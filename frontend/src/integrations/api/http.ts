import { apiBaseUrl } from "./client.ts";

export class ApiError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "ApiError";
  }
}

export async function requestJson<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("Accept", "application/json");
  if (init.body !== undefined) {
    headers.set("Content-Type", "application/json");
  }

  let response: Response;
  try {
    response = await fetch(`${apiBaseUrl()}${path}`, { ...init, headers });
  } catch (error) {
    if (isAbort(error)) {
      throw error;
    }
    throw new ApiError("The trip service could not be reached.");
  }

  const text = await response.text();
  let body: unknown = null;
  if (text) {
    try {
      body = JSON.parse(text) as unknown;
    } catch {
      throw new ApiError(
        response.ok
          ? "The trip service returned an unreadable response."
          : "The trip service could not be reached.",
      );
    }
  }

  if (!response.ok) {
    throw new ApiError(detailMessage(body));
  }
  return body as T;
}

function detailMessage(body: unknown): string {
  if (
    body !== null &&
    typeof body === "object" &&
    !Array.isArray(body) &&
    "detail" in body &&
    typeof body.detail === "string" &&
    body.detail.trim() !== ""
  ) {
    return body.detail;
  }
  return "The trip service could not be reached.";
}

function isAbort(error: unknown): boolean {
  return error instanceof DOMException && error.name === "AbortError";
}
