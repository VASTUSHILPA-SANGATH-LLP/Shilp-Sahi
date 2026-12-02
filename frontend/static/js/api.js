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
    let detailMsg = "";
    if (data && typeof data === "object") {
      const raw = data.error || data.detail;
      if (typeof raw === "string") {
        detailMsg = raw;
      } else if (Array.isArray(raw)) {
        detailMsg = raw.map((d) => (d && typeof d === "object" ? d.msg || JSON.stringify(d) : String(d))).join("; ");
      } else if (raw && typeof raw === "object") {
        detailMsg = [raw.error || raw.message, raw.hint].filter(Boolean).join(" - ") || JSON.stringify(raw);
      }
    }
    throw new Error(detailMsg || `Request failed (${resp.status})`);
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
