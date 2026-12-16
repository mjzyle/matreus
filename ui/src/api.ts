// The only way the UI talks to Python: HTTP to the local server, with the app token.
// (No pywebview bridge calls, so the window shell can change without touching this.)

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

export type Fetch = typeof fetch;

export function createApi(token: string, fetchImpl: Fetch = (...args) => fetch(...args)) {
  async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
    const response = await fetchImpl(path, {
      method,
      headers: {
        "X-Matreus-Token": token,
        ...(body === undefined ? {} : { "Content-Type": "application/json" }),
      },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      const detail = typeof data?.detail === "string" ? data.detail : `Request failed (${response.status})`;
      throw new ApiError(response.status, detail);
    }
    return data as T;
  }

  return {
    get: <T>(path: string) => request<T>("GET", path),
    post: <T>(path: string, body: unknown = {}) => request<T>("POST", path, body),
    put: <T>(path: string, body: unknown) => request<T>("PUT", path, body),
  };
}

export type Api = ReturnType<typeof createApi>;

// --- Shapes returned by the server (matreus/app/server.py) ---

export interface CampaignSummary {
  slug: string;
  name: string;
}

export interface Location {
  env: string;
  label: string;
  kind: "folder" | "text";
  value: string | null;
  source: "app" | "env" | "default" | "unset";
  exists: boolean | null;
}

export interface RulebookChoice {
  book: string;
  edition: string;
  pages: string | null;
  label?: string;
}

export interface WikiCategory {
  name: string;
  vault_dir: string;
  site_dir: string;
  publish_details?: string[];
  publish_sections?: string[];
  player_sections?: string[];
  ai_sections?: string[];
}

export interface CampaignSettings {
  slug: string;
  name: string;
  ready: boolean;
  problems: string[];
  locations: Location[];
  story_dir: string | null;
  site: Record<string, string | null>;
  wiki: WikiCategory[];
  linked_pages: { site_dir: string; url: string; exclude_dirs?: string[] } | null;
  home: Record<string, string> | null;
  mechanics: Record<string, string> | null;
  handouts: { dir: string } | null;
  rulebooks: Record<string, RulebookChoice>;
  page_files: string[];
}

export interface RulebookCatalog {
  kinds: { kind: string; label: string; default_book: string }[];
  books: { book: string; title: string; editions: string[] }[];
}

export interface IndexStats {
  notes: number;
  wip: number;
  without_vault_only: number;
  with_placeholder: number;
  refreshed_at: string | null;
}

export interface Attention {
  wip: string[];
  placeholder: string[];
  no_vault_only: string[];
}
