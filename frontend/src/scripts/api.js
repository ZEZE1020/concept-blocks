const ACTIVE_LEARNER_KEY = "conceptblocks.activeLearnerId";
const SAFE_METHODS = new Set(["GET", "HEAD", "OPTIONS"]);
let csrfToken;

export async function api(path, options = {}) {
  const method = (options.method || "GET").toUpperCase();
  const headers = new Headers(options.headers || {});
  if (options.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (!SAFE_METHODS.has(method)) {
    headers.set("X-CSRF-Token", await getCsrfToken());
  }
  const response = await fetch(path, {...options, method, headers, credentials: "same-origin"});
  const contentType = response.headers.get("content-type") || "";
  const payload = contentType.includes("application/json")
    ? await response.json()
    : null;
  if (!response.ok) {
    if (response.status === 403 && !headers.has("X-CSRF-Token")) csrfToken = undefined;
    throw new Error(payload?.error || "That didn't work. Try again.");
  }
  return payload;
}

export async function getCsrfToken() {
  if (csrfToken) return csrfToken;
  const response = await fetch("/api/auth/csrf", {credentials: "same-origin"});
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.error || "Unable to initialize a secure session.");
  csrfToken = payload.csrf_token;
  return csrfToken;
}

export function setCsrfToken(token) {
  csrfToken = token;
}

export function getActiveLearnerId() {
  return localStorage.getItem(ACTIVE_LEARNER_KEY) || "kid_1";
}

export function setActiveLearnerId(kidId) {
  if (!/^[A-Za-z0-9_-]+$/.test(kidId)) {
    throw new Error("Choose a valid learner profile.");
  }
  localStorage.setItem(ACTIVE_LEARNER_KEY, kidId);
}

export function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (character) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  })[character]);
}

export function icon(name, className = "inline-icon", alt = "") {
  const safeName = /^[a-z0-9-]+$/.test(name) ? name : "puzzle";
  return `<img class="${className}" src="/icons/${safeName}.png" alt="${escapeHtml(alt)}" width="40" height="40">`;
}

export function showError(target, error) {
  target.innerHTML = `<p class="error-message">${escapeHtml(error.message)}</p>`;
}
