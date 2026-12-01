import { ICONS } from "./icons.js?v=6";
import { apiFetch, showToast } from "./api.js?v=6";
import { createSourceViewer } from "./source_viewer.js?v=6";
import { createChecklistView } from "./checklist.js?v=6";
import { createNewCheckView } from "./new_check.js?v=6";
import { createResultsView } from "./results.js?v=6";
import { createRuleLibraryView } from "./rule_library.js?v=6";
import { createReportsView } from "./reports.js?v=6";
import { createSettingsView } from "./settings.js?v=6";
import { createHelpView } from "./help.js?v=6";
import { createParserDebugView } from "./parser_debug.js?v=6";

const NAV_ITEMS = [
  {
    key: "source",
    label: "Source Viewer",
    subtitle: "Search SP 7 clauses, inspect Table and Figure regions, and verify PDF pages.",
    icon: ICONS.source,
  },
  {
    key: "checklist",
    label: "Checklist",
    subtitle: "23-item architectural compliance checklist (13 internal, 10 external) with completion tracking.",
    icon: ICONS.checklist,
  },
  {
    key: "new-check",
    label: "New Check",
    subtitle: "Upload drawing PDF and/or CAD DWG, select national and state packs, confirm parameters, and run check.",
    icon: ICONS.newCheck,
  },
  {
    key: "results",
    label: "Results",
    subtitle: "Inspect Pass, Fail, Review Required, and Insufficient Data findings on the annotated drawing.",
    icon: ICONS.results,
  },
  {
    key: "rules",
    label: "Rule Library",
    subtitle: "Manage National, Gujarat, Maharashtra, MP, and Firm rules; approve thresholds and add manual rules.",
    icon: ICONS.rules,
  },
  {
    key: "reports",
    label: "Reports",
    subtitle: "Download synchronized Excel issue workbooks (.xlsx) and red-box marked-up drawing PDFs (.pdf).",
    icon: ICONS.reports,
  },
  {
    key: "settings",
    label: "Settings",
    subtitle: "Configure reviewer identity, ODA File Converter path, source document, and optional AI assistant.",
    icon: ICONS.settings,
  },
  {
    key: "debug",
    label: "Parser Debug",
    subtitle: "Upload a drawing PDF to inspect extracted facts, unrecognised text, red-line findings, and Excel export.",
    icon: ICONS.debug,
  },
  {
    key: "help",
    label: "Help",
    subtitle: "User guide, border-only highlight legend, compliance statuses, and SP 7 2026 scope notes.",
    icon: ICONS.help,
  },
];

const state = {
  activeView: "source",
  health: null,
};

let sourceViewer = null;
let checklistView = null;
let newCheckView = null;
let resultsView = null;
let ruleLibraryView = null;
let reportsView = null;
let settingsView = null;
let helpView = null;
let parserDebugView = null;

function renderNav() {
  const nav = document.getElementById("nav-list");
  nav.innerHTML = NAV_ITEMS.map((item) => {
    const activeClass = state.activeView === item.key ? "is-active" : "";
    return `
      <button type="button" class="nav-btn ${activeClass}" data-nav="${item.key}">
        ${item.icon}
        <span class="nav-label">${item.label}</span>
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
  } else if (state.activeView === "checklist") {
    checklistView.mount(root);
  } else if (state.activeView === "new-check") {
    newCheckView.mount(root);
  } else if (state.activeView === "results") {
    resultsView.mount(root);
  } else if (state.activeView === "rules") {
    ruleLibraryView.mount(root);
  } else if (state.activeView === "reports") {
    reportsView.mount(root);
  } else if (state.activeView === "settings") {
    settingsView.mount(root);
  } else if (state.activeView === "debug") {
    parserDebugView.mount(root);
  } else if (state.activeView === "help") {
    helpView.mount(root);
  }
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
}

document.addEventListener("DOMContentLoaded", () => {
  document.getElementById("brand-icon").innerHTML = ICONS.building;

  const openClauseInSource = async (pageNum, clauseId) => {
    await sourceViewer.openTarget(pageNum, clauseId);
    state.activeView = "source";
    render();
  };

  sourceViewer = createSourceViewer(refreshHealth);
  checklistView = createChecklistView(openClauseInSource);
  resultsView = createResultsView();
  ruleLibraryView = createRuleLibraryView(refreshHealth, openClauseInSource);
  newCheckView = createNewCheckView(
    (runId) => {
      resultsView.openRun(runId);
      state.activeView = "results";
      render();
    },
    () => {
      state.activeView = "rules";
      render();
    }
  );
  reportsView = createReportsView((runId) => {
    resultsView.openRun(runId);
    state.activeView = "results";
    render();
  });
  settingsView = createSettingsView(() => state.health, refreshHealth);
  parserDebugView = createParserDebugView();
  helpView = createHelpView();

  render();
  refreshHealth();
});
