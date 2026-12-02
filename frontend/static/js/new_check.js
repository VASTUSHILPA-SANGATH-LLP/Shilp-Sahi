import { apiFetch, showToast } from "./api.js?v=5";

function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function isJunkFile(file) {
  const rel = String(file.webkitRelativePath || file.name || "").replaceAll("\\", "/");
  const parts = rel.split("/").filter(Boolean);
  if (parts.includes("__MACOSX")) return true;
  const name = parts[parts.length - 1] || file.name || "";
  const lower = name.toLowerCase();
  return name.startsWith("._") || lower === ".ds_store" || lower === "thumbs.db" || lower === "desktop.ini";
}

export function createNewCheckView(onNavigateToResults, onNavigateToRules) {
  const ncState = {
    step: 1,
    packs: [],
    selectedPacks: new Set(["national_nbc_2026"]),
    folderPath: "",
    pickedFolderName: "",
    pdfFiles: [],
    dwgFiles: [],
    analyzing: false,
    running: false,
    parsed: null,
    occupancyGroup: "Not sure: ask senior",
    prefill: null,
    gate: {
      sheet_type: "other",
      package_building: "",
      floor_or_level: "",
      num_floors: "",
      height_m: "",
      sprinklered: "not_known",
      occupants: "",
      construction_type: "",
      plot_area: "",
      road_width: "",
    },
  };

  async function loadPacks(root) {
    try {
      const res = await apiFetch("/api/rules/packs");
      ncState.packs = res.packs || [];
    } catch (err) {
      showToast(err.message, true);
    }
    render(root);
  }

  function applyParsedResult(data) {
    ncState.parsed = data;
    if (data.sheet_meta) {
      ncState.prefill = data.sheet_meta;
      ncState.gate.sheet_type = data.sheet_meta.sheet_type || ncState.gate.sheet_type;
      ncState.gate.package_building = data.sheet_meta.package_building || ncState.gate.package_building;
      ncState.gate.floor_or_level = data.sheet_meta.floor_or_level || ncState.gate.floor_or_level;
      if (data.sheet_meta.occupants_prefill != null) {
        ncState.gate.occupants = String(data.sheet_meta.occupants_prefill);
      }
      if (data.sheet_meta.occupancy_group) {
        ncState.occupancyGroup = data.sheet_meta.occupancy_group;
      }
    }
    ncState.step = 2;
    showToast(data.ai_verification?.used ? "Building package parsed and AI-verified." : "Building package parsed. Review merged parameters before running check.");
  }

  async function analyzeFolderPath(root) {
    const folderPath = (root.querySelector("#nc-folder-path")?.value || ncState.folderPath || "").trim();
    if (!folderPath) {
      showToast("Enter a folder path first, or pick files/folder below.", true);
      return;
    }
    ncState.folderPath = folderPath;
    ncState.analyzing = true;
    render(root);
    try {
      const res = await fetch("/api/checks/parse-folder", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          folder_path: folderPath,
          selected_packs: Array.from(ncState.selectedPacks),
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || data.error || "Failed to scan building folder.");
      }
      applyParsedResult(data);
    } catch (err) {
      showToast(err.message, true);
    } finally {
      ncState.analyzing = false;
      render(root);
    }
  }

  async function analyzeDrawing(root) {
    const hasFiles = ncState.pdfFiles.length > 0 || ncState.dwgFiles.length > 0;
    const typedPath = (root.querySelector("#nc-folder-path")?.value || ncState.folderPath || "").trim();
    if (!hasFiles && typedPath) {
      return analyzeFolderPath(root);
    }
    if (!hasFiles) {
      showToast("Enter a folder path, pick a whole folder, or select .pdf / .dwg files.", true);
      return;
    }
    ncState.analyzing = true;
    render(root);
    try {
      const fd = new FormData();
      ncState.pdfFiles.forEach((f) => fd.append("pdf_files", f));
      ncState.dwgFiles.forEach((f) => fd.append("dwg_files", f));
      fd.append("selected_packs", JSON.stringify(Array.from(ncState.selectedPacks)));

      const res = await fetch("/api/checks/parse-upload", { method: "POST", body: fd });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || data.error || "Failed to parse drawing package.");
      }
      applyParsedResult(data);
    } catch (err) {
      showToast(err.message, true);
    } finally {
      ncState.analyzing = false;
      render(root);
    }
  }

  async function runComplianceCheck(root) {
    if (!ncState.parsed) return;
    ncState.running = true;
    render(root);
    try {
      const payload = {
        staging_id: ncState.parsed.staging_id,
        project_name: root.querySelector("#nc-project-name")?.value.trim() || ncState.parsed.project_name,
        drawing_no: root.querySelector("#nc-drawing-no")?.value.trim() || ncState.parsed.drawing_no,
        sheet_title: root.querySelector("#nc-sheet-title")?.value.trim() || ncState.parsed.sheet_title,
        sheet_type: root.querySelector("#nc-sheet-type")?.value || ncState.gate.sheet_type,
        occupancy_group: root.querySelector("#nc-occupancy")?.value || ncState.occupancyGroup,
        selected_packs: Array.from(ncState.selectedPacks),
        parameters: ncState.parsed.master_parameters || ncState.parsed.parameters,
        ai_findings: ncState.parsed.ai_verification?.ai_findings || [],
      };
      const result = await apiFetch("/api/checks/run", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      showToast(`Check complete (${result.issues_flagged} issue(s) flagged).`);
      ncState.step = 1;
      onNavigateToResults?.(result.run_id);
    } catch (err) {
      showToast(err.message, true);
    } finally {
      ncState.running = false;
      render(root);
    }
  }

  function renderStep1(root) {
    const zeroApprovedSelected = ncState.packs.filter(
      (p) => ncState.selectedPacks.has(p.id) && p.approved_rules === 0
    );

    const canAnalyze = Boolean(ncState.folderPath.trim() || ncState.pdfFiles.length || ncState.dwgFiles.length);

    root.innerHTML = `
      <div class="card">
        <h2 class="card-title">1. Load Whole Building Folder (Recommended)</h2>
        <p class="card-desc">Scan an entire building package across nested Floor Plan, Elevation, Section, PDF, and DWG subfolders at once (skips macOS/Windows junk files automatically).</p>
        <div class="grid-2" style="margin-top:12px;">
          <div class="dropzone" style="text-align:left;">
            <label class="field-label" for="nc-folder-path">Option A: Folder path on this computer</label>
            <div style="display:flex;gap:8px;margin-top:6px;">
              <input type="text" id="nc-folder-path" class="input" value="${escapeHtml(ncState.folderPath)}" placeholder="D:\\Sangath Intenship\\Project 1\\...\\GUEST HOUSE" />
              <button type="button" class="btn btn-primary" id="nc-scan-folder-btn" ${ncState.analyzing ? "disabled" : ""}>Scan Folder</button>
            </div>
          </div>
          <div class="dropzone" style="text-align:left;">
            <label class="field-label" for="nc-folder-input">Option B: Pick a whole folder in browser</label>
            <input type="file" id="nc-folder-input" webkitdirectory multiple style="margin-top:6px;" />
            <div class="card-meta" style="margin-top:6px;">
              ${
                ncState.pickedFolderName
                  ? `Folder <strong>${escapeHtml(ncState.pickedFolderName)}</strong>: ${ncState.pdfFiles.length} PDF(s), ${ncState.dwgFiles.length} CAD file(s)`
                  : "Automatically collects all nested .pdf, .dwg, and .dxf files"
              }
            </div>
          </div>
        </div>
      </div>

      <div class="grid-2">
        <div class="card">
          <h2 class="card-title">2A. Or Pick Individual PDFs (.pdf)</h2>
          <p class="card-desc">AutoCAD-exported PDFs (Floor Plans, Elevations, Sections) for package-wide extraction and markup.</p>
          <div class="dropzone" style="margin-top:12px;">
            <input type="file" id="nc-pdf-input" accept=".pdf" multiple />
            <div class="card-meta" style="margin-top:6px;">
              ${
                ncState.pdfFiles.length
                  ? `Selected ${ncState.pdfFiles.length} PDF(s): <strong>${ncState.pdfFiles.slice(0, 6).map((f) => escapeHtml(f.name)).join(", ")}${ncState.pdfFiles.length > 6 ? `, +${ncState.pdfFiles.length - 6} more` : ""}</strong>`
                  : "No PDFs selected (optional if CAD drawings or folder path used)"
              }
            </div>
          </div>
        </div>

        <div class="card">
          <h2 class="card-title">2B. Or Pick Individual CAD Files (.dwg / .dxf)</h2>
          <p class="card-desc">CAD drawings for block, door/exit, toilet, and geometry extraction. Uses ODA automatically when configured.</p>
          <div class="dropzone" style="margin-top:12px;">
            <input type="file" id="nc-dwg-input" accept=".dwg,.dxf" multiple />
            <div class="card-meta" style="margin-top:6px;">
              ${
                ncState.dwgFiles.length
                  ? `Selected ${ncState.dwgFiles.length} CAD file(s): <strong>${ncState.dwgFiles.slice(0, 6).map((f) => escapeHtml(f.name)).join(", ")}${ncState.dwgFiles.length > 6 ? `, +${ncState.dwgFiles.length - 6} more` : ""}</strong>`
                  : "No CAD drawings selected (optional if PDFs or folder path used)"
              }
            </div>
          </div>
        </div>
      </div>

      <div class="card">
        <div class="pane-header" style="margin-bottom:8px;">
          <div>
            <h2 class="card-title">3. Select Guideline Packs</h2>
            <p class="card-desc">National NBC 2026 is selected by default. Enable applicable state or firm packs.</p>
          </div>
          <button type="button" class="btn btn-sm" id="nc-open-rules">Open Rule Library</button>
        </div>

        <div class="grid-2" style="margin-top:10px;">
          ${ncState.packs
            .map((p) => {
              const checked = ncState.selectedPacks.has(p.id) ? "checked" : "";
              return `
                <label class="pack-option">
                  <input type="checkbox" class="nc-pack-chk" value="${escapeHtml(p.id)}" ${checked} />
                  <div style="flex:1;">
                    <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
                      <strong>${escapeHtml(p.name)}</strong>
                      ${p.is_default ? `<span class="badge badge-pass">Default</span>` : ""}
                      <span class="badge ${p.approved_rules > 0 ? "badge-info" : "badge-warn"}">${p.approved_rules} approved / ${p.total_rules}</span>
                    </div>
                    <div class="card-meta">${escapeHtml(p.code_reference)} &middot; ${escapeHtml(p.description)}</div>
                  </div>
                </label>
              `;
            })
            .join("")}
        </div>

        ${
          zeroApprovedSelected.length
            ? `<div class="alert-warn" style="margin-top:12px;margin-bottom:0;">
                Selected pack(s) with 0 approved rules (${zeroApprovedSelected.map((x) => escapeHtml(x.name)).join(", ")}) will not evaluate until rules are approved in Rule Library.
              </div>`
            : ""
        }

        <div class="form-actions">
          <button type="button" class="btn btn-primary" id="nc-analyze-btn" ${ncState.analyzing || !canAnalyze ? "disabled" : ""}>
            ${ncState.analyzing ? "Analyzing Building Package..." : "Analyze Building Package"}
          </button>
        </div>
      </div>
    `;

    root.querySelector("#nc-folder-path")?.addEventListener("input", (e) => {
      ncState.folderPath = e.target.value;
      const btn = root.querySelector("#nc-analyze-btn");
      if (btn) {
        btn.disabled = ncState.analyzing || !(ncState.folderPath.trim() || ncState.pdfFiles.length || ncState.dwgFiles.length);
      }
    });
    root.querySelector("#nc-scan-folder-btn")?.addEventListener("click", () => analyzeFolderPath(root));
    root.querySelector("#nc-folder-input")?.addEventListener("change", (e) => {
      const picked = Array.from(e.target.files || []).filter((f) => !isJunkFile(f));
      const pdfs = [];
      const dwgs = [];
      let rootFolder = "";
      for (const f of picked) {
        if (!rootFolder && f.webkitRelativePath) {
          rootFolder = f.webkitRelativePath.split("/")[0] || "";
        }
        const lower = (f.name || "").toLowerCase();
        if (lower.endsWith(".pdf")) pdfs.push(f);
        else if (lower.endsWith(".dwg") || lower.endsWith(".dxf")) dwgs.push(f);
      }
      ncState.pickedFolderName = rootFolder || (picked.length ? "Selected Folder" : "");
      ncState.pdfFiles = pdfs;
      ncState.dwgFiles = dwgs;
      render(root);
    });

    root.querySelector("#nc-pdf-input")?.addEventListener("change", async (e) => {
      ncState.pickedFolderName = "";
      ncState.pdfFiles = Array.from(e.target.files || []).filter((f) => !isJunkFile(f));
      if (ncState.pdfFiles.length) {
        try {
          const fd = new FormData();
          fd.append("file", ncState.pdfFiles[0]);
          const pr = await fetch("/api/debug/prefill", { method: "POST", body: fd });
          if (pr.ok) {
            const meta = await pr.json();
            ncState.prefill = meta;
            ncState.gate.sheet_type = meta.sheet_type || "other";
            ncState.gate.package_building = meta.package_building || "";
            ncState.gate.floor_or_level = meta.floor_or_level || "";
            ncState.gate.occupants = meta.occupants_prefill ? String(meta.occupants_prefill) : "";
          }
        } catch (_) {}
      }
      render(root);
    });
    root.querySelector("#nc-dwg-input")?.addEventListener("change", (e) => {
      ncState.pickedFolderName = "";
      ncState.dwgFiles = Array.from(e.target.files || []).filter((f) => !isJunkFile(f));
      render(root);
    });
    root.querySelectorAll(".nc-pack-chk").forEach((chk) => {
      chk.addEventListener("change", () => {
        if (chk.checked) ncState.selectedPacks.add(chk.value);
        else ncState.selectedPacks.delete(chk.value);
        render(root);
      });
    });
    root.querySelector("#nc-open-rules")?.addEventListener("click", () => onNavigateToRules?.());
    root.querySelector("#nc-analyze-btn")?.addEventListener("click", () => analyzeDrawing(root));
  }

  function renderStep2(root) {
    const p = ncState.parsed;
    const paramMap = p.master_parameters || p.parameters || {};
    const paramEntries = Object.entries(paramMap);

    root.innerHTML = `
      <div class="card">
        <div class="pane-header" style="margin-bottom:10px;">
          <div>
            <h2 class="card-title">Step 2: Review Detected Parameters &amp; Metadata</h2>
            <p class="card-desc">Confirm extracted dimensions or enter missing plan values before running approved rules.</p>
          </div>
          <button type="button" class="btn btn-sm" id="nc-back-step1">Back to Upload</button>
        </div>

        ${
          p.oda_status === "not_configured"
            ? `<div class="alert-warn">ODA File Converter is not configured in Settings, so the .dwg file was skipped. PDF extraction succeeded cleanly.</div>`
            : ""
        }
        ${
          p.ai_verification?.used
            ? `<div class="alert-warn" style="background:#ecfdf5;border-color:#86efac;color:#166534;"><strong>AI Vision Verified (${escapeHtml(p.ai_verification.provider)} / ${escapeHtml(p.ai_verification.model)}):</strong> ${escapeHtml(p.ai_verification.summary)}</div>`
            : p.ai_verification?.status === "disabled" && p.ai_verification?.key_saved
              ? `<div class="alert-warn" style="display:flex;align-items:center;justify-content:space-between;gap:12px;">
                   <span>Your <strong>${escapeHtml(p.ai_verification.provider)}</strong> API key is saved, but AI verification was left unchecked.</span>
                   <button type="button" class="btn btn-primary btn-sm" id="nc-enable-ai-now">Enable AI &amp; Re-Verify Now</button>
                 </div>`
              : p.ai_verification?.message
                ? `<div class="card-meta" style="margin-bottom:10px;">${escapeHtml(p.ai_verification.message)}</div>`
                : ""
        }

        <div class="form-grid">
          <label class="field">
            <span class="field-label">Sheet Type</span>
            <select id="nc-sheet-type" class="input">
              <option value="master_plan" ${ncState.gate.sheet_type === "master_plan" ? "selected" : ""}>Master Plan</option>
              <option value="floor_plan" ${ncState.gate.sheet_type === "floor_plan" ? "selected" : ""}>Floor Plan</option>
              <option value="elevation" ${ncState.gate.sheet_type === "elevation" ? "selected" : ""}>Elevation</option>
              <option value="section" ${ncState.gate.sheet_type === "section" ? "selected" : ""}>Section</option>
              <option value="road_section" ${ncState.gate.sheet_type === "road_section" ? "selected" : ""}>Road Section</option>
              <option value="schedule" ${ncState.gate.sheet_type === "schedule" ? "selected" : ""}>Schedule</option>
              <option value="other" ${ncState.gate.sheet_type === "other" ? "selected" : ""}>Other</option>
            </select>
          </label>
          <label class="field">
            <span class="field-label">Package &amp; Building</span>
            <input type="text" id="nc-pkg-building" class="input" value="${escapeHtml(ncState.gate.package_building || p.project_name || "")}" placeholder="e.g. 06 - Kitchen and Dining" />
          </label>
          <label class="field">
            <span class="field-label">Floor or Level</span>
            <input type="text" id="nc-floor-level" class="input" value="${escapeHtml(ncState.gate.floor_or_level || "")}" placeholder="e.g. Ground Floor" />
          </label>
          <label class="field">
            <span class="field-label">Occupancy Group</span>
            <select id="nc-occupancy" class="input">
              ${["Not sure: ask senior", "Residential", "Mercantile", "Assembly", "Business", "Industrial"]
                .map((o) => `<option value="${o}" ${ncState.occupancyGroup === o ? "selected" : ""}>${o}</option>`)
                .join("")}
            </select>
          </label>
          <label class="field">
            <span class="field-label">Number of Floors</span>
            <input type="text" id="nc-num-floors" class="input" value="${escapeHtml(ncState.gate.num_floors)}" placeholder="Leave blank if unknown" />
          </label>
          <label class="field">
            <span class="field-label">Building Height (m)</span>
            <input type="text" id="nc-height-m" class="input" value="${escapeHtml(ncState.gate.height_m)}" placeholder="Leave blank if unknown" />
          </label>
          <label class="field">
            <span class="field-label">Sprinklered</span>
            <select id="nc-sprinklered" class="input">
              <option value="not_known" ${ncState.gate.sprinklered === "not_known" ? "selected" : ""}>Not known</option>
              <option value="yes" ${ncState.gate.sprinklered === "yes" ? "selected" : ""}>Yes</option>
              <option value="no" ${ncState.gate.sprinklered === "no" ? "selected" : ""}>No</option>
            </select>
          </label>
          <label class="field">
            <span class="field-label">Occupants ${ncState.prefill?.occupants_source ? `(read from "${escapeHtml(ncState.prefill.occupants_source)}")` : ""}</span>
            <input type="text" id="nc-occupants" class="input" value="${escapeHtml(ncState.gate.occupants)}" placeholder="Leave blank if unknown" />
          </label>
          <label class="field">
            <span class="field-label">Construction Type</span>
            <input type="text" id="nc-construction-type" class="input" value="${escapeHtml(ncState.gate.construction_type)}" placeholder="Leave blank if unknown" />
          </label>
          <label class="field">
            <span class="field-label">Plot Area / Road Width</span>
            <input type="text" id="nc-plot-road" class="input" value="${escapeHtml(ncState.gate.plot_area)}" placeholder="Leave blank if unknown" />
          </label>
          <label class="field">
            <span class="field-label">Project Name</span>
            <input type="text" id="nc-project-name" class="input" value="${escapeHtml(p.project_name || "")}" />
          </label>
          <label class="field">
            <span class="field-label">Drawing No. / Sheet Title</span>
            <input type="text" id="nc-drawing-no" class="input" value="${escapeHtml(p.drawing_no || "")}" />
          </label>
        </div>
      </div>

      <div class="card" style="padding:0;overflow:hidden;">
        <div class="table-scroll-full">
          <table class="data-table">
            <thead>
              <tr>
                <th>Parameter</th>
                <th style="width:130px">Source</th>
                <th style="width:150px">PDF Coordinates</th>
                <th>Detected Location</th>
                <th style="width:165px">Confirmed Value</th>
              </tr>
            </thead>
            <tbody>
              ${paramEntries
                .map(([key, item]) => {
                  const hasBox = Array.isArray(item.bbox) && item.bbox.length === 4;
                  const valStr = item.value === null || item.value === undefined ? "" : String(item.value);
                  const rawLoc = String(item.location_label || "").trim();
                  const sheetTag = item.sheet_name ? `Found on ${item.sheet_name}` : "";
                  const locText = sheetTag
                    ? (rawLoc.startsWith("Found ") ? rawLoc : (rawLoc ? `${sheetTag} — ${rawLoc}` : sheetTag))
                    : (rawLoc || "—");
                  return `
                    <tr>
                      <td>
                        <div style="font-weight:500;">${escapeHtml(item.label || key)}</div>
                        <code style="font-size:11.5px;">${escapeHtml(key)}</code>
                      </td>
                      <td><span class="badge ${item.source === "Not on Sheet" ? "badge-neutral" : "badge-info"}">${escapeHtml(item.source || "Manual")}</span></td>
                      <td><span class="badge ${hasBox ? "badge-pass" : "badge-neutral"}">${hasBox ? `Located (p.${escapeHtml(item.page_number || 1)})` : "No Box"}</span></td>
                      <td style="font-size:12px;color:var(--ink-muted);">${escapeHtml(locText)}</td>
                      <td>
                        <div style="display:flex;align-items:center;gap:6px;">
                          <input type="number" step="any" class="input nc-param-val" data-param-key="${escapeHtml(key)}" value="${escapeHtml(valStr)}" style="width:105px;height:32px;" placeholder="Empty" />
                          <span class="muted" style="font-size:12px;">${escapeHtml(item.unit || "")}</span>
                        </div>
                      </td>
                    </tr>
                  `;
                })
                .join("")}
            </tbody>
          </table>
        </div>
      </div>

      <div class="card compact-banner">
        <div class="ingest-row">
          <span class="card-desc">
            Active Packs: <strong>${Array.from(ncState.selectedPacks).map((id) => escapeHtml(ncState.packs.find((pk) => pk.id === id)?.name || id)).join(", ")}</strong>
            &middot; Sheet: <strong>${escapeHtml(p.sheet_size)}</strong> (${p.page_count} page)
          </span>
          <button type="button" class="btn btn-primary" id="nc-run-check" ${ncState.running ? "disabled" : ""}>
            ${ncState.running ? "Evaluating Rules..." : "Run Compliance Check"}
          </button>
        </div>
      </div>
    `;

    root.querySelector("#nc-enable-ai-now")?.addEventListener("click", async () => {
      try {
        await apiFetch("/api/settings", {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ llm_enabled: true }),
        });
        showToast("AI verification enabled. Re-analyzing drawing...");
        await analyzeDrawing(root);
      } catch (err) {
        showToast(err.message, true);
      }
    });
    root.querySelector("#nc-back-step1")?.addEventListener("click", () => {
      ncState.step = 1;
      render(root);
    });
    root.querySelectorAll(".nc-param-val").forEach((inp) => {
      inp.addEventListener("input", () => {
        const key = inp.dataset.paramKey;
        const val = inp.value.trim();
        const target = ncState.parsed.master_parameters || ncState.parsed.parameters;
        target[key].value = val === "" ? null : Number(val);
      });
    });
    root.querySelector("#nc-run-check")?.addEventListener("click", () => runComplianceCheck(root));
  }

  function render(root) {
    if (ncState.step === 2 && ncState.parsed) {
      renderStep2(root);
    } else {
      renderStep1(root);
    }
  }

  return {
    mount(root) {
      loadPacks(root);
    },
  };
}
