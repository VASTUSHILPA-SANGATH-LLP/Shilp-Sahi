import { apiFetch, showToast } from "./api.js?v=7";

function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function fileBasename(fullPath) {
  const clean = String(fullPath || "").trim();
  if (!clean) return "Not configured";
  const parts = clean.split(/[\\/]/);
  return parts[parts.length - 1] || clean;
}

export function createSettingsView(getHealthFn, onRefreshHealth) {
  const sState = {
    settings: null,
    saving: false,
  };

  async function loadSettings(root) {
    try {
      sState.settings = await apiFetch("/api/settings");
    } catch (err) {
      showToast(err.message, true);
    }
    render(root);
  }

  async function savePartial(payload, successMsg, root) {
    sState.saving = true;
    try {
      sState.settings = await apiFetch("/api/settings", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      showToast(successMsg);
    } catch (err) {
      showToast(err.message, true);
    } finally {
      sState.saving = false;
      render(root);
    }
  }

  async function triggerReindex() {
    try {
      await apiFetch("/api/ingest/start", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ force: true }),
      });
      showToast("Re-indexing NBC 2026 PDF in background...");
      onRefreshHealth?.();
    } catch (err) {
      showToast(err.message, true);
    }
  }

  function render(root) {
    if (!sState.settings) {
      root.innerHTML = `<div class="card"><div class="empty-state">Loading settings...</div></div>`;
      return;
    }

    const st = sState.settings;
    const health = getHealthFn?.();
    const activePdfPath = st.source_pdf_path || health?.pdf_path || "";

    root.innerHTML = `
      <div class="col gap-2">
        <div class="card">
          <h2 class="section-title">Reviewer profile</h2>
          <p class="card-desc mb-2">Recorded automatically on compliance reports and finding sign-offs.</p>
          <div class="form-grid">
            <label class="field">
              <span class="field-label">Reviewer name</span>
              <input type="text" id="set-reviewer-name" class="input" placeholder="e.g. A. Mehta" value="${escapeHtml(st.reviewer_name)}" />
            </label>
            <label class="field">
              <span class="field-label">Role / designation</span>
              <input type="text" id="set-reviewer-role" class="input" placeholder="e.g. Project Architect" value="${escapeHtml(st.reviewer_role)}" />
            </label>
          </div>
          <div class="form-actions">
            <button type="button" class="btn btn-primary" id="btn-save-reviewer" ${sState.saving ? "disabled" : ""}>Save reviewer</button>
          </div>
        </div>

        <div class="card">
          <h2 class="section-title">Reference document &amp; system status</h2>
          <div class="kv-list">
            <div class="kv-row">
              <span class="kv-key">Reference standard</span>
              <span class="kv-val truncate" title="${escapeHtml(activePdfPath)}">${escapeHtml(fileBasename(activePdfPath))}</span>
            </div>
            <div class="kv-row">
              <span class="kv-key">PDF index status</span>
              <span class="kv-val row gap-1">
                <span class="badge ${health?.ingested ? "badge-pass" : "badge-warn"}">${health?.ingested ? "Indexed" : "Pending"}</span>
                ${health?.ingest_meta ? `<span class="t-xs muted">${health.ingest_meta.clause_count.toLocaleString()} clauses (${health.ingest_meta.page_count} pp)</span>` : ""}
              </span>
            </div>
            <div class="kv-row">
              <span class="kv-key">Rule library</span>
              <span class="kv-val">${health?.rules_total ?? 0} active rules</span>
            </div>
            <div class="kv-row">
              <span class="kv-key">Application version</span>
              <span class="kv-val">v${escapeHtml(health?.version || "0.1.0")} (Offline)</span>
            </div>
          </div>

          <div class="form-actions">
            <button type="button" class="btn" id="btn-settings-reindex" ${health?.pdf_found ? "" : "disabled"}>Re-index reference PDF</button>
          </div>

          <details class="advanced-box">
            <summary>Source file path override</summary>
            <div class="field mt-2">
              <span class="field-label">Custom SP 7 PDF path</span>
              <input type="text" id="set-pdf-path" class="input" placeholder="Leave blank for auto-detected SP 7 PDF" value="${escapeHtml(st.source_pdf_path)}" />
            </div>
            <p class="path-code mt-1 mb-1">Detected: ${escapeHtml(health?.pdf_path || "None")}</p>
            <button type="button" class="btn btn-sm" id="btn-save-pdf-path">Update source path</button>
          </details>
        </div>
      </div>
    `;

    root.querySelector("#btn-save-reviewer")?.addEventListener("click", () => {
      savePartial(
        {
          reviewer_name: root.querySelector("#set-reviewer-name").value,
          reviewer_role: root.querySelector("#set-reviewer-role").value,
        },
        "Reviewer configuration saved.",
        root
      );
    });

    root.querySelector("#btn-settings-reindex")?.addEventListener("click", triggerReindex);

    root.querySelector("#btn-save-pdf-path")?.addEventListener("click", () => {
      savePartial(
        { source_pdf_path: root.querySelector("#set-pdf-path").value },
        "Source PDF path updated.",
        root
      );
    });
  }

  return {
    mount(root) {
      loadSettings(root);
    },
  };
}
