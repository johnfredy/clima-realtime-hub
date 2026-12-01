import type { CityComparisonEntry } from "../types/weather";

interface Props {
  cityA: string;
  cityB: string;
  comparison: Record<string, CityComparisonEntry>;
}

function findEntry(
  comparison: Record<string, CityComparisonEntry>,
  city: string
): CityComparisonEntry | undefined {
  if (comparison[city]) return comparison[city];
  const lower = city.toLowerCase();
  const matchKey = Object.keys(comparison).find(
    (k) => k.toLowerCase() === lower
  );
  return matchKey ? comparison[matchKey] : undefined;
}

export function CityComparisonCards({ cityA, cityB, comparison }: Props) {
  const cities = [cityA, cityB].filter(Boolean);

  return (
    <div
      style={{
        display: "grid",
        gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))",
        gap: "16px",
      }}
    >
      {cities.map((city) => {
        const entry = findEntry(comparison, city);
        const latest = entry?.latest;
        const avgTemp = entry?.stats?.avg_temperature;

        return (
          <div
            key={city}
            style={{
              border: "1px solid #e2e8f0",
              borderRadius: "12px",
              padding: "18px",
              background: "#ffffff",
              boxShadow: "0 1px 3px rgba(0,0,0,0.05)",
            }}
          >
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "baseline",
                marginBottom: "12px",
              }}
            >
              <h3 style={{ margin: 0, fontSize: "1.2rem" }}>{city}</h3>
              {latest?.timestamp && (
                <small style={{ color: "#64748b" }}>
                  {new Date(latest.timestamp).toLocaleTimeString()}
                </small>
              )}
            </div>

            {latest ? (
              <>
                <div
                  style={{
                    display: "grid",
                    gridTemplateColumns: "repeat(3, 1fr)",
                    gap: "10px",
                    textAlign: "center",
                  }}
                >
                  <div>
                    <div style={{ fontSize: "0.8rem", color: "#64748b" }}>
                      Temperatura
                    </div>
                    <strong style={{ fontSize: "1.35rem" }}>
                      {latest.temperature.toFixed(1)}°C
                    </strong>
                  </div>
                  <div>
                    <div style={{ fontSize: "0.8rem", color: "#64748b" }}>
                      Humedad
                    </div>
                    <strong style={{ fontSize: "1.35rem" }}>
                      {latest.humidity.toFixed(0)}%
                    </strong>
                  </div>
                  <div>
                    <div style={{ fontSize: "0.8rem", color: "#64748b" }}>
                      Viento
                    </div>
                    <strong style={{ fontSize: "1.35rem" }}>
                      {latest.wind_speed.toFixed(1)} m/s
                    </strong>
                  </div>
                </div>
                {typeof avgTemp === "number" && (
                  <div
                    style={{
                      marginTop: "12px",
                      fontSize: "0.85rem",
                      color: "#475569",
                    }}
                  >
                    Promedio histórico temp: <strong>{avgTemp.toFixed(1)}°C</strong>
                  </div>
                )}
              </>
            ) : (
              <p style={{ color: "#64748b", margin: 0 }}>
                Sin registros aún. Pulsa &ldquo;Consultar / Actualizar&rdquo;.
              </p>
            )}
          </div>
        );
      })}
    </div>
  );
}