import { describe, expect, it, vi } from "vitest";
import { ApiError, createApi } from "./api";

function fakeFetch(status: number, body: unknown) {
  return vi.fn(async () => new Response(JSON.stringify(body), { status }));
}

describe("createApi", () => {
  it("sends the app token on every request", async () => {
    const fetchImpl = fakeFetch(200, { status: "ok" });
    const api = createApi("secret-token", fetchImpl);
    await api.get("/api/health");
    await api.put("/api/x", { a: 1 });
    for (const call of fetchImpl.mock.calls as unknown as [string, RequestInit][]) {
      expect((call[1].headers as Record<string, string>)["X-Matreus-Token"]).toBe("secret-token");
    }
    const [, init] = fetchImpl.mock.calls[1] as unknown as [string, RequestInit];
    expect(init.body).toBe('{"a":1}');
  });

  it("turns the server's error detail into an ApiError", async () => {
    const api = createApi("t", fakeFetch(400, { detail: "Vault folder: not an existing folder" }));
    await expect(api.get("/api/x")).rejects.toEqual(new ApiError(400, "Vault folder: not an existing folder"));
  });
});
