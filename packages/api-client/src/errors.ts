export type ApiErrorCode =
  | "CONNECTION_FAILED"
  | "TIMEOUT"
  | "ABORTED"
  | "BAD_RESPONSE"
  | "HTTP_ERROR"
  | "VALIDATION_ERROR";

export class ApiError extends Error {
  readonly code: ApiErrorCode;
  readonly status: number | null;
  readonly details: unknown;

  constructor(
    message: string,
    code: ApiErrorCode,
    status: number | null = null,
    details: unknown = null,
  ) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.status = status;
    this.details = details;
  }

  get isConnectionError(): boolean {
    return this.code === "CONNECTION_FAILED" || this.code === "TIMEOUT";
  }

  get isAborted(): boolean {
    return this.code === "ABORTED";
  }
}

export function isAbortError(error: unknown): boolean {
  if (error instanceof ApiError) return error.isAborted;
  return (
    error instanceof DOMException && error.name === "AbortError" ||
    (typeof error === "object" &&
      error !== null &&
      "name" in error &&
      (error as { name?: string }).name === "AbortError")
  );
}
