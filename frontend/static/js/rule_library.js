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
      return r.threshold === 1 ? "Yes (Required)" : "No";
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
      <div class="grid-4" style="margin-bottom:14px;">
        <div class="card kpi-card"><div class="stat-label">Active National Rules</div><div class="stat-value">${totals.active_rules ?? allRules.length}</div></div>
        <div class="card kpi-card kpi-pass"><div class="stat-label">Auto-Checkable (BIM)</div><div class="stat-value" style="color:var(--ok-ink);">${totals.auto_model ?? 0}</div></div>
        <div class="card kpi-card kpi-info"><div class="stat-label">Architect Input</div><div class="stat-value" style="color:var(--info-ink);">${totals.architect_input ?? 0}</div></div>
        <div class="card kpi-card kpi-neutral"><div class="stat-label">Unmeasurable / Process</div><div class="stat-value">${(totals.unmeasurable_geometry ?? 0) + (totals.not_checkable_process_or_material ?? 0)}</div></div>
      </div>

      <div class="card" style="margin-bottom:14px;">
        <h3 class="card-title" style="margin-bottom:8px;">SP 7 Table Data Files (${state.tables.length})</h3>
        <div style="display:flex;flex-wrap:wrap;gap:8px;">
          ${state.tables
            .map(
              (t) => `
            <div class="badge ${t.verified ? "badge-pass" : "badge-warn"}" style="padding:4px 10px;font-size:12px;">
              ${escapeHtml(t.table_number)}: ${escapeHtml(t.title)} (${t.rows_count} rows) &middot; ${t.verified ? "Verified" : "table value, unverified"}
            </div>
          `
            )
            .join("")}
        </div>
      </div>

      <div class="card">
        <div class="pane-header" style="flex-wrap:wrap;gap:10px;">
          <h2 class="card-title">NBCS 2026 (SP 7) Rules (${allRules.length})</h2>
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <select id="rl-part-filter" class="input" style="height:32px;font-size:12.5px;">
              <option value="ALL" ${state.partFilter === "ALL" ? "selected" : ""}>All Parts (A-F)</option>
              ${state.parts
                .map((p) => `<option value="${escapeHtml((p.rules?.[0]?.part) || p.part)}" ${state.partFilter === (p.rules?.[0]?.part || p.part) ? "selected" : ""}>${escapeHtml(p.part)} (${(p.rules || []).length})</option>`)
                .join("")}
            </select>
            <input type="text" id="rl-search" class="input" value="${escapeHtml(state.search)}" placeholder="Search clause, rule, parameter..." style="height:32px;font-size:12.5px;min-width:220px;" />
          </div>
        </div>

        <div class="table-scroll-full">
          <table class="data-table" style="font-size:12.5px;">
            <thead>
              <tr>
                <th>Part / Clause</th>
                <th>Rule</th>
                <th>Parameter</th>
                <th>Threshold</th>
                <th>Source</th>
                <th>Severity</th>
              </tr>
            </thead>
            <tbody>
              ${
                allRules.length === 0
                  ? `<tr><td colspan="6" class="muted" style="text-align:center;padding:18px;">No rules match this filter (Part A and Part B contain no building geometry rules).</td></tr>`
                  : allRules
                      .map((r) => {
                        const tf = r.table_lookup?.table_file;
                        const isUnverified = tf && !tableVerifiedMap.get(tf);
                        return `
                          <tr>
                            <td style="white-space:nowrap;">
                              <strong>${escapeHtml(r.part)}</strong>
                              <a href="#" class="rl-open-clause" data-page="${r.page}" data-clause="${escapeHtml(r.clause)}" style="margin-left:4px;">cl. ${escapeHtml(r.clause)} (p.${r.page})</a>
                            </td>
                            <td style="font-weight:600;">${escapeHtml(r.title)}</td>
                            <td><span class="path-code">${escapeHtml(r.parameter)}</span></td>
                            <td>
                              ${formatRuleThreshold(r)}
                              ${isUnverified ? `<span class="badge badge-warn" style="font-size:10px;padding:1px 5px;margin-left:4px;">table value, unverified</span>` : ""}
                            </td>
                            <td><span class="badge ${r.data_source === "model" ? "badge-pass" : "badge-info"}">${r.data_source === "model" ? "BIM Model" : "Architect Input"}</span></td>
                            <td><span class="badge badge-neutral">${escapeHtml(r.severity)}</span></td>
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

    root.querySelector("#rl-part-filter")?.addEventListener("change", (e) => {
      state.partFilter = e.target.value;
      render(root);
    });
    root.querySelector("#rl-search")?.addEventListener("input", (e) => {
      state.search = e.target.value;
      render(root);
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
    mount(container) {
      loadAll(container);
    },
  };
}
