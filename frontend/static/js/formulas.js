import { apiFetch, showToast } from "./api.js?v=7";

function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

export function createFormulasView() {
  const fState = {
    loaded: false,
    loading: false,
    payload: null,
    latestParams: null,
    latestRunLabel: "",
    query: "",
    section: "BIM",
    onlyAuto: true,
    partFilter: "ALL",
  };

  async function load(root) {
    if (fState.loading) return;
    fState.loading = true;
    render(root);
    try {
      const [formulasData, runsData] = await Promise.all([
        apiFetch("/api/rules/formulas"),
        apiFetch("/api/checks/runs").catch(() => ({ runs: [] })),
      ]);
      fState.payload = formulasData;
      const latest = (runsData.runs || [])[0];
      if (latest?.run_id) {
        try {
          const detail = await apiFetch(`/api/checks/runs/${encodeURIComponent(latest.run_id)}`);
          fState.latestParams = detail.extracted_params || detail.parameters || null;
          fState.latestRunLabel = `${latest.project_name} (${latest.drawing_no || latest.run_id})`;
        } catch (_) {
          fState.latestParams = null;
        }
      }
      fState.loaded = true;
    } catch (err) {
      showToast(err.message || "Failed to load formulas.", true);
    } finally {
      fState.loading = false;
      render(root);
    }
  }

  function render(root) {
    if (fState.loading && !fState.payload) {
      root.innerHTML = `<div class="card"><div class="empty-state">Loading calculation formulas...</div></div>`;
      return;
    }

    const p = fState.payload || { bim_formulas: [], rule_groups: [], total_auto_formulas: 0, total_rules: 0 };
    const q = fState.query.trim().toLowerCase();

    const bimFiltered = (p.bim_formulas || []).filter((item) => {
      if (fState.onlyAuto && !item.auto_extracted) return false;
      if (!q) return true;
      return `${item.key} ${item.label} ${item.formula} ${item.architect_explanation} ${item.elements}`.toLowerCase().includes(q);
    });

    const groupsFiltered = (p.rule_groups || [])
      .filter((g) => fState.partFilter === "ALL" || g.part === fState.partFilter)
      .map((g) => ({
        ...g,
        rules: (g.rules || []).filter((r) => {
          if (!q) return true;
          return `${r.clause} ${r.title} ${r.parameter} ${r.formula} ${r.architect_explanation}`.toLowerCase().includes(q);
        }),
      }))
      .filter((g) => g.rules.length > 0 || !q);

    root.innerHTML = `
      <div class="card compact-banner col gap-2">
        <div class="row between wrap gap-2">
          <div class="seg" role="tablist" aria-label="Formula section">
            <button type="button" role="tab" aria-selected="${fState.section === "BIM"}" class="seg-btn ${fState.section === "BIM" ? "is-active" : ""}" id="fm-tab-bim">BIM formulas (${p.total_auto_formulas})</button>
            <button type="button" role="tab" aria-selected="${fState.section === "RULES"}" class="seg-btn ${fState.section === "RULES" ? "is-active" : ""}" id="fm-tab-rules">NBC rules (${p.total_rules})</button>
          </div>
          ${
            fState.latestRunLabel
              ? `<span class="badge badge-info truncate" title="${escapeHtml(fState.latestRunLabel)}">Run: ${escapeHtml(fState.latestRunLabel)}</span>`
              : `<span class="t-xs muted">Run a check to see live values</span>`
          }
        </div>
        <div class="row wrap gap-2">
          <input type="text" id="fm-search" class="input grow" placeholder="Search formula, parameter, clause..." aria-label="Search formulas" value="${escapeHtml(fState.query)}" />
          ${
            fState.section === "BIM"
              ? `<label class="toggle-chip">
                  <input type="checkbox" id="fm-only-auto" ${fState.onlyAuto ? "checked" : ""} />
                  <span>Auto-extracted only</span>
                </label>`
              : `<select id="fm-part-filter" class="input select-part" aria-label="Filter by NBC Part">
                  <option value="ALL" ${fState.partFilter === "ALL" ? "selected" : ""}>All parts</option>
                  ${(p.rule_groups || []).map((g) => `<option value="${escapeHtml(g.part)}" ${fState.partFilter === g.part ? "selected" : ""}>${escapeHtml(g.part)} (${g.rule_count})</option>`).join("")}
                </select>`
          }
        </div>
      </div>

      ${
        fState.section === "BIM"
          ? `<div class="card">
              <h2 class="section-title">How Archicad values are calculated (${bimFiltered.length})</h2>
              ${
                bimFiltered.length === 0
                  ? `<div class="empty-state">No formulas match your search.</div>`
                  : `<div class="col gap-1 mt-1">
                      ${bimFiltered
                        .map((item) => {
                          const live = fState.latestParams?.[item.key];
                          const liveVal =
                            live && live.value !== null && live.value !== undefined
                              ? `${live.value} ${live.unit || item.unit || ""}`.trim()
                              : "—";
                          return `
                            <div class="list-card col gap-1">
                              <div class="row between wrap gap-1">
                                <span class="b t-sm">${escapeHtml(item.label)}</span>
                                <span class="badge ${liveVal !== "—" ? "badge-pass" : "badge-neutral"}" title="${escapeHtml(live?.location_label || "")}">${escapeHtml(liveVal)}</span>
                              </div>
                              <div class="t-xs muted"><span class="mono">${escapeHtml(item.key)}</span> · ${escapeHtml(item.elements)}</div>
                              <div class="mono-block">${escapeHtml(item.formula)}</div>
                              <div class="t-xs">${escapeHtml(item.architect_explanation)}</div>
                            </div>
                          `;
                        })
                        .join("")}
                    </div>`
              }
            </div>`
          : groupsFiltered
              .map(
                (g) => `
                <div class="card">
                  <h2 class="section-title">${escapeHtml(g.part)} (${g.rules.length})</h2>
                  ${
                    g.rules.length === 0
                      ? `<div class="empty-state">${escapeHtml(g.note || "No rules in this part.")}</div>`
                      : `<div class="col gap-1 mt-1">
                          ${g.rules
                            .map(
                              (r) => `
                              <div class="list-card col gap-1">
                                <div class="row between wrap gap-1">
                                  <span class="b t-sm">${escapeHtml(r.title)}</span>
                                  <span class="badge badge-neutral nowrap">${escapeHtml(r.clause || "—")}${r.page ? ` (p.${r.page})` : ""}</span>
                                </div>
                                <div class="mono-block">${escapeHtml(r.formula)}</div>
                                <div class="t-xs muted">${escapeHtml(r.architect_explanation)}</div>
                              </div>
                            `
                            )
                            .join("")}
                        </div>`
                  }
                </div>
              `
              )
              .join("")
      }
    `;

    root.querySelector("#fm-tab-bim")?.addEventListener("click", () => {
      fState.section = "BIM";
      render(root);
    });
    root.querySelector("#fm-tab-rules")?.addEventListener("click", () => {
      fState.section = "RULES";
      render(root);
    });
    root.querySelector("#fm-search")?.addEventListener("input", (e) => {
      const pos = e.target.selectionStart;
      fState.query = e.target.value;
      render(root);
      const inp = root.querySelector("#fm-search");
      if (inp) {
        inp.focus();
        inp.setSelectionRange(pos, pos);
      }
    });
    root.querySelector("#fm-only-auto")?.addEventListener("change", (e) => {
      fState.onlyAuto = e.target.checked;
      render(root);
    });
    root.querySelector("#fm-part-filter")?.addEventListener("change", (e) => {
      fState.partFilter = e.target.value;
      render(root);
    });
  }

  return {
    mount(root) {
      if (!fState.loaded) load(root);
      else render(root);
    },
  };
}
