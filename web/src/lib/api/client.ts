import createClient from "openapi-fetch";
import type { components, paths } from "./schema";

export type Schemas = components["schemas"];

/** What the backend answered instead of a result. `code` is stable, so it can be translated. */
export class ApiError extends Error {
  constructor(
    readonly code: string,
    readonly status: number,
  ) {
    super(code);
    this.name = "ApiError";
  }
}

/** Same origin as the page: Next.js or the server in front of it passes `/v1` on. */
export const api = createClient<paths>({ baseUrl: "/" });

interface Answer<Result> {
  readonly data?: Result;
  readonly error?: unknown;
  readonly response: Response;
}

export async function resultOf<Result>(call: Promise<Answer<Result>>): Promise<Result> {
  const { data, error, response } = await call;
  if (!response.ok) throw new ApiError(problemCode(error), response.status);
  return data as Result;
}

function problemCode(problem: unknown): string {
  const isProblem = typeof problem === "object" && problem !== null && "code" in problem;
  return isProblem ? String(problem.code) : "UNKNOWN";
}
