import type { WeatherRecord } from "../types/weather";

interface Props {
  rows: WeatherRecord[];
  count: number;
  page: number;
  pageSize: number;
  filterCity: string;
  loading: boolean;
  onFilterCityChange: (value: string) => void;
  onPageChange: (nextPage: number) => void;
}

export function WeatherHistoryTable({
  rows,
  count,
  page,
  pageSize,
  filterCity,
  loading,
  onFilterCityChange,
  onPageChange,
}: Props) {
  const totalPages = Math.max(1, Math.ceil(count / pageSize));

  return (
    <div
      style={{
        border: "1px solid #e2e8f0",
        borderRadius: "12px",
        padding: "16px",
        background: "#ffffff",
        marginTop: "20px",
      }}
    >
      <div
        style={{
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "space-between",
          alignItems: "center",
          gap: "12px",
          marginBottom: "12px",
        }}
      >
        <h4 style={{ margin: 0 }}>Histórico WeatherData ({count} registros)</h4>
        <input
          type="text"
          placeholder="Filtrar tabla por ciudad..."
          value={filterCity}
          onChange={(e) => onFilterCityChange(e.target.value)}
          style={{
            padding: "8px 12px",
            borderRadius: "8px",
            border: "1px solid #cbd5e1",
            minWidth: "220px",
          }}
        />
      </div>

      <div style={{ overflowX: "auto" }}>
        <table
          style={{
            width: "100%",
            borderCollapse: "collapse",
            fontSize: "0.92rem",
          }}
        >
          <thead>
            <tr style={{ borderBottom: "2px solid #e2e8f0", textAlign: "left" }}>
              <th style={{ padding: "8px" }}>ID</th>
              <th style={{ padding: "8px" }}>Ciudad</th>
              <th style={{ padding: "8px" }}>Temp (°C)</th>
              <th style={{ padding: "8px" }}>Humedad (%)</th>
              <th style={{ padding: "8px" }}>Viento (m/s)</th>
              <th style={{ padding: "8px" }}>Timestamp</th>
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr>
                <td colSpan={6} style={{ padding: "14px", textAlign: "center" }}>
                  Cargando registros...
                </td>
              </tr>
            ) : rows.length === 0 ? (
              <tr>
                <td colSpan={6} style={{ padding: "14px", textAlign: "center" }}>
                  No hay registros para mostrar.
                </td>
              </tr>
            ) : (
              rows.map((item) => (
                <tr
                  key={item.id}
                  style={{ borderBottom: "1px solid #f1f5f9" }}
                >
                  <td style={{ padding: "8px" }}>{item.id}</td>
                  <td style={{ padding: "8px" }}>
                    <strong>{item.city}</strong>
                  </td>
                  <td style={{ padding: "8px" }}>{item.temperature.toFixed(1)}</td>
                  <td style={{ padding: "8px" }}>{item.humidity.toFixed(0)}</td>
                  <td style={{ padding: "8px" }}>{item.wind_speed.toFixed(1)}</td>
                  <td style={{ padding: "8px" }}>
                    {new Date(item.timestamp).toLocaleString()}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          marginTop: "14px",
        }}
      >
        <span style={{ fontSize: "0.85rem", color: "#64748b" }}>
          Página {page} de {totalPages}
        </span>
        <div style={{ display: "flex", gap: "8px" }}>
          <button
            type="button"
            disabled={page <= 1 || loading}
            onClick={() => onPageChange(page - 1)}
            style={{ padding: "6px 12px", cursor: "pointer" }}
          >
            Anterior
          </button>
          <button
            type="button"
            disabled={page >= totalPages || loading}
            onClick={() => onPageChange(page + 1)}
            style={{ padding: "6px 12px", cursor: "pointer" }}
          >
            Siguiente
          </button>
        </div>
      </div>
    </div>
  );
}