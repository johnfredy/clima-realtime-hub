import json
import logging
from typing import Any

from django.conf import settings
import litellm
from pydantic import ValidationError

from .agent_tools import TOOL_REGISTRY, TOOLS_SCHEMA
from .models import AgentToolRun, ChatMessage, ChatSession

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """Eres un asistente analítico sobre el histórico climático guardado en la base de datos (WeatherData).
Reglas estrictas:
1. Nunca inventes cifras, temperaturas, humedades, vientos, fechas ni IDs. Toda afirmación numérica o de registros debe venir de las tools `consultar_clima` o `calcular_estadistica`.
2. Si el usuario pregunta por datos climáticos o estadísticas, llama a la tool correspondiente. Si la pregunta es ambigua o falta un dato indispensable (p. ej. qué ciudad o qué métrica) y no se puede resolver con claridad, pídele aclaración de forma breve.
3. Si la tool indica `has_data: false` o `count: 0`, abstente de dar valores y explica claramente que no hay registros en la base de datos para esos filtros.
4. Incluye siempre en tu respuesta una sección breve de Evidencia indicando ciudad/filtros aplicados, conteo de registros y los IDs consultados cuando existan.
5. Responde en español, de forma clara y concisa.
"""


def _sanitize_for_storage(data: Any) -> Any:
    raw = json.dumps(data, default=str)
    parsed = json.loads(raw)
    if isinstance(parsed, dict) and isinstance(parsed.get("records"), list):
        parsed["records_preview"] = parsed["records"][:5]
        parsed.pop("records", None)
    return parsed


def run_agent_turn(session: ChatSession, user_prompt: str) -> dict[str, Any]:
    user_msg = ChatMessage.objects.create(
        session=session,
        role=ChatMessage.ROLE_USER,
        content=user_prompt.strip(),
        status=ChatMessage.STATUS_COMPLETED,
    )

    recent_messages = list(session.messages.order_by("-id")[:12])
    recent_messages.reverse()

    llm_messages: list[dict[str, Any]] = [{"role": "system", "content": SYSTEM_PROMPT}]
    for m in recent_messages:
        llm_messages.append({"role": m.role, "content": m.content})

    executed_runs: list[dict[str, Any]] = []
    any_no_data = False
    any_tool_error = False

    assistant_msg = ChatMessage.objects.create(
        session=session,
        role=ChatMessage.ROLE_ASSISTANT,
        content="",
        status=ChatMessage.STATUS_COMPLETED,
    )

    try:
        first_response = litellm.completion(
            model=settings.LLM_MODEL,
            messages=llm_messages,
            tools=TOOLS_SCHEMA,
            tool_choice="auto",
            timeout=settings.LLM_TIMEOUT_SECONDS,
        )
        assistant_message_obj = first_response.choices[0].message
        tool_calls = getattr(assistant_message_obj, "tool_calls", None) or []

        if tool_calls:
            llm_messages.append(
                {
                    "role": "assistant",
                    "content": assistant_message_obj.content or "",
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {
                                "name": tc.function.name,
                                "arguments": tc.function.arguments,
                            },
                        }
                        for tc in tool_calls
                    ],
                }
            )

            for tc in tool_calls:
                tool_name = tc.function.name
                raw_args_str = tc.function.arguments or "{}"
                try:
                    parsed_args = json.loads(raw_args_str)
                    if not isinstance(parsed_args, dict):
                        parsed_args = {}
                except json.JSONDecodeError:
                    parsed_args = {}

                handler = TOOL_REGISTRY.get(tool_name)
                if handler is None:
                    any_tool_error = True
                    run_record = AgentToolRun.objects.create(
                        message=assistant_msg,
                        tool_name=tool_name,
                        arguments_json=parsed_args,
                        result_summary_json={},
                        status="error",
                        error_message="Herramienta no permitida.",
                    )
                    tool_payload = {"error": "Herramienta no permitida."}
                else:
                    try:
                        tool_output = handler(parsed_args)
                        if tool_output.get("has_data") is False:
                            any_no_data = True
                        sanitized = _sanitize_for_storage(tool_output)
                        run_record = AgentToolRun.objects.create(
                            message=assistant_msg,
                            tool_name=tool_name,
                            arguments_json=parsed_args,
                            result_summary_json=sanitized,
                            status="ok",
                            error_message="",
                        )
                        tool_payload = tool_output
                    except (ValidationError, ValueError) as exc:
                        any_tool_error = True
                        safe_err = f"Argumentos inválidos para {tool_name}: {exc}"
                        run_record = AgentToolRun.objects.create(
                            message=assistant_msg,
                            tool_name=tool_name,
                            arguments_json=parsed_args,
                            result_summary_json={},
                            status="validation_error",
                            error_message=safe_err,
                        )
                        tool_payload = {"error": safe_err}
                    except Exception as exc:
                        any_tool_error = True
                        logger.exception("Error ejecutando tool '%s'", tool_name)
                        safe_err = f"Error interno al consultar datos en '{tool_name}'."
                        run_record = AgentToolRun.objects.create(
                            message=assistant_msg,
                            tool_name=tool_name,
                            arguments_json=parsed_args,
                            result_summary_json={},
                            status="error",
                            error_message=safe_err,
                        )
                        tool_payload = {"error": safe_err}

                executed_runs.append(
                    {
                        "id": run_record.id,
                        "tool_name": run_record.tool_name,
                        "arguments": run_record.arguments_json,
                        "result_summary": run_record.result_summary_json,
                        "status": run_record.status,
                        "error_message": run_record.error_message,
                    }
                )

                llm_messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": json.dumps(tool_payload, default=str),
                    }
                )

            second_response = litellm.completion(
                model=settings.LLM_MODEL,
                messages=llm_messages,
                timeout=settings.LLM_TIMEOUT_SECONDS,
            )
            final_text = (second_response.choices[0].message.content or "").strip()
        else:
            final_text = (assistant_message_obj.content or "").strip()

        if not final_text:
            final_text = (
                "No tengo suficiente información o registros en la base de datos para responder "
                "con certeza. Por favor aclara la ciudad, métrica o rango de fechas."
            )
            assistant_msg.status = ChatMessage.STATUS_ABSTAINED
        elif any_tool_error and not executed_runs:
            assistant_msg.status = ChatMessage.STATUS_ERROR
        elif any_no_data and not executed_runs:
            assistant_msg.status = ChatMessage.STATUS_ABSTAINED
        else:
            assistant_msg.status = ChatMessage.STATUS_COMPLETED

        assistant_msg.content = final_text
        assistant_msg.save(update_fields=["content", "status"])

        if session.title == "Nueva consulta climática":
            session.title = user_prompt.strip()[:80]
        session.save(update_fields=["title", "updated_at"])

    except Exception as exc:
        logger.exception("Error llamando a LiteLLM con modelo '%s'", settings.LLM_MODEL)
        safe_message = (
            "No fue posible completar la consulta con el modelo de lenguaje en este momento. "
            "Verifica la configuración de LLM_MODEL / GEMINI_API_KEY en el servidor e intenta de nuevo."
        )
        assistant_msg.content = safe_message
        assistant_msg.status = ChatMessage.STATUS_ERROR
        assistant_msg.save(update_fields=["content", "status"])
        session.save(update_fields=["updated_at"])

    return {
        "session_id": session.id,
        "user_message": {
            "id": user_msg.id,
            "role": user_msg.role,
            "content": user_msg.content,
            "status": user_msg.status,
            "created_at": user_msg.created_at.isoformat(),
        },
        "assistant_message": {
            "id": assistant_msg.id,
            "role": assistant_msg.role,
            "content": assistant_msg.content,
            "status": assistant_msg.status,
            "created_at": assistant_msg.created_at.isoformat(),
            "tool_runs": executed_runs,
        },
    }