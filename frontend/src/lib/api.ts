export const API_BASE =
  process.env.NEXT_PUBLIC_USE_PROXY === "true"
    ? ""
    : process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

const rawWs = process.env.NEXT_PUBLIC_WS_URL || "ws://localhost:8000/ws/campus";
export const WS_BASE =
  rawWs.startsWith("ws://") || rawWs.startsWith("wss://")
    ? rawWs
    : `wss://${rawWs.replace(/^https?:\/\//, "")}/ws/campus`;

function getCookie(name: string): string | null {
  if (typeof document === "undefined") return null;
  const match = document.cookie.match(new RegExp(`(^| )${name}=([^;]+)`));
  return match ? decodeURIComponent(match[2]) : null;
}

export class ApiError extends Error {
  status: number;
  detail: unknown;
  constructor(message: string, status: number, detail?: unknown) {
    super(message);
    this.status = status;
    this.detail = detail;
  }
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const method = (options.method || "GET").toUpperCase();
  const headers = new Headers(options.headers || {});

  if (
    !headers.has("Content-Type") &&
    options.body &&
    !(options.body instanceof FormData)
  ) {
    headers.set("Content-Type", "application/json");
  }

  if (["POST", "PUT", "PATCH", "DELETE"].includes(method)) {
    const csrf = getCookie("scip_csrf");
    if (csrf && !headers.has("X-CSRF-Token")) {
      headers.set("X-CSRF-Token", csrf);
    }
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
    credentials: "include",
  });

  if (!res.ok) {
    let errBody: Record<string, unknown> = {};
    try {
      errBody = await res.json();
    } catch {
      errBody = { detail: res.statusText };
    }
    const msg =
      typeof errBody.detail === "string"
        ? errBody.detail
        : JSON.stringify(errBody.detail || res.statusText);
    throw new ApiError(msg, res.status, errBody.detail);
  }

  const contentType = res.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    return (await res.json()) as T;
  }
  return (await res.text()) as unknown as T;
}

export interface CurrentUser {
  id: number;
  email: string;
  full_name: string;
  role: "admin" | "faculty" | "student";
  permissions: string[];
  totp_enabled: boolean;
  is_demo_data: boolean;
  student_id: number | null;
  student_code: string | null;
  faculty_id: number | null;
  employee_code: string | null;
  csrf_token: string | null;
  notification_preferences: {
    email_enabled: boolean;
    attendance_alerts: boolean;
    timetable_changes: boolean;
    assignment_reminders: boolean;
    library_due_alerts: boolean;
  };
}
