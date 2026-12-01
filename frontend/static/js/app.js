import { ICONS } from "./icons.js?v=4";
import { apiFetch, showToast } from "./api.js?v=4";
import { createSourceViewer } from "./source_viewer.js?v=4";
import { createChecklistView } from "./checklist.js?v=4";
import { createSettingsView } from "./settings.js?v=4";
import { createHelpView } from "./help.js?v=4";

const NAV_ITEMS = [
  {
    key: "source",
    label: "Source Viewer",
    subtitle: "Search SP 7 clauses, inspect Table and Figure regions, and verify PDF pages.",
    icon: ICONS.source,
    ready: true,
  },
  {
    key: "checklist",
    label: "Checklist",
    subtitle: "23-item architectural compliance checklist (13 internal, 10 external) with completion tracking.",
    icon: ICONS.checklist,
    ready: true,
  },
  {
    key: "new-check",
    label: "New Check",
    subtitle: "Upload DXF/DWG, Excel, or vector PDF drawings and run deterministic compliance checks.",
    icon: ICONS.newCheck,
    ready: false,
    phaseHint: "Phase 4 UI (Backend API ready)",
  },
  {
    key: "results",
    label: "Results",
    subtitle: "Inspect Pass, Fail, Review Required, and Insufficient Data findings with clause citations.",
    icon: ICONS.results,
    ready: false,
    phaseHint: "Phase 4 UI (Backend API ready)",
  },
  {
    key: "rules",
    label: "Rule Library",
    subtitle: "Review, edit, and approve NBC 2026 rules derived from SP 7 text and page images.",
    icon: ICONS.rules,
    ready: false,
    phaseHint: "Phase 4 UI (Backend API ready)",
  },
  {
    key: "reports",
    label: "Reports",
    subtitle: "Browse past compliance runs and download formatted 6-sheet Excel workbooks.",
    icon: ICONS.reports,
    ready: false,
    phaseHint: "Phase 5 UI",
  },
  {
    key: "settings",
    label: "Settings",
    subtitle: "Configure reviewer identity, ODA File Converter path, source document, and optional AI assistant.",
    icon: ICONS.settings,
    ready: true,
  },
  {
    key: "help",
    label: "Help",
    subtitle: "User guide, border-only highlight legend, compliance statuses, and SP 7 2026 scope notes.",
    icon: ICONS.help,
    ready: true,
  },
];

const state = {
  activeView: "source",
  health: null,
};

let sourceViewer = null;
let checklistView = null;
let settingsView = null;
let helpView = null;

function renderNav() {
  const nav = document.getElementById("nav-list");
  nav.innerHTML = NAV_ITEMS.map((item) => {
    const activeClass = state.activeView === item.key ? "is-active" : "";
    const upcomingClass = item.ready ? "" : "is-upcoming";
    const tag = item.ready ? "" : `<span class="nav-tag">Soon</span>`;
    return `
      <button type="button" class="nav-btn ${activeClass} ${upcomingClass}" data-nav="${item.key}">
        ${item.icon}
        <span class="nav-label">${item.label}</span>
        ${tag}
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

function renderUpcomingPlaceholder(root, meta) {
  const draftCount = state.health?.rules_total ?? 0;
  const approvedCount = state.health?.rules_approved ?? 0;

  root.innerHTML = `
    <div class="card">
      <div class="pane-header" style="margin-bottom:8px;">
        <h2 class="card-title" style="margin:0;">${meta.label} — Frontend Screen Planned (${meta.phaseHint})</h2>
        <span class="badge badge-neutral">In Development</span>
      </div>
      <p class="card-desc">
        ${meta.subtitle} Currently, <strong>${draftCount}</strong> draft rule templates are loaded
        (<strong>${approvedCount}</strong> approved) and the Phase 3 backend parsers and deterministic engine APIs are active.
      </p>
      <div class="form-actions">
        <button type="button" class="btn btn-primary" data-jump-view="source">Open Source Viewer</button>
        <button type="button" class="btn" data-jump-view="checklist">Open 23-Item Checklist</button>
        <button type="button" class="btn" data-jump-view="settings">Configure Settings</button>
      </div>
    </div>
  `;

  root.querySelectorAll("[data-jump-view]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.activeView = btn.dataset.jumpView;
      render();
    });
  });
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
  if (state.activeView === "settings") {
    settingsView.mount(root);
    return;
  }
  if (state.activeView === "help") {
    helpView.mount(root);
    return;
  }
  renderUpcomingPlaceholder(root, meta);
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
  if (!["source", "checklist", "settings", "help"].includes(state.activeView)) {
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
  settingsView = createSettingsView(() => state.health, refreshHealth);
  helpView = createHelpView();
  render();
  refreshHealth();
});
