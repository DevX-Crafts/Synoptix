export type DesktopEngineStatus = {
  state: string;
  url: string;
  managed: boolean;
  message?: string | null;
};

type TauriInvoke = <T>(cmd: string, args?: Record<string, unknown>) => Promise<T>;

declare global {
  interface Window {
    __TAURI_INTERNALS__?: { invoke: TauriInvoke };
  }
}

export function isTauriDesktop(): boolean {
  return typeof window !== "undefined" && typeof window.__TAURI_INTERNALS__?.invoke === "function";
}

async function invoke<T>(cmd: string, args?: Record<string, unknown>): Promise<T> {
  if (!isTauriDesktop()) throw new Error("Desktop-only action is unavailable in the web build.");
  return window.__TAURI_INTERNALS__!.invoke<T>(cmd, args);
}

export async function desktopEngineStatus(): Promise<DesktopEngineStatus> {
  return invoke<DesktopEngineStatus>("get_engine_status");
}

export async function desktopStartEngine(): Promise<DesktopEngineStatus> {
  return invoke<DesktopEngineStatus>("start_local_engine");
}

export async function desktopStopEngine(): Promise<DesktopEngineStatus> {
  return invoke<DesktopEngineStatus>("stop_local_engine");
}

export async function desktopPickExportPath(suggestedName: string): Promise<string | null> {
  return invoke<string | null>("pick_export_path", { suggestedName });
}

export async function desktopWriteExportFile(path: string, bytes: Uint8Array): Promise<void> {
  return invoke<void>("write_export_file", { path, contents: Array.from(bytes) });
}

export async function desktopLoadSettings(): Promise<Record<string, unknown>> {
  return invoke<Record<string, unknown>>("load_app_settings");
}

export async function desktopSaveSetting(key: string, value: unknown): Promise<void> {
  return invoke<void>("save_app_setting", { key, value });
}

export async function desktopAcceptOcrModel(modelId: string, expectedSha256: string, sourcePath: string) {
  return invoke<{ accepted: boolean; model_id?: string; verified: boolean; message?: string }>(
    "accept_ocr_model",
    { modelId, expectedSha256, sourcePath },
  );
}
