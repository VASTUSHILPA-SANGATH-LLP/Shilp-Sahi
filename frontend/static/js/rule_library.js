import { apiFetch, showToast } from "./api.js?v=7";
import { formatStatus, statusBadgeClass, truncateWords } from "./labels.js?v=6";

function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

const PARAMETER_OPTIONS = [
  "stair_count",
  "staircase_width_m",
  "stair_landing_width_m",
  "corridor_width_m",
  "window_count",
  "window_min_width_m",
  "door_min_width_m",
  "exit_count",
  "fire_door_count",
  "wc_count",
  "urinal_count",
  "wash_basin_count",
  "drinking_water_count",
  "expansion_joint_count",
  "lift_count",
  "service_duct_min_width_m",
  "waiting_chair_count",
  "floor_count",
  "building_height_m",
  "floor_to_floor_height_m",
  "parapet_height_m",
  "max_travel_distance_m",
  "habitable_room_area_sqm",
  "fire_water_tank_litres",
  "domestic_water_tank_litres",
  "access_road_width_m",
  "road_turning_radius_m",
  "parking_ecs_total",
  "car_parking_count",
  "two_wheeler_parking_count",
  "far_ratio",
  "plot_area_sqm",
  "dense_landscape_area_sqm",
  "percolation_pit_count",
  "fire_truck_clearance_m",
  "inter_building_distance_m",
  "buffer_setback_m",
  "front_setback_m",
];

export function createRuleLibraryView(onRulesChanged, onOpenClause) {
  const rlState = {
    packs: [],
    rules: [],
    counts: {},
    packFilter: "",
    statusFilter: "",
    search: "",
    selectedIds: new Set(),
    editingRule: null,
    showAddModal: false,
    loading: false,
  };

  async function loadAll(root) {
    rlState.loading = true;
    render(root);
    try {
      const params = new URLSearchParams();
      if (rlState.packFilter) params.set("pack_id", rlState.packFilter);
      if (rlState.statusFilter) params.set("status", rlState.statusFilter);
      if (rlState.search.trim()) params.set("q", rlState.search.trim());
      const [packsRes, rulesRes] = await Promise.all([
        apiFetch("/api/rules/packs"),
        apiFetch(`/api/rules?${params.toString()}`),
      ]);
      rlState.packs = packsRes.packs || [];
      rlState.rules = rulesRes.rules || [];
      rlState.counts = rulesRes.counts_by_status || {};
    } catch (err) {
      showToast(err.message, true);
    } finally {
      rlState.loading = false;
      render(root);
    }
  }

  async function approveRule(ruleId, root) {
    try {
      await apiFetch(`/api/rules/${encodeURIComponent(ruleId)}/approve`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({}),
      });
      showToast(`Approved ${ruleId}`);
      onRulesChanged?.();
      await loadAll(root);
    } catch (err) {
      showToast(err.message, true);
    }
  }

  async function revokeRule(ruleId, root) {
    try {
      await apiFetch(`/api/rules/${encodeURIComponent(ruleId)}/revoke`, { method: "POST" });
      showToast(`Reverted ${ruleId} to Draft`);
      onRulesChanged?.();
      await loadAll(root);
    } catch (err) {
      showToast(err.message, true);
    }
  }

  async function bulkApprove(root) {
    const ids = Array.from(rlState.selectedIds);
    if (!ids.length) return;
    try {
      const res = await apiFetch("/api/rules/bulk-approve", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ rule_ids: ids }),
      });
      rlState.selectedIds.clear();
      const msg = `Approved ${res.approved.length} rule(s)${res.skipped.length ? `, skipped ${res.skipped.length} (missing threshold)` : ""}.`;
      showToast(msg, res.approved.length === 0);
      onRulesChanged?.();
      await loadAll(root);
    } catch (err) {
      showToast(err.message, true);
    }
  }

  function formatThreshold(r) {
    if (r.threshold_min === null || r.threshold_min === undefined) {
      return `<span class="muted">Threshold pending</span>`;
    }
    if (r.operator === "between" && r.threshold_max !== null && r.threshold_max !== undefined) {
      return `${r.threshold_min} – ${r.threshold_max} ${escapeHtml(r.unit || "")}`;
    }
    return `${escapeHtml(r.operator)} ${r.threshold_min} ${escapeHtml(r.unit || "")}`;
  }

  function renderModal(root) {
    if (!rlState.showAddModal && !rlState.editingRule) return "";
    const isEdit = Boolean(rlState.editingRule);
    const r = rlState.editingRule || {
      pack_id: rlState.packFilter || "custom_firm_rules",
      rule_code: "",
      title: "",
      parameter_key: "parapet_height_m",
      operator: ">=",
      threshold_min: "",
      threshold_max: "",
      unit: "m",
      severity: "Major",
      occupancy_filter: "ALL",
      min_height_m: "",
      visual_table_required: false,
      remediation_note: "",
    };

    return `
      <div class="modal-backdrop" id="rl-modal-backdrop">
        <div class="card modal-card" role="dialog" aria-modal="true">
          <div class="pane-header">
            <h2 class="card-title">${isEdit ? `Edit Rule: ${escapeHtml(r.rule_code || r.rule_id)}` : "Add Manual Rule"}</h2>
            <button type="button" class="btn btn-sm" id="btn-close-modal">Close</button>
          </div>
          <form id="rl-rule-form" class="form-grid">
            <label class="field">
              <span class="field-label">Guideline Pack</span>
              <select id="rf-pack" class="input">
                ${rlState.packs
                  .map((p) => `<option value="${escapeHtml(p.id)}" ${r.pack_id === p.id ? "selected" : ""}>${escapeHtml(p.name)}</option>`)
                  .join("")}
              </select>
            </label>
            <label class="field">
              <span class="field-label">Rule Code</span>
              <input type="text" id="rf-code" class="input" placeholder="e.g. FIRM-001 or GJ-CGDCR-14.2" value="${escapeHtml(r.rule_code || "")}" required />
            </label>
            <label class="field field-full">
              <span class="field-label">Rule Title</span>
              <input type="text" id="rf-title" class="input" placeholder="e.g. Minimum terrace parapet height" value="${escapeHtml(r.title || "")}" required />
            </label>
            <label class="field">
              <span class="field-label">Metric Parameter</span>
              <select id="rf-param" class="input">
                ${PARAMETER_OPTIONS.map((p) => `<option value="${p}" ${r.parameter_key === p ? "selected" : ""}>${p}</option>`).join("")}
                ${!PARAMETER_OPTIONS.includes(r.parameter_key) && r.parameter_key ? `<option value="${escapeHtml(r.parameter_key)}" selected>${escapeHtml(r.parameter_key)}</option>` : ""}
              </select>
            </label>
            <label class="field">
              <span class="field-label">Operator</span>
              <select id="rf-op" class="input">
                ${[">=", ">", "<=", "<", "==", "between"].map((op) => `<option value="${op}" ${r.operator === op ? "selected" : ""}>${op}</option>`).join("")}
              </select>
            </label>
            <label class="field">
              <span class="field-label">Threshold Min (or Value)</span>
              <input type="number" step="any" id="rf-tmin" class="input" value="${r.threshold_min ?? ""}" placeholder="e.g. 1.05" />
            </label>
            <label class="field">
              <span class="field-label">Threshold Max (for between)</span>
              <input type="number" step="any" id="rf-tmax" class="input" value="${r.threshold_max ?? ""}" placeholder="Optional" />
            </label>
            <label class="field">
              <span class="field-label">Unit</span>
              <input type="text" id="rf-unit" class="input" value="${escapeHtml(r.unit || "m")}" placeholder="m / sqm / count" />
            </label>
            <label class="field">
              <span class="field-label">Severity</span>
              <select id="rf-sev" class="input">
                ${["Critical", "Major", "Minor"].map((s) => `<option value="${s}" ${r.severity === s ? "selected" : ""}>${s}</option>`).join("")}
              </select>
            </label>
            <label class="field">
              <span class="field-label">Occupancy Filter</span>
              <select id="rf-occ" class="input">
                ${["ALL", "Residential", "Mercantile", "Assembly", "Business", "Industrial"].map((o) => `<option value="${o}" ${r.occupancy_filter === o ? "selected" : ""}>${o}</option>`).join("")}
              </select>
            </label>
            <label class="field">
              <span class="field-label">Min Height Applicability (m)</span>
              <input type="number" step="any" id="rf-minh" class="input" value="${r.min_height_m ?? ""}" placeholder="Optional e.g. 15.0" />
            </label>
            <label class="field field-full">
              <span class="field-label">Remediation Note</span>
              <textarea id="rf-rem" class="input" style="height:66px;padding:8px 12px;" placeholder="Actionable instruction when rule fails...">${escapeHtml(r.remediation_note || "")}</textarea>
            </label>
            <div class="form-actions field-full" style="margin-top:4px;">
              <button type="submit" class="btn btn-primary">${isEdit ? "Save Changes (as Draft)" : "Create Draft Rule"}</button>
              <button type="button" class="btn" id="btn-cancel-modal">Cancel</button>
            </div>
          </form>
        </div>
      </div>
    `;
  }

  function render(root) {
    const prevWinY = window.scrollY;
    const mainEl = document.querySelector(".app-main");
    const prevMainScroll = mainEl?.scrollTop || 0;
    const prevTblScroll = root.querySelector(".table-scroll-full")?.scrollTop || 0;
    const approvedTotal = rlState.counts.APPROVED || 0;
    const draftTotal = rlState.counts.DRAFT || 0;

    root.innerHTML = `
      <div class="card compact-banner">
        <div class="ingest-row">
          <div class="quick-jumps" style="margin-top:0;flex-wrap:wrap;">
            <button type="button" class="chip-btn ${rlState.packFilter === "" ? "is-active-chip" : ""}" data-pack-tab="">
              All Packs (${approvedTotal + draftTotal})
            </button>
            ${rlState.packs
              .map(
                (p) => `
                  <button type="button" class="chip-btn ${rlState.packFilter === p.id ? "is-active-chip" : ""}" data-pack-tab="${escapeHtml(p.id)}">
                    ${escapeHtml(p.name)} (${p.approved_rules}/${p.total_rules})
                  </button>`
              )
              .join("")}
          </div>
          <button type="button" class="btn btn-primary btn-sm" id="btn-add-manual-rule">+ Add Manual Rule</button>
        </div>
      </div>

      <div class="card search-bar-card">
        <div class="search-form">
          <input type="text" id="rl-search" class="input flex-1" placeholder="Search rules by code, title, parameter, or remediation..." value="${escapeHtml(rlState.search)}" />
          <select id="rl-status" class="input">
            <option value="" ${rlState.statusFilter === "" ? "selected" : ""}>All Statuses</option>
            <option value="APPROVED" ${rlState.statusFilter === "APPROVED" ? "selected" : ""}>Approved (${approvedTotal})</option>
            <option value="DRAFT" ${rlState.statusFilter === "DRAFT" ? "selected" : ""}>Draft (${draftTotal})</option>
          </select>
          <button type="button" class="btn" id="btn-bulk-approve" ${rlState.selectedIds.size === 0 ? "disabled" : ""}>
            Approve Selected (${rlState.selectedIds.size})
          </button>
        </div>
      </div>

      <div class="card" style="padding:0;overflow:hidden;">
        <div class="table-scroll-full">
          <table class="data-table">
            <thead>
              <tr>
                <th style="width:36px"><input type="checkbox" id="rl-select-all" aria-label="Select all draft rules" /></th>
                <th style="width:140px">Code &amp; Pack</th>
                <th>Rule &amp; Remediation</th>
                <th style="width:165px">Parameter</th>
                <th style="width:140px">Threshold</th>
                <th style="width:95px">Status</th>
                <th style="width:185px">Actions</th>
              </tr>
            </thead>
            <tbody>
              ${
                rlState.loading
                  ? `<tr><td colspan="7" class="empty-state">Loading rules...</td></tr>`
                  : rlState.rules.length === 0
                  ? `<tr><td colspan="7" class="empty-state">No rules match the current filter.</td></tr>`
                  : rlState.rules
                      .map((r) => {
                        const checked = rlState.selectedIds.has(r.rule_id) ? "checked" : "";
                        const isApproved = r.status === "APPROVED";
                        const canApprove = r.threshold_min !== null && r.threshold_min !== undefined;
                        return `
                          <tr>
                            <td><input type="checkbox" class="rl-row-chk" data-rule-chk="${escapeHtml(r.rule_id)}" ${checked} /></td>
                            <td>
                              <div style="font-weight:600;">${escapeHtml(r.rule_code || r.rule_id)}</div>
                              <div class="muted" style="font-size:11.5px;">${escapeHtml(r.pack_name || r.pack_id)}</div>
                            </td>
                            <td>
                              <div style="font-weight:500;">${escapeHtml(r.title)}</div>
                              <div class="muted" style="font-size:12px;margin-top:2px;">${escapeHtml(truncateWords(r.remediation_note || r.notes || "", 120))}</div>
                            </td>
                            <td>
                              <code>${escapeHtml(r.parameter_key || r.parameter)}</code>
                              <div class="muted" style="font-size:11px;">${escapeHtml(r.severity)} &middot; ${escapeHtml(r.occupancy_filter || "ALL")}</div>
                            </td>
                            <td>${formatThreshold(r)}</td>
                            <td><span class="badge ${statusBadgeClass(r.status)}">${escapeHtml(formatStatus(r.status))}</span></td>
                            <td>
                              <div class="page-nav" style="flex-wrap:wrap;">
                                <button type="button" class="btn btn-sm" data-edit-rule="${escapeHtml(r.rule_id)}">Edit</button>
                                ${
                                  isApproved
                                    ? `<button type="button" class="btn btn-sm" data-revoke-rule="${escapeHtml(r.rule_id)}">Revoke</button>`
                                    : `<button type="button" class="btn btn-primary btn-sm" data-approve-rule="${escapeHtml(r.rule_id)}" ${canApprove ? "" : "disabled title='Enter threshold first'"}>Approve</button>`
                                }
                                ${
                                  r.source_page
                                    ? `<button type="button" class="chip-btn" data-open-source-page="${r.source_page}">p.${r.source_page}</button>`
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

      ${renderModal(root)}
    `;

    bindEvents(root);
  }

  function bindEvents(root) {
    root.querySelectorAll("[data-pack-tab]").forEach((btn) => {
      btn.addEventListener("click", () => {
        rlState.packFilter = btn.dataset.packTab;
        loadAll(root);
      });
    });

    root.querySelector("#rl-search")?.addEventListener("input", (e) => {
      rlState.search = e.target.value;
      loadAll(root);
    });
    root.querySelector("#rl-status")?.addEventListener("change", (e) => {
      rlState.statusFilter = e.target.value;
      loadAll(root);
    });

    root.querySelector("#rl-select-all")?.addEventListener("change", (e) => {
      if (e.target.checked) {
        rlState.rules.filter((r) => r.status === "DRAFT").forEach((r) => rlState.selectedIds.add(r.rule_id));
      } else {
        rlState.selectedIds.clear();
      }
      render(root);
    });

    root.querySelectorAll("[data-rule-chk]").forEach((chk) => {
      chk.addEventListener("change", () => {
        const id = chk.dataset.ruleChk;
        if (chk.checked) rlState.selectedIds.add(id);
        else rlState.selectedIds.delete(id);
        render(root);
      });
    });

    root.querySelector("#btn-bulk-approve")?.addEventListener("click", () => bulkApprove(root));

    root.querySelector("#btn-add-manual-rule")?.addEventListener("click", () => {
      rlState.editingRule = null;
      rlState.showAddModal = true;
      render(root);
    });

    root.querySelectorAll("[data-edit-rule]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const found = rlState.rules.find((r) => r.rule_id === btn.dataset.editRule);
        if (found) {
          rlState.editingRule = found;
          rlState.showAddModal = false;
          render(root);
        }
      });
    });

    root.querySelectorAll("[data-approve-rule]").forEach((btn) => {
      btn.addEventListener("click", () => approveRule(btn.dataset.approveRule, root));
    });

    root.querySelectorAll("[data-revoke-rule]").forEach((btn) => {
      btn.addEventListener("click", () => revokeRule(btn.dataset.revokeRule, root));
    });

    root.querySelectorAll("[data-open-source-page]").forEach((btn) => {
      btn.addEventListener("click", () => onOpenClause?.(Number(btn.dataset.openSourcePage), null));
    });

    const closeModal = () => {
      rlState.showAddModal = false;
      rlState.editingRule = null;
      render(root);
    };
    root.querySelector("#btn-close-modal")?.addEventListener("click", closeModal);
    root.querySelector("#btn-cancel-modal")?.addEventListener("click", closeModal);

    root.querySelector("#rl-rule-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const tMinRaw = root.querySelector("#rf-tmin").value;
      const tMaxRaw = root.querySelector("#rf-tmax").value;
      const minHRaw = root.querySelector("#rf-minh").value;
      const payload = {
        pack_id: root.querySelector("#rf-pack").value,
        rule_code: root.querySelector("#rf-code").value.trim(),
        title: root.querySelector("#rf-title").value.trim(),
        parameter_key: root.querySelector("#rf-param").value,
        operator: root.querySelector("#rf-op").value,
        threshold_min: tMinRaw === "" ? null : Number(tMinRaw),
        threshold_max: tMaxRaw === "" ? null : Number(tMaxRaw),
        unit: root.querySelector("#rf-unit").value.trim(),
        severity: root.querySelector("#rf-sev").value,
        occupancy_filter: root.querySelector("#rf-occ").value,
        min_height_m: minHRaw === "" ? null : Number(minHRaw),
        remediation_note: root.querySelector("#rf-rem").value.trim(),
      };

      try {
        if (rlState.editingRule) {
          await apiFetch(`/api/rules/${encodeURIComponent(rlState.editingRule.rule_id)}`, {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload),
          });
          showToast("Rule updated as Draft for review.");
        } else {
          await apiFetch("/api/rules", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload),
          });
          showToast("Manual rule created as Draft.");
        }
        rlState.showAddModal = false;
        rlState.editingRule = null;
        onRulesChanged?.();
        await loadAll(root);
      } catch (err) {
        showToast(err.message, true);
      }
    });

    const tblEl = root.querySelector(".table-scroll-full");
    if (tblEl && prevTblScroll > 0) tblEl.scrollTop = prevTblScroll;
    if (mainEl && prevMainScroll > 0) mainEl.scrollTop = prevMainScroll;
    if (prevWinY > 0) window.scrollTo(0, prevWinY);
  }

  return {
    mount(root) {
      loadAll(root);
    },
  };
}
