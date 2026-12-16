import { firebaseAuth } from "./firebase";

const GUEST_KEY = "kinora.guest";

/** RFC 4122 v4 UUID. crypto.randomUUID only exists on https/localhost, and phones on the LAN use plain http. */
function uuid4(): string {
  if (typeof crypto.randomUUID === "function") return crypto.randomUUID();
  const b = crypto.getRandomValues(new Uint8Array(16));
  b[6] = (b[6] & 0x0f) | 0x40;
  b[8] = (b[8] & 0x3f) | 0x80;
  const h = Array.from(b, (x) => x.toString(16).padStart(2, "0")).join("");
  return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`;
}

export function guestId(): string {
  if (typeof window === "undefined") return "";
  let id = localStorage.getItem(GUEST_KEY);
  if (!id) {
    id = uuid4();
    localStorage.setItem(GUEST_KEY, id);
  }
  return id;
}

export function resetGuest() {
  localStorage.removeItem(GUEST_KEY);
}

export function hasGuest() {
  return typeof window !== "undefined" && localStorage.getItem(GUEST_KEY) != null;
}

async function headers(withGuest: boolean): Promise<Record<string, string>> {
  const user = firebaseAuth()?.currentUser;
  if (!user) return { "X-Guest-Id": guestId() };
  const h: Record<string, string> = { Authorization: `Bearer ${await user.getIdToken()}` };
  if (withGuest && hasGuest()) h["X-Guest-Id"] = guestId(); // only when merging a guest into the account
  return h;
}

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

export async function api<T = unknown>(path: string, init: RequestInit & { json?: unknown; withGuest?: boolean } = {}): Promise<T> {
  const { json, withGuest = false, ...rest } = init;
  const res = await fetch(`/api${path}`, {
    ...rest,
    headers: {
      ...(await headers(withGuest)),
      ...(json !== undefined ? { "Content-Type": "application/json" } : {}),
      ...rest.headers,
    },
    body: json !== undefined ? JSON.stringify(json) : rest.body,
  });
  if (!res.ok) {
    let msg = res.statusText;
    try {
      msg = (await res.json()).error ?? msg;
    } catch {}
    throw new ApiError(res.status, msg);
  }
  return res.json() as Promise<T>;
}

export const fetcher = <T,>(path: string) => api<T>(path);
