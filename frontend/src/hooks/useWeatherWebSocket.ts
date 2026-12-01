import { useEffect, useRef, useState } from "react";
import type { WeatherRecord } from "../types/weather";

const WS_BASE_URL =
  import.meta.env.VITE_WS_BASE_URL || "ws://localhost:8000";

export function useWeatherWebSocket(
  onWeatherCreated: (record: WeatherRecord) => void
) {
  const [connected, setConnected] = useState(false);
  const callbackRef = useRef(onWeatherCreated);
  callbackRef.current = onWeatherCreated;

  useEffect(() => {
    let active = true;
    let reconnectTimer: number | undefined;
    let attempt = 0;
    let ws: WebSocket | undefined;

    const connect = () => {
      if (!active) return;
      ws = new WebSocket(`${WS_BASE_URL}/ws/weather/`);

      ws.onopen = () => {
        if (!active) return;
        attempt = 0;
        setConnected(true);
      };

      ws.onclose = () => {
        if (!active) return;
        setConnected(false);
        const delay = Math.min(1000 * 2 ** attempt, 10000);
        attempt += 1;
        reconnectTimer = window.setTimeout(connect, delay);
      };

      ws.onerror = () => {
        if (!active) return;
        setConnected(false);
      };

      ws.onmessage = (event) => {
        try {
          const parsed = JSON.parse(event.data);
          if (parsed?.event === "weather.created" && parsed?.data) {
            callbackRef.current(parsed.data as WeatherRecord);
          }
        } catch {
          // Ignorar tramas no JSON
        }
      };
    };

    connect();

    return () => {
      active = false;
      if (reconnectTimer) window.clearTimeout(reconnectTimer);
      ws?.close();
    };
  }, []);

  return { connected };
}