import { apiFetch, showToast } from "./api.js?v=7";

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

const SHEET_TYPES = [
  { value: "architectural_bim", label: "Architectural Building BIM Model" },
  { value: "site_and_building_bim", label: "Architectural + Site BIM Model" },
  { value: "floor_plan", label: "Floor Plan" },
  { value: "section_elevation", label: "Section / Elevation" },
  { value: "site_plan", label: "Site Plan" },
  { value: "door_window_schedule", label: "Door / Window Schedule" },
];

const OCCUPANCY_GROUPS = [
  { value: "Residential", label: "Residential (Group A)" },
  { value: "Educational", label: "Educational (Group B)" },
  { value: "Institutional", label: "Institutional (Group C)" },
  { value: "Assembly", label: "Assembly (Group D)" },
  { value: "Business", label: "Business (Group E)" },
  { value: "Mercantile", label: "Mercantile (Group F)" },
  { value: "Industrial", label: "Industrial (Group G)" },
  { value: "Storage", label: "Storage (Group H)" },
];

const ESSENTIAL_MANUAL_KEYS = new Set([
  "male_population",
  "female_population",
]);

export function createNewCheckView(onRunComplete, onOpenRules) {
  let root = null;
  let step = 1;
  let packs = [];
  let selectedPacks = [];
  let loading = false;
  let running = false;
  let projectNameInput = "";
  let parsed = null;
  let groupedInputs = [];
  let editableParams = [];
  const expandedParams = new Set();
  const addedManualKeys = new Set();
  let showManualPicker = false;
  let manualSearchQuery = "";
  let selectedAcGuids = new Set();

  async function loadPacks() {
    try {
      const res = await apiFetch("/api/rules/packs");
      packs = Array.isArray(res) ? res : res?.packs || [];
      if (!selectedPacks.length && packs.length) {
        const defaults = packs.filter((p) => p.is_default).map((p) => p.id);
        selectedPacks = defaults.length ? defaults : [packs[0].id];
      }
    } catch (err) {
      showToast(`Failed to load rule packs: ${err.message}`, true);
    }
  }

  function normalizeParameters(data) {
    const src = data?.master_parameters || data?.parameters || {};
    const entries = Array.isArray(src)
      ? src.map((item) => [item.name || item.key, item])
      : Object.entries(src);

    return entries.map(([name, entry]) => {
      const isObj = entry !== null && typeof entry === "object" && !Array.isArray(entry);
      const rawVal = isObj ? entry.value : entry;
      return {
        name,
        label: (isObj && entry.label) || name,
        category: (isObj && entry.category) || "General",
        extraction_mode: (isObj && entry.extraction_mode) || "",
        value: rawVal === null || rawVal === undefined ? "" : String(rawVal),
        unit: (isObj && entry.unit) || "",
        source: (isObj && entry.source) || "Archicad Live BIM",
        sheet_name: (isObj && entry.sheet_name) || "Archicad Live Model",
        page_number: (isObj && entry.page_number) || 1,
        bbox: isObj && "bbox" in entry ? entry.bbox : null,
        element_box: isObj && "element_box" in entry ? entry.element_box : null,
        items: isObj && Array.isArray(entry.items) ? entry.items : (isObj && Array.isArray(entry.element_box?.candidates) ? entry.element_box.candidates : []),
        location_label: (isObj && entry.location_label) || "",
        how_found: (isObj && entry.how_found) || "",
      };
    });
  }

  async function extractFromArchicad() {
    if (loading) return;
    const nameEl = root?.querySelector("#nc-project-name");
    if (nameEl) projectNameInput = nameEl.value.trim();

    const checkedPacks = Array.from(root?.querySelectorAll(".nc-pack-chk:checked") || []).map(
      (el) => el.value
    );
    if (checkedPacks.length) selectedPacks = checkedPacks;

    loading = true;
    render();
    try {
      const data = await apiFetch("/api/checks/extract-bim", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          project_name: projectNameInput || null,
          selected_packs: selectedPacks,
        }),
      });
      parsed = data;
      if (Array.isArray(data.selected_packs) && data.selected_packs.length) {
        selectedPacks = data.selected_packs;
      }
      editableParams = normalizeParameters(data);
      groupedInputs = Array.isArray(data.grouped_inputs) ? data.grouped_inputs : [];
      addedManualKeys.clear();
      showManualPicker = false;
      manualSearchQuery = "";
      step = 2;
      showToast("BIM parameters extracted from live Archicad model.", false);
    } catch (err) {
      showToast(err.message || "Failed to connect to live Archicad model.", true);
    } finally {
      loading = false;
      render();
    }
  }

  function collectParamsPayload() {
    const out = {};
    const rows = root?.querySelectorAll(".nc-param-row") || [];
    const domVals = {};
    rows.forEach((row) => {
      const key = row.getAttribute("data-param");
      const valInput = row.querySelector(".nc-param-val");
      if (key && valInput) domVals[key] = valInput.value.trim();
    });

    editableParams.forEach((meta) => {
      const key = meta.name;
      const raw = key in domVals ? domVals[key] : String(meta.value ?? "").trim();
      meta.value = raw;

      let parsedVal = null;
      if (raw !== "") {
        const num = Number(raw);
        parsedVal = Number.isFinite(num) && /^-?\d+(\.\d+)?$/.test(raw) ? num : raw;
      }

      const isManualEdit = raw !== "" && meta.source === "Not in BIM";
      out[key] = {
        value: parsedVal,
        unit: meta.unit || "",
        label: meta.label || key,
        category: meta.category || "General",
        extraction_mode: meta.extraction_mode || "",
        source: isManualEdit ? "Manual Entry" : meta.source || "Archicad Live BIM",
        sheet_name: meta.sheet_name || "Archicad Live Model",
        page_number: meta.page_number || 1,
        bbox: meta.bbox ?? null,
        element_box: meta.element_box ?? null,
        items: Array.isArray(meta.items) ? meta.items : [],
        location_label: meta.location_label || (isManualEdit ? "Architect Input" : ""),
        how_found: meta.how_found || (isManualEdit ? "Entered by architect in Step 2" : ""),
      };
    });
    return out;
  }

  async function runComplianceCheck() {
    if (running || !parsed) return;
    const project_name =
      root?.querySelector("#nc-meta-project")?.value.trim() || "Archicad BIM Project";
    const drawing_no = root?.querySelector("#nc-meta-drawing")?.value.trim() || "BIM-MODEL";
    const sheet_title =
      root?.querySelector("#nc-meta-title")?.value.trim() || "Archicad Live BIM";
    const sheet_type = root?.querySelector("#nc-meta-sheet-type")?.value || "architectural_bim";
    const occupancy_group = root?.querySelector("#nc-meta-occupancy")?.value || "Residential";

    const checkedPacks = Array.from(root?.querySelectorAll(".nc-pack-chk:checked") || []).map(
      (el) => el.value
    );
    const packsToRun = checkedPacks.length ? checkedPacks : selectedPacks;
    if (!packsToRun.length) {
      showToast("Select at least one guideline pack.", true);
      return;
    }

    const parameters = collectParamsPayload();
    running = true;
    render();
    try {
      const res = await apiFetch("/api/checks/run", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          staging_id: parsed.staging_id,
          project_name,
          drawing_no,
          sheet_title,
          sheet_type,
          occupancy_group,
          selected_packs: packsToRun,
          male_population: parameters.male_population?.value ?? null,
          female_population: parameters.female_population?.value ?? null,
          parameters,
        }),
      });
      showToast("Compliance check completed.", false);
      if (typeof onRunComplete === "function") {
        onRunComplete(res.run_id);
      }
    } catch (err) {
      showToast(err.message || "Compliance check failed.", true);
    } finally {
      running = false;
      render();
    }
  }

  function renderPackCheckboxes() {
    if (!packs.length) {
      return `
        <div class="muted" style="font-size:13px;">
          No guideline packs found.
          <button type="button" class="btn btn-sm" id="nc-open-rules" style="margin-left:8px;">
            Open Rule Books
          </button>
        </div>
      `;
    }
    return `
      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:10px;">
        ${packs
          .map((p) => {
            const checked = selectedPacks.includes(p.id) ? "checked" : "";
            const approvedCount = p.approved_rules ?? p.rule_count ?? "";
            return `
              <label class="pack-option">
                <input type="checkbox" class="nc-pack-chk" value="${escapeHtml(p.id)}" ${checked} />
                <div>
                  <div style="font-weight:600;font-size:13px;">${escapeHtml(p.name || p.id)}</div>
                  ${
                    approvedCount !== ""
                      ? `<div class="muted" style="font-size:12px;">${escapeHtml(approvedCount)} active rules</div>`
                      : ""
                  }
                </div>
              </label>
            `;
          })
          .join("")}
      </div>
    `;
  }

  function renderStep1() {
    return `
      <div class="card card-highlight" style="max-width:820px;margin:0 auto;">
        <div style="margin-bottom:18px;">
          <h2 class="card-title" style="font-size:18px;">New Compliance Check (Live Archicad BIM)</h2>
          <p class="card-desc">
            Extract geometry, stories, openings, exits, and plumbing fixtures directly from your open Archicad model and evaluate against active rule books.
          </p>
        </div>

        <div style="display:flex;flex-direction:column;gap:18px;">
          <div>
            <label for="nc-project-name" class="field-label" style="display:block;margin-bottom:6px;">
              Project Name (optional)
            </label>
            <input
              id="nc-project-name"
              type="text"
              class="input"
              placeholder="e.g. Guest House"
              value="${escapeHtml(projectNameInput)}"
              style="width:100%;"
            />
          </div>

          <div>
            <label class="field-label" style="display:block;margin-bottom:8px;">
              Guideline Rule Books
            </label>
            ${renderPackCheckboxes()}
          </div>

          <div class="dropzone" style="font-size:13px;">
            <strong>Prerequisite:</strong> Keep your <code>.pla</code> or <code>.pln</code> project open in Archicad before extracting.
          </div>

          <div style="display:flex;gap:12px;align-items:center;">
            <button type="button" id="nc-extract-bim" class="btn btn-primary" ${loading ? "disabled" : ""}>
              ${loading ? "Connecting to Archicad..." : "Extract from Live Archicad Model"}
            </button>
          </div>
        </div>
      </div>
    `;
  }

  function renderBimSummary(summary) {
    const s = summary || {};
    const items = [
      { label: "Stories", value: s.story_count ?? 0 },
      { label: "Zones", value: s.zone_count ?? 0 },
      { label: "Stairs", value: s.stair_count ?? 0 },
      { label: "Doors", value: s.total_door_count ?? 0 },
      { label: "Windows", value: s.total_window_count ?? 0 },
      { label: "WCs", value: s.wc_count ?? 0 },
      { label: "Urinals", value: s.urinal_count ?? 0 },
      { label: "Wash Basins", value: s.wash_basin_count ?? 0 },
      { label: "Smallest Habitable Room", value: s.habitable_room_name || "N/A" },
    ];
    return `
      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:10px;">
        ${items
          .map(
            (item) => `
          <div class="card" style="padding:10px 12px;margin:0;">
            <div class="field-label">${escapeHtml(item.label)}</div>
            <div style="font-size:16px;font-weight:700;margin-top:4px;">${escapeHtml(item.value)}</div>
          </div>
        `
          )
          .join("")}
      </div>
    `;
  }

  function renderParamTableRows(list) {
    return list
      .map((param) => {
        const hasVal = param.value !== "";
        const badgeCls = hasVal && param.source !== "Not in BIM" ? "badge-pass" : "badge-neutral";
        const items = Array.isArray(param.items) ? param.items : [];
        const isOpen = expandedParams.has(param.name);
        const toggleBtn = items.length
          ? `<button type="button" class="chip-btn nc-toggle-items" data-param="${escapeHtml(param.name)}" style="margin-top:4px;font-size:11px;">${isOpen ? "Hide" : "Inspect"} ${items.length} element${items.length === 1 ? "" : "s"} ${isOpen ? "▴" : "▾"}</button>`
          : "";
        const subTable =
          isOpen && items.length
            ? `<tr class="nc-items-row" style="background:#f8fafc;">
                <td colspan="5" style="padding:10px 14px;">
                  <div class="nc-items-scroll" data-scroll-param="${escapeHtml(param.name)}" style="max-height:240px;overflow-y:auto;border:1px solid var(--border);border-radius:6px;background:#fff;">
                    <table class="data-table" style="margin:0;font-size:12px;">
                      <thead>
                        <tr>
                          <th>Element ID</th>
                          <th>Story</th>
                          <th>Measured</th>
                          <th>Detail</th>
                          <th style="width:90px;">Action</th>
                        </tr>
                      </thead>
                      <tbody>
                        ${items
                          .map((it) => {
                            const valStr = it.val !== null && it.val !== undefined ? `${it.val} ${it.unit || param.unit || ""}`.trim() : "—";
                            const hasTarget = Boolean(it.guid || it.eid);
                            return `<tr>
                              <td style="font-weight:600;">${escapeHtml(it.eid || "—")} ${it.origin === "text" ? `<span class="badge badge-warn" style="font-size:10px;padding:1px 5px;margin-left:4px;">2D Text</span>` : ""}</td>
                              <td>${escapeHtml(it.story || "—")}</td>
                              <td style="font-weight:600;">${escapeHtml(valStr)}</td>
                              <td class="muted">${escapeHtml(it.detail || "—")}</td>
                              <td>${
                                hasTarget && it.guid
                                  ? (() => {
                                      const rowSel = selectedAcGuids.has(it.guid);
                                      return `<button type="button" class="btn btn-sm ${rowSel ? "btn-primary" : ""} nc-select-el" data-selected="${rowSel ? "1" : "0"}" data-guid="${escapeHtml(it.guid)}" data-eid="${escapeHtml(it.eid || "")}" style="padding:2px 8px;font-size:11px;">${rowSel ? "Deselect" : "Select"}</button>`;
                                    })()
                                  : `<span class="muted" style="font-size:11px;">—</span>`
                              }</td>
                            </tr>`;
                          })
                          .join("")}
                      </tbody>
                    </table>
                  </div>
                </td>
              </tr>`
            : "";
        const canRemove = addedManualKeys.has(param.name);
        const nameColor =
          !hasVal || param.source === "Not in BIM"
            ? "#991b1b"
            : param.extraction_mode === "text"
            ? "#b48200"
            : "#166534";
        return `
          <tr class="nc-param-row" data-param="${escapeHtml(param.name)}">
            <td>
              <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
                <span style="font-weight:700;color:${nameColor};">${escapeHtml(param.label)}</span>
                ${canRemove ? `<button type="button" class="chip-btn nc-remove-manual" data-param="${escapeHtml(param.name)}" style="font-size:10.5px;padding:1px 6px;">Remove</button>` : ""}
              </div>
              <div class="path-code">${escapeHtml(param.name)}</div>
              ${toggleBtn}
            </td>
            <td>
              <input
                type="text"
                class="input nc-param-val"
                value="${escapeHtml(param.value)}"
                placeholder="not set"
                style="width:110px;"
              />
            </td>
            <td class="muted">${escapeHtml(param.unit)}</td>
            <td style="font-size:12px;color:var(--ink-muted);">${escapeHtml(param.how_found || "—")}</td>
            <td style="font-size:12px;">${escapeHtml(param.location_label || "—")}</td>
          </tr>
          ${subTable}
        `;
      })
      .join("");
  }

  function renderManualPickerItems(hiddenPool) {
    const q = manualSearchQuery.trim().toLowerCase();
    const matches = hiddenPool.filter((item) => {
      if (!q) return true;
      return (
        item.label.toLowerCase().includes(q) ||
        item.name.toLowerCase().includes(q) ||
        (item.category || "").toLowerCase().includes(q)
      );
    });
    if (!matches.length) {
      return `<div class="muted" style="padding:10px;font-size:12px;">No matching parameters found.</div>`;
    }
    return matches
      .map(
        (item) => `
          <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;padding:7px 10px;border-bottom:1px solid var(--border);">
            <div>
              <div style="font-size:12.5px;font-weight:600;">${escapeHtml(item.label)} <span class="muted" style="font-weight:400;">(${escapeHtml(item.unit || "value")})</span></div>
              <div class="muted" style="font-size:11px;">${escapeHtml(item.category || "General")} &middot; <span class="path-code">${escapeHtml(item.name)}</span></div>
            </div>
            <button type="button" class="btn btn-sm nc-add-manual-item" data-param="${escapeHtml(item.name)}" style="padding:2px 10px;font-size:11.5px;">+ Add</button>
          </div>
        `
      )
      .join("");
  }

  function renderStep2() {
    const p = parsed || {};
    const suggestedOcc = p.suggested_occupancy || "Residential";
    const bimExtracted = editableParams.filter(
      (item) => item.source !== "Not in BIM" && item.value !== ""
    );
    const allManualPool = editableParams.filter(
      (item) => item.source === "Not in BIM" || item.value === ""
    );
    const groupedKeySet = new Set(["male_population", "female_population"]);
    groupedInputs.forEach((g) => (g.fields || []).forEach((f) => groupedKeySet.add(f.parameter)));
    const visibleManualInputs = allManualPool.filter(
      (item) => groupedKeySet.has(item.name) || addedManualKeys.has(item.name) || item.value !== ""
    );
    const hiddenManualPool = allManualPool.filter(
      (item) => !groupedKeySet.has(item.name) && !addedManualKeys.has(item.name) && item.value === ""
    );

    const renderGroupedInputsHtml = () => {
      const paramMap = new Map(editableParams.map((it) => [it.name, it]));
      const popKeys = ["male_population", "female_population"].filter((k) => paramMap.has(k));
      const sections = [];
      if (popKeys.length) {
        sections.push({
          group: "Occupant Load & Population (used for Exit Capacity, Sanitary & Water Demand)",
          fields: popKeys.map((k) => ({ parameter: k, label: paramMap.get(k).label, unit: paramMap.get(k).unit, clauses: ["Part F Table 2 / Table 3", "Part E Sec 2 Table 1-15"] })),
        });
      }
      groupedInputs.forEach((g) => {
        const unextracted = (g.fields || []).filter((f) => {
          const pm = paramMap.get(f.parameter);
          return !pm || pm.source === "Not in BIM" || pm.value === "";
        });
        if (unextracted.length) {
          sections.push({ group: g.group, fields: unextracted });
        }
      });
      const extraManual = visibleManualInputs.filter((it) => !groupedKeySet.has(it.name));
      if (extraManual.length) {
        sections.push({
          group: "Additional Manual Parameters",
          fields: extraManual.map((it) => ({ parameter: it.name, label: it.label, unit: it.unit, clauses: [] })),
        });
      }
      if (!sections.length) {
        return `<div class="muted" style="font-size:13px;">All applicable parameters were extracted from the BIM model.</div>`;
      }
      return sections
        .map((sec) => {
          const rows = sec.fields
            .map((f) => {
              const pm = paramMap.get(f.parameter) || { name: f.parameter, label: f.label, value: "", unit: f.unit || "", source: "Not in BIM" };
              const clauseStr = (f.clauses || []).join(" · ");
              const canRemove = addedManualKeys.has(pm.name);
              return `
                <tr class="nc-param-row" data-param="${escapeHtml(pm.name)}">
                  <td>
                    <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
                      <span style="font-weight:700;color:${pm.value !== "" ? "#166534" : "#991b1b"};">${escapeHtml(pm.label || f.label)}</span>
                      ${canRemove ? `<button type="button" class="chip-btn nc-remove-manual" data-param="${escapeHtml(pm.name)}" style="font-size:10.5px;padding:1px 6px;">Remove</button>` : ""}
                    </div>
                    <div class="path-code">${escapeHtml(pm.name)}</div>
                  </td>
                  <td>
                    <input type="text" class="input nc-param-val" value="${escapeHtml(pm.value)}" placeholder="not provided" style="width:120px;" />
                  </td>
                  <td class="muted">${escapeHtml(pm.unit || f.unit || "")}</td>
                  <td style="font-size:12px;color:var(--ink-muted);">${escapeHtml(clauseStr || pm.how_found || "—")}</td>
                </tr>
              `;
            })
            .join("");
          return `
            <div style="margin-bottom:14px;">
              <div style="font-weight:700;font-size:13px;padding:6px 10px;background:#f1f5f9;border-radius:6px 6px 0 0;border:1px solid var(--border);border-bottom:0;">
                ${escapeHtml(sec.group)}
              </div>
              <div class="table-scroll-full">
                <table class="data-table" style="margin:0;">
                  <thead>
                    <tr>
                      <th>Parameter</th>
                      <th>Value</th>
                      <th>Unit</th>
                      <th>Required By Clause(s)</th>
                    </tr>
                  </thead>
                  <tbody>${rows}</tbody>
                </table>
              </div>
            </div>
          `;
        })
        .join("");
    };

    return `
      <div style="max-width:1160px;margin:0 auto;display:flex;flex-direction:column;gap:16px;">
        <div class="card compact-banner">
          <div class="pane-header" style="margin:0;border:0;padding:0;">
            <div>
              <h2 class="card-title" style="font-size:18px;">Review Extracted BIM Parameters &amp; Architect Inputs</h2>
              <p class="card-desc">
                Verify auto-extracted BIM measurements (with exact extraction logic &amp; element locations), enter Male/Female population and site data, then run compliance at the bottom.
              </p>
            </div>
            <div style="display:flex;gap:8px;">
              <button type="button" id="nc-back-step1" class="btn" ${running ? "disabled" : ""}>
                Back
              </button>
            </div>
          </div>
        </div>

        <div class="card">
          <h3 class="card-title" style="margin-bottom:10px;">BIM Element Summary</h3>
          ${renderBimSummary(p.bim_summary)}
        </div>

        <div class="card">
          <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px;margin-bottom:16px;">
            <div>
              <label for="nc-meta-project" class="field-label" style="display:block;margin-bottom:4px;">Project Name</label>
              <input id="nc-meta-project" type="text" class="input" value="${escapeHtml(p.project_name || "Archicad BIM Project")}" style="width:100%;" />
            </div>
            <div>
              <label for="nc-meta-drawing" class="field-label" style="display:block;margin-bottom:4px;">Model / Drawing No.</label>
              <input id="nc-meta-drawing" type="text" class="input" value="${escapeHtml(p.drawing_no || "BIM-MODEL")}" style="width:100%;" />
            </div>
            <div>
              <label for="nc-meta-title" class="field-label" style="display:block;margin-bottom:4px;">Sheet / Model Title</label>
              <input id="nc-meta-title" type="text" class="input" value="${escapeHtml(p.sheet_title || "Archicad Live BIM")}" style="width:100%;" />
            </div>
            <div>
              <label for="nc-meta-sheet-type" class="field-label" style="display:block;margin-bottom:4px;">Model Type</label>
              <select id="nc-meta-sheet-type" class="input" style="width:100%;">
                ${SHEET_TYPES.map(
                  (t) => `<option value="${escapeHtml(t.value)}" ${t.value === (p.suggested_sheet_type || "architectural_bim") ? "selected" : ""}>${escapeHtml(t.label)}</option>`
                ).join("")}
              </select>
            </div>
            <div>
              <label for="nc-meta-occupancy" class="field-label" style="display:block;margin-bottom:4px;">Occupancy Group</label>
              <select id="nc-meta-occupancy" class="input" style="width:100%;">
                ${OCCUPANCY_GROUPS.map(
                  (g) => `<option value="${escapeHtml(g.value)}" ${g.value === suggestedOcc ? "selected" : ""}>${escapeHtml(g.label)}</option>`
                ).join("")}
              </select>
              ${p.occupancy_reason ? `<div class="muted" style="font-size:11px;margin-top:3px;">${escapeHtml(p.occupancy_reason)}</div>` : ""}
            </div>
          </div>

          <div>
            <label class="field-label" style="display:block;margin-bottom:8px;">Active Rule Books</label>
            ${renderPackCheckboxes()}
          </div>
        </div>

        <div class="card">
          <h3 class="card-title" style="margin-bottom:4px;">Auto-Extracted from Archicad BIM</h3>
          <p class="card-desc" style="margin-bottom:10px;">
            Values extracted directly from live Archicad elements, showing how each value was computed and the limiting element ID / story / coordinates.
          </p>
          <div class="table-scroll-full">
            <table class="data-table">
              <thead>
                <tr>
                  <th>Parameter</th>
                  <th>Value</th>
                  <th>Unit</th>
                  <th>How It Was Found</th>
                  <th>Element ID / Story / Location</th>
                </tr>
              </thead>
              <tbody>
                ${renderParamTableRows(bimExtracted)}
              </tbody>
            </table>
          </div>
        </div>

        <div class="card">
          <div class="pane-header" style="margin:0 0 8px 0;padding:0;border:0;align-items:flex-start;">
            <div>
              <h3 class="card-title" style="margin-bottom:4px;">Architect &amp; Site Inputs (Essential Manual Inputs)</h3>
              <p class="card-desc" style="margin:0;">
                Only key unmodeled inputs are shown by default. Use <strong>+ Add Manual Parameter</strong> to search and add any other Internal Layout or External Masterplan checklist item.
              </p>
            </div>
            ${
              hiddenManualPool.length
                ? `<button type="button" class="btn btn-sm" id="nc-toggle-manual-picker" style="white-space:nowrap;">${showManualPicker ? "Close List" : `+ Add Manual Parameter (${hiddenManualPool.length})`}</button>`
                : ""
            }
          </div>
          ${
            showManualPicker && hiddenManualPool.length
              ? `<div style="margin-bottom:12px;border:1px solid var(--border);border-radius:8px;background:#f8fafc;padding:10px;">
                  <input
                    type="text"
                    id="nc-manual-search"
                    class="input"
                    value="${escapeHtml(manualSearchQuery)}"
                    placeholder="Search checklist items (e.g. road, turning radius, fire door, duct, lift, FAR, landscape, tank, parking)..."
                    style="width:100%;margin-bottom:8px;background:#fff;"
                  />
                  <div id="nc-manual-picker-list" style="max-height:220px;overflow-y:auto;border:1px solid var(--border);border-radius:6px;background:#fff;">
                    ${renderManualPickerItems(hiddenManualPool)}
                  </div>
                </div>`
              : ""
          }
          ${renderGroupedInputsHtml()}
        </div>

        <div class="card compact-banner">
          <div class="pane-header" style="margin:0;border:0;padding:0;">
            <span class="muted" style="font-size:13px;">Ready to evaluate against selected rule books.</span>
            <div style="display:flex;gap:8px;">
              <button type="button" id="nc-back-step1-bottom" class="btn" ${running ? "disabled" : ""}>
                Back
              </button>
              <button type="button" id="nc-run-check" class="btn btn-primary" ${running ? "disabled" : ""}>
                ${running ? "Running Compliance Check..." : "Run Compliance Check"}
              </button>
            </div>
          </div>
        </div>
      </div>
    `;
  }

  function bindEvents() {
    if (!root) return;
    root.querySelector("#nc-extract-bim")?.addEventListener("click", extractFromArchicad);
    root.querySelector("#nc-open-rules")?.addEventListener("click", () => {
      if (typeof onOpenRules === "function") onOpenRules();
    });
    const goBack = () => {
      step = 1;
      render();
    };
    root.querySelector("#nc-back-step1")?.addEventListener("click", goBack);
    root.querySelector("#nc-back-step1-bottom")?.addEventListener("click", goBack);
    root.querySelector("#nc-run-check")?.addEventListener("click", runComplianceCheck);

    root.querySelector("#nc-toggle-manual-picker")?.addEventListener("click", () => {
      showManualPicker = !showManualPicker;
      render();
      if (showManualPicker) {
        root.querySelector("#nc-manual-search")?.focus();
      }
    });

    const bindPickerAddButtons = () => {
      root.querySelectorAll(".nc-add-manual-item").forEach((btn) => {
        btn.addEventListener("click", () => {
          const key = btn.getAttribute("data-param");
          if (!key) return;
          addedManualKeys.add(key);
          render();
        });
      });
    };
    bindPickerAddButtons();

    root.querySelector("#nc-manual-search")?.addEventListener("input", (e) => {
      manualSearchQuery = e.target.value || "";
      const listBox = root.querySelector("#nc-manual-picker-list");
      if (!listBox) return;
      const allManualPool = editableParams.filter(
        (item) => item.source === "Not in BIM" || item.value === ""
      );
      const hiddenManualPool = allManualPool.filter(
        (item) => !ESSENTIAL_MANUAL_KEYS.has(item.name) && !addedManualKeys.has(item.name) && item.value === ""
      );
      listBox.innerHTML = renderManualPickerItems(hiddenManualPool);
      bindPickerAddButtons();
    });

    root.querySelectorAll(".nc-remove-manual").forEach((btn) => {
      btn.addEventListener("click", () => {
        const key = btn.getAttribute("data-param");
        if (!key) return;
        addedManualKeys.delete(key);
        const item = editableParams.find((p) => p.name === key);
        if (item) item.value = "";
        render();
      });
    });

    root.querySelectorAll(".nc-param-row").forEach((row) => {
      const key = row.getAttribute("data-param");
      const input = row.querySelector(".nc-param-val");
      input?.addEventListener("input", () => {
        const item = editableParams.find((p) => p.name === key);
        if (item) item.value = input.value;
      });
    });

    root.querySelectorAll(".nc-toggle-items").forEach((btn) => {
      btn.addEventListener("click", () => {
        const key = btn.getAttribute("data-param");
        if (!key) return;
        if (expandedParams.has(key)) expandedParams.delete(key);
        else expandedParams.add(key);
        render();
      });
    });

    root.querySelectorAll(".nc-select-el").forEach((btn) => {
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
            if (res.deselected) selectedAcGuids.delete(guid);
            showToast(res.message || `Deselected ${eid || guid}.`, !res.deselected);
          } else {
            const res = await apiFetch("/api/checks/archicad/highlight", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ guid: guid || null, element_id: eid || null }),
            });
            if (res.highlighted) selectedAcGuids = new Set(res.guids || (guid ? [guid] : []));
            showToast(res.message || `Selected ${eid || guid} in Archicad.`, !res.highlighted);
          }
          render();
        } catch (err) {
          showToast(err.message || "Could not update Archicad selection.", true);
        } finally {
          btn.disabled = false;
        }
      });
    });

    root.querySelector("#nc-meta-occupancy")?.addEventListener("change", async (e) => {
      const newOcc = e.target.value;
      if (parsed) parsed.suggested_occupancy = newOcc;
      try {
        const res = await apiFetch("/api/checks/preview-inputs", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ occupancy_group: newOcc, parameters: collectParamsPayload() }),
        });
        groupedInputs = Array.isArray(res.grouped_inputs) ? res.grouped_inputs : [];
        render();
      } catch (_) {}
    });

    root.querySelectorAll(".nc-pack-chk").forEach((chk) => {
      chk.addEventListener("change", () => {
        selectedPacks = Array.from(root.querySelectorAll(".nc-pack-chk:checked")).map(
          (el) => el.value
        );
      });
    });
  }

  function render() {
    if (!root) return;
    const prevWinY = window.scrollY;
    const mainEl = document.querySelector(".app-main");
    const prevMainScroll = mainEl?.scrollTop || 0;
    const itemScrolls = {};
    root.querySelectorAll(".nc-items-scroll").forEach((el) => {
      const k = el.getAttribute("data-scroll-param");
      if (k && el.scrollTop > 0) itemScrolls[k] = el.scrollTop;
    });
    root.innerHTML = step === 1 ? renderStep1() : renderStep2();
    bindEvents();
    root.querySelectorAll(".nc-items-scroll").forEach((el) => {
      const k = el.getAttribute("data-scroll-param");
      if (k && itemScrolls[k]) el.scrollTop = itemScrolls[k];
    });
    if (mainEl && prevMainScroll > 0) mainEl.scrollTop = prevMainScroll;
    if (prevWinY > 0) window.scrollTo(0, prevWinY);
  }

  return {
    async mount(container) {
      root = container;
      if (!packs.length) {
        await loadPacks();
      }
      render();
    },
  };
}
