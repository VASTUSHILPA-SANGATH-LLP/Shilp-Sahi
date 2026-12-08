import { apiFetch, showToast } from "./api.js?v=7";

function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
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
      await onRefreshHealth?.();
      showToast(successMsg);
    } catch (err) {
      showToast(err.message, true);
    } finally {
      sState.saving = false;
      render(root);
    }
  }

  function render(root) {
    if (!sState.settings) {
      root.innerHTML = `<div class="card"><div class="empty-state">Loading settings...</div></div>`;
      return;
    }

    const st = sState.settings;
    const health = getHealthFn?.();
    const activePdf = st.source_pdf_path || health?.pdf_path || "";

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
          <h2 class="section-title">NBC 2026 Reference PDF</h2>
          <p class="card-desc mb-2">Paste the local file path or URL to <code>sp7_2026_nbc.pdf</code> so Source Viewer renders PDF pages directly inside Archicad.</p>
          <div class="field mb-2">
            <span class="field-label">PDF file path or link</span>
            <input type="text" id="set-pdf-path" class="input w-full" placeholder="e.g. D:\\Docs\\sp7_2026_nbc.pdf or https://..." value="${escapeHtml(activePdf)}" />
          </div>
          <div class="row between wrap gap-2">
            <div class="row gap-1">
              <span class="badge ${health?.pdf_found ? "badge-pass" : "badge-warn"}">${health?.pdf_found ? "PDF Connected" : "PDF Not Found"}</span>
              <span class="t-xs muted truncate">${escapeHtml(health?.pdf_path || "No active PDF resolved")}</span>
            </div>
            <button type="button" class="btn btn-primary btn-sm" id="btn-save-pdf-path" ${sState.saving ? "disabled" : ""}>Save PDF link</button>
          </div>
        </div>

        <div class="card">
          <h2 class="section-title">Add-on status</h2>
          <div class="kv-list">
            <div class="kv-row">
              <span class="kv-key">Host environment</span>
              <span class="kv-val">${escapeHtml(health?.archicad_version || "Archicad Native Add-On")}</span>
            </div>
            <div class="kv-row">
              <span class="kv-key">Clause database</span>
              <span class="kv-val row gap-1">
                <span class="badge ${health?.ingested ? "badge-pass" : "badge-neutral"}">${health?.ingested ? "Loaded" : "Empty"}</span>
                ${health?.ingest_meta ? `<span class="t-xs muted">${(health.ingest_meta.clause_count || 0).toLocaleString()} SP 7 clauses</span>` : ""}
              </span>
            </div>
            <div class="kv-row">
              <span class="kv-key">Rule library</span>
              <span class="kv-val">${health?.rules_total ?? 0} active rules</span>
            </div>
          </div>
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

    root.querySelector("#btn-save-pdf-path")?.addEventListener("click", () => {
      savePartial(
        {
          source_pdf_path: root.querySelector("#set-pdf-path").value,
        },
        "Reference PDF link updated.",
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
