export interface WeatherRecord {
  id: number;
  city: string;
  temperature: number;
  humidity: number;
  wind_speed: number;
  timestamp: string;
  source?: string;
}

export interface PaginatedWeatherResponse {
  count: number;
  next: string | null;
  previous: string | null;
  results: WeatherRecord[];
}

export interface CityStats {
  avg_temperature: number | null;
  min_temperature: number | null;
  max_temperature: number | null;
  avg_humidity: number | null;
  avg_wind_speed: number | null;
}

export interface CityComparisonEntry {
  latest: WeatherRecord | null;
  stats: CityStats;
  series: WeatherRecord[];
}

export interface DashboardDataResponse {
  cities: string[];
  comparison: Record<string, CityComparisonEntry>;
}

export interface FetchWeatherResponse {
  results: WeatherRecord[];
  errors: Array<{ city: string; detail: string }>;
}