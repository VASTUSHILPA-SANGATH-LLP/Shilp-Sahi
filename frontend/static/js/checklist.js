import { apiFetch, showToast } from "./api.js";

function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

export function createChecklistView(onOpenClause) {
  const cState = {
    data: null,
    scopeFilter: "ALL",
    sourceFilter: "ALL",
    search: "",
  };

  function sourceBadgeClass(src) {
    if (src === "NBC_2026") return "badge-pass";
    if (src === "LOCAL_RULES") return "badge-warn";
    return "badge-info";
  }

  function render(root) {
    if (!cState.data) {
      root.innerHTML = `<div class="card"><div class="empty-state">Loading 23-item compliance checklist...</div></div>`;
      return;
    }

    const items = cState.data.items || [];
    const filtered = items.filter((item) => {
      if (cState.scopeFilter !== "ALL" && item.scope !== cState.scopeFilter) return false;
      if (cState.sourceFilter !== "ALL" && item.rule_source !== cState.sourceFilter) return false;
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
        <div class="card">
          <h2 class="card-title">23-Item Pre-Check Scope</h2>
          <p class="card-desc"><strong>${cState.data.internal_count}</strong> Internal building checks &middot; <strong>${cState.data.external_count}</strong> External site checks</p>
        </div>
        <div class="card">
          <h2 class="card-title">Mapped to SP 7 2026</h2>
          <p class="card-desc"><strong>${nbcCount}</strong> items anchored directly to NBC 2026 clauses (click any clause to inspect page image)</p>
        </div>
        <div class="card">
          <h2 class="card-title">Local / Consultant Rules Needed</h2>
          <p class="card-desc"><strong>${localCount}</strong> items (FAR, setbacks, parking, landscape, percolation) require local rules</p>
        </div>
      </div>

      <div class="card search-bar-card">
        <div class="search-form">
          <input type="text" id="chk-search" class="input flex-1" placeholder="Filter checklist items..." value="${escapeHtml(cState.search)}" />
          <select id="chk-scope" class="input">
            <option value="ALL" ${cState.scopeFilter === "ALL" ? "selected" : ""}>All Scopes (23)</option>
            <option value="Internal" ${cState.scopeFilter === "Internal" ? "selected" : ""}>Internal (13)</option>
            <option value="External" ${cState.scopeFilter === "External" ? "selected" : ""}>External (10)</option>
          </select>
          <select id="chk-source" class="input">
            <option value="ALL" ${cState.sourceFilter === "ALL" ? "selected" : ""}>All Sources</option>
            <option value="NBC_2026" ${cState.sourceFilter === "NBC_2026" ? "selected" : ""}>NBC_2026</option>
            <option value="LOCAL_RULES" ${cState.sourceFilter === "LOCAL_RULES" ? "selected" : ""}>LOCAL_RULES</option>
            <option value="CONSULTANT_INPUT" ${cState.sourceFilter === "CONSULTANT_INPUT" ? "selected" : ""}>CONSULTANT_INPUT</option>
          </select>
        </div>
      </div>

      <div class="card">
        <div class="table-scroll-full">
          <table class="data-table">
            <thead>
              <tr>
                <th style="width:82px">ID</th>
                <th style="width:90px">Scope</th>
                <th>Checklist Item</th>
                <th style="width:140px">Rule Source</th>
                <th style="width:240px">Mapped SP 7 Clauses</th>
                <th>Inputs &amp; Visual Notes</th>
              </tr>
            </thead>
            <tbody>
              ${filtered
                .map((item) => {
                  const clauseBtns = item.clauses.length
                    ? item.clauses
                        .map(
                          (c) => `
                            <button type="button" class="chip-btn" data-open-page="${c.page}" data-open-clause="${c.clause_id || ""}">
                              ${escapeHtml(c.clause_no)} (p.${c.page})
                            </button>`
                        )
                        .join(" ")
                    : `<span class="muted">Not in SP 7 2026</span>`;
                  return `
                    <tr>
                      <td><strong>${escapeHtml(item.id)}</strong></td>
                      <td><span class="badge badge-info">${escapeHtml(item.scope)}</span></td>
                      <td><strong>${escapeHtml(item.title)}</strong></td>
                      <td><span class="badge ${sourceBadgeClass(item.rule_source)}">${escapeHtml(item.rule_source)}</span></td>
                      <td><div class="clause-badges">${clauseBtns}</div></td>
                      <td>
                        <div>${escapeHtml(item.inputs)}</div>
                        <div class="muted" style="font-size:11.5px;margin-top:2px;">${escapeHtml(item.note)}</div>
                      </td>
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
