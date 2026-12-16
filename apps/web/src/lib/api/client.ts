import createClient, { type Middleware } from "openapi-fetch";

import { answeredBy, slowEnded, slowStarted } from "../status";
import type { components, paths } from "./schema";

export type Schemas = components["schemas"];
export type Person = Schemas["PersonOut"];
export type LeaveSummary = Schemas["LeaveSummary"];
export type LeaveDetail = Schemas["LeaveDetail"];
export type Duty = Schemas["DutyOut"];
export type Assignment = Schemas["AssignmentOut"];
export type Finding = Schemas["FindingOut"];
export type ChangeRequest = Schemas["ChangeOut"];
export type ReturnView = Schemas["ReturnView"];
export type ReturnItem = Schemas["ReturnItemOut"];
export type ReturnExplanation = Schemas["ReturnExplanation"];

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

// The signed session token from POST /api/v1/session. The API verifies it on every request.
let sessionToken: string | null = null;
export function setApiToken(token: string | null) {
  sessionToken = token;
}

const persona: Middleware = {
  onRequest({ request }) {
    if (sessionToken) request.headers.set("Authorization", `Bearer ${sessionToken}`);
    return request;
  },
  onResponse({ response }) {
    // An expired or invalid session: forget it and go back to sign-in once.
    if (response.status === 401 && sessionToken && typeof window !== "undefined") {
      sessionToken = null;
      try {
        window.localStorage.removeItem("shetu.session");
      } catch {
        /* storage blocked */
      }
      // A full page load on purpose: this runs outside React, so the router is not available.
      // eslint-disable-next-line @next/next/no-location-assign-relative-destination
      window.location.assign("/sign-in");
    }
    return response;
  },
};

// A read that takes this long is probably waking the sleeping server.
const SLOW_MS = 5_000;
// The API gives one model step 45 seconds and a whole operation 80; past this the answer is not coming.
const GIVE_UP_MS = 90_000;

async function watched(request: Request): Promise<Response> {
  // Fail closed if any component in the simulated workspace tries to use the live transport.
  if (typeof window !== "undefined" && /^\/tour\/?$/.test(window.location.pathname))
    throw new Error("Live requests are disabled in the tour.");
  let slow = false;
  const timer =
    request.method === "GET" && typeof window !== "undefined"
      ? setTimeout(() => {
          slow = true;
          slowStarted();
        }, SLOW_MS)
      : undefined;
  try {
    const response = await fetch(request, { signal: AbortSignal.timeout(GIVE_UP_MS) });
    const ai = response.headers.get("x-shetu-ai");
    if (ai) answeredBy(ai);
    return response;
  } catch {
    throw new Error("The server did not answer. Check the connection and try again.");
  } finally {
    clearTimeout(timer);
    if (slow) slowEnded();
  }
}

export const api = createClient<paths>({ baseUrl: API_URL, fetch: watched });
api.use(persona);

/** Turns an openapi-fetch error body into a readable message. */
export function errorMessage(error: unknown): string {
  if (!error) return "Something went wrong.";
  if (typeof error === "string") return error;
  const detail = (error as { detail?: unknown }).detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((d: { message?: string; msg?: string }) => d.message ?? d.msg ?? "")
      .filter(Boolean)
      .join(" ");
  }
  if (detail && typeof detail === "object" && "message" in detail) {
    return String((detail as { message: string }).message);
  }
  return "Something went wrong.";
}

/** A refusal from the API, with its status, so that only server trouble is tried again. */
export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

/** Unwraps an openapi-fetch result, throwing a readable Error on failure. */
export async function unwrap<T>(
  promise: Promise<{ data?: T; error?: unknown; response: Response }>,
): Promise<T> {
  const { data, error, response } = await promise;
  // 204 No Content is a success with no body (for example, resetting the demo).
  if (error !== undefined || !response.ok || (data === undefined && response.status !== 204)) {
    throw new ApiError(errorMessage(error) || `Request failed (${response.status}).`, response.status);
  }
  return data as T;
}
