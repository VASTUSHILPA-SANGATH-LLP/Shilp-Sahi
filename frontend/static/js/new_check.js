import { apiFetch, showToast } from "./api.js?v=5";

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

const SHEET_TYPES = [
  { value: "architectural_bim", label: "Architectural BIM Model" },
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

export function createNewCheckView(onRunComplete, onOpenRules) {
  let root = null;
  let step = 1;
  let packs = [];
  let selectedPacks = [];
  let loading = false;
  let running = false;
  let projectNameInput = "";
  let parsed = null;
  let editableParams = [];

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
    const master = Array.isArray(data?.master_parameters) ? data.master_parameters : [];
    if (master.length) {
      return master.map((item) => ({
        name: item.name,
        value: item.value ?? "",
        unit: item.unit || "",
        source: item.source || "Archicad BIM",
        confidence: item.confidence ?? 1.0,
      }));
    }
    const raw = data?.parameters || {};
    return Object.entries(raw).map(([name, val]) => ({
      name,
      value: val ?? "",
      unit: "",
      source: "Archicad BIM",
      confidence: 1.0,
    }));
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
    rows.forEach((row) => {
      const key = row.getAttribute("data-param");
      const valInput = row.querySelector(".nc-param-val");
      if (!key || !valInput) return;
      const raw = valInput.value.trim();
      if (raw === "") {
        out[key] = null;
        return;
      }
      const num = Number(raw);
      out[key] = Number.isFinite(num) && /^-?\d+(\.\d+)?$/.test(raw) ? num : raw;
    });
    return out;
  }

  async function runComplianceCheck() {
    if (running || !parsed) return;
    const project_name = root?.querySelector("#nc-meta-project")?.value.trim() || "Archicad BIM Project";
    const drawing_no = root?.querySelector("#nc-meta-drawing")?.value.trim() || "BIM-MODEL";
    const sheet_title = root?.querySelector("#nc-meta-title")?.value.trim() || "Archicad Live BIM";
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
          <button type="button" class="btn btn-secondary btn-sm" id="nc-open-rules" style="margin-left:8px;">
            Open Rule Books
          </button>
        </div>
      `;
    }
    return `
      <div class="nc-packs-grid" style="display:flex;flex-wrap:wrap;gap:10px;">
        ${packs
          .map((p) => {
            const checked = selectedPacks.includes(p.id) ? "checked" : "";
            return `
              <label class="pack-chip" style="display:inline-flex;align-items:center;gap:8px;padding:8px 12px;border:1px solid var(--border);border-radius:8px;cursor:pointer;background:var(--bg-elevated);">
                <input type="checkbox" class="nc-pack-chk" value="${escapeHtml(p.id)}" ${checked} />
                <span><strong>${escapeHtml(p.name || p.id)}</strong></span>
              </label>
            `;
          })
          .join("")}
      </div>
    `;
  }

  function renderStep1() {
    return `
      <div class="card" style="max-width:780px;margin:0 auto;">
        <div class="card-header" style="display:flex;justify-content:space-between;align-items:center;">
          <div>
            <h2 style="margin:0;">New Compliance Check (Live Archicad BIM)</h2>
            <p class="muted" style="margin:4px 0 0 0;">
              Extract geometry, openings, zones, and plumbing fixtures directly from your open Archicad model and check against active rule books.
            </p>
          </div>
        </div>

        <div class="card-body" style="display:flex;flex-direction:column;gap:18px;">
          <div class="form-group">
            <label for="nc-project-name" style="display:block;font-weight:600;margin-bottom:6px;">Project Name (optional)</label>
            <input
              id="nc-project-name"
              type="text"
              class="input"
              placeholder="e.g. Guest House"
              value="${escapeHtml(projectNameInput)}"
              style="width:100%;"
            />
          </div>

          <div class="form-group">
            <label style="display:block;font-weight:600;margin-bottom:8px;">Guideline Rule Books</label>
            ${renderPackCheckboxes()}
          </div>

          <div class="info-box" style="padding:12px 14px;border-radius:8px;background:var(--bg-subtle, rgba(128,128,128,0.08));border:1px solid var(--border);font-size:13px;">
            <strong>Prerequisite:</strong> Keep your <code>.pla</code> or <code>.pln</code> project open in Archicad with the Python API enabled before extracting.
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
      { label: "Zones", value: s.zone_count ?? 0 },
      { label: "Stairs", value: s.stair_count ?? 0 },
      { label: "Doors", value: s.total_door_count ?? 0 },
      { label: "Windows", value: s.total_window_count ?? 0 },
      { label: "WCs", value: s.wc_count ?? 0 },
      { label: "Wash Basins", value: s.wash_basin_count ?? 0 },
      { label: "Urinals", value: s.urinal_count ?? 0 },
      { label: "Smallest Habitable Room", value: s.habitable_room_name || "N/A" },
    ];
    return `
      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;">
        ${items
          .map(
            (item) => `
          <div style="padding:10px 12px;border:1px solid var(--border);border-radius:8px;background:var(--bg-elevated);">
            <div class="muted" style="font-size:12px;">${escapeHtml(item.label)}</div>
            <div style="font-size:16px;font-weight:600;margin-top:2px;">${escapeHtml(item.value)}</div>
          </div>
        `
          )
          .join("")}
      </div>
    `;
  }

  function renderStep2() {
    const p = parsed || {};
    return `
      <div class="card" style="max-width:1040px;margin:0 auto;">
        <div class="card-header" style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;">
          <div>
            <h2 style="margin:0;">Review Extracted BIM Parameters</h2>
            <p class="muted" style="margin:4px 0 0 0;">
              Verify the values extracted from Archicad and run the deterministic rule-book compliance engine.
            </p>
          </div>
          <div style="display:flex;gap:8px;">
            <button type="button" id="nc-back-step1" class="btn btn-secondary" ${running ? "disabled" : ""}>
              Back
            </button>
            <button type="button" id="nc-run-check" class="btn btn-primary" ${running ? "disabled" : ""}>
              ${running ? "Running Compliance Check..." : "Run Compliance Check"}
            </button>
          </div>
        </div>

        <div class="card-body" style="display:flex;flex-direction:column;gap:20px;">
          <div>
            <h3 style="margin:0 0 10px 0;font-size:15px;">BIM Element Summary</h3>
            ${renderBimSummary(p.bim_summary)}
          </div>

          <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;">
            <div>
              <label for="nc-meta-project" style="display:block;font-size:12px;font-weight:600;margin-bottom:4px;">Project Name</label>
              <input id="nc-meta-project" type="text" class="input" value="${escapeHtml(p.project_name || "Archicad BIM Project")}" style="width:100%;" />
            </div>
            <div>
              <label for="nc-meta-drawing" style="display:block;font-size:12px;font-weight:600;margin-bottom:4px;">Model / Drawing No.</label>
              <input id="nc-meta-drawing" type="text" class="input" value="${escapeHtml(p.drawing_no || "BIM-MODEL")}" style="width:100%;" />
            </div>
            <div>
              <label for="nc-meta-title" style="display:block;font-size:12px;font-weight:600;margin-bottom:4px;">Sheet / Model Title</label>
              <input id="nc-meta-title" type="text" class="input" value="${escapeHtml(p.sheet_title || "Archicad Live BIM")}" style="width:100%;" />
            </div>
            <div>
              <label for="nc-meta-sheet-type" style="display:block;font-size:12px;font-weight:600;margin-bottom:4px;">Model Type</label>
              <select id="nc-meta-sheet-type" class="input" style="width:100%;">
                ${SHEET_TYPES.map(
                  (t) => `<option value="${escapeHtml(t.value)}">${escapeHtml(t.label)}</option>`
                ).join("")}
              </select>
            </div>
            <div>
              <label for="nc-meta-occupancy" style="display:block;font-size:12px;font-weight:600;margin-bottom:4px;">Occupancy Group</label>
              <select id="nc-meta-occupancy" class="input" style="width:100%;">
                ${OCCUPANCY_GROUPS.map(
                  (g) => `<option value="${escapeHtml(g.value)}">${escapeHtml(g.label)}</option>`
                ).join("")}
              </select>
            </div>
          </div>

          <div>
            <label style="display:block;font-size:12px;font-weight:600;margin-bottom:6px;">Active Rule Books</label>
            ${renderPackCheckboxes()}
          </div>

          <div>
            <h3 style="margin:0 0 10px 0;font-size:15px;">Compliance Parameters</h3>
            <div style="overflow-x:auto;">
              <table class="table" style="width:100%;border-collapse:collapse;">
                <thead>
                  <tr>
                    <th style="text-align:left;padding:8px;">Parameter</th>
                    <th style="text-align:left;padding:8px;">Value</th>
                    <th style="text-align:left;padding:8px;">Unit</th>
                    <th style="text-align:left;padding:8px;">Source</th>
                  </tr>
                </thead>
                <tbody>
                  ${editableParams
                    .map(
                      (param) => `
                    <tr class="nc-param-row" data-param="${escapeHtml(param.name)}">
                      <td style="padding:8px;font-family:monospace;font-size:13px;">${escapeHtml(param.name)}</td>
                      <td style="padding:8px;">
                        <input
                          type="text"
                          class="input nc-param-val"
                          value="${escapeHtml(param.value)}"
                          placeholder="null"
                          style="width:140px;"
                        />
                      </td>
                      <td style="padding:8px;" class="muted">${escapeHtml(param.unit)}</td>
                      <td style="padding:8px;" class="muted">${escapeHtml(param.source)}</td>
                    </tr>
                  `
                    )
                    .join("")}
                </tbody>
              </table>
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
    root.querySelector("#nc-back-step1")?.addEventListener("click", () => {
      step = 1;
      render();
    });
    root.querySelector("#nc-run-check")?.addEventListener("click", runComplianceCheck);
  }

  function render() {
    if (!root) return;
    root.innerHTML = step === 1 ? renderStep1() : renderStep2();
    bindEvents();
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
