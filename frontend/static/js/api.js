export async function apiFetch(path, options = {}) {
  const resp = await fetch(path, options);
  const contentType = resp.headers.get("content-type") || "";
  let data = null;
  if (contentType.includes("application/json")) {
    data = await resp.json();
  } else {
    data = await resp.text();
  }
  if (!resp.ok) {
    const message =
      (data && typeof data === "object" && (data.error || data.detail)) ||
      `Request failed (${resp.status})`;
    throw new Error(message);
  }
  return data;
}

export function showToast(message, isError = false) {
  const container = document.getElementById("toast-container");
  if (!container) return;
  const el = document.createElement("div");
  el.className = `toast ${isError ? "toast-error" : ""}`;
  el.textContent = message;
  container.appendChild(el);
  setTimeout(() => {
    el.remove();
  }, 4000);
}
