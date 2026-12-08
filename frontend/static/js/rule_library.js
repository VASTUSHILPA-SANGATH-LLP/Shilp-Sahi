import { apiFetch, showToast } from "./api.js?v=7";

function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

export function createRuleLibraryView(onRulesChanged, onOpenClause) {
  const state = {
    parts: [],
    coverage: null,
    tables: [],
    partFilter: "ALL",
    search: "",
    loading: false,
  };

  async function loadAll(root) {
    state.loading = true;
    render(root);
    try {
      const res = await apiFetch("/api/rules/national");
      state.parts = res.parts || [];
      state.coverage = res.coverage_summary || null;
      state.tables = res.tables || [];
    } catch (err) {
      showToast(err.message, true);
    } finally {
      state.loading = false;
      render(root);
    }
  }

  function formatRuleThreshold(r) {
    if (r.table_lookup) {
      return `${escapeHtml(r.comparator)} ${escapeHtml(r.table_lookup.mode || "Table lookup")} (${escapeHtml(r.unit || "")})`;
    }
    if (Array.isArray(r.threshold) && r.threshold.length === 2) {
      return `${r.threshold[0]} - ${r.threshold[1]} ${escapeHtml(r.unit || "")}`;
    }
    if (r.unit === "bool") {
      return r.threshold === 1 ? "Yes (required)" : "No";
    }
    return `${escapeHtml(r.comparator)} ${escapeHtml(r.threshold)} ${escapeHtml(r.unit || "")}`;
  }

  function render(root) {
    if (state.loading && !state.parts.length) {
      root.innerHTML = `<div class="card"><div class="empty-state">Loading NBCS 2026 (SP 7) rule registry...</div></div>`;
      return;
    }

    const totals = state.coverage?.totals || {};
    const q = state.search.trim().toLowerCase();
    const allRules = [];
    state.parts.forEach((p) => {
      (p.rules || []).forEach((r) => {
        if (state.partFilter !== "ALL" && r.part !== state.partFilter) return;
        if (q) {
          const hay = `${r.id} ${r.clause} ${r.title} ${r.parameter} ${r.input_group}`.toLowerCase();
          if (!hay.includes(q)) return;
        }
        allRules.push(r);
      });
    });

    const tableVerifiedMap = new Map(state.tables.map((t) => [t.file, t.verified]));

    root.innerHTML = `
      <div class="kpi-strip">
        <div class="kpi-item kpi-neutral"><div class="stat-label">Active rules</div><div class="stat-value">${totals.active_rules ?? allRules.length}</div></div>
        <div class="kpi-item kpi-pass"><div class="stat-label">Auto (BIM)</div><div class="stat-value c-ok">${totals.auto_model ?? 0}</div></div>
        <div class="kpi-item kpi-info"><div class="stat-label">Architect input</div><div class="stat-value c-info">${totals.architect_input ?? 0}</div></div>
        <div class="kpi-item kpi-neutral"><div class="stat-label">Unmeasurable</div><div class="stat-value">${(totals.unmeasurable_geometry ?? 0) + (totals.not_checkable_process_or_material ?? 0)}</div></div>
      </div>

      <details class="advanced-box m-0">
        <summary>SP 7 table data files (${state.tables.length})</summary>
        <div class="row wrap gap-1 mt-2">
          ${state.tables
            .map(
              (t) => `
            <span class="badge ${t.verified ? "badge-pass" : "badge-warn"}" title="${escapeHtml(t.title)} (${t.rows_count} rows)">
              ${escapeHtml(t.table_number)} (${t.rows_count} rows) · ${t.verified ? "Verified" : "Unverified"}
            </span>
          `
            )
            .join("")}
        </div>
      </details>

      <div class="card">
        <div class="row between wrap gap-2 mb-2">
          <h2 class="section-title m-0">NBCS 2026 rules (${allRules.length})</h2>
          <div class="row wrap gap-1 grow">
            <select id="rl-part-filter" class="input grow" aria-label="Filter by NBC Part">
              <option value="ALL" ${state.partFilter === "ALL" ? "selected" : ""}>All parts (A-F)</option>
              ${state.parts
                .map((p) => `<option value="${escapeHtml(p.rules?.[0]?.part || p.part)}" ${state.partFilter === (p.rules?.[0]?.part || p.part) ? "selected" : ""}>${escapeHtml(p.part)} (${(p.rules || []).length})</option>`)
                .join("")}
            </select>
            <input type="text" id="rl-search" class="input grow" value="${escapeHtml(state.search)}" placeholder="Search clause, rule, parameter..." aria-label="Search rules" />
          </div>
        </div>

        ${
          allRules.length === 0
            ? `<div class="empty-state">No rules match this filter (Parts A and B contain no building geometry rules).</div>`
            : `<div class="col gap-1">
                ${allRules
                  .map((r) => {
                    const tf = r.table_lookup?.table_file;
                    const isUnverified = tf && !tableVerifiedMap.get(tf);
                    return `
                      <div class="list-card col gap-1">
                        <div class="row between wrap gap-1">
                          <div class="row wrap gap-1">
                            <span class="b t-xs">${escapeHtml(r.part)}</span>
                            <a href="#" class="rl-open-clause clause-link" data-page="${r.page}" data-clause="${escapeHtml(r.clause)}" title="Open SP 7 page ${r.page}">cl. ${escapeHtml(r.clause)} · p.${r.page}</a>
                          </div>
                          <div class="row wrap gap-1">
                            <span class="badge ${r.data_source === "model" ? "badge-pass" : "badge-info"}">${r.data_source === "model" ? "BIM" : "Input"}</span>
                            <span class="badge badge-neutral">${escapeHtml(r.severity)}</span>
                          </div>
                        </div>
                        <div class="b t-sm">${escapeHtml(r.title)}</div>
                        <div class="row between gap-2 t-xs muted" style="flex-wrap:nowrap;align-items:baseline;">
                          <span class="mono" style="min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${escapeHtml(r.parameter)}</span>
                          <span class="row gap-1" style="flex-shrink:0;white-space:nowrap;">
                            <span>${formatRuleThreshold(r)}</span>
                            ${isUnverified ? `<span class="badge badge-warn">Unverified table</span>` : ""}
                          </span>
                        </div>
                      </div>
                    `;
                  })
                  .join("")}
              </div>`
        }
      </div>
    `;

    root.querySelector("#rl-part-filter")?.addEventListener("change", (e) => {
      state.partFilter = e.target.value;
      render(root);
    });
    root.querySelector("#rl-search")?.addEventListener("input", (e) => {
      const pos = e.target.selectionStart;
      state.search = e.target.value;
      render(root);
      const inp = root.querySelector("#rl-search");
      if (inp) {
        inp.focus();
        inp.setSelectionRange(pos, pos);
      }
    });
    root.querySelectorAll(".rl-open-clause").forEach((lnk) => {
      lnk.addEventListener("click", (e) => {
        e.preventDefault();
        const pg = Number(lnk.dataset.page);
        const cl = lnk.dataset.clause || null;
        if (pg && onOpenClause) onOpenClause(pg, cl);
      });
    });
  }

  return {
    mount(root) {
      loadAll(root);
    },
  };
}
