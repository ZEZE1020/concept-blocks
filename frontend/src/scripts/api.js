export async function api(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: {
      ...(options.body ? {"Content-Type": "application/json"} : {}),
      ...options.headers
    }
  });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.error || "That didn't work. Try again.");
  return payload;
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
