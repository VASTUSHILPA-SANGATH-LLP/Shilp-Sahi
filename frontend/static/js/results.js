import { apiFetch, showToast } from "./api.js?v=7";
import { ICONS } from "./icons.js?v=7";
import { formatStatus, MISSING_REASON_LABELS, statusBadgeClass } from "./labels.js?v=6";

function statusTextClass(status) {
  const s = String(status || "").toUpperCase();
  if (s === "PASS") return "c-ok";
  if (s === "FAIL") return "c-fail";
  if (s === "REVIEW_REQUIRED") return "c-warn";
  if (s === "INSUFFICIENT_DATA") return "c-info";
  return "c-neutral";
}

function statusDotClass(status) {
  const s = String(status || "").toUpperCase();
  if (s === "PASS") return "dot-ok";
  if (s === "FAIL") return "dot-fail";
  if (s === "REVIEW_REQUIRED") return "dot-warn";
  if (s === "INSUFFICIENT_DATA") return "dot-info";
  return "dot-neutral";
}

function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function tgtItemsMode(finding) {
  const tgt = extractArchicadTarget(finding);
  const items = tgt.items || [];
  if (!items.length) return "";
  const allText = items.every((it) => it.origin === "text");
  if (allText) return `<span class="badge badge-warn" style="font-size:10px;padding:1px 6px;margin-left:6px;">From 2D Text</span>`;
  return `<span class="badge badge-pass" style="font-size:10px;padding:1px 6px;margin-left:6px;">BIM Element</span>`;
}

function extractArchicadTarget(finding) {
  if (!finding) return { guids: [], guid: "", elementId: "", items: [] };
  let box = finding.bbox || null;
  if (!box && finding.bbox_json) {
    try {
      box = typeof finding.bbox_json === "string" ? JSON.parse(finding.bbox_json) : finding.bbox_json;
    } catch {
      box = null;
    }
  }
  const items = Array.isArray(box?.items) ? box.items : [];
  const failingGuids = Array.isArray(box?.failing_guids) ? box.failing_guids.map((g) => String(g || "").trim()).filter(Boolean) : [];
  const allGuids = Array.isArray(box?.all_guids) ? box.all_guids.map((g) => String(g || "").trim()).filter(Boolean) : [];
  const itemGuids = items.map((it) => String(it?.guid || "").trim()).filter(Boolean);
  const guid = String(box?.guid || "").trim();
  const guids = failingGuids.length
    ? failingGuids
    : allGuids.length
    ? allGuids
    : itemGuids.length
    ? itemGuids
    : guid
    ? [guid]
    : [];
  let elementId = String(box?.eid || "").trim();
  if (!elementId && guids.length && finding.location_label) {
    const firstPart = String(finding.location_label).split("·")[0].trim();
    const low = firstPart.toLowerCase();
    const isGeneric =
      !firstPart ||
      low.startsWith("no ") ||
      low.startsWith("requires ") ||
      low.startsWith("structural ") ||
      low.startsWith("gf exterior") ||
      low.startsWith("archicad ") ||
      /\b(object|element|span|story|stories)\(s\)\b/i.test(firstPart);
    if (!isGeneric && firstPart.length <= 40) {
      elementId = firstPart;
    }
  }
  return { guids, guid: guids[0] || "", elementId, items, hasFailing: failingGuids.length > 0 };
}

const ZOOM_STEPS = ["fit", 100, 125, 140, 175];

export function createResultsView(onOpenSource = null) {
  const rState = {
    runs: [],
    selectedRunId: null,
    runDetail: null,
    viewMode: "findings",
    filter: "ALL",
    missingReasonFilter: "ALL",
    showNotExpected: false,
    showNotApplicable: false,
    selectedFindingId: null,
    lastRenderedFindingId: null,
    selectedAcGuids: new Set(),
    diagFilter: "ALL",
    diagExpanded: true,
    zoomMode: "fit",
    previewPage: null,
    loading: false,
  };

  async function loadRuns(root, targetRunId = null) {
    rState.loading = true;
    render(root);
    try {
      const res = await apiFetch("/api/reports/runs");
      rState.runs = res.runs || [];
      const validIds = new Set(rState.runs.map((r) => r.run_id));
      const chosen =
        targetRunId && validIds.has(targetRunId)
          ? targetRunId
          : rState.selectedRunId && validIds.has(rState.selectedRunId)
          ? rState.selectedRunId
          : rState.runs[0]?.run_id || null;
      if (chosen) {
        await loadRunDetail(chosen, root);
      } else {
        rState.selectedRunId = null;
        rState.runDetail = null;
        rState.selectedFindingId = null;
      }
    } catch (err) {
      showToast(err.message, true);
    } finally {
      rState.loading = false;
      render(root);
    }
  }

  async function loadRunDetail(runId, root, preserveFindingId = null) {
    const switchingRun = rState.selectedRunId !== runId;
    rState.selectedRunId = runId;
    rState.previewPage = null;
    if (switchingRun) {
      rState.selectedAcGuids.clear();
      rState.diagFilter = "ALL";
    }
    try {
      rState.runDetail = await apiFetch(`/api/checks/runs/${encodeURIComponent(runId)}`);
      const findings = rState.runDetail.findings || [];
      const kept = preserveFindingId ? findings.find((f) => f.id === preserveFindingId) : null;
      const firstIssue = findings.find(
        (f) => f.status === "FAIL" || f.status === "REVIEW_REQUIRED"
      );
      rState.selectedFindingId = kept?.id || firstIssue?.id || findings[0]?.id || null;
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
      await loadRunDetail(rState.selectedRunId, root, findingId);
    } catch (err) {
      showToast(err.message, true);
    }
  }

  function sortFindings(items) {
    const rank = { FAIL: 0, REVIEW_REQUIRED: 1, PASS: 2, INSUFFICIENT_DATA: 3, NOT_APPLICABLE: 4 };
    return [...items].sort((a, b) => {
      const ra = rank[a.status] ?? 5;
      const rb = rank[b.status] ?? 5;
      if (ra !== rb) return ra - rb;
      return String(a.issue_code || a.clause_id || "").localeCompare(String(b.issue_code || b.clause_id || ""));
    });
  }

  function filteredFindings() {
    const all = rState.runDetail?.findings || [];
    let out = all;
    if (rState.filter === "ISSUES") {
      out = all.filter((f) => f.status === "FAIL" || f.status === "REVIEW_REQUIRED");
    } else if (rState.filter === "PASSED") {
      out = all.filter((f) => f.status === "PASS");
    } else if (rState.filter === "MISSING") {
      out = all.filter((f) => f.status === "INSUFFICIENT_DATA" || f.status === "NOT_APPLICABLE");
    }
    if (rState.missingReasonFilter !== "ALL") {
      out = out.filter((f) => (f.missing_reason || "") === rState.missingReasonFilter);
    }
    return sortFindings(out);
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
    const prevListScroll = root.querySelector(".results-list")?.scrollTop || 0;
    const prevDiagEl = root.querySelector(".res-diag-scroll");
    const prevDiagScroll = prevDiagEl?.scrollTop || 0;
    const prevDiagScrollLeft = prevDiagEl?.scrollLeft || 0;
    const prevRightEl = root.querySelector(".pane-right");
    const prevRightScroll = prevRightEl?.scrollTop || 0;
    const prevRightScrollLeft = prevRightEl?.scrollLeft || 0;
    const mainEl = document.querySelector(".main-area");
    const prevMainScroll = mainEl?.scrollTop || 0;
    const prevMainScrollLeft = mainEl?.scrollLeft || 0;
    const prevWinX = window.scrollX;
    const prevWinY = window.scrollY;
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
    const allFindings = d?.findings || [];
    const mrCounts = {
      NOT_DRAWN: allFindings.filter((f) => f.missing_reason === "NOT_DRAWN").length,
      NEEDS_INPUT: allFindings.filter((f) => f.missing_reason === "NEEDS_INPUT").length,
      COULD_NOT_READ: allFindings.filter((f) => f.missing_reason === "COULD_NOT_READ").length,
      NEEDS_MEASURING: allFindings.filter((f) => f.missing_reason === "NEEDS_MEASURING").length,
      NOT_EXPECTED_ON_SHEET: allFindings.filter((f) => f.missing_reason === "NOT_EXPECTED_ON_SHEET").length,
    };
    const rawList = filteredFindings();
    const naHiddenCount = rawList.filter((f) => f.status === "NOT_APPLICABLE").length;
    const list = rawList.filter((f) => {
      if (!rState.showNotExpected && f.missing_reason === "NOT_EXPECTED_ON_SHEET") return false;
      if (!rState.showNotApplicable && rState.filter === "ALL" && f.status === "NOT_APPLICABLE") return false;
      return true;
    });
    const sortedRulesAll = sortFindings(allFindings);
    const rulesNaCount = sortedRulesAll.filter((f) => f.status === "NOT_APPLICABLE").length;
    const visibleRulesAll = rState.showNotApplicable
      ? sortedRulesAll
      : sortedRulesAll.filter((f) => f.status !== "NOT_APPLICABLE");
    const sel = allFindings.find((f) => f.id === rState.selectedFindingId) || list[0] || null;
    const isBimRun = d?.file_type === "archicad_bim";
    const pageNum = rState.previewPage || sel?.page_number || 1;
    const hasWorkingPdf = Boolean(d?.working_pdf_path);
    const hasDownloadPdf = hasWorkingPdf || isBimRun;

    root.innerHTML = `
      <div class="card compact-banner col gap-2">
        <div class="row between wrap gap-2">
          <div class="row gap-1 grow">
            <label class="field-label nowrap" for="res-run-select">Run:</label>
            <select id="res-run-select" class="input grow">
              ${rState.runs
                .map(
                  (r) =>
                    `<option value="${escapeHtml(r.run_id)}" ${r.run_id === rState.selectedRunId ? "selected" : ""}>${escapeHtml(r.project_name)} (${escapeHtml(r.drawing_no || r.run_id)})</option>`
                )
                .join("")}
            </select>
          </div>
          <div class="row wrap gap-1">
            <div class="seg" role="tablist" aria-label="Results view mode">
              <button type="button" role="tab" aria-selected="${rState.viewMode === "findings"}" class="seg-btn ${rState.viewMode === "findings" ? "is-active" : ""}" id="res-mode-findings">Findings</button>
              <button type="button" role="tab" aria-selected="${rState.viewMode === "rules"}" class="seg-btn ${rState.viewMode === "rules" ? "is-active" : ""}" id="res-mode-rules">Rules (${allFindings.length})</button>
            </div>
            <a class="btn btn-sm" href="/api/reports/${encodeURIComponent(rState.selectedRunId)}/excel" target="_blank" title="Download Excel workbook">Excel</a>
            ${
              hasDownloadPdf
                ? `<a class="btn btn-primary btn-sm" href="/api/reports/${encodeURIComponent(rState.selectedRunId)}/pdf" target="_blank" title="Download 1-page Audit PDF">Audit PDF</a>`
                : ""
            }
          </div>
        </div>
      </div>

      <div class="kpi-strip">
        <div class="kpi-item kpi-pass"><div class="stat-label">Pass</div><div class="stat-value c-ok">${c.PASS ?? c.pass ?? 0}</div></div>
        <div class="kpi-item kpi-fail"><div class="stat-label">Fail</div><div class="stat-value c-fail">${c.FAIL ?? c.fail ?? 0}</div></div>
        <div class="kpi-item kpi-warn"><div class="stat-label">Needs Review</div><div class="stat-value c-warn">${c.REVIEW_REQUIRED ?? c.review_required ?? 0}</div></div>
        <div class="kpi-item kpi-info"><div class="stat-label">Needs Input</div><div class="stat-value c-info">${c.INSUFFICIENT_DATA ?? c.insufficient_data ?? 0}</div></div>
        <div class="kpi-item kpi-neutral"><div class="stat-label">Not Applicable</div><div class="stat-value c-neutral">${c.NOT_APPLICABLE ?? c.not_applicable ?? 0}</div></div>
      </div>

      ${
        mrCounts.NOT_DRAWN + mrCounts.NEEDS_INPUT + mrCounts.COULD_NOT_READ + mrCounts.NEEDS_MEASURING + mrCounts.NOT_EXPECTED_ON_SHEET > 0
          ? `<div class="card compact-banner">
              <div class="row wrap gap-1">
                <span class="muted t-xs">Missing:</span>
                <button type="button" class="chip-btn ${rState.missingReasonFilter === "ALL" ? "is-active" : ""}" data-mr-filter="ALL">All</button>
                ${mrCounts.NOT_DRAWN > 0 ? `<button type="button" class="chip-btn ${rState.missingReasonFilter === "NOT_DRAWN" ? "is-active" : ""}" data-mr-filter="NOT_DRAWN">Not drawn (${mrCounts.NOT_DRAWN})</button>` : ""}
                ${mrCounts.NEEDS_INPUT > 0 ? `<button type="button" class="chip-btn ${rState.missingReasonFilter === "NEEDS_INPUT" ? "is-active" : ""}" data-mr-filter="NEEDS_INPUT">Needs input (${mrCounts.NEEDS_INPUT})</button>` : ""}
                ${mrCounts.COULD_NOT_READ > 0 ? `<button type="button" class="chip-btn ${rState.missingReasonFilter === "COULD_NOT_READ" ? "is-active" : ""}" data-mr-filter="COULD_NOT_READ">Unreadable (${mrCounts.COULD_NOT_READ})</button>` : ""}
                ${mrCounts.NEEDS_MEASURING > 0 ? `<button type="button" class="chip-btn ${rState.missingReasonFilter === "NEEDS_MEASURING" ? "is-active" : ""}" data-mr-filter="NEEDS_MEASURING">Needs measuring (${mrCounts.NEEDS_MEASURING})</button>` : ""}
                ${
                  mrCounts.NOT_EXPECTED_ON_SHEET > 0
                    ? `<button type="button" class="chip-btn" id="res-tog-not-expected">${rState.showNotExpected ? "Hide" : "Show"} ${mrCounts.NOT_EXPECTED_ON_SHEET} not expected</button>`
                    : ""
                }
              </div>
            </div>`
          : ""
      }

      ${(() => {
        const bp = d?.building_profile || {};
        if (!bp.occupancy) return "";
        const checkedCnt = (c.PASS ?? 0) + (c.FAIL ?? 0);
        const applicableCnt = allFindings.length - (c.NOT_APPLICABLE ?? 0);
        return `
          <div class="card compact-banner row between wrap gap-2 t-xs muted">
            <div>
              <strong class="b">Profile:</strong> ${escapeHtml(bp.occupancy)} (Group ${escapeHtml(bp.occupancy_code || "—")})
              · H: <strong>${bp.height_m != null ? `${bp.height_m} m` : "—"}</strong>${bp.is_high_rise ? " (High-rise)" : ""}
              · Storeys: <strong>${bp.storeys ?? "—"}</strong>
              · Basements: <strong>${bp.basement_count ?? 0}</strong>
              · Pop: <strong>${bp.population ?? "—"}</strong>
            </div>
            <div>
              <strong>Coverage:</strong> ${applicableCnt}/${allFindings.length} applicable · ${checkedCnt} checked · ${c.INSUFFICIENT_DATA ?? 0} need input
            </div>
          </div>
        `;
      })()}

      ${
        rState.viewMode === "rules"
          ? `<div class="card">
              <div class="pane-header">
                <h2 class="card-title">Rules for this building (${allFindings.length})</h2>
              </div>
              <div class="table-scroll-full">
                <table class="data-table rules-table" style="font-size:12.5px;">
                  <thead>
                    <tr>
                      <th>Clause</th>
                      <th>Rule</th>
                      <th>Threshold</th>
                      <th>Measured</th>
                      <th>Result</th>
                      <th>Reason / Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    ${visibleRulesAll
                      .map((f) => {
                        const measStr = f.measured_value !== null && f.measured_value !== undefined ? `${f.measured_value} ${f.unit || ""}`.trim() : "—";
                        const reqRaw = String(f.required_text || f.required_value || "—");
                        const hasUnverified = reqRaw.includes("[table value, unverified]");
                        const reqClean = reqRaw.replace("[table value, unverified]", "").trim();
                        const stLabel =
                          f.status === "PASS" ? "PASS" :
                          f.status === "FAIL" ? "FAIL" :
                          f.status === "REVIEW_REQUIRED" ? "Needs Review" :
                          f.status === "NOT_APPLICABLE" ? "NOT APPLICABLE" : "NEEDS INPUT";
                        const stCls =
                          f.status === "PASS" ? "badge-pass" :
                          f.status === "FAIL" ? "badge-fail" :
                          f.status === "REVIEW_REQUIRED" ? "badge-warn" :
                          f.status === "NOT_APPLICABLE" ? "badge-neutral" : "badge-info";
                        return `
                          <tr>
                            <td style="white-space:nowrap;">
                              ${f.source_page ? `<a href="#" class="clause-link" data-open-nbc-page="${f.source_page}" data-open-nbc-clause="${escapeHtml(f.clause_id || "")}" title="Open SP 7 page ${f.source_page}">${escapeHtml(f.clause_id || f.rule_code || "—")} · p.${f.source_page}</a>` : `<span class="t-xs muted">${escapeHtml(f.clause_id || "—")}</span>`}
                            </td>
                            <td style="font-weight:600;">${escapeHtml(f.rule_title)}</td>
                            <td>
                              ${escapeHtml(reqClean || "—")}
                              ${hasUnverified ? `<span class="badge badge-warn" style="font-size:10px;padding:1px 5px;margin-left:4px;">table value, unverified</span>` : ""}
                            </td>
                            <td>${escapeHtml(measStr)}</td>
                            <td><span class="badge ${stCls}">${stLabel}</span></td>
                            <td class="muted">${escapeHtml(f.status === "PASS" ? "Compliant" : f.remediation_note || f.location_label || "—")}</td>
                          </tr>
                        `;
                      })
                      .join("")}
                  </tbody>
                </table>
              </div>
              ${
                rulesNaCount > 0
                  ? `<div style="margin-top:12px;text-align:center;">
                      <button type="button" class="btn btn-sm res-toggle-na">${rState.showNotApplicable ? `Hide ${rulesNaCount} Not Applicable` : `Show More (${rulesNaCount} Not Applicable)`}</button>
                    </div>`
                  : ""
              }
            </div>`
          : `<div class="split-pane">
        <div class="card pane-left">
          <div class="pane-header">
            <h2 class="section-title m-0">Findings (${list.length})</h2>
            <select id="res-filter" class="input" aria-label="Filter findings">
              <option value="ALL" ${rState.filter === "ALL" ? "selected" : ""}>All</option>
              <option value="ISSUES" ${rState.filter === "ISSUES" ? "selected" : ""}>Failures &amp; reviews</option>
              <option value="PASSED" ${rState.filter === "PASSED" ? "selected" : ""}>Passed</option>
              <option value="MISSING" ${rState.filter === "MISSING" ? "selected" : ""}>Missing / N/A</option>
            </select>
          </div>
          <div class="results-list">
            ${
              list.length === 0
                ? `<div class="empty-state">No findings in this filter.</div>`
                : list
                    .map((f) => {
                      const active = sel?.id === f.id ? "is-selected" : "";
                      const measuredStr = f.measured_value !== null && f.measured_value !== undefined ? `${f.measured_value} ${f.unit || ""}`.trim() : (f.found_value || "—");
                      const isNotExp = f.missing_reason === "NOT_EXPECTED_ON_SHEET";
                      const reqShort = String(f.required_text || f.required_value || "—").replace("[table value, unverified]", "").trim();
                      const locShort = f.location_label || f.evidence_location || "";
                      return `
                        <button type="button" class="clause-item ${active} ${isNotExp ? "is-dim" : ""}" data-finding-id="${escapeHtml(f.id)}" title="${escapeHtml(f.rule_title)}">
                          <div class="row gap-1">
                            <span class="status-dot ${statusDotClass(f.status)}"></span>
                            ${f.issue_code ? `<span class="b t-xs ${statusTextClass(f.status)} nowrap">${escapeHtml(f.issue_code)}</span>` : ""}
                            <span class="clause-item-title truncate grow">${escapeHtml(f.rule_title)}</span>
                          </div>
                          <div class="clause-item-path truncate">
                            <strong>${escapeHtml(measuredStr)}</strong> vs ${escapeHtml(reqShort)}${locShort ? ` · ${escapeHtml(locShort)}` : ""}
                          </div>
                        </button>
                      `;
                    })
                    .join("")
            }
            ${
              naHiddenCount > 0 && rState.filter === "ALL"
                ? `<div class="mt-1">
                    <button type="button" class="btn btn-sm res-toggle-na w-full">${rState.showNotApplicable ? `Hide ${naHiddenCount} not applicable` : `Show ${naHiddenCount} not applicable`}</button>
                  </div>`
                : ""
            }
          </div>
        </div>

        <div class="card pane-right">
          ${
            sel
              ? `
                <div class="pane-header">
                  <div>
                    <div class="clause-badges">
                      ${sel.issue_code ? `<span class="badge ${statusBadgeClass(sel.status)}">${escapeHtml(sel.issue_code)}</span>` : ""}
                      <h2 class="card-title" style="margin:0;">${escapeHtml(sel.rule_title)}</h2>
                    </div>
                  </div>
                </div>
                ${
                  sel.location_label || sel.measured_value !== null
                    ? `<div class="grid-2">
                        <div class="card">
                          <div class="field-label">Measured vs Required ${tgtItemsMode(sel)}</div>
                          <div style="font-size:15px;font-weight:700;margin-top:4px;">
                            ${escapeHtml(sel.measured_value !== null && sel.measured_value !== undefined ? `${sel.measured_value} ${sel.unit || ""}` : "—")}
                            <span class="muted" style="font-weight:400;font-size:13px;"> vs ${escapeHtml(sel.required_text || sel.required_value || "—")}</span>
                          </div>
                        </div>
                        <div class="card">
                          <div class="field-label">Where to Fix in Archicad</div>
                          <div style="font-size:13px;font-weight:600;margin-top:4px;">${escapeHtml(sel.location_label || "—")}</div>
                          ${(() => {
                            const tgt = extractArchicadTarget(sel);
                            if (!isBimRun || !tgt.guids.length) return "";
                            const isAllSelected = tgt.guids.every((g) => rState.selectedAcGuids.has(g));
                            const btnLabel = isAllSelected
                              ? "Deselect"
                              : tgt.guids.length > 1
                              ? `Select (${tgt.guids.length})`
                              : "Select";
                            return `<div style="margin-top:8px;">
                              <button type="button" class="btn-locate ${isAllSelected ? "is-selected" : ""}" id="res-highlight-ac" data-selected="${isAllSelected ? "1" : "0"}" data-guids="${escapeHtml(JSON.stringify(tgt.guids))}" data-guid="${escapeHtml(tgt.guid)}" data-eid="${escapeHtml(tgt.elementId)}">${ICONS.locate}<span>${escapeHtml(btnLabel)}</span></button>
                            </div>`;
                          })()}
                        </div>
                      </div>`
                    : ""
                }
                ${
                  isBimRun
                    ? `<div class="card" style="margin:0;">
                        <div class="field-label">What to Change</div>
                        <div style="font-size:13px;margin-top:4px;">${escapeHtml(sel.status === "PASS" ? "Compliant — no change required." : sel.remediation_note || sel.message || "Review this parameter in Archicad.")}</div>
                      </div>`
                    : ""
                }
                ${(() => {
                  const tgt = extractArchicadTarget(sel);
                  const allItems = tgt.items || [];
                  if (!isBimRun || !allItems.length) return "";
                  const failCnt = allItems.filter((it) => it.status === "FAIL").length;
                  const passCnt = allItems.filter((it) => it.status === "PASS").length;
                  const showStatusCol = failCnt > 0 || passCnt > 0;
                  const shown =
                    rState.diagFilter === "FAIL"
                      ? allItems.filter((it) => it.status === "FAIL")
                      : rState.diagFilter === "PASS"
                      ? allItems.filter((it) => it.status === "PASS")
                      : allItems;
                  const summaryBadge =
                    failCnt > 0
                      ? `<span class="badge badge-fail">${failCnt} failing</span>`
                      : passCnt > 0
                      ? `<span class="badge badge-pass">All ${passCnt} passing</span>`
                      : `<span class="badge badge-neutral">${allItems.length} counted</span>`;
                  return `<div class="card" style="margin:0;">
                    <div class="pane-header" style="margin:0;padding:0;border:0;">
                      <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
                        <div class="field-label" style="margin:0;">Element-by-Element Diagnostics (${allItems.length})</div>
                        ${summaryBadge}
                      </div>
                      <button type="button" class="inspect-toggle row gap-1" id="res-diag-toggle" aria-expanded="${rState.diagExpanded ? "true" : "false"}">${rState.diagExpanded ? `Collapse ${ICONS.chevronUp}` : `Expand ${ICONS.chevronDown}`}</button>
                    </div>
                    ${
                      rState.diagExpanded
                        ? `<div style="margin-top:10px;display:flex;flex-direction:column;gap:8px;">
                            ${
                              showStatusCol
                                ? `<div style="display:flex;gap:6px;flex-wrap:wrap;">
                                    <button type="button" class="chip-btn ${rState.diagFilter === "ALL" ? "is-active" : ""}" data-diag-filter="ALL">All (${allItems.length})</button>
                                    ${failCnt > 0 ? `<button type="button" class="chip-btn ${rState.diagFilter === "FAIL" ? "is-active" : ""}" data-diag-filter="FAIL">Failing (${failCnt})</button>` : ""}
                                    ${passCnt > 0 ? `<button type="button" class="chip-btn ${rState.diagFilter === "PASS" ? "is-active" : ""}" data-diag-filter="PASS">Passing (${passCnt})</button>` : ""}
                                  </div>`
                                : ""
                            }
                            <div class="res-diag-scroll" style="max-height:260px;overflow:auto;border:1px solid var(--border);border-radius:6px;">
                              <table class="data-table res-diag-table" style="margin:0;">
                                <thead>
                                  <tr>
                                    <th>ID</th>
                                    <th>Story</th>
                                    <th>Measured</th>
                                    ${showStatusCol ? `<th>Status</th>` : ""}
                                    <th>Archicad</th>
                                  </tr>
                                </thead>
                                <tbody>
                                  ${shown
                                    .map((it) => {
                                      const valStr =
                                        it.val !== null && it.val !== undefined
                                          ? `${it.val} ${it.unit || sel.unit || ""}`.trim()
                                          : it.detail || "—";
                                      const stCls =
                                        it.status === "FAIL"
                                          ? "badge-fail"
                                          : it.status === "PASS"
                                          ? "badge-pass"
                                          : "badge-neutral";
                                      const stLbl =
                                        it.status === "FAIL"
                                          ? "Fail"
                                          : it.status === "PASS"
                                          ? "Pass"
                                          : "—";
                                      return `<tr>
                                        <td style="font-weight:600;">${escapeHtml(it.eid || "—")} ${it.origin === "text" ? `<span class="badge badge-warn" style="font-size:10px;padding:1px 5px;margin-left:4px;">2D Text</span>` : ""}</td>
                                        <td>${escapeHtml(it.story || "—")}</td>
                                        <td style="font-weight:600;">${escapeHtml(valStr)}</td>
                                        ${showStatusCol ? `<td><span class="badge ${stCls}">${stLbl}</span></td>` : ""}
                                        <td>${
                                          it.guid
                                            ? (() => {
                                                const rowSel = rState.selectedAcGuids.has(it.guid);
                                                return `<button type="button" class="btn-locate ${rowSel ? "is-selected" : ""} res-select-one" data-selected="${rowSel ? "1" : "0"}" data-guid="${escapeHtml(it.guid)}" data-eid="${escapeHtml(it.eid || "")}">${ICONS.locate}<span>${rowSel ? "Deselect" : "Select"}</span></button>`;
                                              })()
                                            : `<span class="muted" style="font-size:11px;">—</span>`
                                        }</td>
                                      </tr>`;
                                    })
                                    .join("")}
                                </tbody>
                              </table>
                            </div>
                          </div>`
                        : ""
                    }
                  </div>`;
                })()}
                ${
                  sel.status === "REVIEW_REQUIRED" || sel.status === "FAIL"
                    ? `
                      <form id="res-signoff-form" class="search-form" style="margin-top:auto;padding-top:16px;border-top:1px solid var(--border);">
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
          ${
            hasWorkingPdf
              ? `<div class="pdf-frame">
                  <div class="page-viewer-bar">
                    <div class="meta-inline">
                      <strong>Annotated Drawing Preview</strong>
                      <button type="button" class="zoom-btn" id="res-page-prev">Prev</button>
                      <span>Page ${pageNum}</span>
                      <button type="button" class="zoom-btn" id="res-page-next">Next</button>
                    </div>
                    <div class="zoom-controls">
                      <button type="button" class="zoom-btn" id="res-zoom-out" title="Zoom out" aria-label="Zoom out">${ICONS.minus}</button>
                      <button type="button" class="zoom-btn ${rState.zoomMode === "fit" ? "is-active" : ""}" data-res-zoom="fit">Fit</button>
                      <button type="button" class="zoom-btn ${rState.zoomMode === 100 ? "is-active" : ""}" data-res-zoom="100">100%</button>
                      <button type="button" class="zoom-btn ${rState.zoomMode === 140 ? "is-active" : ""}" data-res-zoom="140">140%</button>
                      <button type="button" class="zoom-btn" id="res-zoom-in" title="Zoom in" aria-label="Zoom in">${ICONS.plus}</button>
                    </div>
                  </div>
                  <div class="pdf-image-wrap">
                    <div class="pdf-stage" style="${stageWidthStyle()}">
                      <img src="/api/reports/${encodeURIComponent(rState.selectedRunId)}/page/${pageNum}/image?dpi=150" alt="Annotated Drawing" class="pdf-page-img" />
                    </div>
                  </div>
                </div>`
              : ""
          }
        </div>
      </div>`
      }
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
    root.querySelector("#res-mode-findings")?.addEventListener("click", () => {
      rState.viewMode = "findings";
      render(root);
    });
    root.querySelector("#res-mode-rules")?.addEventListener("click", () => {
      rState.viewMode = "rules";
      render(root);
    });
    root.querySelectorAll(".res-toggle-na").forEach((btn) => {
      btn.addEventListener("click", () => {
        rState.showNotApplicable = !rState.showNotApplicable;
        render(root);
      });
    });
    root.querySelector("#res-run-select")?.addEventListener("change", (e) => {
      loadRunDetail(e.target.value, root);
    });
    root.querySelector("#res-filter")?.addEventListener("change", (e) => {
      rState.filter = e.target.value;
      render(root);
    });
    root.querySelectorAll("[data-mr-filter]").forEach((btn) => {
      btn.addEventListener("click", () => {
        rState.missingReasonFilter = btn.dataset.mrFilter;
        if (rState.missingReasonFilter !== "ALL") rState.filter = "ALL";
        render(root);
      });
    });
    root.querySelector("#res-tog-not-expected")?.addEventListener("click", () => {
      rState.showNotExpected = !rState.showNotExpected;
      render(root);
    });
    root.querySelectorAll("[data-open-nbc-page]").forEach((lnk) => {
      lnk.addEventListener("click", (e) => {
        e.preventDefault();
        e.stopPropagation();
        const pg = Number(lnk.dataset.openNbcPage);
        const cl = lnk.dataset.openNbcClause || null;
        if (pg && onOpenSource) onOpenSource(pg, cl);
      });
    });
    root.querySelectorAll("[data-finding-id]").forEach((btn) => {
      btn.addEventListener("click", () => {
        rState.selectedFindingId = btn.dataset.findingId;
        rState.diagFilter = "ALL";
        render(root);
      });
    });
    root.querySelector("#res-diag-toggle")?.addEventListener("click", () => {
      rState.diagExpanded = !rState.diagExpanded;
      render(root);
    });
    root.querySelectorAll("[data-diag-filter]").forEach((btn) => {
      btn.addEventListener("click", () => {
        rState.diagFilter = btn.dataset.diagFilter || "ALL";
        render(root);
      });
    });
    root.querySelectorAll(".res-select-one").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const guid = btn.dataset.guid || "";
        const eid = btn.dataset.eid || "";
        const isSelected = btn.dataset.selected === "1";
        btn.disabled = true;
        try {
          if (isSelected) {
            const res = await apiFetch("/api/checks/archicad/deselect", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ guids: guid ? [guid] : [] }),
            });
            if (res.deselected) {
              rState.selectedAcGuids.delete(guid);
            }
            showToast(res.message || `Deselected ${eid || guid}.`, !res.deselected);
          } else {
            rState.selectedAcGuids.clear();
        const res = await apiFetch("/api/checks/archicad/highlight", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ guid: guid || null, element_id: eid || null }),
            });
            if (res.highlighted) {
              rState.selectedAcGuids = new Set(res.guids || (guid ? [guid] : []));
            }
            showToast(res.message || `Selected ${eid || guid} in Archicad.`, !res.highlighted);
          }
          render(root);
        } catch (err) {
          showToast(err.message || "Could not update Archicad selection.", true);
        } finally {
          btn.disabled = false;
        }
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
    root.querySelector("#res-highlight-ac")?.addEventListener("click", async (e) => {
      const btn = e.currentTarget;
      const guid = btn.dataset.guid || "";
      const isSelected = btn.dataset.selected === "1";
      let guids = [];
      try {
        guids = JSON.parse(btn.dataset.guids || "[]");
      } catch {
        guids = [];
      }
      const elementId = btn.dataset.eid || "";
      btn.disabled = true;
      const origText = btn.textContent;
      const lblSpan = btn.querySelector("span");
      if (lblSpan) lblSpan.textContent = isSelected ? "Deselecting..." : "Selecting...";
      else btn.textContent = isSelected ? "Deselecting..." : "Selecting...";
      try {
        if (isSelected) {
          const res = await apiFetch("/api/checks/archicad/deselect", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ guids }),
          });
          if (res.deselected) {
            guids.forEach((g) => rState.selectedAcGuids.delete(g));
            if (guid) rState.selectedAcGuids.delete(guid);
          }
          showToast(res.message || "Deselected in Archicad.", !res.deselected);
          render(root);
          return;
        }
        rState.selectedAcGuids.clear();
        const res = await apiFetch("/api/checks/archicad/highlight", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ guids, guid: guid || null, element_id: elementId || null }),
        });
        if (res.highlighted) {
          rState.selectedAcGuids = new Set(res.guids || guids || (guid ? [guid] : []));
        }
        showToast(res.message || (res.highlighted ? "Selected in Archicad." : "No matching elements found."), !res.highlighted);
        render(root);
      } catch (err) {
        showToast(err.message || "Could not update Archicad selection.", true);
        btn.disabled = false;
        btn.textContent = origText;
      }
    });
    root.querySelector("#res-page-prev")?.addEventListener("click", () => {
      const cur = rState.previewPage || pageNum;
      rState.previewPage = Math.max(1, cur - 1);
      render(root);
    });
    root.querySelector("#res-page-next")?.addEventListener("click", () => {
      const cur = rState.previewPage || pageNum;
      rState.previewPage = cur + 1;
      render(root);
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

    const listEl = root.querySelector(".results-list");
    if (listEl && prevListScroll > 0) listEl.scrollTop = prevListScroll;
    const diagEl = root.querySelector(".res-diag-scroll");
    const sameFinding = sel?.id && sel.id === rState.lastRenderedFindingId;
    if (diagEl && sameFinding) {
      if (prevDiagScroll > 0) diagEl.scrollTop = prevDiagScroll;
      if (prevDiagScrollLeft > 0) diagEl.scrollLeft = prevDiagScrollLeft;
    }
    const rightEl = root.querySelector(".pane-right");
    if (rightEl && sameFinding) {
      if (prevRightScroll > 0) rightEl.scrollTop = prevRightScroll;
      if (prevRightScrollLeft > 0) rightEl.scrollLeft = prevRightScrollLeft;
    }
    rState.lastRenderedFindingId = sel?.id || null;
    if (mainEl) {
      if (prevMainScroll > 0) mainEl.scrollTop = prevMainScroll;
      if (prevMainScrollLeft > 0) mainEl.scrollLeft = prevMainScrollLeft;
    }
    if (prevWinX > 0 || prevWinY > 0) window.scrollTo(prevWinX, prevWinY);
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
