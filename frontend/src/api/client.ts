export type PlanRequest = {
  conversation_id?: string;
  message?: string;
  location: string;
  latitude?: number | null;
  longitude?: number | null;
  radius_m: number;
  available_minutes: number;
  budget_amount?: number | null;
  currency: string;
  interests: string[];
  group_size: number;
  pace: 'relaxed' | 'balanced' | 'active';
  setting: 'any' | 'indoor' | 'outdoor';
  travel_mode: 'WALK' | 'DRIVE' | 'TRANSIT' | 'BICYCLE';
  accessibility_needs: string[];
  locale: string;
};

export type PlanResponse = {
  conversation_id: string;
  title: string;
  summary: string;
  stops: { place_id: string; name: string; address?: string | null; activity: string; visit_minutes: number; travel_minutes_from_previous?: number | null; estimated_spend_min?: number | null; estimated_spend_max?: number | null; maps_uri?: string | null }[];
  total_visit_minutes: number;
  total_travel_minutes?: number | null;
  estimated_total_min?: number | null;
  estimated_total_max?: number | null;
  currency: string;
  assumptions: string[];
  data_caveats: string[];
  status: string;
};

function resolveApiBaseUrl(configuredUrl?: string): string {
  const base = configuredUrl?.trim().replace(/\/+$/, '');
  if (!base) return '/api/v1';
  return /\/api\/v1$/i.test(base) ? base : `${base}/api/v1`;
}

export const apiBaseUrl = resolveApiBaseUrl(import.meta.env.VITE_API_BASE_URL);

export async function createPlan(request: PlanRequest): Promise<PlanResponse> {
  const response = await fetch(`${apiBaseUrl}/plans`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(request) });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail ?? `Plan request failed (${response.status})`);
  }
  return response.json() as Promise<PlanResponse>;
}

export async function clearConversation(id: string): Promise<void> {
  const response = await fetch(`${apiBaseUrl}/conversations/${id}`, { method: 'DELETE' });
  if (!response.ok && response.status !== 404) throw new Error(`Clear request failed (${response.status})`);
}

export async function reverseGeocode(latitude: number, longitude: number): Promise<string> {
  const params = new URLSearchParams({ latitude: String(latitude), longitude: String(longitude) });
  const response = await fetch(`${apiBaseUrl}/location/reverse-geocode?${params}`);
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(body.detail ?? 'Could not find a readable address for your location.');
  return body.formatted_address as string;
}


