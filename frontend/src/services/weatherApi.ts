import type {
  DashboardDataResponse,
  FetchWeatherResponse,
  PaginatedWeatherResponse,
} from "../types/weather";

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api";

async function parseJsonOrThrow<T>(response: Response): Promise<T> {
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const message =
      (data as { detail?: string }).detail ||
      `Error HTTP ${response.status} al comunicarse con el backend.`;
    throw new Error(message);
  }
  return data as T;
}

export async function fetchWeatherForCities(
  cities: string[],
  forceRefresh = false
): Promise<FetchWeatherResponse> {
  const response = await fetch(`${API_BASE_URL}/weather/fetch/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ cities, force_refresh: forceRefresh }),
  });
  return parseJsonOrThrow<FetchWeatherResponse>(response);
}

export async function getDashboardData(
  cityA: string,
  cityB: string,
  limit = 20
): Promise<DashboardDataResponse> {
  const params = new URLSearchParams({
    city_a: cityA,
    city_b: cityB,
    limit: String(limit),
  });
  const response = await fetch(
    `${API_BASE_URL}/dashboard-data/?${params.toString()}`
  );
  return parseJsonOrThrow<DashboardDataResponse>(response);
}

export async function getWeatherHistory(params: {
  page?: number;
  pageSize?: number;
  city?: string;
}): Promise<PaginatedWeatherResponse> {
  const search = new URLSearchParams();
  search.set("page", String(params.page ?? 1));
  search.set("page_size", String(params.pageSize ?? 10));
  if (params.city && params.city.trim()) {
    search.set("city", params.city.trim());
  }

  const response = await fetch(`${API_BASE_URL}/weather/?${search.toString()}`);
  return parseJsonOrThrow<PaginatedWeatherResponse>(response);
}

export function getCsvExportUrl(city?: string): string {
  const search = new URLSearchParams();
  if (city && city.trim()) {
    search.set("city", city.trim());
  }
  const query = search.toString();
  return query
    ? `${API_BASE_URL}/weather/export/?${query}`
    : `${API_BASE_URL}/weather/export/`;
}