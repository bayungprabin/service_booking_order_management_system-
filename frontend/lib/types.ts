export type UserRole = "CUSTOMER" | "ADMIN";

export type BookingStatus =
  | "PENDING"
  | "CONFIRMED"
  | "IN_PROGRESS"
  | "COMPLETED"
  | "CANCELLED";

export interface BookingStatusChangedEvent {
  type: "booking.updated";
  booking_id: number;
  status: BookingStatus;
}

export interface BookingEventsReady {
  type: "connection.ready";
}

export type AdminBookingEventsMessage =
  | BookingStatusChangedEvent
  | BookingEventsReady;

export interface User {
  id: number;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
}

export interface Service {
  id: number;
  name: string;
  description: string | null;
  price: string;
  duration_minutes: number;
  is_active: boolean;
}

export interface Booking {
  id: number;
  user_id: number;
  service_id: number;
  service_name: string;
  booking_date: string;
  start_time: string;
  status: BookingStatus;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface AdminBooking extends Booking {
  customer_full_name: string;
}

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  size: number;
}

export interface ServiceFilters {
  search?: string;
  min_price?: string;
  max_price?: string;
  sort_by?: "id" | "name" | "price" | "duration_minutes" | "created_at";
  sort_order?: "asc" | "desc";
  page?: number;
  size?: number;
}

export interface BookingFilters {
  status?: BookingStatus;
  date_from?: string;
  date_to?: string;
  sort_by?: "id" | "booking_date" | "start_time" | "status" | "created_at";
  sort_order?: "asc" | "desc";
  page?: number;
  size?: number;
}

export interface ServicePayload {
  name: string;
  description: string | null;
  price: number;
  duration_minutes: number;
  is_active?: boolean;
}

export interface BookingPayload {
  service_id: number;
  booking_date: string;
  start_time: string;
  notes: string | null;
}

export interface ApiProblem {
  detail: string | Array<{ msg?: string }>;
  code: string;
}
