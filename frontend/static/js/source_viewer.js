import { apiFetch, showToast } from "./api.js";

function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

const PRIORITY_JUMPS = [
  { label: "Part F: Fire & Life Safety", part: "PART F", page: 2766 },
  { label: "Part D-1: Lighting & Nat. Vent", part: "PART D", page: 1569 },
  { label: "Part E-2: Drainage & Sanitation", part: "PART E", page: 2589 },
  { label: "Part E-1: Water Supply", part: "PART E", page: 2520 },
  { label: "Part D-5: Lifts & Parking", part: "PART D", page: 2222 },
  { label: "Part E-3: Solid Waste", part: "PART E", page: 2685 },
];

export function createSourceViewer(onRulesChanged) {
  const svState = {
    query: "",
    partFilter: "",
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
    if (!q) {
      svState.results = [];
      svState.elapsedMs = null;
      renderFn();
      return;
    }
    svState.loadingSearch = true;
    renderFn();
    try {
      const params = new URLSearchParams({ q, limit: "30" });
      if (svState.partFilter) params.set("part", svState.partFilter);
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
    svState.loadingPage = true;
    renderFn();
    try {
      svState.pageDetail = await apiFetch(`/api/source/page/${p}`);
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
            <span><strong>${meta.table_count.toLocaleString()}</strong> tables</span>
            <span class="muted">(${meta.duration_sec}s)</span>
          </div>
          <button type="button" class="btn btn-sm" id="btn-ingest-force">Re-index PDF</button>
        </div>
      </div>
    `;
  }

  function renderTablesHtml(tables, pageNeedsReview) {
    if ((!tables || tables.length === 0) && !pageNeedsReview) return "";
    let html = "";
    if (pageNeedsReview) {
      html += `<div class="alert-warn">This page contains embedded figures or raster tables flagged as <strong>needs_visual_review</strong>. Inspect the rendered PDF page below.</div>`;
    }
    for (const tbl of tables || []) {
      if (!tbl.rows || tbl.rows.length === 0) continue;
      const head = tbl.rows[0];
      const body = tbl.rows.slice(1, 16);
      html += `
        <div class="extracted-table-wrap">
          <div class="table-caption">Extracted Table ${tbl.table_index + 1} (${tbl.row_count} rows)</div>
          <div class="table-scroll">
            <table class="data-table compact-table">
              <thead><tr>${head.map((c) => `<th>${escapeHtml(c)}</th>`).join("")}</tr></thead>
              <tbody>
                ${body.map((r) => `<tr>${r.map((c) => `<td>${escapeHtml(c)}</td>`).join("")}</tr>`).join("")}
              </tbody>
            </table>
          </div>
          ${tbl.rows.length > 16 ? `<div class="muted small-note">Showing first 15 data rows of ${tbl.rows.length - 1}.</div>` : ""}
        </div>
      `;
    }
    return html;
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
      return `<div class="empty-state">Index the NBC PDF above to browse and search 9,000+ clauses.</div>`;
    }
    if (svState.loadingSearch) {
      return `<div class="empty-state">Searching clauses...</div>`;
    }
    const list = svState.results.length > 0 ? svState.results : svState.pageDetail?.clauses || [];
    if (list.length === 0) {
      return `<div class="empty-state">${svState.query ? "No matching clauses found." : "Enter a search query or click a Quick Jump section."}</div>`;
    }
    return list
      .map((c) => {
        const active = svState.selectedClause?.id === c.id ? "is-selected" : "";
        const snippetHtml = c.snippet || escapeHtml((c.text || "").slice(0, 220));
        return `
          <button type="button" class="clause-item ${active}" data-clause-id="${c.id}">
            <div class="clause-item-top">
              <span class="badge badge-info">Clause ${escapeHtml(c.clause_no)}</span>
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
    const tables = svState.pageDetail?.tables || [];

    return `
      <div class="pane-header">
        <div>
          <h2 class="card-title">${sel ? `Clause ${escapeHtml(sel.clause_no)} — ${escapeHtml(sel.heading || "")}` : `Page ${svState.pageNum}`}</h2>
          <p class="card-desc">${sel ? escapeHtml(sel.section_path || sel.part || "") : escapeHtml(pageInfo?.part || "")}</p>
        </div>
        ${sel ? `<button type="button" class="btn btn-primary" id="btn-create-draft">Create Rule from Clause</button>` : ""}
      </div>

      ${sel ? `<pre class="clause-full-text">${escapeHtml(sel.text)}</pre>` : ""}

      ${renderTablesHtml(tables, Boolean(pageInfo?.needs_visual_review))}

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
        <button type="button" class="btn btn-sm" id="btn-zoom-page">${svState.zoomed ? "Fit Width" : "Zoom 150%"}</button>
      </div>

      <div class="pdf-image-wrap ${svState.zoomed ? "is-zoomed" : ""}">
        <img
          src="/api/source/page/${svState.pageNum}/image?dpi=150"
          alt="NBC 2026 Page ${svState.pageNum}"
          class="pdf-page-img"
        />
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
      runSearch(() => render(root));
    });

    root.querySelector("#sv-part")?.addEventListener("change", (e) => {
      svState.partFilter = e.target.value;
      if (svState.query.trim()) runSearch(() => render(root));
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
