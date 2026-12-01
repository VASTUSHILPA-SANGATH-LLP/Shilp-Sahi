import { apiFetch, showToast } from "./api.js";

function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

const PRIORITY_JUMPS = [
  { label: "Part F: Fire & Life Safety", page: 2766 },
  { label: "Part D-1: Lighting & Nat. Vent", page: 1569 },
  { label: "Part E-2: Drainage & Sanitation", page: 2591 },
  { label: "Part E-1: Water Supply", page: 2520 },
  { label: "Part D-5: Lifts & Parking", page: 2222 },
  { label: "Part E-3: Solid Waste", page: 2685 },
];

export function createSourceViewer(onRulesChanged) {
  const svState = {
    query: "",
    partFilter: "",
    onlyVisual: false,
    results: [],
    elapsedMs: null,
    selectedClause: null,
    pageNum: 2766,
    pageDetail: null,
    parts: [],
    ingestStatus: null,
    pollTimer: null,
    zoomed: false,
    loadingSearch: false,
    loadingPage: false,
  };

  async function loadSections() {
    try {
      const data = await apiFetch("/api/source/sections");
      svState.parts = data.parts || [];
    } catch {
      svState.parts = [];
    }
  }

  async function refreshIngestStatus(renderFn) {
    try {
      svState.ingestStatus = await apiFetch("/api/ingest/status");
      if (svState.ingestStatus.running) {
        if (!svState.pollTimer) {
          svState.pollTimer = setInterval(async () => {
            await refreshIngestStatus(renderFn);
          }, 1000);
        }
      } else if (svState.pollTimer) {
        clearInterval(svState.pollTimer);
        svState.pollTimer = null;
        await loadSections();
        onRulesChanged?.();
      }
      renderFn();
    } catch {
      // ignore transient errors
    }
  }

  async function startIngest(force, renderFn) {
    try {
      await apiFetch("/api/ingest/start", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ force }),
      });
      showToast(force ? "Re-indexing NBC 2026 PDF..." : "Started NBC 2026 PDF ingestion...");
      await refreshIngestStatus(renderFn);
    } catch (err) {
      showToast(err.message, true);
    }
  }

  async function runSearch(renderFn) {
    const q = svState.query.trim();
    if (!q && !svState.onlyVisual && !svState.partFilter) {
      svState.results = [];
      svState.elapsedMs = null;
      renderFn();
      return;
    }
    svState.loadingSearch = true;
    renderFn();
    try {
      const params = new URLSearchParams({ limit: "30" });
      if (q) params.set("q", q);
      if (svState.partFilter) params.set("part", svState.partFilter);
      if (svState.onlyVisual) params.set("only_visual", "true");
      const data = await apiFetch(`/api/source/search?${params.toString()}`);
      svState.results = data.results || [];
      svState.elapsedMs = data.elapsed_ms;
      if (svState.results.length > 0) {
        svState.selectedClause = svState.results[0];
        await loadPage(svState.results[0].page_num, renderFn);
      }
    } catch (err) {
      showToast(err.message, true);
    } finally {
      svState.loadingSearch = false;
      renderFn();
    }
  }

  async function loadPage(pageNum, renderFn) {
    const p = Math.max(1, Number(pageNum) || 1);
    svState.pageNum = p;
    svState.pageDetail = null;
    svState.loadingPage = true;
    renderFn();
    try {
      const qs = svState.onlyVisual ? "?only_visual=true" : "";
      svState.pageDetail = await apiFetch(`/api/source/page/${p}${qs}`);
    } catch {
      svState.pageDetail = null;
    } finally {
      svState.loadingPage = false;
      renderFn();
    }
  }

  async function createDraftFromClause(clause) {
    try {
      const res = await apiFetch("/api/source/create-rule-draft", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          clause_id: clause.id,
          clause_no: clause.clause_no,
          heading: clause.heading || "",
          text: clause.text || "",
          page_num: clause.page_num,
          volume: clause.volume || "",
          part: clause.part || "",
          section: clause.section || "",
          has_table: Boolean(clause.has_table),
          has_figure: Boolean(clause.has_figure),
        }),
      });
      showToast(res.message);
      onRulesChanged?.();
    } catch (err) {
      showToast(err.message, true);
    }
  }

  function renderIngestBanner() {
    const st = svState.ingestStatus;
    const meta = st?.meta;
    const running = st?.running;
    const pct = st?.percent ?? (meta ? 100 : 0);

    if (running) {
      return `
        <div class="card ingest-banner">
          <div class="ingest-row">
            <div>
              <strong>Indexing NBC 2026 PDF</strong>
              <span class="muted"> — ${escapeHtml(st.phase)}</span>
            </div>
            <span class="badge badge-info">${pct}%</span>
          </div>
          <div class="progress-track">
            <div class="progress-fill" style="width:${pct}%"></div>
          </div>
        </div>
      `;
    }

    if (!meta) {
      return `
        <div class="card ingest-banner">
          <div class="ingest-row">
            <div>
              <h2 class="card-title">NBC 2026 PDF Not Indexed Yet</h2>
              <p class="card-desc">Run one-time parallel extraction into SQLite FTS5 to enable sub-200 ms clause search and page viewing.</p>
            </div>
            <button type="button" class="btn btn-primary" id="btn-ingest-start">Index NBC PDF Now</button>
          </div>
        </div>
      `;
    }

    return `
      <div class="card compact-banner">
        <div class="ingest-row">
          <div class="meta-inline">
            <span class="badge badge-pass">Indexed</span>
            <span><strong>${meta.page_count.toLocaleString()}</strong> pages</span>
            <span><strong>${meta.clause_count.toLocaleString()}</strong> clauses</span>
            <span><strong>${(meta.table_region_count ?? 0).toLocaleString()}</strong> tables</span>
            <span><strong>${(meta.figure_region_count ?? 0).toLocaleString()}</strong> figures</span>
            <span class="muted">(${meta.duration_sec}s)</span>
          </div>
          <button type="button" class="btn btn-sm" id="btn-ingest-force">Re-index PDF</button>
        </div>
      </div>
    `;
  }

  function renderVisualBadges(clause) {
    const parts = [];
    if (clause?.has_table) parts.push(`<span class="badge badge-table">Table</span>`);
    if (clause?.has_figure) parts.push(`<span class="badge badge-figure">Figure</span>`);
    return parts.join(" ");
  }

  function renderClauseProse(text) {
    const paragraphs = String(text || "")
      .split(/\n{2,}/)
      .map((p) => p.trim())
      .filter(Boolean);
    if (paragraphs.length === 0) return "";
    return `
      <div class="clause-prose">
        ${paragraphs
          .map((p) => {
            if (p === "[Table: see page image]" || p === "[Figure: see page image]") {
              return `<p class="prose-placeholder">${escapeHtml(p)}</p>`;
            }
            return `<p>${escapeHtml(p)}</p>`;
          })
          .join("")}
      </div>
    `;
  }

  function renderOverlaySvg(pageInfo, regions, selectedClause) {
    if (!pageInfo || Number(pageInfo.page_num) !== Number(svState.pageNum)) {
      return "";
    }
    const pw = pageInfo.page_width || 595.0;
    const ph = pageInfo.page_height || 842.0;

    const clauseBoxes = (selectedClause?.bboxes || []).filter(
      (b) => Number(b.page_num) === Number(svState.pageNum)
    );

    const clauseRects = clauseBoxes
      .map((item) => {
        const [x0, y0, x1, y1] = item.bbox || [0, 0, 0, 0];
        return `<rect x="${x0}" y="${y0}" width="${Math.max(1, x1 - x0)}" height="${Math.max(1, y1 - y0)}" fill="none" class="hl-clause" rx="2" />`;
      })
      .join("");

    // Render strictly one border-only rect per unique table/figure bbox (no fills, no text labels)
    const seen = new Set();
    const regionRects = (regions || [])
      .filter((reg) => {
        const b = reg.bbox || [];
        if (b.length !== 4) return false;
        const key = `${reg.region_type}:${b.map((v) => Math.round(v)).join(",")}`;
        if (seen.has(key)) return false;
        seen.add(key);
        return true;
      })
      .map((reg) => {
        const [x0, y0, x1, y1] = reg.bbox;
        const cls = reg.region_type === "table" ? "hl-table" : "hl-figure";
        return `<rect x="${x0}" y="${y0}" width="${Math.max(1, x1 - x0)}" height="${Math.max(1, y1 - y0)}" fill="none" class="${cls}" rx="2" />`;
      })
      .join("");

    return `
      <svg class="pdf-overlay" viewBox="0 0 ${pw} ${ph}" preserveAspectRatio="xMidYMid meet" aria-hidden="true">
        ${clauseRects}
        ${regionRects}
      </svg>
    `;
  }

  function render(root) {
    const isIngested = Boolean(svState.ingestStatus?.meta);

    root.innerHTML = `
      ${renderIngestBanner()}

      <div class="card search-bar-card">
        <form id="sv-search-form" class="search-form">
          <input
            type="text"
            id="sv-query"
            class="input flex-1"
            placeholder="Search NBC clauses or terms (e.g. 4.4.2.4.3, staircase width, travel distance, water closet)..."
            value="${escapeHtml(svState.query)}"
          />
          <select id="sv-part" class="input select-part">
            <option value="">All Parts</option>
            ${svState.parts.map((p) => `<option value="${escapeHtml(p)}" ${svState.partFilter === p ? "selected" : ""}>${escapeHtml(p)}</option>`).join("")}
          </select>
          <label class="toggle-chip">
            <input type="checkbox" id="sv-only-visual" ${svState.onlyVisual ? "checked" : ""} />
            <span>Tables and figures only</span>
          </label>
          <button type="submit" class="btn btn-primary" ${!isIngested ? "disabled" : ""}>Search</button>
        </form>
        <div class="quick-jumps">
          <span class="muted">Quick jump:</span>
          ${PRIORITY_JUMPS.map(
            (j) => `<button type="button" class="chip-btn" data-jump-page="${j.page}">${escapeHtml(j.label)} (p.${j.page})</button>`
          ).join("")}
          ${svState.elapsedMs !== null ? `<span class="badge badge-info ml-auto">${svState.results.length} hits in ${svState.elapsedMs} ms</span>` : ""}
        </div>
      </div>

      <div class="split-pane">
        <div class="card pane-left">
          <div class="pane-header">
            <h2 class="card-title">Search Results &amp; Page Clauses</h2>
          </div>
          <div id="sv-results-list" class="results-list">
            ${renderLeftList(isIngested)}
          </div>
        </div>

        <div class="card pane-right">
          ${renderRightDetail(isIngested)}
        </div>
      </div>
    `;

    bindEvents(root);
  }

  function renderLeftList(isIngested) {
    if (!isIngested) {
      return `<div class="empty-state">Index the NBC PDF above to browse and search clauses.</div>`;
    }
    if (svState.loadingSearch) {
      return `<div class="empty-state">Searching clauses...</div>`;
    }
    const list = svState.results.length > 0 ? svState.results : svState.pageDetail?.clauses || [];
    if (list.length === 0) {
      return `<div class="empty-state">${svState.query || svState.onlyVisual ? "No matching clauses found." : "Enter a search query or click a Quick Jump section."}</div>`;
    }
    return list
      .map((c) => {
        const active = svState.selectedClause?.id === c.id ? "is-selected" : "";
        const snippetHtml = c.snippet || escapeHtml((c.text || "").slice(0, 220));
        return `
          <button type="button" class="clause-item ${active}" data-clause-id="${c.id}">
            <div class="clause-item-top">
              <div class="clause-badges">
                <span class="badge badge-info">Clause ${escapeHtml(c.clause_no)}</span>
                ${renderVisualBadges(c)}
              </div>
              <span class="muted">p. ${c.page_num}</span>
            </div>
            <div class="clause-item-title">${escapeHtml(c.heading || "Untitled clause")}</div>
            <div class="clause-item-path">${escapeHtml(c.section_path || c.part || "")}</div>
            <div class="clause-item-snippet">${snippetHtml}</div>
          </button>
        `;
      })
      .join("");
  }

  function renderRightDetail(isIngested) {
    if (!isIngested) {
      return `<div class="empty-state">Page viewer and clause inspection will appear after indexing.</div>`;
    }
    const sel = svState.selectedClause;
    const totalPages = svState.pageDetail?.total_pages || 2999;
    const pageInfo = svState.pageDetail?.page;
    const regions = svState.pageDetail?.regions || [];
    const showVisualNote = Boolean(sel?.has_table || sel?.has_figure);

    return `
      <div class="pane-header">
        <div>
          <div class="clause-badges">
            <h2 class="card-title">${sel ? `Clause ${escapeHtml(sel.clause_no)} — ${escapeHtml(sel.heading || "")}` : `Page ${svState.pageNum}`}</h2>
            ${sel ? renderVisualBadges(sel) : ""}
          </div>
          <p class="card-desc">${sel ? escapeHtml(sel.section_path || sel.part || "") : escapeHtml(pageInfo?.part || "")}</p>
        </div>
        ${sel ? `<button type="button" class="btn btn-primary" id="btn-create-draft">Create Rule from Clause</button>` : ""}
      </div>

      ${showVisualNote ? `<div class="alert-warn">Values are in the table. Read them on the page image.</div>` : ""}

      ${sel ? renderClauseProse(sel.text) : ""}

      <div class="page-viewer-bar">
        <div class="page-nav">
          <button type="button" class="btn btn-sm" id="btn-prev-page" ${svState.pageNum <= 1 ? "disabled" : ""}>Prev Page</button>
          <form id="sv-page-jump" class="inline-form">
            <span>Page</span>
            <input type="number" id="sv-page-input" class="input input-page" min="1" max="${totalPages}" value="${svState.pageNum}" />
            <span class="muted">/ ${totalPages}</span>
          </form>
          <button type="button" class="btn btn-sm" id="btn-next-page" ${svState.pageNum >= totalPages ? "disabled" : ""}>Next Page</button>
        </div>
        <div class="overlay-legend">
          <span class="legend-item"><i class="swatch swatch-clause"></i>Clause</span>
          <span class="legend-item"><i class="swatch swatch-table"></i>Table (${regions.filter((r) => r.region_type === "table").length})</span>
          <span class="legend-item"><i class="swatch swatch-figure"></i>Figure (${regions.filter((r) => r.region_type === "figure").length})</span>
          <button type="button" class="btn btn-sm" id="btn-zoom-page">${svState.zoomed ? "Fit Width" : "Zoom 140%"}</button>
        </div>
      </div>

      <div class="pdf-image-wrap ${svState.zoomed ? "is-zoomed" : ""}">
        <div class="pdf-stage">
          <img
            src="/api/source/page/${svState.pageNum}/image?dpi=150"
            alt="NBC 2026 Page ${svState.pageNum}"
            class="pdf-page-img"
          />
          ${renderOverlaySvg(pageInfo, regions, sel)}
        </div>
      </div>
    `;
  }

  function bindEvents(root) {
    root.querySelector("#btn-ingest-start")?.addEventListener("click", () => startIngest(false, () => render(root)));
    root.querySelector("#btn-ingest-force")?.addEventListener("click", () => startIngest(true, () => render(root)));

    root.querySelector("#sv-search-form")?.addEventListener("submit", (e) => {
      e.preventDefault();
      svState.query = root.querySelector("#sv-query").value;
      svState.partFilter = root.querySelector("#sv-part").value;
      svState.onlyVisual = root.querySelector("#sv-only-visual").checked;
      runSearch(() => render(root));
    });

    root.querySelector("#sv-part")?.addEventListener("change", (e) => {
      svState.partFilter = e.target.value;
      runSearch(() => render(root));
    });

    root.querySelector("#sv-only-visual")?.addEventListener("change", (e) => {
      svState.onlyVisual = e.target.checked;
      if (svState.query.trim() || svState.onlyVisual) {
        runSearch(() => render(root));
      } else {
        svState.results = [];
        loadPage(svState.pageNum, () => render(root));
      }
    });

    root.querySelectorAll("[data-jump-page]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        svState.results = [];
        svState.query = "";
        svState.selectedClause = null;
        await loadPage(Number(btn.dataset.jumpPage), () => render(root));
      });
    });

    root.querySelectorAll("[data-clause-id]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const cid = Number(btn.dataset.clauseId);
        const pool = svState.results.length > 0 ? svState.results : svState.pageDetail?.clauses || [];
        const found = pool.find((c) => c.id === cid);
        if (found) {
          svState.selectedClause = found;
          await loadPage(found.page_num, () => render(root));
        }
      });
    });

    root.querySelector("#btn-create-draft")?.addEventListener("click", () => {
      if (svState.selectedClause) createDraftFromClause(svState.selectedClause);
    });

    root.querySelector("#btn-prev-page")?.addEventListener("click", () => loadPage(svState.pageNum - 1, () => render(root)));
    root.querySelector("#btn-next-page")?.addEventListener("click", () => loadPage(svState.pageNum + 1, () => render(root)));
    root.querySelector("#sv-page-jump")?.addEventListener("submit", (e) => {
      e.preventDefault();
      const val = Number(root.querySelector("#sv-page-input").value);
      loadPage(val, () => render(root));
    });
    root.querySelector("#btn-zoom-page")?.addEventListener("click", () => {
      svState.zoomed = !svState.zoomed;
      render(root);
    });
  }

  return {
    async openTarget(pageNum, clauseId = null) {
      svState.results = [];
      svState.query = "";
      svState.onlyVisual = false;
      svState.pageNum = Math.max(1, Number(pageNum) || 1);
      svState.selectedClause = null;
      if (clauseId) {
        try {
          svState.selectedClause = await apiFetch(`/api/source/clause/${clauseId}`);
        } catch {
          svState.selectedClause = null;
        }
      }
      svState.pageDetail = null;
    },
    async mount(root) {
      await loadSections();
      await refreshIngestStatus(() => render(root));
      if (svState.ingestStatus?.meta && !svState.pageDetail) {
        await loadPage(svState.pageNum, () => render(root));
      } else {
        render(root);
      }
    },
  };
}
