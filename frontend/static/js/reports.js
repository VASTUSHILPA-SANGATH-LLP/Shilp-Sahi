import { apiFetch, showToast } from "./api.js?v=5";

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
  };

  async function loadRuns(root) {
    repState.loading = true;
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

  function render(root) {
    root.innerHTML = `
      <div class="card compact-banner">
        <div class="ingest-row">
          <div>
            <h2 class="card-title">Compliance Deliverables History</h2>
            <p class="card-desc">Download synchronized Excel issue workbooks (.xlsx) and red-box marked-up drawing PDFs (.pdf).</p>
          </div>
          <button type="button" class="btn btn-sm" id="rep-refresh-btn">Refresh</button>
        </div>
      </div>

      <div class="card" style="padding:0;overflow:hidden;">
        <div class="table-scroll-full">
          <table class="data-table">
            <thead>
              <tr>
                <th>Run &amp; Project</th>
                <th>Drawing / Files</th>
                <th>Guideline Packs</th>
                <th style="width:190px">Summary Counts</th>
                <th style="width:270px">Deliverables</th>
              </tr>
            </thead>
            <tbody>
              ${
                repState.loading
                  ? `<tr><td colspan="5" class="empty-state">Loading completed runs...</td></tr>`
                  : repState.runs.length === 0
                  ? `<tr><td colspan="5" class="empty-state">No completed compliance runs yet. Run a check from <strong>New Check</strong> first.</td></tr>`
                  : repState.runs
                      .map((r) => {
                        const c = r.summary_counts || {};
                        const fail = c.FAIL ?? c.fail ?? 0;
                        const rev = c.REVIEW_REQUIRED ?? c.review_required ?? 0;
                        const pass = c.PASS ?? c.pass ?? 0;
                        const files = [r.pdf_filename, r.dwg_filename].filter(Boolean).join(" + ") || r.file_name;
                        return `
                          <tr>
                            <td>
                              <div style="font-weight:600;">${escapeHtml(r.project_name)}</div>
                              <div class="muted" style="font-size:11.5px;">${escapeHtml(r.run_id)} &middot; ${escapeHtml(r.created_at)}</div>
                            </td>
                            <td>
                              <div>${escapeHtml(r.drawing_no || r.sheet_title || "—")}</div>
                              <div class="muted" style="font-size:11.5px;">${escapeHtml(files)}</div>
                            </td>
                            <td style="font-size:12px;">${escapeHtml((r.selected_packs || []).join(", ") || "National - NBC 2026")}</td>
                            <td>
                              <div class="clause-badges">
                                <span class="badge badge-pass">${pass} Pass</span>
                                <span class="badge badge-fail">${fail} Fail</span>
                                <span class="badge badge-warn">${rev} Review</span>
                              </div>
                            </td>
                            <td>
                              <div class="page-nav" style="flex-wrap:wrap;">
                                <button type="button" class="btn btn-sm" data-open-run="${escapeHtml(r.run_id)}">Inspect</button>
                                <a class="btn btn-sm" href="/api/reports/${encodeURIComponent(r.run_id)}/excel" target="_blank">Excel (.xlsx)</a>
                                ${
                                  r.has_pdf
                                    ? `<a class="btn btn-primary btn-sm" href="/api/reports/${encodeURIComponent(r.run_id)}/pdf" target="_blank">Marked PDF</a>`
                                    : ""
                                }
                              </div>
                            </td>
                          </tr>
                        `;
                      })
                      .join("")
              }
            </tbody>
          </table>
        </div>
      </div>
    `;

    root.querySelector("#rep-refresh-btn")?.addEventListener("click", () => loadRuns(root));
    root.querySelectorAll("[data-open-run]").forEach((btn) => {
      btn.addEventListener("click", () => onOpenRunResults?.(btn.dataset.openRun));
    });
  }

  return {
    mount(root) {
      loadRuns(root);
    },
  };
}
