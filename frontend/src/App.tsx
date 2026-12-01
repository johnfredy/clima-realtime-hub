import { useCallback, useEffect, useState } from "react";
import { CityComparisonCards } from "./components/CityComparisonCards";
import { WeatherCharts } from "./components/WeatherCharts";
import { WeatherHistoryTable } from "./components/WeatherHistoryTable";
import { useWeatherWebSocket } from "./hooks/useWeatherWebSocket";
import {
  fetchWeatherForCities,
  getCsvExportUrl,
  getDashboardData,
  getWeatherHistory,
} from "./services/weatherApi";
import type {
  CityComparisonEntry,
  WeatherRecord,
} from "./types/weather";

export function App() {
  const [cityA, setCityA] = useState("Bogota");
  const [cityB, setCityB] = useState("Medellin");
  const [comparison, setComparison] = useState<
    Record<string, CityComparisonEntry>
  >({});

  const [rows, setRows] = useState<WeatherRecord[]>([]);
  const [totalCount, setTotalCount] = useState(0);
  const [page, setPage] = useState(1);
  const pageSize = 10;
  const [filterCity, setFilterCity] = useState("");

  const [loading, setLoading] = useState(false);
  const [tableLoading, setTableLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [noticeMsg, setNoticeMsg] = useState<string | null>(null);

  const loadDashboard = useCallback(async () => {
    try {
      const data = await getDashboardData(cityA, cityB, 20);
      setComparison(data.comparison);
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : "Error cargando dashboard"
      );
    }
  }, [cityA, cityB]);

  const loadHistory = useCallback(async () => {
    setTableLoading(true);
    try {
      const data = await getWeatherHistory({
        page,
        pageSize,
        city: filterCity,
      });
      setRows(data.results);
      setTotalCount(data.count);
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : "Error cargando histórico"
      );
    } finally {
      setTableLoading(false);
    }
  }, [page, pageSize, filterCity]);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  useEffect(() => {
    loadHistory();
  }, [loadHistory]);

  const handleRealtimeRecord = useCallback(
    (record: WeatherRecord) => {
      setNoticeMsg(
        `Tiempo real: nueva lectura de ${record.city} (${record.temperature}°C)`
      );
      loadDashboard();
      loadHistory();
    },
    [loadDashboard, loadHistory]
  );

  const { connected } = useWeatherWebSocket(handleRealtimeRecord);

  const handleFetchCities = async (forceRefresh = false) => {
    setErrorMsg(null);
    setNoticeMsg(null);
    setLoading(true);

    const cities = [cityA.trim(), cityB.trim()].filter(Boolean);
    if (cities.length === 0) {
      setErrorMsg("Ingresa al menos una ciudad para consultar.");
      setLoading(false);
      return;
    }

    try {
      const res = await fetchWeatherForCities(cities, forceRefresh);
      if (res.errors.length > 0) {
        setErrorMsg(
          res.errors.map((e) => `${e.city}: ${e.detail}`).join(" | ")
        );
      }
      if (res.results.length > 0) {
        const sources = res.results
          .map((r) => `${r.city} [${r.source ?? "ok"}]`)
          .join(", ");
        setNoticeMsg(`Actualizado: ${sources}`);
      }
      await Promise.all([loadDashboard(), loadHistory()]);
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : "Error consultando el clima"
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <main
      style={{
        maxWidth: "1140px",
        margin: "0 auto",
        padding: "24px 16px",
        fontFamily: "system-ui, -apple-system, sans-serif",
        color: "#0f172a",
      }}
    >
      <header
        style={{
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "space-between",
          alignItems: "center",
          gap: "12px",
          marginBottom: "20px",
        }}
      >
        <div>
          <h1 style={{ margin: 0, fontSize: "1.6rem" }}>
            Clima Realtime Hub
          </h1>
          <p style={{ margin: "4px 0 0", color: "#64748b" }}>
            Comparación climática en tiempo real, caché Redis e histórico
          </p>
        </div>
        <span
          style={{
            padding: "6px 12px",
            borderRadius: "999px",
            fontSize: "0.85rem",
            background: connected ? "#dcfce7" : "#fee2e2",
            color: connected ? "#166534" : "#991b1b",
          }}
        >
          WS: {connected ? "Conectado" : "Desconectado"}
        </span>
      </header>

      <section
        style={{
          display: "flex",
          flexWrap: "wrap",
          gap: "12px",
          alignItems: "end",
          background: "#f8fafc",
          padding: "16px",
          borderRadius: "12px",
          border: "1px solid #e2e8f0",
          marginBottom: "20px",
        }}
      >
        <label style={{ display: "flex", flexDirection: "column", gap: "4px" }}>
          <span style={{ fontSize: "0.85rem", fontWeight: 600 }}>Ciudad A</span>
          <input
            type="text"
            value={cityA}
            onChange={(e) => setCityA(e.target.value)}
            style={{
              padding: "8px 12px",
              borderRadius: "8px",
              border: "1px solid #cbd5e1",
            }}
          />
        </label>

        <label style={{ display: "flex", flexDirection: "column", gap: "4px" }}>
          <span style={{ fontSize: "0.85rem", fontWeight: 600 }}>Ciudad B</span>
          <input
            type="text"
            value={cityB}
            onChange={(e) => setCityB(e.target.value)}
            style={{
              padding: "8px 12px",
              borderRadius: "8px",
              border: "1px solid #cbd5e1",
            }}
          />
        </label>

        <button
          type="button"
          disabled={loading}
          onClick={() => handleFetchCities(false)}
          style={{
            padding: "9px 16px",
            borderRadius: "8px",
            border: "none",
            background: "#2563eb",
            color: "#ffffff",
            fontWeight: 600,
            cursor: "pointer",
          }}
        >
          {loading ? "Consultando..." : "Consultar / Actualizar"}
        </button>

        <button
          type="button"
          disabled={loading}
          onClick={() => handleFetchCities(true)}
          style={{
            padding: "9px 14px",
            borderRadius: "8px",
            border: "1px solid #cbd5e1",
            background: "#ffffff",
            cursor: "pointer",
          }}
        >
          Forzar refresco (ignorar caché)
        </button>

        <a
          href={getCsvExportUrl(filterCity)}
          style={{
            padding: "9px 14px",
            borderRadius: "8px",
            border: "1px solid #cbd5e1",
            background: "#ffffff",
            color: "#0f172a",
            textDecoration: "none",
            fontWeight: 500,
          }}
        >
          Exportar CSV
        </a>
      </section>

      {errorMsg && (
        <div
          style={{
            padding: "12px 16px",
            borderRadius: "8px",
            background: "#fef2f2",
            color: "#991b1b",
            border: "1px solid #fecaca",
            marginBottom: "16px",
          }}
        >
          {errorMsg}
        </div>
      )}

      {noticeMsg && (
        <div
          style={{
            padding: "12px 16px",
            borderRadius: "8px",
            background: "#eff6ff",
            color: "#1e40af",
            border: "1px solid #bfdbfe",
            marginBottom: "16px",
          }}
        >
          {noticeMsg}
        </div>
      )}

      <CityComparisonCards
        cityA={cityA}
        cityB={cityB}
        comparison={comparison}
      />

      <WeatherCharts cityA={cityA} cityB={cityB} comparison={comparison} />

      <WeatherHistoryTable
        rows={rows}
        count={totalCount}
        page={page}
        pageSize={pageSize}
        filterCity={filterCity}
        loading={tableLoading}
        onFilterCityChange={(val) => {
          setFilterCity(val);
          setPage(1);
        }}
        onPageChange={(nextPage) => setPage(nextPage)}
      />
    </main>
  );
}

export default App;