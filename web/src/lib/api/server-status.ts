import "server-only";
import type { paths } from "./schema";

type Readiness =
  paths["/v1/health/ready"]["get"]["responses"][200]["content"]["application/json"];

const DEFAULT_API_ORIGIN = "http://127.0.0.1:8000";
const TIMEOUT_MS = 5_000;

/** Whether the backend and its database can work. A failed call is a "no". */
export async function isServerReady(): Promise<boolean> {
  const origin = process.env.RESOLVR_API_ORIGIN ?? DEFAULT_API_ORIGIN;
  try {
    const answer = await fetch(`${origin}/v1/health/ready`, {
      cache: "no-store",
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
    if (!answer.ok) return false;
    const readiness = (await answer.json()) as Readiness;
    return readiness.status === "ok";
  } catch {
    // Refused, timed out or not JSON: for the visitor all of these mean "not available".
    return false;
  }
}
