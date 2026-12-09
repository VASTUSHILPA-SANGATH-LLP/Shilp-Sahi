export async function apiFetch(path, options = {}) {
  if (typeof window !== "undefined" && window.shilpSahi && typeof window.shilpSahi.invoke === "function") {
    const method = (options.method || "GET").toUpperCase();
    const body = typeof options.body === "string"
      ? options.body
      : options.body != null
        ? JSON.stringify(options.body)
        : "";
    const rawResp = await window.shilpSahi.invoke(JSON.stringify({ method, path, body }));
    const parsed = typeof rawResp === "string" ? JSON.parse(rawResp) : rawResp;
    if (!parsed || (parsed.status && parsed.status >= 400)) {
      const detail = parsed?.body?.detail || parsed?.body?.error || `Request failed (${parsed?.status || 500})`;
      throw new Error(detail);
    }
    return parsed.body ?? parsed;
  }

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
  if (!isError) return;
  const container = document.getElementById("toast-container");
  if (!container) return;
  const el = document.createElement("div");
  el.className = `toast ${isError ? "toast-error" : ""}`;
  const msgSpan = document.createElement("span");
  msgSpan.textContent = message;
  const closeBtn = document.createElement("button");
  closeBtn.type = "button";
  closeBtn.className = "toast-close";
  closeBtn.setAttribute("aria-label", "Dismiss");
  closeBtn.textContent = "×";
  closeBtn.addEventListener("click", () => el.remove());
  el.appendChild(msgSpan);
  el.appendChild(closeBtn);
  container.appendChild(el);
  setTimeout(() => {
    el.remove();
  }, 5000);
}
