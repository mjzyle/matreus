// The server hands the UI its per-launch token in the URL fragment (#token=...).
// Fragments are never sent to a server or in a Referer header. The token is
// moved to sessionStorage (so a reload still works) and removed from the URL.

const KEY = "matreus-token";

export function takeToken(location: Location = window.location, storage: Storage = window.sessionStorage): string | null {
  const match = /(?:^#|&)token=([^&]+)/.exec(location.hash);
  if (match) {
    const token = decodeURIComponent(match[1]);
    storage.setItem(KEY, token);
    window.history.replaceState(null, "", location.pathname + location.search);
    return token;
  }
  return storage.getItem(KEY);
}
