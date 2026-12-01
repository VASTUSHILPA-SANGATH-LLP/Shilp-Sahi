import { ICONS } from "./icons.js?v=3";
import { apiFetch, showToast } from "./api.js?v=3";
import { createSourceViewer } from "./source_viewer.js?v=3";
import { createChecklistView } from "./checklist.js?v=3";
import { createHelpView } from "./help.js?v=3";

const NAV_ITEMS = [
  {
    key: "source",
    label: "Source Viewer",
    subtitle: "Search SP 7 clauses, inspect Table/Figure regions, and view highlighted PDF pages.",
    icon: ICONS.source,
  },
  {
    key: "checklist",
    label: "Checklist",
    subtitle: "23-item architectural compliance checklist (13 internal, 10 external) mapped to NBC 2026 & local rules.",
    icon: ICONS.checklist,
  },
  {
    key: "new-check",
    label: "New Check",
    subtitle: "Upload DXF/DWG, Excel, or vector PDF drawings and run deterministic NBC 2026 compliance checks.",
    icon: ICONS.newCheck,
  },
  {
    key: "results",
    label: "Results",
    subtitle: "Inspect PASS, FAIL, REVIEW_REQUIRED, and missing data findings with clause citations.",
    icon: ICONS.results,
  },
  {
    key: "rules",
    label: "Rule Library",
    subtitle: "Review, edit, and approve NBC 2026 rules derived from SP 7 text and page images.",
    icon: ICONS.rules,
  },
  {
    key: "reports",
    label: "Reports",
    subtitle: "Browse past compliance runs and download formatted Excel reports.",
    icon: ICONS.reports,
  },
  {
    key: "settings",
    label: "Settings",
    subtitle: "Configure reviewer identity, ODA File Converter path, and optional LLM assistant.",
    icon: ICONS.settings,
  },
  {
    key: "help",
    label: "Help",
    subtitle: "User guide, highlight legend, compliance statuses, and SP 7 2026 scope notes.",
    icon: ICONS.help,
  },
];

const state = {
  activeView: "source",
  health: null,
};

let sourceViewer = null;
let checklistView = null;
let helpView = null;

function renderNav() {
  const nav = document.getElementById("nav-list");
  nav.innerHTML = NAV_ITEMS.map((item) => {
    const activeClass = state.activeView === item.key ? "is-active" : "";
    return `
      <button type="button" class="nav-btn ${activeClass}" data-nav="${item.key}">
        ${item.icon}
        <span>${item.label}</span>
      </button>
    `;
  }).join("");

  nav.querySelectorAll("[data-nav]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.activeView = btn.dataset.nav;
      render();
    });
  });
}

function renderHealth() {
  const statusEl = document.getElementById("health-status");
  const ingestEl = document.getElementById("health-ingest");
  const rulesEl = document.getElementById("health-rules");

  if (!state.health) {
    statusEl.textContent = "Offline";
    statusEl.className = "status-pill status-warn";
    ingestEl.textContent = "—";
    rulesEl.textContent = "—";
    return;
  }

  statusEl.textContent = state.health.status === "ok" ? "Online" : "Error";
  statusEl.className = `status-pill ${state.health.status === "ok" ? "status-ok" : "status-warn"}`;
  ingestEl.textContent = state.health.ingested
    ? `${state.health.ingest_meta?.clause_count?.toLocaleString() || ""} clauses`
    : "Pending Ingest";
  rulesEl.textContent = `${state.health.rules_approved} / ${state.health.rules_total}`;
}

function renderView() {
  const meta = NAV_ITEMS.find((n) => n.key === state.activeView) || NAV_ITEMS[0];
  document.getElementById("page-title").textContent = meta.label;
  document.getElementById("page-subtitle").textContent = meta.subtitle;

  const root = document.getElementById("view-root");
  if (state.activeView === "source") {
    sourceViewer.mount(root);
    return;
  }
  if (state.activeView === "checklist") {
    checklistView.mount(root);
    return;
  }
  if (state.activeView === "help") {
    helpView.mount(root);
    return;
  }

  const pdfLabel = state.health?.pdf_found
    ? `Detected: ${state.health.pdf_path}`
    : "Source PDF not detected yet";

  root.innerHTML = `
    <div class="grid-3">
      <div class="card">
        <h2 class="card-title">NBC 2026 Source</h2>
        <p class="card-desc">${pdfLabel}</p>
      </div>
      <div class="card">
        <h2 class="card-title">Ingestion Status</h2>
        <p class="card-desc">${state.health?.ingested ? "Indexed in SQLite FTS5" : "Open Source Viewer to index NBC PDF"}</p>
      </div>
      <div class="card">
        <h2 class="card-title">Rule Engine</h2>
        <p class="card-desc">Deterministic Python evaluator (${state.health?.rules_approved ?? 0} approved / ${state.health?.rules_total ?? 0} total)</p>
      </div>
    </div>
    <div class="card">
      <h2 class="card-title">${meta.label} Module</h2>
      <p class="card-desc">
        Source Viewer, 23-item Checklist, and Help are active. Checking, Rule Library, Reports, and Settings arrive in Phases 3–6.
      </p>
    </div>
  `;
}

function render() {
  renderNav();
  renderHealth();
  renderView();
}

async function refreshHealth() {
  try {
    state.health = await apiFetch("/api/health");
  } catch (err) {
    state.health = null;
    showToast(err.message, true);
  }
  renderHealth();
  if (!["source", "checklist", "help"].includes(state.activeView)) {
    renderView();
  }
}

document.addEventListener("DOMContentLoaded", () => {
  document.getElementById("brand-icon").innerHTML = ICONS.building;
  sourceViewer = createSourceViewer(refreshHealth);
  checklistView = createChecklistView(async (pageNum, clauseId) => {
    await sourceViewer.openTarget(pageNum, clauseId);
    state.activeView = "source";
    render();
  });
  helpView = createHelpView();
  render();
  refreshHealth();
});
