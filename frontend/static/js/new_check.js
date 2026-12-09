import { apiFetch, showToast } from "./api.js?v=7";
import { ICONS } from "./icons.js?v=7";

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
  { value: "Hazardous", label: "Hazardous (Group J)" },
];

const OCCUPANCY_SUBDIVISIONS = {
  Residential: [
    { value: "1-2 Family", label: "1-2 Family Dwelling (<= 1.0 m stair)" },
    { value: "Row Housing", label: "2-Storey Row Housing (0.75 m stair)" },
    { value: "A-I", label: "A-I Lodging / Rooming / Guest House" },
    { value: "A-II", label: "A-II Dormitories" },
    { value: "A-III", label: "A-III Apartments / Flats" },
    { value: "Residential_Hotel", label: "A-IV / A-V Hotels & Starred" },
    { value: "Residential_Hostel", label: "Hostel" },
    { value: "Residential_Lodging", label: "Lodging / Service Apartments" },
  ],
  Educational: [{ value: "B-1", label: "B-1 / B-2 Schools & Colleges" }],
  Institutional: [{ value: "C-1", label: "C-1 Hospitals / C-2 Custodial / C-3 Penal" }],
  Assembly: [{ value: "D-1", label: "D-1 to D-5 Assembly / Auditorium / Mall" }],
  Business: [{ value: "E-1", label: "E-1 to E-5 Offices / IT / Banks" }],
  Mercantile: [{ value: "F-1", label: "F-1 / F-2 / F-3 Shops & Malls" }],
  Industrial: [{ value: "G-1", label: "G-1 / G-2 / G-3 Industrial" }],
  Storage: [{ value: "H", label: "H Storage / Warehouse" }],
  Hazardous: [{ value: "J", label: "J Hazardous" }],
};

const CONSTRUCTION_TYPES = [
  { value: "Type 1", label: "Type 1 - Fire-resistant", help: "RCC or protected steel frame, 3-4 hr rating." },
  { value: "Type 2", label: "Type 2 - Non-combustible", help: "Unprotected non-combustible frame, 1-2 hr rating." },
  { value: "Type 3", label: "Type 3 - Mixed", help: "Non-combustible exterior walls with combustible interior framing." },
  { value: "Type 4", label: "Type 4 - Combustible", help: "Heavy timber or combustible structural construction." },
];

const STORY_ROLES = [
  "Basement",
  "Ground / Plinth Datum",
  "Stilt / Podium Parking",
  "Habitable Floor",
  "Refuge Floor",
  "Terrace / Roof",
  "Mumty / LMR / OHT",
  "Ignore / Template",
];

const FEATURE_CHECKLIST_ITEMS = [
  { key: "has_parapet_walls", label: "Roof / Terrace Parapet Walls" },
  { key: "has_low_glazing", label: "Glazing Within 1.5 m of Floor" },
  { key: "has_escalator", label: "Escalators / Moving Walks" },
  { key: "has_mech_parking", label: "Automated / Mechanical Parking" },
  { key: "has_oht", label: "Overhead Water Tank (OHT)" },
  { key: "has_ugt", label: "Underground Water Tank (UGT)" },
  { key: "has_external_stair", label: "External Fire Escape Stair" },
  { key: "has_exit_ramp", label: "Exit Ramps (Non-Parking)" },
  { key: "has_spiral_stair", label: "Spiral Staircase" },
  { key: "has_substation", label: "Oil-Filled Substation / Switchgear" },
  { key: "has_turnstiles", label: "Turnstiles / Access Control Gates" },
  { key: "has_utility_room", label: "Critical Utility Rooms (Elec/UPS/Server/LMR)" },
  { key: "has_commercial_kitchen", label: "Commercial / Live-Cooking Kitchen" },
  { key: "has_false_ceiling_over_800mm", label: "False Ceiling Void > 800 mm" },
  { key: "has_atrium", label: "Atrium" },
  { key: "has_ev_parking", label: "EV Parking / Charging Stations" },
  { key: "has_basement_parking", label: "Basement Car Parking" },
  { key: "has_basement_parking_direct_approach", label: "Direct Interior Access to Basement Parking" },
  { key: "has_fire_wall_openings", label: "Door Openings in Fire Compartment Walls" },
  { key: "has_destination_control", label: "Destination-Control Lift System" },
];

const ESSENTIAL_MANUAL_KEYS = new Set(["male_population", "female_population"]);

export function createNewCheckView(onRunComplete, onOpenRules) {
  let root = null;
  let step = 1; // 1 = Extract BIM, 2 = 4-Step Wizard
  let wizardStep = 1; // 1 = Profile, 2 = Stories, 3 = Elements, 4 = Features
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
  let fieldErrors = {}; // { fieldId: message }

  let tier1 = {
    occupancy_subdivision: "",
    construction_type: "",
    is_sprinklered: "",
    dwelling_unit_count: "",
    total_occupants: "",
    male_population: "",
    female_population: "",
    is_mixed_use_mall: "0",
    apartments_have_balconies: "0",
  };
  let storyRoles = [];
  let candState = {
    exit_doors: [],
    staircases: [],
    parapets: [],
    corridors: [],
    lifts: [],
  };
  let addedParapetGuids = new Set();
  let parapetModalOpen = false;
  let parapetSearch = "";
  let parapetStoryFilter = "ALL";
  let featureFlags = {};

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

  function initConfirmationState(data) {
    const hints = data?.feature_hints || {};
    const rawParams = data?.parameters || {};
    const areaSqm = Number(rawParams.max_compartment_area_sqm?.value || 0);
    const storeys = Math.max(1, Number(rawParams.floor_count?.value || 1));
    const estOccupants = areaSqm > 0 ? String(Math.max(1, Math.ceil((areaSqm * storeys) / 12.5))) : "";

    tier1 = {
      occupancy_subdivision: "",
      construction_type: "",
      is_sprinklered: "",
      dwelling_unit_count: "",
      total_occupants: estOccupants,
      male_population: "",
      female_population: "",
      is_mixed_use_mall: "0",
      apartments_have_balconies: "0",
    };
    storyRoles = (Array.isArray(data?.stories) ? data.stories : []).map((s) => ({
      index: s.index,
      name: s.name,
      raw_level_m: s.raw_level_m,
      level_m: s.level_m,
      role: s.suggested_role || "Habitable Floor",
    }));
    const cands = data?.candidates || {};
    candState = {
      exit_doors: (Array.isArray(cands.exit_doors) ? cands.exit_doors : []).map((d) => ({ ...d, confirmed: Boolean(d.preselected) })),
      staircases: (Array.isArray(cands.staircases) ? cands.staircases : []).map((s) => ({ ...s, confirmed: Boolean(s.preselected) })),
      parapets: (Array.isArray(cands.parapets) ? cands.parapets : []).map((p) => ({ ...p, confirmed: Boolean(p.preselected) })),
      corridors: (Array.isArray(cands.corridors) ? cands.corridors : []).map((c) => ({ ...c, confirmed: Boolean(c.preselected) })),
      lifts: (Array.isArray(cands.lifts) ? cands.lifts : []).map((l) => ({ ...l, confirmed: Boolean(l.preselected) })),
    };
    addedParapetGuids = new Set();
    parapetModalOpen = false;
    parapetSearch = "";
    parapetStoryFilter = "ALL";
    featureFlags = {};
    FEATURE_CHECKLIST_ITEMS.forEach((f) => {
      if (typeof hints[f.key] === "boolean") {
        featureFlags[f.key] = hints[f.key] ? "1" : "";
      } else {
        featureFlags[f.key] = "";
      }
    });
    fieldErrors = {};
    wizardStep = 1;
  }

  async function extractFromArchicad() {
    if (loading) return;
    const nameEl = root?.querySelector("#nc-project-name");
    if (nameEl) projectNameInput = nameEl.value.trim();

    const checkedPacks = Array.from(root?.querySelectorAll(".nc-pack-chk:checked") || []).map((el) => el.value);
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
      initConfirmationState(data);
      step = 2;
    } catch (err) {
      showToast(err.message || "Failed to connect to live Archicad model.", true);
    } finally {
      loading = false;
      render();
    }
  }

  function isSinglePopMode(occGroup) {
    return occGroup === "Residential" && tier1.occupancy_subdivision !== "Residential_Hostel";
  }

  function validateStep(targetStep, occGroup) {
    const errors = [];
    if (targetStep === 1) {
      if (!tier1.occupancy_subdivision) {
        errors.push({ step: 1, focusId: "nc-t1-subdiv", message: "Select an Occupancy Sub-division." });
      }
      if (!tier1.construction_type) {
        errors.push({ step: 1, focusId: "nc-t1-const", message: "Select a Construction Type." });
      }
      if (tier1.is_sprinklered !== "1" && tier1.is_sprinklered !== "0") {
        errors.push({ step: 1, focusId: "nc-t1-spr-wrap", message: "Confirm whether the building is sprinklered." });
      }
      if (isSinglePopMode(occGroup) && tier1.dwelling_unit_count === "") {
        errors.push({ step: 1, focusId: "nc-t1-units", message: "Enter Dwelling Unit Count." });
      }
    } else if (targetStep === 2) {
      if (storyRoles.length > 0 && !storyRoles.some((s) => s.role === "Ground / Plinth Datum")) {
        errors.push({ step: 2, focusId: "nc-story-table", message: "Assign one story to Ground / Plinth Datum." });
      }
    } else if (targetStep === 4) {
      const firstUnset = FEATURE_CHECKLIST_ITEMS.find(
        (f) => featureFlags[f.key] !== "1" && featureFlags[f.key] !== "0"
      );
      if (firstUnset) {
        errors.push({
          step: 4,
          focusId: `nc-feat-${firstUnset.key}`,
          message: `Confirm Yes or No for "${firstUnset.label}" (or click Mark Unset as No).`,
        });
      }
    }
    return errors;
  }

  function showValidationErrorAndJump(errors) {
    if (!errors.length) return false;
    const first = errors[0];
    fieldErrors = { [first.focusId]: first.message };
    wizardStep = first.step;
    showToast(first.message, true);
    render();
    const targetEl = root?.querySelector(`#${first.focusId}`);
    if (targetEl) {
      targetEl.scrollIntoView({ behavior: "smooth", block: "center" });
      if (typeof targetEl.focus === "function") targetEl.focus();
    }
    return true;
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
        how_found: meta.how_found || (isManualEdit ? "Entered by architect" : ""),
      };
    });
    return out;
  }

  function getTerraceStoryNames() {
    return new Set(storyRoles.filter((s) => s.role === "Terrace / Roof").map((s) => s.name));
  }

  function getVisibleParapets() {
    const terraceStories = getTerraceStoryNames();
    return candState.parapets.filter(
      (p) => terraceStories.has(p.story) || addedParapetGuids.has(p.guid)
    );
  }

  function applyConfirmedStateToParams(parameters, occGroup) {
    const setVal = (key, val, unit = "", label = key) => {
      if (val === "" || val === null || val === undefined) return;
      if (!parameters[key]) {
        parameters[key] = { value: val, unit, label, source: "Confirmed in Wizard" };
      } else {
        parameters[key].value = val;
      }
    };
    setVal("occupancy_subdivision", tier1.occupancy_subdivision, "", "Occupancy Sub-division");
    setVal("construction_type", tier1.construction_type, "", "Construction Type");
    setVal("is_sprinklered", Number(tier1.is_sprinklered), "bool", "Building Fully Sprinklered");

    if (isSinglePopMode(occGroup)) {
      if (tier1.dwelling_unit_count !== "") {
        setVal("dwelling_unit_count", Number(tier1.dwelling_unit_count), "count", "Dwelling Unit Count");
      }
      if (tier1.total_occupants !== "") {
        const tot = Math.max(0, Number(tier1.total_occupants));
        const halfM = Math.ceil(tot / 2);
        const halfF = Math.max(0, tot - halfM);
        setVal("occupant_load", tot, "persons", "Total Occupants");
        setVal("male_population", halfM, "persons", "Male Occupant Count");
        setVal("female_population", halfF, "persons", "Female Occupant Count");
      }
      setVal("apartments_have_balconies", Number(tier1.apartments_have_balconies || "0"), "bool", "Apartments Have Balconies");
    } else {
      if (tier1.male_population !== "") {
        setVal("male_population", Number(tier1.male_population), "persons", "Male Occupant Count");
      }
      if (tier1.female_population !== "") {
        setVal("female_population", Number(tier1.female_population), "persons", "Female Occupant Count");
      }
      setVal("is_mixed_use_mall", Number(tier1.is_mixed_use_mall || "0"), "bool", "Mixed-Use Mall");
    }

    if (storyRoles.length > 0) {
      const datum = storyRoles.find((s) => s.role === "Ground / Plinth Datum");
      const gl = datum ? datum.raw_level_m : 0;
      const hab = storyRoles.filter((s) =>
        s.role === "Ground / Plinth Datum" || s.role === "Habitable Floor" || s.role === "Refuge Floor" || s.role === "Stilt / Podium Parking"
      );
      const bas = storyRoles.filter((s) => s.role === "Basement");
      setVal("floor_count", hab.length, "count", "Above-Ground Storeys (Confirmed)");
      setVal("basement_count", bas.length, "count", "Basement Storeys (Confirmed)");
      if (bas.length === 0) {
        delete parameters.basement_clear_height_m;
      }
      const roof = storyRoles.filter((s) => s.role === "Terrace / Roof");
      if (roof.length > 0) {
        const roofH = Math.max(...roof.map((r) => r.raw_level_m - gl));
        if (roofH > 0 && (!parameters.building_height_m || roofH > Number(parameters.building_height_m.value || 0))) {
          setVal("building_height_m", Math.round(roofH * 1000) / 1000, "m", "Building Height (Confirmed Datum)");
        }
      }
    }

    const confDoors = candState.exit_doors.filter((d) => d.confirmed);
    if (candState.exit_doors.length > 0) {
      setVal("exit_count", confDoors.length, "count", "Confirmed Fire Exits");
      if (confDoors.length > 0) {
        setVal("exit_door_min_width_m", Math.min(...confDoors.map((d) => d.width)), "m", "Minimum Exit Doorway Width");
        setVal("exit_door_min_height_m", Math.min(...confDoors.map((d) => d.height)), "m", "Minimum Exit Doorway Height");
      }
    }
    const confStairs = candState.staircases.filter((s) => s.confirmed);
    if (candState.staircases.length > 0) {
      setVal("stair_count", confStairs.length, "count", "Confirmed Escape Staircases");
      const widths = confStairs.map((s) => s.min_flight_width).filter((w) => w > 0);
      if (widths.length > 0) {
        setVal("staircase_width_m", Math.min(...widths), "m", "Minimum Staircase Flight Width");
      }
    }
    const visibleParapets = getVisibleParapets();
    const confParapets = visibleParapets.filter((p) => p.confirmed);
    if (confParapets.length > 0) {
      setVal("parapet_min_thickness_m", Math.min(...confParapets.map((p) => p.thickness)), "m", "Parapet Wall Thickness");
      setVal("parapet_max_height_m", Math.max(...confParapets.map((p) => p.height)), "m", "Parapet Wall Height");
      setVal("parapet_max_slenderness", Math.max(...confParapets.map((p) => p.slenderness)), "ratio", "Parapet Height-to-Thickness Ratio");
    }
    const confCorridors = candState.corridors.filter((c) => c.confirmed);
    if (confCorridors.length > 0) {
      const narrowest = confCorridors.reduce((a, b) => (b.width_m < a.width_m ? b : a), confCorridors[0]);
      setVal("corridor_width_m", narrowest.width_m, "m", "Minimum Corridor Width");
      parameters.corridor_width_m.location_label = narrowest.eid + (narrowest.story ? ` · ${narrowest.story}` : "");
      parameters.corridor_width_m.items = confCorridors.map((c) => ({
        guid: c.guid,
        eid: c.eid,
        element_id: c.eid,
        story: c.story || "",
        val: c.width_m,
        value: c.width_m,
        unit: "m",
      }));
    }
    if (candState.lifts.length > 0) {
      const confLifts = candState.lifts.filter((l) => l.confirmed);
      setVal("firemans_lift_count", confLifts.length, "count", "Confirmed Fireman's Lifts");
    }

    FEATURE_CHECKLIST_ITEMS.forEach((f) => {
      setVal(f.key, Number(featureFlags[f.key] || "0"), "bool", f.label);
    });
  }

  async function runComplianceCheck() {
    if (running || !parsed) return;
    const occupancy_group = parsed.suggested_occupancy || "Residential";

    for (const s of [1, 2, 4]) {
      const errs = validateStep(s, occupancy_group);
      if (showValidationErrorAndJump(errs)) return;
    }
    fieldErrors = {};

    const project_name = (parsed.project_name || "Archicad BIM Project").trim();
    const drawing_no = (parsed.drawing_no || "BIM-MODEL").trim();
    const sheet_title = (parsed.sheet_title || "Archicad Live BIM").trim();
    const sheet_type = parsed.suggested_sheet_type || "architectural_bim";
    const packsToRun = selectedPacks.length ? selectedPacks : ["national_nbc_2026"];

    const parameters = collectParamsPayload();
    applyConfirmedStateToParams(parameters, occupancy_group);
    running = true;
    render();
    try {
      try {
        const stairItems = [];
        candState.staircases.forEach((s) => {
          (s.guids || []).forEach((g) => {
            stairItems.push({ guid: g, staircase_id: s.confirmed ? s.staircase_id : "" });
          });
        });
        await apiFetch("/api/checks/archicad/save-tags", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            exit_doors: candState.exit_doors.map((d) => ({ guid: d.guid, value: Boolean(d.confirmed) })),
            parapets: getVisibleParapets().map((p) => ({ guid: p.guid, value: Boolean(p.confirmed) })),
            staircases: stairItems,
          }),
        });
      } catch (_) {}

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
          <button type="button" class="btn btn-sm" id="nc-open-rules" style="margin-left:8px;">Open Rule Books</button>
        </div>
      `;
    }
    return `
      <div class="form-grid">
        ${packs
          .map((p) => {
            const checked = selectedPacks.includes(p.id) ? "checked" : "";
            const approvedCount = p.approved_rules ?? p.rule_count ?? "";
            return `
              <label class="pack-option">
                <input type="checkbox" class="nc-pack-chk" value="${escapeHtml(p.id)}" ${checked} />
                <div class="grow">
                  <div class="b t-sm">${escapeHtml(p.name || p.id)}</div>
                  ${approvedCount !== "" ? `<div class="muted t-xs">${escapeHtml(approvedCount)} active rules</div>` : ""}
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
      <div class="card">
        <div class="mb-2">
          <h2 class="section-title">New compliance check (live Archicad BIM)</h2>
          <p class="card-desc">
            Extract geometry, stories, openings, exits, and plumbing fixtures directly from your open Archicad model.
          </p>
        </div>

        <div class="col gap-3">
          <div class="field">
            <label for="nc-project-name" class="field-label">Project Name (optional)</label>
            <input id="nc-project-name" type="text" class="input" placeholder="e.g. Guest House" value="${escapeHtml(projectNameInput)}" style="width:100%;" />
          </div>

          <div>
            <label class="field-label" style="display:block;margin-bottom:8px;">Guideline Rule Books</label>
            ${renderPackCheckboxes()}
          </div>

          <div class="dropzone" style="font-size:13px;">
            <strong>Prerequisite:</strong> Keep your <code>.pla</code> or <code>.pln</code> project open in Archicad before extracting.
          </div>

          <div style="display:flex;gap:12px;align-items:center;">
            <button type="button" id="nc-extract-bim" class="btn btn-primary" ${loading ? "disabled" : ""}>
              ${loading ? "Extracting..." : "Extract BIM"}
            </button>
          </div>
        </div>
      </div>
    `;
  }

  function renderParamInput(val, unit) {
    const v = String(val ?? "").trim();
    if (String(unit || "").toLowerCase() === "bool") {
      return `
        <div class="radio-group">
          <input type="hidden" class="nc-param-val" value="${escapeHtml(v)}" />
          <label class="radio-opt"><input type="radio" name="p_${Math.random().toString(36).slice(2)}" class="nc-param-radio" value="1" ${v === "1" ? "checked" : ""} /> Yes</label>
          <label class="radio-opt"><input type="radio" name="p_${Math.random().toString(36).slice(2)}" class="nc-param-radio" value="0" ${v === "0" ? "checked" : ""} /> No</label>
        </div>
      `;
    }
    return `<input type="text" class="input nc-param-val" style="width:76px;min-width:60px;" value="${escapeHtml(v)}" placeholder="Enter..." />`;
  }

  function renderParamTableRows(list) {
    if (!list.length) {
      return `<tr><td colspan="5" class="muted" style="text-align:center;">No extracted parameters in this category.</td></tr>`;
    }
    return list
      .map((item) => {
        const items = Array.isArray(item.items) ? item.items : [];
        const isExpanded = expandedParams.has(item.name);
        const rawLoc = String(item.location_label || "").trim();
        let locHtml = escapeHtml(rawLoc || "—");
        const firstGuid = items[0]?.guid || "";
        if (firstGuid && rawLoc) {
          const isSel = selectedAcGuids.has(firstGuid);
          locHtml = `<div class="locate-row"><span class="locate-label">${escapeHtml(rawLoc)}</span><button type="button" class="btn-locate nc-select-el ${isSel ? "is-selected" : ""}" data-guid="${escapeHtml(firstGuid)}" data-eid="${escapeHtml(items[0]?.eid || rawLoc)}" data-selected="${isSel ? "1" : "0"}">${ICONS.locate}<span>${isSel ? "Deselect" : "Select"}</span></button></div>`;
        }
        return `
          <tr class="nc-param-row" data-param="${escapeHtml(item.name)}">
            <td style="min-width:140px;">
              <span class="${item.value !== "" ? "p-bim" : "p-missing"}">${escapeHtml(item.label)}</span>
              <div class="path-code">${escapeHtml(item.name)}</div>
            </td>
            <td style="min-width:86px;">${renderParamInput(item.value, item.unit)}</td>
            <td class="muted col-unit">${escapeHtml(item.unit || "")}</td>
            <td style="min-width:150px;font-size:12px;color:var(--ink-muted);">${escapeHtml(item.how_found || item.source || "BIM Model")}</td>
            <td style="min-width:140px;font-size:12px;color:var(--ink-muted);">${locHtml}</td>
          </tr>
        `;
      })
      .join("");
  }

  function renderCandSelectBtn(guid, eid) {
    const isSel = selectedAcGuids.has(guid);
    return `<button type="button" class="btn-locate nc-select-el ${isSel ? "is-selected" : ""}" data-guid="${escapeHtml(guid)}" data-eid="${escapeHtml(eid)}" data-selected="${isSel ? "1" : "0"}">${ICONS.locate}<span>${isSel ? "Deselect" : "Select"}</span></button>`;
  }

  function renderRadioYesNo(name, currentVal, cls, extraAttr = "") {
    return `
      <div class="radio-group">
        <label class="radio-opt"><input type="radio" name="${escapeHtml(name)}" class="${cls}" value="1" ${extraAttr} ${currentVal === "1" ? "checked" : ""} /> Yes</label>
        <label class="radio-opt"><input type="radio" name="${escapeHtml(name)}" class="${cls}" value="0" ${extraAttr} ${currentVal === "0" ? "checked" : ""} /> No</label>
      </div>
    `;
  }

  function renderWizardStep1(p, suggestedOcc) {
    const subs = OCCUPANCY_SUBDIVISIONS[suggestedOcc] || [{ value: "Standard", label: "Standard" }];
    const selCon = CONSTRUCTION_TYPES.find((c) => c.value === tier1.construction_type);
    const singlePop = isSinglePopMode(suggestedOcc);
    const errHtml = (id) => (fieldErrors[id] ? `<div class="field-error">${escapeHtml(fieldErrors[id])}</div>` : "");
    const errCls = (id) => (fieldErrors[id] ? "input-error" : "");

    return `
      <div class="card">
        <h3 class="card-title" style="margin-bottom:4px;">1. Project Profile</h3>
        <p class="card-desc" style="margin-bottom:10px;">Confirm project metadata, occupancy sub-division, construction type, and sprinkler protection.</p>

        <div class="form-grid mb-2">
          <div class="field">
            <label for="nc-meta-project" class="field-label">Project name</label>
            <input id="nc-meta-project" type="text" class="input w-full" value="${escapeHtml(p.project_name || "Archicad BIM Project")}" />
          </div>
          <div class="field">
            <label for="nc-meta-drawing" class="field-label">Model / drawing no.</label>
            <input id="nc-meta-drawing" type="text" class="input w-full" value="${escapeHtml(p.drawing_no || "BIM-MODEL")}" />
          </div>
          <div class="field">
            <label for="nc-meta-title" class="field-label">Sheet / model title</label>
            <input id="nc-meta-title" type="text" class="input w-full" value="${escapeHtml(p.sheet_title || "Archicad Live BIM")}" />
          </div>
          <div class="field">
            <label for="nc-meta-sheet-type" class="field-label">Model type</label>
            <select id="nc-meta-sheet-type" class="input w-full">
              ${SHEET_TYPES.map((t) => `<option value="${escapeHtml(t.value)}" ${t.value === (p.suggested_sheet_type || "architectural_bim") ? "selected" : ""}>${escapeHtml(t.label)}</option>`).join("")}
            </select>
          </div>
        </div>

        <div class="form-grid mb-2">
          <div class="field">
            <label for="nc-meta-occupancy" class="field-label">Occupancy Group</label>
            <select id="nc-meta-occupancy" class="input w-full">
              ${OCCUPANCY_GROUPS.map((g) => `<option value="${escapeHtml(g.value)}" ${g.value === suggestedOcc ? "selected" : ""}>${escapeHtml(g.label)}</option>`).join("")}
            </select>
          </div>
          <div class="field">
            <label for="nc-t1-subdiv" class="field-label">Occupancy Sub-division *</label>
            <select id="nc-t1-subdiv" class="input w-full ${errCls("nc-t1-subdiv")}">
              <option value="">-- Select Sub-division --</option>
              ${subs.map((s) => `<option value="${escapeHtml(s.value)}" ${tier1.occupancy_subdivision === s.value ? "selected" : ""}>${escapeHtml(s.label)}</option>`).join("")}
            </select>
            ${errHtml("nc-t1-subdiv")}
          </div>
          <div class="field">
            <label for="nc-t1-const" class="field-label">Construction Type *</label>
            <select id="nc-t1-const" class="input w-full ${errCls("nc-t1-const")}">
              <option value="">-- Select Construction Type --</option>
              ${CONSTRUCTION_TYPES.map((ct) => `<option value="${escapeHtml(ct.value)}" ${tier1.construction_type === ct.value ? "selected" : ""}>${escapeHtml(ct.label)}</option>`).join("")}
            </select>
            ${selCon ? `<div class="muted t-xs" style="margin-top:3px;">${escapeHtml(selCon.help)}</div>` : ""}
            ${errHtml("nc-t1-const")}
          </div>
          <div class="field" id="nc-t1-spr-wrap">
            <label class="field-label">Building Fully Sprinklered *</label>
            <div class="${errCls("nc-t1-spr-wrap")}" style="padding:2px 4px;border-radius:var(--r-1);">
              ${renderRadioYesNo("nc_t1_sprinklered", tier1.is_sprinklered, "nc-t1-spr")}
            </div>
            ${errHtml("nc-t1-spr-wrap")}
          </div>

          ${singlePop ? `
            <div class="field">
              <label for="nc-t1-units" class="field-label">Dwelling Unit Count *</label>
              <input id="nc-t1-units" type="number" min="1" step="1" class="input w-full ${errCls("nc-t1-units")}" value="${escapeHtml(tier1.dwelling_unit_count)}" placeholder="e.g. 1" />
              ${errHtml("nc-t1-units")}
            </div>
            <div class="field">
              <label for="nc-t1-total-occ" class="field-label">Total Occupants (auto-estimated)</label>
              <input id="nc-t1-total-occ" type="number" min="0" step="1" class="input w-full" value="${escapeHtml(tier1.total_occupants)}" placeholder="Estimated from floor area" />
            </div>
            <div class="field">
              <label class="field-label">Apartments Have Balconies</label>
              ${renderRadioYesNo("nc_t1_balconies", tier1.apartments_have_balconies, "nc-t1-balc")}
            </div>
          ` : `
            <div class="field">
              <label for="nc-t1-male" class="field-label">Male Occupants</label>
              <input id="nc-t1-male" type="number" min="0" step="1" class="input w-full" value="${escapeHtml(tier1.male_population)}" placeholder="e.g. 20" />
            </div>
            <div class="field">
              <label for="nc-t1-female" class="field-label">Female Occupants</label>
              <input id="nc-t1-female" type="number" min="0" step="1" class="input w-full" value="${escapeHtml(tier1.female_population)}" placeholder="e.g. 20" />
            </div>
            ${suggestedOcc === "Assembly" || suggestedOcc === "Mercantile" ? `
              <div class="field">
                <label class="field-label">Mixed-Use Mall</label>
                ${renderRadioYesNo("nc_t1_mall", tier1.is_mixed_use_mall, "nc-t1-mall")}
              </div>
            ` : ""}
          `}
        </div>

        <div>
          <label class="field-label" style="display:block;margin-bottom:6px;">Active Rule Books</label>
          ${renderPackCheckboxes()}
        </div>
      </div>
    `;
  }

  function renderWizardStep2() {
    const errMsg = fieldErrors["nc-story-table"];
    return `
      <div class="card" id="nc-story-table">
        <h3 class="card-title" style="margin-bottom:4px;">2. Story Roles (Confirm GL = 0.00 Datum)</h3>
        <p class="card-desc" style="margin-bottom:10px;">Verify each story role. Building height, floor count, and basement count are computed from this table.</p>
        ${errMsg ? `<div class="field-error mb-2">${escapeHtml(errMsg)}</div>` : ""}
        ${storyRoles.length ? `
          <div class="table-scroll-full">
            <table class="data-table nc-param-table">
              <thead>
                <tr>
                  <th style="min-width:130px;">Story</th>
                  <th style="min-width:75px;">Level</th>
                  <th style="min-width:165px;">Confirmed Role</th>
                </tr>
              </thead>
              <tbody>
                ${storyRoles.map((st, idx) => `
                  <tr>
                    <td><strong>${escapeHtml(st.name)}</strong></td>
                    <td>${escapeHtml(st.level_m)} m</td>
                    <td>
                      <select class="input nc-story-role" data-story-idx="${idx}" style="width:100%;">
                        ${STORY_ROLES.map((r) => `<option value="${escapeHtml(r)}" ${st.role === r ? "selected" : ""}>${escapeHtml(r)}</option>`).join("")}
                      </select>
                    </td>
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </div>
        ` : `<div class="muted t-sm">No stories extracted from Archicad.</div>`}
      </div>
    `;
  }

  function renderWizardStep3() {
    const visibleParapets = getVisibleParapets();
    const allParapetsSelected = visibleParapets.length > 0 && visibleParapets.every((p) => p.confirmed);
    const otherStoryParapets = candState.parapets.filter(
      (p) => !getTerraceStoryNames().has(p.story) && !addedParapetGuids.has(p.guid)
    );

    return `
      <div class="card">
        <h3 class="card-title" style="margin-bottom:4px;">3. Model Elements</h3>
        <p class="card-desc" style="margin-bottom:10px;">Confirm fire exits, escape staircases, roof parapets, and corridor zones. Confirmed tags are saved to Archicad Properties.</p>

        <details open class="advanced-box mb-2">
          <summary>Exit Doors (${candState.exit_doors.filter((d) => d.confirmed).length}/${candState.exit_doors.length} confirmed)</summary>
          ${candState.exit_doors.length ? `
            <div class="table-scroll-full cand-scroll mt-2">
              <table class="data-table nc-param-table">
                <thead><tr><th style="min-width:56px;">Use</th><th style="min-width:90px;">Door</th><th style="min-width:95px;">W x H</th><th style="min-width:100px;">Story</th><th style="min-width:76px;">Action</th></tr></thead>
                <tbody>
                  ${candState.exit_doors.map((d, i) => `
                    <tr>
                      <td><input type="checkbox" class="nc-cand-chk" data-kind="exit_doors" data-idx="${i}" ${d.confirmed ? "checked" : ""} /></td>
                      <td><strong>${escapeHtml(d.eid)}</strong></td>
                      <td>${escapeHtml(d.width)} x ${escapeHtml(d.height)} m</td>
                      <td>${escapeHtml(d.story)}</td>
                      <td>${renderCandSelectBtn(d.guid, d.eid)}</td>
                    </tr>
                  `).join("")}
                </tbody>
              </table>
            </div>
          ` : `<div class="muted t-xs mt-1">No candidate exit doors detected.</div>`}
        </details>

        <details open class="advanced-box mb-2">
          <summary>Escape Staircases (${candState.staircases.filter((s) => s.confirmed).length}/${candState.staircases.length} confirmed)</summary>
          ${candState.staircases.length ? `
            <div class="table-scroll-full cand-scroll mt-2">
              <table class="data-table nc-param-table">
                <thead><tr><th style="min-width:56px;">Use</th><th style="min-width:120px;">Staircase</th><th style="min-width:80px;">Width</th><th style="min-width:120px;">Stories</th><th style="min-width:76px;">Action</th></tr></thead>
                <tbody>
                  ${candState.staircases.map((s, i) => `
                    <tr>
                      <td><input type="checkbox" class="nc-cand-chk" data-kind="staircases" data-idx="${i}" ${s.confirmed ? "checked" : ""} /></td>
                      <td><strong>${escapeHtml(s.staircase_id)}</strong> (${(s.guids || []).length})</td>
                      <td>${escapeHtml(s.min_flight_width)} m</td>
                      <td>${escapeHtml((s.stories || []).join(", "))}</td>
                      <td>${s.guids && s.guids[0] ? renderCandSelectBtn(s.guids[0], s.staircase_id) : "—"}</td>
                    </tr>
                  `).join("")}
                </tbody>
              </table>
            </div>
          ` : `<div class="muted t-xs mt-1">No staircases detected.</div>`}
        </details>

        <details open class="advanced-box mb-2">
          <summary>Roof / Terrace Parapets (${visibleParapets.filter((p) => p.confirmed).length}/${visibleParapets.length} confirmed)</summary>
          <div class="row between wrap gap-1 mt-2 mb-1">
            <span class="muted t-xs">Showing walls on stories marked <strong>Terrace / Roof</strong>.</span>
            <div class="row gap-1">
              ${visibleParapets.length ? `<button type="button" id="nc-parapet-toggle-all" class="btn btn-sm">${allParapetsSelected ? "Clear All" : "Select All"}</button>` : ""}
              ${otherStoryParapets.length ? `<button type="button" id="nc-parapet-modal-open" class="btn btn-sm">Search walls on other stories...</button>` : ""}
            </div>
          </div>
          ${visibleParapets.length ? `
            <div class="table-scroll-full cand-scroll">
              <table class="data-table nc-param-table">
                <thead><tr><th style="min-width:56px;">Use</th><th style="min-width:90px;">Wall</th><th style="min-width:110px;">H x T (Ratio)</th><th style="min-width:100px;">Story</th><th style="min-width:76px;">Action</th></tr></thead>
                <tbody>
                  ${visibleParapets.map((p) => {
                    const realIdx = candState.parapets.indexOf(p);
                    return `
                      <tr>
                        <td><input type="checkbox" class="nc-cand-chk" data-kind="parapets" data-idx="${realIdx}" ${p.confirmed ? "checked" : ""} /></td>
                        <td><strong>${escapeHtml(p.eid)}</strong></td>
                        <td>${escapeHtml(p.height)} x ${escapeHtml(p.thickness)} m (${escapeHtml(p.slenderness)})</td>
                        <td>${escapeHtml(p.story)}</td>
                        <td>${renderCandSelectBtn(p.guid, p.eid)}</td>
                      </tr>
                    `;
                  }).join("")}
                </tbody>
              </table>
            </div>
          ` : `<div class="muted t-xs mt-1">No parapet walls found on Terrace / Roof stories.</div>`}
        </details>

        <details open class="advanced-box mb-2">
          <summary>Corridor Zones (${candState.corridors.filter((c) => c.confirmed).length}/${candState.corridors.length} confirmed)</summary>
          ${candState.corridors.length ? `
            <div class="table-scroll-full cand-scroll mt-2">
              <table class="data-table nc-param-table">
                <thead><tr><th style="min-width:56px;">Use</th><th style="min-width:110px;">Zone</th><th style="min-width:80px;">Width</th><th style="min-width:95px;">Note</th><th style="min-width:76px;">Action</th></tr></thead>
                <tbody>
                  ${candState.corridors.map((c, i) => `
                    <tr>
                      <td><input type="checkbox" class="nc-cand-chk" data-kind="corridors" data-idx="${i}" ${c.confirmed ? "checked" : ""} /></td>
                      <td><strong>${escapeHtml(c.eid)}</strong></td>
                      <td>${escapeHtml(c.width_m)} m</td>
                      <td class="t-xs muted">${c.is_sliver ? "Sliver (<0.5m)" : c.is_hall ? "Hall (review)" : "Corridor"}</td>
                      <td>${renderCandSelectBtn(c.guid, c.eid)}</td>
                    </tr>
                  `).join("")}
                </tbody>
              </table>
            </div>
          ` : `<div class="muted t-xs mt-1">No corridor zones detected.</div>`}
        </details>

        ${candState.lifts.length ? `
          <details class="advanced-box">
            <summary>Fireman's Lifts (${candState.lifts.filter((l) => l.confirmed).length}/${candState.lifts.length} confirmed)</summary>
            <div class="table-scroll-full cand-scroll mt-2">
              <table class="data-table nc-param-table">
                <thead><tr><th style="min-width:56px;">Fire</th><th style="min-width:110px;">Lift</th><th style="min-width:100px;">Story</th><th style="min-width:76px;">Action</th></tr></thead>
                <tbody>
                  ${candState.lifts.map((l, i) => `
                    <tr>
                      <td><input type="checkbox" class="nc-cand-chk" data-kind="lifts" data-idx="${i}" ${l.confirmed ? "checked" : ""} /></td>
                      <td><strong>${escapeHtml(l.eid)}</strong></td>
                      <td>${escapeHtml(l.story)}</td>
                      <td>${renderCandSelectBtn(l.guid, l.eid)}</td>
                    </tr>
                  `).join("")}
                </tbody>
              </table>
            </div>
          </details>
        ` : ""}
      </div>
    `;
  }

  function renderWizardStep4() {
    const bimExtracted = editableParams.filter((item) => item.source !== "Not in BIM");
    return `
      <div class="card">
        <div class="pane-header" style="margin:0 0 8px 0;padding:0;border:0;align-items:center;">
          <div>
            <h3 class="card-title" style="margin-bottom:4px;">4. Building Features Checklist</h3>
            <p class="card-desc" style="margin:0;">Confirm Yes or No for each building feature so non-applicable rules are cleanly gated.</p>
          </div>
          <button type="button" id="nc-features-default-no" class="btn btn-sm">Mark Unset as No</button>
        </div>
        <div class="table-scroll-full">
          <table class="data-table nc-param-table">
            <thead><tr><th style="min-width:200px;">Feature</th><th style="min-width:130px;">Present?</th></tr></thead>
            <tbody>
              ${FEATURE_CHECKLIST_ITEMS.map((f) => {
                const errId = `nc-feat-${f.key}`;
                const hasErr = Boolean(fieldErrors[errId]);
                return `
                  <tr id="${escapeHtml(errId)}" tabindex="-1" class="${hasErr ? "input-error" : ""}">
                    <td>
                      ${escapeHtml(f.label)}
                      ${hasErr ? `<div class="field-error">${escapeHtml(fieldErrors[errId])}</div>` : ""}
                    </td>
                    <td>${renderRadioYesNo(`feat_${f.key}`, featureFlags[f.key], "nc-feat-radio", `data-fkey="${escapeHtml(f.key)}"`)}</td>
                  </tr>
                `;
              }).join("")}
            </tbody>
          </table>
        </div>
      </div>

      <details class="advanced-box">
        <summary>View All Extracted BIM Parameters (${bimExtracted.length})</summary>
        <div class="table-scroll-full mt-2">
          <table class="data-table nc-param-table nc-param-table--bim">
            <thead>
              <tr>
                <th style="min-width:140px;">Parameter</th>
                <th style="min-width:86px;">Value</th>
                <th class="col-unit">Unit</th>
                <th style="min-width:150px;">How It Was Found</th>
                <th style="min-width:140px;">Element / Location</th>
              </tr>
            </thead>
            <tbody>${renderParamTableRows(bimExtracted)}</tbody>
          </table>
        </div>
      </details>
    `;
  }

  function renderParapetModal() {
    if (!parapetModalOpen) return "";
    const terraceStories = getTerraceStoryNames();
    const otherWalls = candState.parapets.filter((p) => !terraceStories.has(p.story));
    const stories = Array.from(new Set(otherWalls.map((p) => p.story))).filter(Boolean);
    const q = parapetSearch.trim().toLowerCase();
    const filtered = otherWalls.filter((p) => {
      if (parapetStoryFilter !== "ALL" && p.story !== parapetStoryFilter) return false;
      if (q && !`${p.eid} ${p.story}`.toLowerCase().includes(q)) return false;
      return true;
    });

    return `
      <div class="modal-backdrop" id="nc-parapet-modal-bg">
        <div class="modal-card" role="dialog" aria-label="Search walls on other stories">
          <div class="row between">
            <h3 class="card-title m-0">Search Walls on Other Stories</h3>
            <button type="button" id="nc-parapet-modal-close" class="btn btn-sm">Close</button>
          </div>
          <div class="row gap-1 wrap">
            <input type="text" id="nc-parapet-search" class="input grow" value="${escapeHtml(parapetSearch)}" placeholder="Search wall ID..." />
            <select id="nc-parapet-story-filter" class="input">
              <option value="ALL">All other stories</option>
              ${stories.map((st) => `<option value="${escapeHtml(st)}" ${parapetStoryFilter === st ? "selected" : ""}>${escapeHtml(st)}</option>`).join("")}
            </select>
          </div>
          <div class="table-scroll-full cand-scroll">
            <table class="data-table nc-param-table">
              <thead><tr><th style="min-width:56px;">Add</th><th style="min-width:90px;">Wall</th><th style="min-width:105px;">H x T</th><th style="min-width:100px;">Story</th></tr></thead>
              <tbody>
                ${filtered.length ? filtered.map((p) => {
                  const isAdded = addedParapetGuids.has(p.guid);
                  return `
                    <tr>
                      <td><input type="checkbox" class="nc-parapet-add-chk" data-guid="${escapeHtml(p.guid)}" ${isAdded ? "checked" : ""} /></td>
                      <td><strong>${escapeHtml(p.eid)}</strong></td>
                      <td>${escapeHtml(p.height)} x ${escapeHtml(p.thickness)} m</td>
                      <td>${escapeHtml(p.story)}</td>
                    </tr>
                  `;
                }).join("") : `<tr><td colspan="4" class="muted">No matching low walls found.</td></tr>`}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    `;
  }

  function renderStep2() {
    const p = parsed || {};
    const suggestedOcc = p.suggested_occupancy || "Residential";
    const stepsMeta = [
      { id: 1, label: "1. Profile" },
      { id: 2, label: "2. Stories" },
      { id: 3, label: "3. Elements" },
      { id: 4, label: "4. Features" },
    ];

    let bodyHtml = "";
    if (wizardStep === 1) bodyHtml = renderWizardStep1(p, suggestedOcc);
    else if (wizardStep === 2) bodyHtml = renderWizardStep2();
    else if (wizardStep === 3) bodyHtml = renderWizardStep3();
    else bodyHtml = renderWizardStep4();

    return `
      <div class="col gap-2">
        <div class="wizard-bar" role="tablist" aria-label="Check configuration steps">
          ${stepsMeta.map((s) => `
            <button type="button" class="wizard-step ${wizardStep === s.id ? "is-active" : wizardStep > s.id ? "is-done" : ""}" data-wstep="${s.id}">
              ${escapeHtml(s.label)}
            </button>
          `).join("")}
        </div>

        ${bodyHtml}

        <div class="wizard-footer">
          <button type="button" id="nc-wiz-back" class="btn" ${running ? "disabled" : ""}>
            ${wizardStep === 1 ? "Back to Extract" : "Back"}
          </button>
          <span class="muted t-xs">Step ${wizardStep} of 4</span>
          ${wizardStep < 4
            ? `<button type="button" id="nc-wiz-next" class="btn btn-primary" ${running ? "disabled" : ""}>Next</button>`
            : `<button type="button" id="nc-run-check" class="btn btn-primary" ${running ? "disabled" : ""}>${running ? "Running..." : "Run Compliance Check"}</button>`}
        </div>
      </div>
      ${renderParapetModal()}
    `;
  }

  function bindEvents() {
    if (!root) return;
    root.querySelector("#nc-extract-bim")?.addEventListener("click", extractFromArchicad);
    root.querySelector("#nc-open-rules")?.addEventListener("click", () => {
      if (typeof onOpenRules === "function") onOpenRules();
    });

    root.querySelectorAll("[data-wstep]").forEach((btn) => {
      btn.addEventListener("click", () => {
        wizardStep = Number(btn.dataset.wstep);
        render();
      });
    });

    root.querySelector("#nc-wiz-back")?.addEventListener("click", () => {
      if (wizardStep === 1) step = 1;
      else wizardStep -= 1;
      render();
    });

    root.querySelector("#nc-wiz-next")?.addEventListener("click", () => {
      const occGroup = parsed?.suggested_occupancy || "Residential";
      const errs = validateStep(wizardStep, occGroup);
      if (showValidationErrorAndJump(errs)) return;
      fieldErrors = {};
      wizardStep = Math.min(4, wizardStep + 1);
      render();
    });

    root.querySelector("#nc-run-check")?.addEventListener("click", runComplianceCheck);

    root.querySelector("#nc-meta-project")?.addEventListener("input", (e) => { if (parsed) parsed.project_name = e.target.value; });
    root.querySelector("#nc-meta-drawing")?.addEventListener("input", (e) => { if (parsed) parsed.drawing_no = e.target.value; });
    root.querySelector("#nc-meta-title")?.addEventListener("input", (e) => { if (parsed) parsed.sheet_title = e.target.value; });
    root.querySelector("#nc-meta-sheet-type")?.addEventListener("change", (e) => { if (parsed) parsed.suggested_sheet_type = e.target.value; });
    root.querySelector("#nc-meta-occupancy")?.addEventListener("change", (e) => {
      if (parsed) parsed.suggested_occupancy = e.target.value;
      tier1.occupancy_subdivision = "";
      render();
    });

    root.querySelector("#nc-t1-subdiv")?.addEventListener("change", (e) => {
      tier1.occupancy_subdivision = e.target.value;
      delete fieldErrors["nc-t1-subdiv"];
      render();
    });
    root.querySelector("#nc-t1-const")?.addEventListener("change", (e) => {
      tier1.construction_type = e.target.value;
      delete fieldErrors["nc-t1-const"];
      render();
    });
    root.querySelector("#nc-t1-units")?.addEventListener("input", (e) => {
      tier1.dwelling_unit_count = e.target.value;
      delete fieldErrors["nc-t1-units"];
    });
    root.querySelector("#nc-t1-total-occ")?.addEventListener("input", (e) => { tier1.total_occupants = e.target.value; });
    root.querySelector("#nc-t1-male")?.addEventListener("input", (e) => { tier1.male_population = e.target.value; });
    root.querySelector("#nc-t1-female")?.addEventListener("input", (e) => { tier1.female_population = e.target.value; });

    root.querySelectorAll(".nc-t1-spr").forEach((r) => {
      r.addEventListener("change", () => {
        tier1.is_sprinklered = r.value;
        delete fieldErrors["nc-t1-spr-wrap"];
        render();
      });
    });
    root.querySelectorAll(".nc-t1-balc").forEach((r) => {
      r.addEventListener("change", () => { tier1.apartments_have_balconies = r.value; });
    });
    root.querySelectorAll(".nc-t1-mall").forEach((r) => {
      r.addEventListener("change", () => { tier1.is_mixed_use_mall = r.value; });
    });

    root.querySelectorAll(".nc-story-role").forEach((sel) => {
      sel.addEventListener("change", () => {
        const idx = Number(sel.dataset.storyIdx);
        if (storyRoles[idx]) storyRoles[idx].role = sel.value;
        delete fieldErrors["nc-story-table"];
      });
    });

    root.querySelectorAll(".nc-cand-chk").forEach((chk) => {
      chk.addEventListener("change", () => {
        const kind = chk.dataset.kind;
        const idx = Number(chk.dataset.idx);
        if (candState[kind] && candState[kind][idx]) {
          candState[kind][idx].confirmed = chk.checked;
          render();
        }
      });
    });

    root.querySelector("#nc-parapet-toggle-all")?.addEventListener("click", () => {
      const vis = getVisibleParapets();
      const allSel = vis.length > 0 && vis.every((p) => p.confirmed);
      vis.forEach((p) => { p.confirmed = !allSel; });
      render();
    });

    root.querySelector("#nc-parapet-modal-open")?.addEventListener("click", () => {
      parapetModalOpen = true;
      render();
      root.querySelector("#nc-parapet-search")?.focus();
    });
    root.querySelector("#nc-parapet-modal-close")?.addEventListener("click", () => {
      parapetModalOpen = false;
      render();
    });
    root.querySelector("#nc-parapet-modal-bg")?.addEventListener("click", (e) => {
      if (e.target.id === "nc-parapet-modal-bg") {
        parapetModalOpen = false;
        render();
      }
    });
    root.querySelector("#nc-parapet-search")?.addEventListener("input", (e) => {
      parapetSearch = e.target.value;
      render();
      const inp = root.querySelector("#nc-parapet-search");
      if (inp) { inp.focus(); inp.setSelectionRange(inp.value.length, inp.value.length); }
    });
    root.querySelector("#nc-parapet-story-filter")?.addEventListener("change", (e) => {
      parapetStoryFilter = e.target.value;
      render();
    });
    root.querySelectorAll(".nc-parapet-add-chk").forEach((chk) => {
      chk.addEventListener("change", () => {
        const g = chk.dataset.guid;
        if (!g) return;
        const p = candState.parapets.find((x) => x.guid === g);
        if (chk.checked) {
          addedParapetGuids.add(g);
          if (p) p.confirmed = true;
        } else {
          addedParapetGuids.delete(g);
          if (p) p.confirmed = false;
        }
        render();
      });
    });

    root.querySelectorAll(".nc-feat-radio").forEach((r) => {
      r.addEventListener("change", () => {
        const fk = r.dataset.fkey;
        if (fk) {
          featureFlags[fk] = r.value;
          delete fieldErrors[`nc-feat-${fk}`];
          render();
        }
      });
    });

    root.querySelector("#nc-features-default-no")?.addEventListener("click", () => {
      FEATURE_CHECKLIST_ITEMS.forEach((f) => {
        if (featureFlags[f.key] !== "1" && featureFlags[f.key] !== "0") {
          featureFlags[f.key] = "0";
        }
        delete fieldErrors[`nc-feat-${f.key}`];
      });
      render();
    });

    root.querySelectorAll(".nc-param-row").forEach((row) => {
      const key = row.getAttribute("data-param");
      const input = row.querySelector(".nc-param-val");
      input?.addEventListener("input", () => {
        const item = editableParams.find((p) => p.name === key);
        if (item) item.value = input.value;
      });
      row.querySelectorAll(".nc-param-radio").forEach((r) => {
        r.addEventListener("change", () => {
          if (input) input.value = r.value;
          const item = editableParams.find((p) => p.name === key);
          if (item) item.value = r.value;
        });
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
          } else {
            const res = await apiFetch("/api/checks/archicad/highlight", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ guid: guid || null, element_id: eid || null }),
            });
            if (res.highlighted) selectedAcGuids = new Set(res.guids || (guid ? [guid] : []));
          }
          render();
        } catch (err) {
          showToast(err.message || "Could not update Archicad selection.", true);
        } finally {
          btn.disabled = false;
        }
      });
    });

    root.querySelectorAll(".nc-pack-chk").forEach((chk) => {
      chk.addEventListener("change", () => {
        selectedPacks = Array.from(root.querySelectorAll(".nc-pack-chk:checked")).map((el) => el.value);
      });
    });
  }

  function render() {
    if (!root) return;
    const prevWinX = window.scrollX;
    const prevWinY = window.scrollY;
    const mainEl = document.querySelector(".main-area");
    const prevMainScroll = mainEl?.scrollTop || 0;
    const prevMainScrollLeft = mainEl?.scrollLeft || 0;
    const detailsOpen = [];
    root.querySelectorAll("details").forEach((el, idx) => { detailsOpen[idx] = el.open; });
    const tableScrolls = [];
    root.querySelectorAll(".table-scroll-full, .cand-scroll").forEach((el, idx) => {
      if (el.scrollLeft > 0 || el.scrollTop > 0) tableScrolls[idx] = { left: el.scrollLeft, top: el.scrollTop };
    });
    root.innerHTML = step === 1 ? renderStep1() : renderStep2();
    bindEvents();
    root.querySelectorAll("details").forEach((el, idx) => {
      if (typeof detailsOpen[idx] === "boolean") el.open = detailsOpen[idx];
    });
    root.querySelectorAll(".table-scroll-full, .cand-scroll").forEach((el, idx) => {
      if (tableScrolls[idx]) {
        el.scrollLeft = tableScrolls[idx].left;
        el.scrollTop = tableScrolls[idx].top;
      }
    });
    if (mainEl) {
      if (prevMainScroll > 0) mainEl.scrollTop = prevMainScroll;
      if (prevMainScrollLeft > 0) mainEl.scrollLeft = prevMainScrollLeft;
    }
    if (prevWinX > 0 || prevWinY > 0) window.scrollTo(prevWinX, prevWinY);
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
