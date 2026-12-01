import { apiFetch, showToast } from "./api.js?v=4";
import { formatSource, formatStatus, sourceBadgeClass } from "./labels.js?v=4";

function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

const ASSESSMENT_OPTIONS = [
  { value: "NOT_STARTED", label: "Not Checked" },
  { value: "PASS", label: "Pass" },
  { value: "FAIL", label: "Fail" },
  { value: "REVIEW_REQUIRED", label: "Review Required" },
  { value: "NOT_APPLICABLE", label: "Not Applicable" },
];

export function createChecklistView(onOpenClause) {
  const cState = {
    data: null,
    scopeFilter: "ALL",
    sourceFilter: "ALL",
    statusFilter: "ALL",
    search: "",
  };

  function selectToneClass(status) {
    if (status === "PASS") return "is-pass";
    if (status === "FAIL") return "is-fail";
    if (status === "REVIEW_REQUIRED") return "is-warn";
    return "is-neutral";
  }

  async function updateItemStatus(itemId, newStatus, root) {
    try {
      await apiFetch(`/api/checklist/${encodeURIComponent(itemId)}/status`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ assessment_status: newStatus }),
      });
      const item = (cState.data?.items || []).find((x) => x.id === itemId);
      if (item) {
        item.assessment_status = newStatus;
        cState.data.completed_count = (cState.data.items || []).filter(
          (x) => x.assessment_status !== "NOT_STARTED"
        ).length;
      }
      showToast(`${itemId} marked as ${formatStatus(newStatus)}`);
      render(root);
    } catch (err) {
      showToast(err.message, true);
    }
  }

  function render(root) {
    if (!cState.data) {
      root.innerHTML = `<div class="card"><div class="empty-state">Loading 23-item compliance checklist...</div></div>`;
      return;
    }

    const items = cState.data.items || [];
    const total = items.length || 23;
    const completed = items.filter((i) => i.assessment_status && i.assessment_status !== "NOT_STARTED").length;
    const pct = Math.round((completed / total) * 100);
    const passCount = items.filter((i) => i.assessment_status === "PASS").length;
    const failCount = items.filter((i) => i.assessment_status === "FAIL").length;
    const reviewCount = items.filter((i) => i.assessment_status === "REVIEW_REQUIRED").length;

    const filtered = items.filter((item) => {
      if (cState.scopeFilter !== "ALL" && item.scope !== cState.scopeFilter) return false;
      if (cState.sourceFilter !== "ALL" && item.rule_source !== cState.sourceFilter) return false;
      if (cState.statusFilter !== "ALL" && (item.assessment_status || "NOT_STARTED") !== cState.statusFilter) return false;
      if (cState.search.trim()) {
        const q = cState.search.trim().toLowerCase();
        const hay = `${item.id} ${item.title} ${item.inputs} ${item.note}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    const nbcCount = items.filter((i) => i.rule_source === "NBC_2026").length;
    const localCount = items.filter((i) => i.rule_source !== "NBC_2026").length;

    root.innerHTML = `
      <div class="grid-3">
        <div class="card card-highlight">
          <div class="stat-label">Completion Progress</div>
          <div class="stat-value">${completed} of ${total} checks completed</div>
          <div class="progress-track" style="margin-top:4px;">
            <div class="progress-fill" style="width:${pct}%"></div>
          </div>
          <p class="card-meta" style="margin-top:8px;">
            ${passCount} Pass &middot; ${failCount} Fail &middot; ${reviewCount} Review Required
          </p>
        </div>
        <div class="card">
          <div class="stat-label">SP 7 2026 Coverage</div>
          <div class="stat-value">${nbcCount} of ${total} items</div>
          <p class="card-desc">Anchored directly to indexed SP 7 clauses. Click any clause tag to view the page image.</p>
        </div>
        <div class="card">
          <div class="stat-label">External &amp; Local Rules</div>
          <div class="stat-value">${localCount} items</div>
          <p class="card-desc">FAR, setbacks, parking, landscape, and recharge wells require Local Rules or Consultant Input.</p>
        </div>
      </div>

      <div class="card search-bar-card">
        <div class="search-form">
          <input type="text" id="chk-search" class="input flex-1" placeholder="Filter checklist items..." value="${escapeHtml(cState.search)}" />
          <select id="chk-scope" class="input">
            <option value="ALL" ${cState.scopeFilter === "ALL" ? "selected" : ""}>All Scopes (${total})</option>
            <option value="Internal" ${cState.scopeFilter === "Internal" ? "selected" : ""}>Internal (${cState.data.internal_count})</option>
            <option value="External" ${cState.scopeFilter === "External" ? "selected" : ""}>External (${cState.data.external_count})</option>
          </select>
          <select id="chk-source" class="input">
            <option value="ALL" ${cState.sourceFilter === "ALL" ? "selected" : ""}>All Sources</option>
            <option value="NBC_2026" ${cState.sourceFilter === "NBC_2026" ? "selected" : ""}>SP 7 2026</option>
            <option value="LOCAL_RULES" ${cState.sourceFilter === "LOCAL_RULES" ? "selected" : ""}>Local Rules</option>
            <option value="CONSULTANT_INPUT" ${cState.sourceFilter === "CONSULTANT_INPUT" ? "selected" : ""}>Consultant Input</option>
          </select>
          <select id="chk-status" class="input">
            <option value="ALL" ${cState.statusFilter === "ALL" ? "selected" : ""}>All Statuses</option>
            ${ASSESSMENT_OPTIONS.map(
              (o) => `<option value="${o.value}" ${cState.statusFilter === o.value ? "selected" : ""}>${o.label}</option>`
            ).join("")}
          </select>
        </div>
      </div>

      <div class="card" style="padding:0;overflow:hidden;">
        <div class="table-scroll-full">
          <table class="data-table">
            <thead>
              <tr>
                <th style="width:94px">Item</th>
                <th>Checklist Requirement</th>
                <th style="width:152px">Assessment Status</th>
                <th style="width:130px">Rule Source</th>
                <th style="width:230px">SP 7 2026 Clauses</th>
                <th style="width:220px">Drawing / Data Inputs</th>
              </tr>
            </thead>
            <tbody>
              ${filtered
                .map((item) => {
                  const status = item.assessment_status || "NOT_STARTED";
                  const rowCls = status === "NOT_STARTED" ? "is-unchecked" : "is-checked";
                  const clauseBtns = item.clauses.length
                    ? item.clauses
                        .map(
                          (c) => `
                            <button type="button" class="chip-btn" data-open-page="${c.page}" data-open-clause="${c.clause_id || ""}">
                              ${escapeHtml(c.clause_no)} (p.${c.page})
                            </button>`
                        )
                        .join(" ")
                    : `<span class="muted" style="font-size:12px;">Not in SP 7 2026</span>`;
                  return `
                    <tr class="${rowCls}">
                      <td>
                        <div style="font-weight:600;color:var(--ink);">${escapeHtml(item.id)}</div>
                        <div class="muted" style="font-size:11.5px;">${escapeHtml(item.scope)}</div>
                      </td>
                      <td>
                        <div style="font-weight:500;color:var(--ink);">${escapeHtml(item.title)}</div>
                        <div class="muted" style="font-size:12px;margin-top:2px;">${escapeHtml(item.note)}</div>
                      </td>
                      <td>
                        <select class="status-select ${selectToneClass(status)}" data-status-item="${escapeHtml(item.id)}" aria-label="Status for ${escapeHtml(item.id)}">
                          ${ASSESSMENT_OPTIONS.map(
                            (o) => `<option value="${o.value}" ${status === o.value ? "selected" : ""}>${o.label}</option>`
                          ).join("")}
                        </select>
                      </td>
                      <td><span class="badge ${sourceBadgeClass(item.rule_source)}">${escapeHtml(formatSource(item.rule_source))}</span></td>
                      <td><div class="clause-badges">${clauseBtns}</div></td>
                      <td style="font-size:12.5px;color:var(--ink-muted);">${escapeHtml(item.inputs)}</td>
                    </tr>`;
                })
                .join("")}
            </tbody>
          </table>
        </div>
      </div>
    `;

    root.querySelector("#chk-search")?.addEventListener("input", (e) => {
      cState.search = e.target.value;
      render(root);
    });
    root.querySelector("#chk-scope")?.addEventListener("change", (e) => {
      cState.scopeFilter = e.target.value;
      render(root);
    });
    root.querySelector("#chk-source")?.addEventListener("change", (e) => {
      cState.sourceFilter = e.target.value;
      render(root);
    });
    root.querySelector("#chk-status")?.addEventListener("change", (e) => {
      cState.statusFilter = e.target.value;
      render(root);
    });
    root.querySelectorAll("[data-status-item]").forEach((sel) => {
      sel.addEventListener("change", () => {
        updateItemStatus(sel.dataset.statusItem, sel.value, root);
      });
    });
    root.querySelectorAll("[data-open-page]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const page = Number(btn.dataset.openPage);
        const cid = btn.dataset.openClause ? Number(btn.dataset.openClause) : null;
        onOpenClause?.(page, cid);
      });
    });
  }

  return {
    async mount(root) {
      render(root);
      try {
        cState.data = await apiFetch("/api/checklist");
      } catch (err) {
        showToast(err.message, true);
      }
      render(root);
    },
  };
}
