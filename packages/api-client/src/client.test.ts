import { describe, expect, it, vi } from "vitest";
import { ApiError, SynoptixClient } from "./client";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("SynoptixClient", () => {
  it("calls health and capabilities endpoints on the configured local engine", async () => {
    const fetchImpl = vi.fn<typeof fetch>()
      .mockResolvedValueOnce(jsonResponse({ status: "healthy", version: "0.1.0-alpha.1" }))
      .mockResolvedValueOnce(jsonResponse({ supported_formats: [".png", ".pdf"], ocr_languages: ["eng"] }));
    const client = new SynoptixClient({ baseUrl: "http://127.0.0.1:8123/", fetchImpl });

    expect(await client.getHealth()).toEqual({ status: "healthy", version: "0.1.0-alpha.1" });
    const caps = await client.getCapabilities();
    expect(caps.formats).toEqual(["png", "pdf"]);
    expect(fetchImpl.mock.calls.map(([url]) => String(url))).toEqual([
      "http://127.0.0.1:8123/api/v1/health",
      "http://127.0.0.1:8123/api/v1/capabilities",
    ]);
  });

  it("retries extraction creation with query parameters on FastAPI 422 field errors", async () => {
    const fetchImpl = vi.fn<typeof fetch>()
      .mockResolvedValueOnce(
        jsonResponse(
          { detail: [{ loc: ["query", "document_id"], msg: "Field required" }] },
          422,
        ),
      )
      .mockResolvedValueOnce(jsonResponse({ job_id: "job-1", status: "queued", progress: 0 }));
    const client = new SynoptixClient({ baseUrl: "http://127.0.0.1:8000", fetchImpl });

    const job = await client.createExtraction({ document_id: "doc-9", extraction_type: "auto" });
    expect(job.jobId).toBe("job-1");
    expect(fetchImpl.mock.calls).toHaveLength(2);
    const secondUrl = String(fetchImpl.mock.calls[1]?.[0]);
    expect(secondUrl).toContain("/api/v1/extractions?");
    expect(new URL(secondUrl).searchParams.get("document_id")).toBe("doc-9");
    expect(new URL(secondUrl).searchParams.get("extraction_type")).toBe("auto");
  });

  it("does not retry 422 validation errors unrelated to missing query fields", async () => {
    const fetchImpl = vi.fn<typeof fetch>().mockResolvedValue(
      jsonResponse({ detail: "Unsupported format" }, 422),
    );
    const client = new SynoptixClient({ baseUrl: "http://127.0.0.1:8000", fetchImpl });
    await expect(
      client.createExtraction({ document_id: "doc-9", extraction_type: "auto" }),
    ).rejects.toMatchObject({ code: "VALIDATION_ERROR", status: 422, message: "Unsupported format" });
    expect(fetchImpl).toHaveBeenCalledTimes(1);
  });

  it("polls until the job completes and never invents a result", async () => {
    const statuses = ["queued", "running", "completed"];
    let index = 0;
    const fetchImpl = vi.fn<typeof fetch>().mockImplementation(async () =>
      jsonResponse({
        job_id: "job-7",
        document_id: "doc-1",
        status: statuses[Math.min(index++, statuses.length - 1)],
        progress: index / statuses.length,
      }),
    );
    const client = new SynoptixClient({ baseUrl: "http://127.0.0.1:8000", fetchImpl });
    const seen: string[] = [];
    const final = await client.pollExtraction("job-7", {
      intervalMs: 1,
      onUpdate: (job) => seen.push(job.status),
    });
    expect(final.status).toBe("completed");
    expect(seen).toEqual(["queued", "running", "completed"]);
  });

  it("surfaces a clear connection error when the local engine is unreachable", async () => {
    const fetchImpl = vi.fn<typeof fetch>().mockRejectedValue(new TypeError("fetch failed"));
    const client = new SynoptixClient({ baseUrl: "http://127.0.0.1:9999", fetchImpl });
    await expect(client.getHealth()).rejects.toMatchObject({
      code: "CONNECTION_FAILED",
      message: expect.stringContaining("http://127.0.0.1:9999"),
    });
  });

  it("reports abort as cancellation", async () => {
    const controller = new AbortController();
    controller.abort();
    const client = new SynoptixClient({
      baseUrl: "http://127.0.0.1:8000",
      fetchImpl: vi.fn<typeof fetch>(),
    });
    await expect(client.getExtraction("job-1", controller.signal)).rejects.toBeInstanceOf(ApiError);
    await expect(client.getExtraction("job-1", controller.signal)).rejects.toMatchObject({
      code: "ABORTED",
    });
  });
});
