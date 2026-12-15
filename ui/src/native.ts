// Native features (folder picker today; notifications and tray later) sit behind
// this one module. Today it asks the Python server, which asks the pywebview
// window. In a Tauri shell, only this file would change, to Tauri's plugins.
import type { Api } from "./api";

export async function pickFolder(api: Api, start?: string | null): Promise<string | null> {
  const result = await api.post<{ path: string | null }>("/api/native/pick-folder", { start: start ?? null });
  return result.path;
}
