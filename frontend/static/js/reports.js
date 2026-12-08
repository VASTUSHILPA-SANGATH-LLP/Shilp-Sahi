import { apiFetch, showToast } from "./api.js?v=7";

function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

export function createReportsView(onOpenRunResults) {
  const repState = {
    runs: [],
    loading: false,
    confirmClear: false,
  };

  async function loadRuns(root) {
    repState.loading = true;
    repState.confirmClear = false;
    render(root);
    try {
      const res = await apiFetch("/api/reports/runs");
      repState.runs = res.runs || [];
    } catch (err) {
      showToast(err.message, true);
    } finally {
      repState.loading = false;
      render(root);
    }
  }

  async function deleteRun(runId, root) {
    try {
      await apiFetch(`/api/reports/runs/${encodeURIComponent(runId)}`, { method: "DELETE" });
      showToast(`Deleted ${runId}.`);
      await loadRuns(root);
    } catch (err) {
      showToast(err.message, true);
    }
  }

  async function clearAllRuns(root) {
    try {
      const res = await apiFetch("/api/reports/runs", { method: "DELETE" });
      showToast(`Cleared ${res.deleted_count ?? 0} run(s).`);
      await loadRuns(root);
    } catch (err) {
      showToast(err.message, true);
    }
  }

  function render(root) {
    root.innerHTML = `
      <div class="card compact-banner">
        <div class="row between wrap gap-2">
          <div class="t-sm muted">
            <strong>${repState.runs.length}</strong> saved compliance run(s)
          </div>
          <div class="row wrap gap-1">
            ${
              repState.confirmClear
                ? `<span class="inline-confirm">
                    Delete all ${repState.runs.length}?
                    <button type="button" class="btn btn-sm btn-danger" id="rep-confirm-yes">Delete</button>
                    <button type="button" class="btn btn-sm" id="rep-confirm-no">Cancel</button>
                  </span>`
                : `<button type="button" class="btn btn-sm btn-danger" id="rep-clear-all" ${repState.runs.length ? "" : "disabled"}>Clear all</button>`
            }
            <button type="button" class="btn btn-sm" id="rep-refresh">Refresh</button>
          </div>
        </div>
      </div>

      <div class="card">
        <h2 class="section-title">Compliance run history</h2>
        ${
          repState.loading
            ? `<div class="empty-state">Loading report history...</div>`
            : repState.runs.length === 0
            ? `<div class="empty-state">No compliance runs yet. Open <strong>New check</strong> to extract from Archicad.</div>`
            : `<div class="col gap-1 mt-2">
                ${repState.runs
                  .map((r) => {
                    const c = r.summary_counts || {};
                    const isBim = r.file_type === "archicad_bim";
                    const hasPdf = Boolean(r.working_pdf_path) || isBim;
                    return `
                      <div class="list-card col gap-1">
                        <div class="row between wrap gap-2">
                          <div class="grow truncate">
                            <span class="b t-sm" title="${escapeHtml(r.project_name)}">${escapeHtml(r.project_name)}</span>
                            <span class="t-xs muted"> · ${escapeHtml(r.drawing_no || r.run_id)}</span>
                          </div>
                          <span class="t-xs muted nowrap">${escapeHtml(String(r.created_at || "").slice(0, 16).replace("T", " "))}</span>
                        </div>
                        <div class="row between wrap gap-2">
                          <div class="row wrap gap-1">
                            <span class="badge badge-pass">Pass ${c.PASS ?? 0}</span>
                            <span class="badge badge-fail">Fail ${c.FAIL ?? 0}</span>
                            <span class="badge badge-info">Missing ${c.INSUFFICIENT_DATA ?? 0}</span>
                            <span class="badge badge-neutral">N/A ${c.NOT_APPLICABLE ?? 0}</span>
                          </div>
                          <div class="row wrap gap-1">
                            <button type="button" class="btn btn-sm" data-open-run="${escapeHtml(r.run_id)}" title="Open findings in Results">Results</button>
                            <a class="btn btn-sm" href="/api/reports/${encodeURIComponent(r.run_id)}/excel" target="_blank" title="Download Excel workbook">Excel</a>
                            ${
                              hasPdf
                                ? `<a class="btn btn-sm btn-primary" href="/api/reports/${encodeURIComponent(r.run_id)}/pdf" target="_blank" title="Download 1-page Audit PDF">Audit PDF</a>`
                                : ""
                            }
                            <button type="button" class="btn btn-sm btn-ghost" data-del-run="${escapeHtml(r.run_id)}" title="Delete run ${escapeHtml(r.run_id)}">Delete</button>
                          </div>
                        </div>
                      </div>
                    `;
                  })
                  .join("")}
              </div>`
        }
      </div>
    `;

    root.querySelectorAll("a[href^='/api/reports/']").forEach((lnk) => {
      lnk.addEventListener("click", async (e) => {
        if (!window.shilpSahi) return;
        e.preventDefault();
        const href = lnk.getAttribute("href") || "";
        const m = href.match(/^\/api\/reports\/([^/]+)\/(excel|pdf)$/);
        if (!m) return;
        try {
          const res = await apiFetch(`/api/reports/${encodeURIComponent(m[1])}/save-${m[2]}`, { method: "POST" });
          showToast(`Saved: ${res.path || res.filename}`, false);
        } catch (err) {
          showToast(err.message || "Export failed", true);
        }
      });
    });
    root.querySelector("#rep-refresh")?.addEventListener("click", () => loadRuns(root));
    root.querySelector("#rep-clear-all")?.addEventListener("click", () => {
      repState.confirmClear = true;
      render(root);
    });
    root.querySelector("#rep-confirm-no")?.addEventListener("click", () => {
      repState.confirmClear = false;
      render(root);
    });
    root.querySelector("#rep-confirm-yes")?.addEventListener("click", () => clearAllRuns(root));
    root.querySelectorAll("[data-open-run]").forEach((btn) => {
      btn.addEventListener("click", () => onOpenRunResults?.(btn.dataset.openRun));
    });
    root.querySelectorAll("[data-del-run]").forEach((btn) => {
      btn.addEventListener("click", () => deleteRun(btn.dataset.delRun, root));
    });
  }

  return {
    mount(root) {
      loadRuns(root);
    },
  };
}
