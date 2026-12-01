import { apiFetch, showToast } from "./api.js?v=5";
import { formatStatus, statusBadgeClass } from "./labels.js?v=5";

function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

const ZOOM_STEPS = ["fit", 100, 125, 140, 175];

export function createResultsView() {
  const rState = {
    runs: [],
    selectedRunId: null,
    runDetail: null,
    filter: "ALL",
    selectedFindingId: null,
    zoomMode: "fit",
    loading: false,
  };

  async function loadRuns(root, targetRunId = null) {
    rState.loading = true;
    render(root);
    try {
      const res = await apiFetch("/api/reports/runs");
      rState.runs = res.runs || [];
      const chosen = targetRunId || rState.selectedRunId || rState.runs[0]?.run_id || null;
      if (chosen) {
        await loadRunDetail(chosen, root);
      } else {
        rState.runDetail = null;
      }
    } catch (err) {
      showToast(err.message, true);
    } finally {
      rState.loading = false;
      render(root);
    }
  }

  async function loadRunDetail(runId, root) {
    rState.selectedRunId = runId;
    try {
      rState.runDetail = await apiFetch(`/api/checks/runs/${encodeURIComponent(runId)}`);
      const firstIssue = (rState.runDetail.findings || []).find(
        (f) => f.status === "FAIL" || f.status === "REVIEW_REQUIRED"
      );
      rState.selectedFindingId = firstIssue?.id || rState.runDetail.findings?.[0]?.id || null;
    } catch (err) {
      showToast(err.message, true);
    }
    render(root);
  }

  async function submitSignoff(findingId, note, newStatus, root) {
    try {
      await apiFetch(`/api/checks/findings/${encodeURIComponent(findingId)}/signoff`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ reviewer_signoff_note: note, status: newStatus }),
      });
      showToast("Reviewer sign-off saved.");
      await loadRunDetail(rState.selectedRunId, root);
    } catch (err) {
      showToast(err.message, true);
    }
  }

  function filteredFindings() {
    const all = rState.runDetail?.findings || [];
    if (rState.filter === "ISSUES") {
      return all.filter((f) => f.status === "FAIL" || f.status === "REVIEW_REQUIRED");
    }
    if (rState.filter === "PASSED") {
      return all.filter((f) => f.status === "PASS");
    }
    if (rState.filter === "MISSING") {
      return all.filter((f) => f.status === "INSUFFICIENT_DATA" || f.status === "NOT_APPLICABLE");
    }
    return all;
  }

  function stageWidthStyle() {
    if (rState.zoomMode === "fit") return "width:100%;max-width:100%;";
    return `width:${Number(rState.zoomMode)}%;max-width:none;`;
  }

  function stepZoom(delta) {
    const idx = ZOOM_STEPS.indexOf(rState.zoomMode);
    const cur = idx === -1 ? 0 : idx;
    const next = Math.max(0, Math.min(ZOOM_STEPS.length - 1, cur + delta));
    rState.zoomMode = ZOOM_STEPS[next];
  }

  function render(root) {
    if (rState.loading && !rState.runDetail) {
      root.innerHTML = `<div class="card"><div class="empty-state">Loading compliance check results...</div></div>`;
      return;
    }

    if (!rState.runs.length) {
      root.innerHTML = `<div class="card"><div class="empty-state">No check runs completed yet. Open <strong>New Check</strong> to analyze a drawing.</div></div>`;
      return;
    }

    const d = rState.runDetail;
    const c = d?.summary_counts || {};
    const list = filteredFindings();
    const sel = (d?.findings || []).find((f) => f.id === rState.selectedFindingId) || list[0] || null;
    const pageNum = sel?.page_number || 1;
    const hasPdf = Boolean(d?.working_pdf_path);

    root.innerHTML = `
      <div class="card compact-banner">
        <div class="ingest-row">
          <div class="page-nav" style="flex:1;">
            <label class="field-label" for="res-run-select">Run:</label>
            <select id="res-run-select" class="input flex-1" style="max-width:420px;">
              ${rState.runs
                .map(
                  (r) =>
                    `<option value="${escapeHtml(r.run_id)}" ${r.run_id === rState.selectedRunId ? "selected" : ""}>${escapeHtml(r.project_name)} (${escapeHtml(r.drawing_no || r.run_id)})</option>`
                )
                .join("")}
            </select>
          </div>
          <div class="page-nav">
            <a class="btn btn-sm" href="/api/reports/${encodeURIComponent(rState.selectedRunId)}/excel" target="_blank">Download Excel (.xlsx)</a>
            ${
              hasPdf
                ? `<a class="btn btn-primary btn-sm" href="/api/reports/${encodeURIComponent(rState.selectedRunId)}/pdf" target="_blank">Download Marked PDF (.pdf)</a>`
                : ""
            }
          </div>
        </div>
      </div>

      <div class="grid-5">
        <div class="card"><div class="stat-label">Pass</div><div class="stat-value" style="color:var(--ok-ink);">${c.PASS ?? c.pass ?? 0}</div></div>
        <div class="card"><div class="stat-label">Fail</div><div class="stat-value" style="color:var(--fail-ink);">${c.FAIL ?? c.fail ?? 0}</div></div>
        <div class="card"><div class="stat-label">Review Required</div><div class="stat-value" style="color:var(--warn-ink);">${c.REVIEW_REQUIRED ?? c.review_required ?? 0}</div></div>
        <div class="card"><div class="stat-label">Insufficient Data</div><div class="stat-value" style="color:var(--info-ink);">${c.INSUFFICIENT_DATA ?? c.insufficient_data ?? 0}</div></div>
        <div class="card"><div class="stat-label">Not Applicable</div><div class="stat-value" style="color:var(--neutral-ink);">${c.NOT_APPLICABLE ?? c.not_applicable ?? 0}</div></div>
      </div>

      <div class="split-pane">
        <div class="card pane-left">
          <div class="pane-header">
            <h2 class="card-title">Findings (${list.length})</h2>
            <select id="res-filter" class="input" style="height:30px;font-size:12px;">
              <option value="ALL" ${rState.filter === "ALL" ? "selected" : ""}>All</option>
              <option value="ISSUES" ${rState.filter === "ISSUES" ? "selected" : ""}>Failures &amp; Reviews</option>
              <option value="PASSED" ${rState.filter === "PASSED" ? "selected" : ""}>Passed</option>
              <option value="MISSING" ${rState.filter === "MISSING" ? "selected" : ""}>Insufficient / N/A</option>
            </select>
          </div>
          <div class="results-list">
            ${
              list.length === 0
                ? `<div class="empty-state">No findings in this filter.</div>`
                : list
                    .map((f) => {
                      const active = sel?.id === f.id ? "is-selected" : "";
                      const measuredStr = f.measured_value !== null && f.measured_value !== undefined ? `${f.measured_value} ${f.unit || ""}` : (f.found_value || "—");
                      return `
                        <button type="button" class="clause-item ${active}" data-finding-id="${escapeHtml(f.id)}">
                          <div class="clause-item-top">
                            <div class="clause-badges">
                              ${f.issue_code ? `<span class="badge badge-fail">${escapeHtml(f.issue_code)}</span>` : ""}
                              <span class="badge ${statusBadgeClass(f.status)}">${escapeHtml(formatStatus(f.status))}</span>
                              <span class="badge badge-neutral">${escapeHtml(f.severity)}</span>
                            </div>
                            <span class="muted" style="font-size:11px;">${escapeHtml(f.pack_name || "")}</span>
                          </div>
                          <div class="clause-item-title">${escapeHtml(f.rule_title)}</div>
                          <div class="clause-item-path">Measured: <strong>${escapeHtml(measuredStr)}</strong> &middot; Required: ${escapeHtml(f.required_text || f.required_value || "")}</div>
                          <div class="clause-item-snippet">${escapeHtml(f.location_label || f.evidence_location || "No sheet location")}</div>
                        </button>
                      `;
                    })
                    .join("")
            }
          </div>
        </div>

        <div class="card pane-right">
          ${
            sel
              ? `
                <div class="pane-header" style="margin-bottom:8px;">
                  <div>
                    <div class="clause-badges">
                      ${sel.issue_code ? `<span class="badge badge-fail">${escapeHtml(sel.issue_code)}</span>` : ""}
                      <h2 class="card-title" style="margin:0;">${escapeHtml(sel.rule_title)}</h2>
                    </div>
                    <p class="card-meta">${escapeHtml(sel.remediation_note || sel.message || "")}</p>
                  </div>
                </div>
                ${
                  sel.status === "REVIEW_REQUIRED" || sel.status === "FAIL"
                    ? `
                      <form id="res-signoff-form" class="search-form" style="margin-bottom:10px;">
                        <input type="text" id="res-signoff-note" class="input flex-1" style="height:32px;" placeholder="Add reviewer sign-off note..." value="${escapeHtml(sel.reviewer_signoff_note || "")}" />
                        <select id="res-signoff-status" class="input" style="height:32px;">
                          <option value="${escapeHtml(sel.status)}">Keep ${escapeHtml(formatStatus(sel.status))}</option>
                          <option value="PASS">Override to Pass</option>
                          <option value="REVIEW_REQUIRED">Mark Review Required</option>
                        </select>
                        <button type="submit" class="btn btn-primary btn-sm">Save Sign-Off</button>
                      </form>
                    `
                    : ""
                }
              `
              : ""
          }
          <div class="pdf-frame">
            <div class="page-viewer-bar">
              <div class="meta-inline">
                <strong>Annotated Drawing Preview</strong>
                <span>Page ${pageNum}</span>
              </div>
              <div class="zoom-controls">
                <button type="button" class="zoom-btn" id="res-zoom-out">-</button>
                <button type="button" class="zoom-btn ${rState.zoomMode === "fit" ? "is-active" : ""}" data-res-zoom="fit">Fit Width</button>
                <button type="button" class="zoom-btn ${rState.zoomMode === 100 ? "is-active" : ""}" data-res-zoom="100">100%</button>
                <button type="button" class="zoom-btn ${rState.zoomMode === 140 ? "is-active" : ""}" data-res-zoom="140">140%</button>
                <button type="button" class="zoom-btn" id="res-zoom-in">+</button>
              </div>
            </div>
            <div class="pdf-image-wrap">
              ${
                hasPdf
                  ? `<div class="pdf-stage" style="${stageWidthStyle()}">
                      <img src="/api/reports/${encodeURIComponent(rState.selectedRunId)}/page/${pageNum}/image?dpi=150" alt="Annotated Drawing" class="pdf-page-img" />
                    </div>`
                  : `<div class="empty-state">No PDF preview available for this run (Excel-only run). Download the Excel report above.</div>`
              }
            </div>
          </div>
        </div>
      </div>
    `;

    root.querySelector("#res-run-select")?.addEventListener("change", (e) => {
      loadRunDetail(e.target.value, root);
    });
    root.querySelector("#res-filter")?.addEventListener("change", (e) => {
      rState.filter = e.target.value;
      render(root);
    });
    root.querySelectorAll("[data-finding-id]").forEach((btn) => {
      btn.addEventListener("click", () => {
        rState.selectedFindingId = btn.dataset.findingId;
        render(root);
      });
    });
    root.querySelector("#res-signoff-form")?.addEventListener("submit", (e) => {
      e.preventDefault();
      if (!sel) return;
      submitSignoff(
        sel.id,
        root.querySelector("#res-signoff-note").value,
        root.querySelector("#res-signoff-status").value,
        root
      );
    });
    root.querySelectorAll("[data-res-zoom]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const raw = btn.dataset.resZoom;
        rState.zoomMode = raw === "fit" ? "fit" : Number(raw);
        render(root);
      });
    });
    root.querySelector("#res-zoom-out")?.addEventListener("click", () => {
      stepZoom(-1);
      render(root);
    });
    root.querySelector("#res-zoom-in")?.addEventListener("click", () => {
      stepZoom(1);
      render(root);
    });
  }

  return {
    openRun(runId) {
      rState.selectedRunId = runId;
    },
    mount(root) {
      loadRuns(root, rState.selectedRunId);
    },
  };
}
