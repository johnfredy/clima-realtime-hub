import {Bar,BarChart,CartesianGrid,Legend,Line,LineChart,ResponsiveContainer,Tooltip,XAxis,YAxis,} from "recharts";
import type { CityComparisonEntry } from "../types/weather";

interface Props {
  cityA: string;
  cityB: string;
  comparison: Record<string, CityComparisonEntry>;
}

function getEntry(
  comparison: Record<string, CityComparisonEntry>,
  city: string
): CityComparisonEntry | undefined {
  if (!city) return undefined;
  if (comparison[city]) return comparison[city];
  const lower = city.toLowerCase();
  const key = Object.keys(comparison).find((k) => k.toLowerCase() === lower);
  return key ? comparison[key] : undefined;
}

export function WeatherCharts({ cityA, cityB, comparison }: Props) {
  const entryA = getEntry(comparison, cityA);
  const entryB = getEntry(comparison, cityB);

  const seriesA = entryA?.series ?? [];
  const seriesB = entryB?.series ?? [];
  const maxLen = Math.max(seriesA.length, seriesB.length);

  const timeSeriesData = Array.from({ length: maxLen }, (_, idx) => {
    const a = seriesA[idx];
    const b = seriesB[idx];
    const refTime = a?.timestamp || b?.timestamp;
    return {
      label: refTime
        ? new Date(refTime).toLocaleTimeString([], {
            hour: "2-digit",
            minute: "2-digit",
            second: "2-digit",
          })
        : `#${idx + 1}`,
      [cityA || "Ciudad A"]: a ? a.temperature : null,
      [cityB || "Ciudad B"]: b ? b.temperature : null,
    };
  });

  const comparisonBarData = [
    {
      metric: "Temp (°C)",
      [cityA || "Ciudad A"]: entryA?.latest?.temperature ?? 0,
      [cityB || "Ciudad B"]: entryB?.latest?.temperature ?? 0,
    },
    {
      metric: "Humedad (%)",
      [cityA || "Ciudad A"]: entryA?.latest?.humidity ?? 0,
      [cityB || "Ciudad B"]: entryB?.latest?.humidity ?? 0,
    },
    {
      metric: "Viento (m/s)",
      [cityA || "Ciudad A"]: entryA?.latest?.wind_speed ?? 0,
      [cityB || "Ciudad B"]: entryB?.latest?.wind_speed ?? 0,
    },
  ];

  return (
    <div
      style={{
        display: "grid",
        gridTemplateColumns: "repeat(auto-fit, minmax(340px, 1fr))",
        gap: "16px",
        marginTop: "20px",
      }}
    >
      <div
        style={{
          border: "1px solid #e2e8f0",
          borderRadius: "12px",
          padding: "16px",
          background: "#ffffff",
        }}
      >
        <h4 style={{ marginTop: 0 }}>Serie de tiempo — Temperatura (°C)</h4>
        <div style={{ width: "100%", height: 260 }}>
          <ResponsiveContainer>
            <LineChart data={timeSeriesData}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="label" />
              <YAxis />
              <Tooltip />
              <Legend />
              {cityA && (
                <Line
                  type="monotone"
                  dataKey={cityA}
                  stroke="#2563eb"
                  strokeWidth={2}
                  connectNulls
                />
              )}
              {cityB && (
                <Line
                  type="monotone"
                  dataKey={cityB}
                  stroke="#16a34a"
                  strokeWidth={2}
                  connectNulls
                />
              )}
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div
        style={{
          border: "1px solid #e2e8f0",
          borderRadius: "12px",
          padding: "16px",
          background: "#ffffff",
        }}
      >
        <h4 style={{ marginTop: 0 }}>Comparación actual entre ciudades</h4>
        <div style={{ width: "100%", height: 260 }}>
          <ResponsiveContainer>
            <BarChart data={comparisonBarData}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="metric" />
              <YAxis />
              <Tooltip />
              <Legend />
              {cityA && <Bar dataKey={cityA} fill="#2563eb" />}
              {cityB && <Bar dataKey={cityB} fill="#16a34a" />}
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
}