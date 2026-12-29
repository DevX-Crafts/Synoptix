import { afterEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { ThemeProvider } from "next-themes";
import { ToastProvider } from "@synoptix/ui";
import { WorkspaceShell } from "./WorkspaceShell";

const ENGINE = "http://127.0.0.1:8000";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

/** Minimal XHR transport stub responding with real-shaped engine document JSON. */
class FakeUploadXHR {
  static lastForm: FormData | null = null;
  upload = { onprogress: null as ((event: { lengthComputable: boolean; total: number; loaded: number }) => void) | null };
  onload: (() => void) | null = null;
  onerror: (() => void) | null = null;
  ontimeout: (() => void) | null = null;
  onabort: (() => void) | null = null;
  responseText = "";
  status = 200;
  timeout = 0;
  responseType = "";

  open(method: string, url: string) {
    expect(method).toBe("POST");
    expect(url).toBe(`${ENGINE}/api/v1/documents`);
  }

  send(form: FormData) {
    FakeUploadXHR.lastForm = form;
    this.upload.onprogress?.({ lengthComputable: true, total: 100, loaded: 100 });
    this.responseText = JSON.stringify({
      document_id: "doc-real-1",
      filename: "quarterly.png",
      size_bytes: 100,
      page_count: 1,
      page_width: 1000,
      page_height: 1000,
    });
    this.onload?.();
  }

  abort() {
    this.onabort?.();
  }
}

function renderWorkspace() {
  return render(
    <ThemeProvider attribute="class">
      <ToastProvider>
        <WorkspaceShell />
      </ToastProvider>
    </ThemeProvider>,
  );
}

function stubEngine(options: { healthy: boolean }) {
  const fetchMock = vi.fn<typeof fetch>(async (input) => {
    const url = String(input);
    if (url.endsWith("/api/v1/health")) {
      return options.healthy
        ? jsonResponse({ status: "healthy", service: "synoptix-engine", version: "0.1.0" })
        : jsonResponse({ detail: "connection refused" }, 503);
    }
    if (url.endsWith("/api/v1/capabilities")) {
      return options.healthy
        ? jsonResponse({
            supported_formats: [".png", ".jpg", ".pdf"],
            extraction_types: ["image_ocr", "table_extraction"],
            ocr_languages: ["eng", "deu"],
            export_formats: ["json", "csv"],
            max_file_size_mb: 20,
          })
        : jsonResponse({ detail: "unavailable" }, 503);
    }
    if (url.endsWith("/api/v1/extractions")) {
      return jsonResponse({ job_id: "job-real-1", document_id: "doc-real-1", status: "completed", progress: 100 });
    }
    if (url.endsWith("/api/v1/extractions/job-real-1")) {
      return jsonResponse({ job_id: "job-real-1", document_id: "doc-real-1", status: "completed", progress: 100 });
    }
    if (url.endsWith("/api/v1/extractions/job-real-1/result")) {
      return jsonResponse({
        job_id: "job-real-1",
        document_id: "doc-real-1",
        coordinate_space: "normalized",
        page_width: 1000,
        page_height: 1000,
        duration_ms: 820,
        elements: [
          {
            id: "el-1",
            type: "text",
            page: 1,
            bbox: { x: 0.1, y: 0.1, width: 0.4, height: 0.05 },
            original_value: "Net revenue rose 12%",
            normalized_value: "Net revenue rose 12%",
            extraction_method: "ocr",
            confidence: 0.96,
            provenance: "extracted",
          },
          {
            id: "el-2",
            type: "table",
            page: 1,
            bbox: { x: 0.1, y: 0.2, width: 0.8, height: 0.3 },
            normalized_value: JSON.stringify({ rows: [["Region", "Revenue"], ["EMEA", "420"]] }),
            confidence: 0.91,
            provenance: "extracted",
          },
        ],
      });
    }
    return jsonResponse({ detail: `Unexpected request: ${url}` }, 404);
  });
  vi.stubGlobal("fetch", fetchMock);
  vi.stubGlobal("XMLHttpRequest", FakeUploadXHR);
  URL.createObjectURL = vi.fn(() => "blob:synoptix-test");
  URL.revokeObjectURL = vi.fn();
  return fetchMock;
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("WorkspaceShell", () => {
  it("shows an explicit unavailable state when the local engine is offline", async () => {
    stubEngine({ healthy: false });
    renderWorkspace();

    expect(await screen.findByText("Extraction engine unavailable")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /retry connection/i })).toBeInTheDocument();
    expect(screen.queryByText(/Net revenue rose/)).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: /choose files/i })).toBeDisabled();
  });

  it("uses advertised capabilities, uploads a real file and renders real engine results", async () => {
    const fetchMock = stubEngine({ healthy: true });
    renderWorkspace();

    expect(await screen.findByText(".PNG")).toBeInTheDocument();
    expect(screen.getByText("Maximum file size: 20 MB")).toBeInTheDocument();
    const fileInput = screen.getByLabelText("Choose documents to upload");
    expect(fileInput).toHaveAttribute("accept", ".png,.jpg,.pdf");

    const file = new File([new Uint8Array([1, 2, 3, 4])], "quarterly.png", { type: "image/png" });
    fireEvent.change(fileInput, { target: { files: [file] } });

    await waitFor(() => expect(screen.getByText("quarterly.png")).toBeInTheDocument());
    expect(FakeUploadXHR.lastForm?.get("file")).toBeTruthy();

    // Start extraction from the results panel CTA.
    const startButton = await screen.findByRole("button", { name: /start extraction/i });
    fireEvent.click(startButton);

    expect(await screen.findByText("Document overview")).toBeInTheDocument();
    const requests = fetchMock.mock.calls.map(([input]) => String(input));
    expect(requests).toContain(`${ENGINE}/api/v1/extractions/job-real-1/result`);

    // Establish real image dimensions so bbox overlays are rendered in the viewer.
    const preview = screen.getByRole("img", { name: "quarterly.png" });
    Object.defineProperty(preview, "naturalWidth", { configurable: true, value: 1000 });
    Object.defineProperty(preview, "naturalHeight", { configurable: true, value: 1000 });
    fireEvent.load(preview);

    fireEvent.click(screen.getByRole("tab", { name: /text/i }));
    const textArea = await screen.findByRole("textbox", { name: /edit text element el-1/i });
    expect(textArea).toHaveValue("Net revenue rose 12%");

    // Bidirectional selection: click a recognized text element to highlight its bbox overlay.
    fireEvent.click(textArea);
    const overlay = await screen.findByRole("button", { name: /Text: Net revenue rose 12%/i });
    expect(overlay).toHaveAttribute("data-selected", "true");

    // Cell edits flow into the corrected JSON view.
    fireEvent.click(screen.getByRole("tab", { name: /tables/i }));
    const cell = screen.getByRole("textbox", { name: "Row 2 column 2" });
    fireEvent.change(cell, { target: { value: "999" } });
    expect(cell).toHaveValue("999");

    fireEvent.click(screen.getByRole("tab", { name: /json/i }));
    const jsonPanel = screen.getByRole("tabpanel", { name: /json/i });
    fireEvent.click(within(jsonPanel).getByRole("button", { name: /table/i }));
    expect(jsonPanel).toHaveTextContent("999");
  });
});
