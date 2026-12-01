import { showToast } from "./api.js?v=6";

function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

const TYPE_COLORS = {
  ROOM: "#2563eb",
  ROAD: "#0d9488",
  PASSAGE: "#7c3aed",
  STAIR: "#d97706",
  LIFT: "#0284c7",
  PARKING: "#16a34a",
  LEVEL: "#ca8a04",
  TITLE_BLOCK: "#475569",
};

export function createParserDebugView(onOpenSource = null) {
  const dState = {
    file: null,
    loading: false,
    data: null,
    showFacts: true,
    showNotRecognised: false,
    showFindings: true,
    showNotExpected: false,
    prefill: null,
    gate: {
      sheet_type: "master_plan",
      package_building: "",
      floor_or_level: "",
      occupancy_group: "Not sure: ask senior",
      num_floors: "",
      height_m: "",
      sprinklered: "not_known",
      occupants: "",
      construction_type: "",
      plot_area: "",
      road_width: "",
    },
    selectedFactId: null,
    selectedFindingNo: null,
    activeTypeFilter: "ALL",
    zoom: 1.0,
    panX: 0,
    panY: 0,
    dragging: false,
    dragStartX: 0,
    dragStartY: 0,
  };

  async function prefillPdf(file, root) {
    try {
      const fd = new FormData();
      fd.append("file", file);
      const resp = await fetch("/api/debug/prefill", { method: "POST", body: fd });
      if (!resp.ok) return;
      const meta = await resp.json();
      dState.prefill = meta;
      dState.gate.sheet_type = meta.sheet_type || "other";
      dState.gate.package_building = meta.package_building || "";
      dState.gate.floor_or_level = meta.floor_or_level || "";
      dState.gate.occupants = meta.occupants_prefill ? String(meta.occupants_prefill) : "";
    } catch (_) {}
    render(root);
  }

  async function analyzePdf(root) {
    if (!dState.file) {
      showToast("Select a drawing PDF first.", true);
      return;
    }
    dState.loading = true;
    render(root);
    try {
      const fd = new FormData();
      fd.append("file", dState.file);
      for (const [k, v] of Object.entries(dState.gate)) {
        if (v !== undefined && v !== null) fd.append(k, String(v));
      }
      const resp = await fetch("/api/debug/analyze", { method: "POST", body: fd });
      const payload = await resp.json();
      if (!resp.ok) {
        throw new Error(payload.detail || payload.error || "Failed to analyze PDF.");
      }
      dState.data = payload;
      dState.zoom = 1.0;
      dState.panX = 0;
      dState.panY = 0;
      dState.selectedFactId = null;
      dState.selectedFindingNo = null;
      showToast(`Parsed ${payload.facts.length} facts and ${payload.findings.length} findings in ${payload.duration_ms} ms.`);
    } catch (err) {
      showToast(err.message, true);
    } finally {
      dState.loading = false;
      render(root);
    }
  }

  function applyTransform(root) {
    const stage = root.querySelector("#dbg-stage");
    if (stage) {
      stage.style.transform = `translate(${dState.panX}px, ${dState.panY}px) scale(${dState.zoom})`;
    }
    const zLbl = root.querySelector("#dbg-zoom-label");
    if (zLbl) zLbl.textContent = `${Math.round(dState.zoom * 100)}%`;
  }

  function centerOnBbox(bbox, root) {
    const viewport = root.querySelector("#dbg-viewport");
    const img = root.querySelector("#dbg-page-img");
    if (!viewport || !img || !dState.data || !bbox) return;

    const baseW = img.clientWidth || viewport.clientWidth;
    const baseH = img.clientHeight || (baseW * dState.data.page_height) / dState.data.page_width;
    const scaleX = baseW / dState.data.page_width;
    const scaleY = baseH / dState.data.page_height;

    const cx = ((bbox[0] + bbox[2]) * 0.5) * scaleX;
    const cy = ((bbox[1] + bbox[3]) * 0.5) * scaleY;

    dState.zoom = Math.max(dState.zoom, 2.4);
    dState.panX = viewport.clientWidth * 0.5 - cx * dState.zoom;
    dState.panY = viewport.clientHeight * 0.5 - cy * dState.zoom;
    applyTransform(root);
  }

  function renderOverlaySvg() {
    const d = dState.data;
    if (!d) return "";
    const pw = d.page_width || 1191;
    const ph = d.page_height || 842;
    const strokeBase = Math.max(0.9, pw / 1400);
    const fFont = Math.max(10, pw / 150);

    const nrRects = dState.showNotRecognised
      ? (d.not_recognised || [])
          .map((nr) => {
            const [x0, y0, x1, y1] = nr.bbox;
            return `<rect x="${x0}" y="${y0}" width="${Math.max(1, x1 - x0)}" height="${Math.max(1, y1 - y0)}"
              fill="rgba(100,116,139,0.06)" stroke="#64748b" stroke-width="${strokeBase * 0.8}" stroke-dasharray="4 3"
              data-tip="${escapeHtml(`NOT RECOGNISED | ${nr.source_text}`)}" />`;
          })
          .join("")
      : "";

    const factRects = dState.showFacts
      ? (d.facts || [])
          .filter((f) => dState.activeTypeFilter === "ALL" || f.fact_type === dState.activeTypeFilter)
          .map((f) => {
            const [x0, y0, x1, y1] = f.bbox;
            const col = TYPE_COLORS[f.fact_type] || "#2563eb";
            const isSel = dState.selectedFactId === f.id;
            const sw = isSel ? strokeBase * 2.5 : strokeBase;
            const tip = `${f.fact_type} | ${f.value} ${f.unit} | conf ${f.confidence} | ${f.source_text}`;
            return `<rect x="${x0}" y="${y0}" width="${Math.max(1, x1 - x0)}" height="${Math.max(1, y1 - y0)}"
              fill="transparent" stroke="${col}" stroke-width="${sw}"
              data-tip="${escapeHtml(tip)}" data-svg-fact="${escapeHtml(f.id)}" />`;
          })
          .join("")
      : "";

    const findingMarks = dState.showFindings
      ? (d.findings || [])
          .filter((fn) => Array.isArray(fn.bbox) && fn.bbox.length === 4)
          .map((fn) => {
            const [x0, y0, x1, y1] = fn.bbox;
            const isSel = dState.selectedFindingNo === fn.finding_no;
            const sw = isSel ? strokeBase * 3.0 : strokeBase * 1.8;
            const pad = strokeBase * 3.0;
            const bx0 = x0 - pad;
            const by0 = y0 - pad;
            const bw = Math.max(4, x1 - x0 + pad * 2);
            const bh = Math.max(4, y1 - y0 + pad * 2);
            const tip = `${fn.finding_no} [${fn.status}] | ${fn.what_found} | ${fn.what_missing}`;
            const tagW = fFont * 3.1;
            const tagH = fFont * 1.35;
            const tx = Math.min(pw - tagW - 2, bx0 + bw + 3);
            const ty = Math.max(2, by0);
            return `
              <g data-tip="${escapeHtml(tip)}">
                <rect x="${bx0}" y="${by0}" width="${bw}" height="${bh}" fill="rgba(220,38,38,0.06)" stroke="#dc2626" stroke-width="${sw}" />
                <rect x="${tx}" y="${ty}" width="${tagW}" height="${tagH}" fill="#dc2626" rx="2" />
                <text x="${tx + 3}" y="${ty + fFont * 1.02}" fill="#ffffff" font-size="${fFont}" font-weight="700" font-family="sans-serif">${escapeHtml(fn.finding_no)}</text>
              </g>
            `;
          })
          .join("")
      : "";

    return `
      <svg class="pdf-overlay" viewBox="0 0 ${pw} ${ph}" preserveAspectRatio="xMidYMid meet" style="pointer-events:auto;">
        ${nrRects}
        ${factRects}
        ${findingMarks}
      </svg>
    `;
  }

  function renderSideList() {
    const d = dState.data;
    if (!d) return `<div class="empty-state">Upload a PDF above to inspect extracted facts and findings.</div>`;

    const grouped = {};
    for (const f of d.facts || []) {
      if (!grouped[f.fact_type]) grouped[f.fact_type] = [];
      grouped[f.fact_type].push(f);
    }

    const allFindings = d.findings || [];
    const activeFindings = allFindings.filter((fn) => fn.missing_reason !== "NOT_EXPECTED_ON_SHEET");
    const collapsedFindings = allFindings.filter((fn) => fn.missing_reason === "NOT_EXPECTED_ON_SHEET");

    const renderFindingCard = (fn, isGreyed = false) => {
      const active = dState.selectedFindingNo === fn.finding_no ? "is-selected" : "";
      const style = isGreyed ? "opacity:0.65;background:#f8fafc;" : "";
      const label = fn.status_label || fn.status;
      const srcLink = fn.page_number_nbc
        ? `<a href="#" class="badge badge-neutral" data-open-nbc-page="${fn.page_number_nbc}" data-open-nbc-clause="${escapeHtml(fn.clause_id || "")}">${escapeHtml(fn.source_ref || "")}</a>`
        : `<span class="badge badge-neutral">${escapeHtml(fn.source_ref || fn.source_tag || "Local rule")}</span>`;
      return `
        <div class="clause-item ${active}" style="${style}" data-click-finding="${escapeHtml(fn.finding_no)}">
          <div class="clause-item-top">
            <span class="badge badge-fail">${escapeHtml(fn.finding_no)}</span>
            <span class="badge ${fn.status === "REVIEW_REQUIRED" ? "badge-warn" : "badge-info"}">${escapeHtml(label)}</span>
            ${srcLink}
          </div>
          <div class="clause-item-title">${escapeHtml(fn.checklist_item)}</div>
          <div class="clause-item-snippet">${escapeHtml(fn.what_found)} &middot; ${escapeHtml(fn.what_missing)}</div>
        </div>
      `;
    };

    const findingsHtml = `
      <div class="dbg-group">
        <div class="dbg-group-title" style="color:#dc2626;">Findings (${activeFindings.length})</div>
        ${activeFindings.map((fn) => renderFindingCard(fn, false)).join("")}
        ${
          collapsedFindings.length
            ? `<div style="margin-top:6px;">
                 <button type="button" class="btn btn-sm" id="dbg-tog-not-expected">
                   ${dState.showNotExpected ? "Hide" : "Show"} ${collapsedFindings.length} not expected on this sheet
                 </button>
                 ${dState.showNotExpected ? collapsedFindings.map((fn) => renderFindingCard(fn, true)).join("") : ""}
               </div>`
            : ""
        }
      </div>
    `;

    const groupsHtml = Object.entries(grouped)
      .filter(([ftype]) => dState.activeTypeFilter === "ALL" || dState.activeTypeFilter === ftype)
      .map(([ftype, list]) => {
        const col = TYPE_COLORS[ftype] || "#2563eb";
        return `
          <div class="dbg-group">
            <div class="dbg-group-title">
              <span style="display:inline-block;width:10px;height:10px;border-radius:2px;background:${col};margin-right:6px;"></span>
              ${escapeHtml(ftype)} (${list.length})
            </div>
            ${list
              .map((f) => {
                const active = dState.selectedFactId === f.id ? "is-selected" : "";
                return `
                  <button type="button" class="clause-item ${active}" data-click-fact="${escapeHtml(f.id)}">
                    <div class="clause-item-top">
                      <strong>${escapeHtml(String(f.value))} ${escapeHtml(f.unit)}</strong>
                      <span class="muted" style="font-size:11px;">conf ${f.confidence}</span>
                    </div>
                    <div class="clause-item-snippet">${escapeHtml(f.source_text)}</div>
                  </button>
                `;
              })
              .join("")}
          </div>
        `;
      })
      .join("");

    return findingsHtml + groupsHtml;
  }

  function render(root) {
    const d = dState.data;
    const typeCounts = d?.counts_by_type || {};

    root.innerHTML = `
      <div class="card compact-banner">
        <div class="ingest-row">
          <div class="page-nav" style="flex-wrap:wrap;">
            <input type="file" id="dbg-file-input" accept=".pdf" />
            <button type="button" class="btn btn-primary btn-sm" id="dbg-analyze-btn" ${dState.loading || !dState.file ? "disabled" : ""}>
              ${dState.loading ? "Parsing..." : "Analyze PDF"}
            </button>
            ${
              d
                ? `<span class="badge badge-pass">${d.facts.length} facts</span>
                   <span class="badge badge-neutral">${d.not_recognised.length} not recognised</span>
                   <span class="badge badge-fail">${d.findings.length} findings</span>
                   <span class="muted" style="font-size:12px;">${d.duration_ms} ms</span>`
                : ""
            }
          </div>
          ${
            d
              ? `<div class="page-nav">
                   <a class="btn btn-primary btn-sm" href="${escapeHtml(d.pdf_download_url)}" target="_blank">Download marked PDF</a>
                   <a class="btn btn-sm" href="${escapeHtml(d.excel_download_url)}" target="_blank">Download Excel</a>
                 </div>`
              : ""
          }
        </div>
        ${
          dState.file
            ? `<details class="advanced-box" style="margin-top:8px;" ${!d ? "open" : ""}>
                 <summary>Sheet &amp; Building Gate (confirm before running checks)</summary>
                 <div class="form-grid" style="margin-top:8px;grid-template-columns:repeat(4,minmax(0,1fr));">
                   <label class="field">
                     <span class="field-label">Sheet Type</span>
                     <select id="dbg-sheet-type" class="input">
                       <option value="master_plan" ${dState.gate.sheet_type === "master_plan" ? "selected" : ""}>Master Plan</option>
                       <option value="floor_plan" ${dState.gate.sheet_type === "floor_plan" ? "selected" : ""}>Floor Plan</option>
                       <option value="road_section" ${dState.gate.sheet_type === "road_section" ? "selected" : ""}>Road Section</option>
                       <option value="elevation" ${dState.gate.sheet_type === "elevation" ? "selected" : ""}>Elevation</option>
                       <option value="section" ${dState.gate.sheet_type === "section" ? "selected" : ""}>Section</option>
                       <option value="schedule" ${dState.gate.sheet_type === "schedule" ? "selected" : ""}>Schedule</option>
                       <option value="other" ${dState.gate.sheet_type === "other" ? "selected" : ""}>Other</option>
                     </select>
                   </label>
                   <label class="field">
                     <span class="field-label">Package / Building</span>
                     <input type="text" id="dbg-pkg" class="input" value="${escapeHtml(dState.gate.package_building)}" placeholder="e.g. 06 - Kitchen and Dining" />
                   </label>
                   <label class="field">
                     <span class="field-label">Floor / Level</span>
                     <input type="text" id="dbg-floor" class="input" value="${escapeHtml(dState.gate.floor_or_level)}" placeholder="e.g. Ground Floor" />
                   </label>
                   <label class="field">
                     <span class="field-label">Occupancy Group</span>
                     <select id="dbg-occ" class="input">
                       <option value="Not sure: ask senior" ${dState.gate.occupancy_group === "Not sure: ask senior" ? "selected" : ""}>Not sure: ask senior</option>
                       <option value="Group A - Residential" ${dState.gate.occupancy_group === "Group A - Residential" ? "selected" : ""}>Group A - Residential</option>
                       <option value="Group D - Assembly" ${dState.gate.occupancy_group === "Group D - Assembly" ? "selected" : ""}>Group D - Assembly</option>
                       <option value="Group E - Business" ${dState.gate.occupancy_group === "Group E - Business" ? "selected" : ""}>Group E - Business</option>
                       <option value="Accessory / Utility" ${dState.gate.occupancy_group === "Accessory / Utility" ? "selected" : ""}>Accessory / Utility</option>
                     </select>
                   </label>
                   <label class="field">
                     <span class="field-label">No. of Floors</span>
                     <input type="text" id="dbg-floors" class="input" value="${escapeHtml(dState.gate.num_floors)}" placeholder="Leave blank if unknown" />
                   </label>
                   <label class="field">
                     <span class="field-label">Height (m)</span>
                     <input type="text" id="dbg-height" class="input" value="${escapeHtml(dState.gate.height_m)}" placeholder="Leave blank if unknown" />
                   </label>
                   <label class="field">
                     <span class="field-label">Sprinklered</span>
                     <select id="dbg-sprinkler" class="input">
                       <option value="not_known" ${dState.gate.sprinklered === "not_known" ? "selected" : ""}>Not known</option>
                       <option value="yes" ${dState.gate.sprinklered === "yes" ? "selected" : ""}>Yes</option>
                       <option value="no" ${dState.gate.sprinklered === "no" ? "selected" : ""}>No</option>
                     </select>
                   </label>
                   <label class="field">
                     <span class="field-label">Occupants ${dState.prefill?.occupants_source ? `(from "${escapeHtml(dState.prefill.occupants_source)}")` : ""}</span>
                     <input type="text" id="dbg-occupants" class="input" value="${escapeHtml(dState.gate.occupants)}" placeholder="Leave blank if unknown" />
                   </label>
                 </div>
               </details>`
            : ""
        }
      </div>

      ${
        d
          ? `<div class="card compact-banner">
               <div class="ingest-row">
                 <div class="page-nav" style="flex-wrap:wrap;">
                   <label class="toggle-chip" style="height:30px;font-size:12px;">
                     <input type="checkbox" id="dbg-tog-facts" ${dState.showFacts ? "checked" : ""} />
                     <span>Show Fact Boxes</span>
                   </label>
                   <label class="toggle-chip" style="height:30px;font-size:12px;">
                     <input type="checkbox" id="dbg-tog-nr" ${dState.showNotRecognised ? "checked" : ""} />
                     <span>Not Recognised (${d.not_recognised.length})</span>
                   </label>
                   <label class="toggle-chip" style="height:30px;font-size:12px;">
                     <input type="checkbox" id="dbg-tog-findings" ${dState.showFindings ? "checked" : ""} />
                     <span>Red Findings (F-01...)</span>
                   </label>
                   <select id="dbg-type-filter" class="input" style="height:30px;font-size:12px;">
                     <option value="ALL" ${dState.activeTypeFilter === "ALL" ? "selected" : ""}>All Fact Types</option>
                     ${Object.entries(typeCounts)
                       .map(([k, v]) => `<option value="${escapeHtml(k)}" ${dState.activeTypeFilter === k ? "selected" : ""}>${escapeHtml(k)} (${v})</option>`)
                       .join("")}
                   </select>
                 </div>
                 <div class="zoom-controls">
                   <button type="button" class="zoom-btn" id="dbg-zoom-out">-</button>
                   <span class="zoom-btn" id="dbg-zoom-label" style="cursor:default;">${Math.round(dState.zoom * 100)}%</span>
                   <button type="button" class="zoom-btn" id="dbg-zoom-in">+</button>
                   <button type="button" class="zoom-btn" id="dbg-zoom-reset">Reset</button>
                 </div>
               </div>
             </div>`
          : ""
      }

      <div class="split-pane" style="grid-template-columns: 330px minmax(0, 1fr);">
        <div class="card pane-left">
          <div class="pane-header">
            <h2 class="card-title">Extracted Facts &amp; Findings</h2>
          </div>
          <div class="results-list">
            ${renderSideList()}
          </div>
        </div>

        <div class="card pane-right" style="padding:0;overflow:hidden;position:relative;">
          ${
            d
              ? `<div id="dbg-viewport" class="debug-viewport">
                   <div id="dbg-stage" class="debug-stage" style="transform: translate(${dState.panX}px, ${dState.panY}px) scale(${dState.zoom});">
                     <img id="dbg-page-img" src="${escapeHtml(d.image_url)}" alt="Debug Page 1" class="pdf-page-img" style="display:block;max-width:100%;height:auto;" />
                     ${renderOverlaySvg()}
                   </div>
                   <div id="dbg-tooltip" class="debug-tooltip" style="display:none;"></div>
                 </div>`
              : `<div class="empty-state" style="padding:48px;">Upload <code>A1_1_Master_Plan.pdf</code> above and click <strong>Analyze PDF</strong> to inspect every extracted box and finding.</div>`
          }
        </div>
      </div>
    `;

    bindEvents(root);
  }

  function bindEvents(root) {
    root.querySelector("#dbg-file-input")?.addEventListener("change", (e) => {
      dState.file = e.target.files?.[0] || null;
      if (dState.file) {
        prefillPdf(dState.file, root);
      } else {
        render(root);
      }
    });
    root.querySelector("#dbg-sheet-type")?.addEventListener("change", (e) => { dState.gate.sheet_type = e.target.value; });
    root.querySelector("#dbg-pkg")?.addEventListener("input", (e) => { dState.gate.package_building = e.target.value; });
    root.querySelector("#dbg-floor")?.addEventListener("input", (e) => { dState.gate.floor_or_level = e.target.value; });
    root.querySelector("#dbg-occ")?.addEventListener("change", (e) => { dState.gate.occupancy_group = e.target.value; });
    root.querySelector("#dbg-floors")?.addEventListener("input", (e) => { dState.gate.num_floors = e.target.value; });
    root.querySelector("#dbg-height")?.addEventListener("input", (e) => { dState.gate.height_m = e.target.value; });
    root.querySelector("#dbg-sprinkler")?.addEventListener("change", (e) => { dState.gate.sprinklered = e.target.value; });
    root.querySelector("#dbg-occupants")?.addEventListener("input", (e) => { dState.gate.occupants = e.target.value; });
    root.querySelector("#dbg-tog-not-expected")?.addEventListener("click", () => {
      dState.showNotExpected = !dState.showNotExpected;
      render(root);
    });
    root.querySelectorAll("[data-open-nbc-page]").forEach((lnk) => {
      lnk.addEventListener("click", (e) => {
        e.preventDefault();
        e.stopPropagation();
        const pg = Number(lnk.dataset.openNbcPage);
        const cl = lnk.dataset.openNbcClause || null;
        if (pg && onOpenSource) onOpenSource(pg, cl);
      });
    });
    root.querySelector("#dbg-analyze-btn")?.addEventListener("click", () => analyzePdf(root));

    root.querySelector("#dbg-tog-facts")?.addEventListener("change", (e) => {
      dState.showFacts = e.target.checked;
      render(root);
    });
    root.querySelector("#dbg-tog-nr")?.addEventListener("change", (e) => {
      dState.showNotRecognised = e.target.checked;
      render(root);
    });
    root.querySelector("#dbg-tog-findings")?.addEventListener("change", (e) => {
      dState.showFindings = e.target.checked;
      render(root);
    });
    root.querySelector("#dbg-type-filter")?.addEventListener("change", (e) => {
      dState.activeTypeFilter = e.target.value;
      render(root);
    });

    root.querySelector("#dbg-zoom-in")?.addEventListener("click", () => {
      dState.zoom = Math.min(8.0, +(dState.zoom * 1.25).toFixed(2));
      applyTransform(root);
    });
    root.querySelector("#dbg-zoom-out")?.addEventListener("click", () => {
      dState.zoom = Math.max(0.5, +(dState.zoom / 1.25).toFixed(2));
      applyTransform(root);
    });
    root.querySelector("#dbg-zoom-reset")?.addEventListener("click", () => {
      dState.zoom = 1.0;
      dState.panX = 0;
      dState.panY = 0;
      applyTransform(root);
    });

    root.querySelectorAll("[data-click-fact]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const fid = btn.dataset.clickFact;
        const found = (dState.data?.facts || []).find((f) => f.id === fid);
        if (found) {
          dState.selectedFactId = fid;
          dState.selectedFindingNo = null;
          render(root);
          centerOnBbox(found.bbox, root);
        }
      });
    });

    root.querySelectorAll("[data-click-finding]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const fno = btn.dataset.clickFinding;
        const found = (dState.data?.findings || []).find((f) => f.finding_no === fno);
        if (found) {
          dState.selectedFindingNo = fno;
          dState.selectedFactId = null;
          render(root);
          if (found.bbox) centerOnBbox(found.bbox, root);
        }
      });
    });

    const viewport = root.querySelector("#dbg-viewport");
    const tooltip = root.querySelector("#dbg-tooltip");
    if (viewport) {
      viewport.addEventListener("wheel", (e) => {
        e.preventDefault();
        const factor = e.deltaY < 0 ? 1.15 : 1 / 1.15;
        dState.zoom = Math.max(0.5, Math.min(8.0, +(dState.zoom * factor).toFixed(2)));
        applyTransform(root);
      }, { passive: false });

      viewport.addEventListener("mousedown", (e) => {
        dState.dragging = true;
        dState.dragStartX = e.clientX - dState.panX;
        dState.dragStartY = e.clientY - dState.panY;
        viewport.style.cursor = "grabbing";
      });

      window.addEventListener("mousemove", (e) => {
        if (!dState.dragging) return;
        dState.panX = e.clientX - dState.dragStartX;
        dState.panY = e.clientY - dState.dragStartY;
        applyTransform(root);
      });

      window.addEventListener("mouseup", () => {
        if (dState.dragging) {
          dState.dragging = false;
          viewport.style.cursor = "grab";
        }
      });

      viewport.addEventListener("mousemove", (e) => {
        if (!tooltip || dState.dragging) return;
        const target = e.target.closest("[data-tip]");
        if (target) {
          const rect = viewport.getBoundingClientRect();
          tooltip.textContent = target.getAttribute("data-tip");
          tooltip.style.display = "block";
          tooltip.style.left = `${Math.min(rect.width - 280, Math.max(8, e.clientX - rect.left + 12))}px`;
          tooltip.style.top = `${Math.max(8, e.clientY - rect.top + 12)}px`;
        } else {
          tooltip.style.display = "none";
        }
      });
    }
  }

  return {
    mount(root) {
      render(root);
    },
  };
}
