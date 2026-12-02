import type {
  AdminBooking,
  ApiProblem,
  Booking,
  BookingFilters,
  BookingPayload,
  BookingStatus,
  Page,
  Service,
  ServiceFilters,
  ServicePayload,
  User,
} from "@/lib/types";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL?.trim().replace(/\/+$/, "");
const TOKEN_KEY = "service-booking-token";
export const AUTH_SESSION_EXPIRED_EVENT = "auth:session-expired";
const AUTH_ENDPOINTS_WITHOUT_REFRESH = new Set([
  "/auth/login",
  "/auth/register",
  "/auth/token",
  "/auth/refresh",
  "/auth/logout",
]);
let refreshInFlight: Promise<string | null> | null = null;

export function getAccessToken(): string | null {
  return typeof window === "undefined"
    ? null
    : window.sessionStorage.getItem(TOKEN_KEY);
}

export function setAccessToken(token: string): void {
  window.sessionStorage.setItem(TOKEN_KEY, token);
}

export function clearAccessToken(notify = false): void {
  if (typeof window === "undefined") return;
  window.sessionStorage.removeItem(TOKEN_KEY);
  if (notify) {
    window.dispatchEvent(new Event(AUTH_SESSION_EXPIRED_EVENT));
  }
}

export async function refreshAccessToken(): Promise<string | null> {
  if (refreshInFlight) return refreshInFlight;
  if (!API_BASE_URL) {
    throw new Error("NEXT_PUBLIC_API_URL is not configured.");
  }

  const refreshing = (async () => {
    const response = await fetch(`${API_BASE_URL}/auth/refresh`, {
      method: "POST",
      headers: { Accept: "application/json" },
      credentials: "include",
      cache: "no-store",
    });
    if (response.status === 401) {
      clearAccessToken(true);
      return null;
    }

    const result = await readResponse<{ access_token: string }>(response);
    setAccessToken(result.access_token);
    return result.access_token;
  })();
  refreshInFlight = refreshing;

  try {
    return await refreshing;
  } finally {
    if (refreshInFlight === refreshing) {
      refreshInFlight = null;
    }
  }
}

export function bookingEventsUrl(audience: "admin" | "customer"): string | null {
  if (!API_BASE_URL) return null;

  const url = new URL(API_BASE_URL);
  url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
  url.pathname = `${url.pathname.replace(/\/+$/, "")}/ws/${audience}/bookings`;
  url.search = "";
  url.hash = "";
  return url.toString();
}

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
    public readonly code: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

function getErrorMessage(problem: ApiProblem): string {
  if (typeof problem.detail === "string") {
    return problem.detail;
  }

  const firstError = problem.detail.find((item) => item.msg);
  return firstError?.msg ?? "The request could not be completed.";
}

async function request<T>(
  path: string,
  init: RequestInit = {},
): Promise<T> {
  if (!API_BASE_URL) {
    throw new Error("NEXT_PUBLIC_API_URL is not configured.");
  }

  const token = getAccessToken();
  let response = await sendRequest(path, init, token);
  if (response.status === 401 && !AUTH_ENDPOINTS_WITHOUT_REFRESH.has(path)) {
    const currentToken = getAccessToken();
    const replacement =
      currentToken && token !== currentToken
        ? currentToken
        : await refreshAccessToken();
    if (replacement) {
      response = await sendRequest(path, init, replacement);
    }
  }

  return readResponse<T>(response);
}

async function sendRequest(
  path: string,
  init: RequestInit,
  token: string | null,
): Promise<Response> {
  const headers = new Headers(init.headers);
  headers.set("Accept", "application/json");

  if (init.body !== undefined) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers,
    credentials: "include",
    cache: "no-store",
  });

  return response;
}

async function readResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    let problem: ApiProblem;
    try {
      problem = (await response.json()) as ApiProblem;
    } catch {
      throw new ApiError(
        `The server returned an unexpected response (${response.status}).`,
        response.status,
        "invalid_response",
      );
    }
    throw new ApiError(
      getErrorMessage(problem),
      response.status,
      problem.code,
    );
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

function jsonBody(value: unknown): string {
  return JSON.stringify(value);
}

function queryString(params: object): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== "") {
      search.set(key, String(value));
    }
  }
  const query = search.toString();
  return query ? `?${query}` : "";
}

export const api = {
  register: (payload: {
    email: string;
    full_name: string;
    password: string;
  }) =>
    request<User>("/auth/register", {
      method: "POST",
      body: jsonBody(payload),
    }),

  login: (payload: { email: string; password: string }) =>
    request<{ access_token: string; token_type: string }>("/auth/login", {
      method: "POST",
      body: jsonBody(payload),
    }),

  logout: () => request<void>("/auth/logout", { method: "POST" }),

  currentUser: () => request<User>("/auth/me"),

  services: (filters: ServiceFilters = {}) =>
    request<Page<Service>>(`/services${queryString(filters)}`),

  service: (serviceId: number) => request<Service>(`/services/${serviceId}`),

  createService: (payload: ServicePayload) =>
    request<Service>("/services", {
      method: "POST",
      body: jsonBody(payload),
    }),

  updateService: (serviceId: number, payload: Partial<ServicePayload>) =>
    request<Service>(`/services/${serviceId}`, {
      method: "PATCH",
      body: jsonBody(payload),
    }),

  deactivateService: (serviceId: number) =>
    request<void>(`/services/${serviceId}`, { method: "DELETE" }),

  customerBookings: (filters: Omit<BookingFilters, "date_from" | "date_to"> = {}) =>
    request<Page<Booking>>(`/bookings${queryString(filters)}`),

  adminBookings: (filters: BookingFilters = {}) =>
    request<Page<AdminBooking>>(`/admin/bookings${queryString(filters)}`),

  createBooking: (payload: BookingPayload) =>
    request<Booking>("/bookings", {
      method: "POST",
      body: jsonBody(payload),
    }),

  cancelBooking: (bookingId: number) =>
    request<Booking>(`/bookings/${bookingId}/cancel`, { method: "POST" }),

  updateBookingStatus: (bookingId: number, status: BookingStatus) =>
    request<AdminBooking>(`/admin/bookings/${bookingId}/status`, {
      method: "PATCH",
      body: jsonBody({ status }),
    }),
};
