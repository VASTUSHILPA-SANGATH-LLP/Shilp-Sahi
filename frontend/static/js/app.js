import { ICONS } from "./icons.js?v=6";
import { apiFetch, showToast } from "./api.js?v=7";
import { createSourceViewer } from "./source_viewer.js?v=6";
import { createChecklistView } from "./checklist.js?v=6";
import { createNewCheckView } from "./new_check.js?v=17";
import { createResultsView } from "./results.js?v=17";
import { createRuleLibraryView } from "./rule_library.js?v=6";
import { createReportsView } from "./reports.js?v=6";
import { createSettingsView } from "./settings.js?v=6";
import { createHelpView } from "./help.js?v=7";
import { createParserDebugView } from "./parser_debug.js?v=6";

const NAV_ITEMS = [
  {
    key: "new-check",
    label: "New Check",
    subtitle: "Upload drawing PDF and/or CAD DWG, confirm sheet type & building details, and run check.",
    icon: ICONS.newCheck,
    adminOnly: false,
  },
  {
    key: "results",
    label: "Results",
    subtitle: "Inspect findings, filter missing-data reasons, jump to SP 7 clauses, and download reports.",
    icon: ICONS.results,
    adminOnly: false,
  },
  {
    key: "reports",
    label: "Reports",
    subtitle: "Download synchronized Excel issue workbooks (.xlsx) and red-box marked-up drawing PDFs (.pdf).",
    icon: ICONS.reports,
    adminOnly: false,
  },
  {
    key: "source",
    label: "Source Viewer",
    subtitle: "Search SP 7 clauses, inspect Table and Figure regions, and verify PDF pages.",
    icon: ICONS.source,
    adminOnly: false,
  },
  {
    key: "settings",
    label: "Settings",
    subtitle: "Configure Reviewer Name and default Guideline Pack (technical options in Admin / Senior mode).",
    icon: ICONS.settings,
    adminOnly: false,
  },
  {
    key: "help",
    label: "Help",
    subtitle: "User guide, border-only highlight legend, compliance statuses, and SP 7 2026 scope notes.",
    icon: ICONS.help,
    adminOnly: false,
  },
  {
    key: "checklist",
    label: "Checklist",
    subtitle: "23-item architectural compliance checklist (13 internal, 10 external) with completion tracking.",
    icon: ICONS.checklist,
    adminOnly: true,
  },
  {
    key: "rules",
    label: "Rule Library",
    subtitle: "Manage National, Gujarat, Maharashtra, MP, and Firm rules; approve thresholds and add manual rules.",
    icon: ICONS.rules,
    adminOnly: true,
  },
  {
    key: "debug",
    label: "Parser Debug",
    subtitle: "Upload a drawing PDF to inspect extracted facts, unrecognised text, red-line findings, and Excel export.",
    icon: ICONS.debug,
    adminOnly: true,
  },
];

const state = {
  activeView: "new-check",
  health: null,
  adminMode: false,
  reviewerName: "",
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
  const visibleItems = NAV_ITEMS.filter((item) => !item.adminOnly || state.adminMode);
  nav.innerHTML =
    visibleItems
      .map((item) => {
        const activeClass = state.activeView === item.key ? "is-active" : "";
        return `
      <button type="button" class="nav-btn ${activeClass}" data-nav="${item.key}">
        ${item.icon}
        <span class="nav-label">${item.label}</span>
      </button>
    `;
      })
      .join("") +
    `
      <div style="margin-top:12px;padding-top:10px;border-top:1px solid var(--border);">
        <button type="button" class="btn btn-sm" id="btn-admin-mode" style="width:100%;justify-content:center;">
          ${state.adminMode ? `Admin / Senior: ON (${state.reviewerName || "Senior"})` : "Admin / Senior mode"}
        </button>
      </div>
    `;

  nav.querySelectorAll("[data-nav]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.activeView = btn.dataset.nav;
      render();
    });
  });

  nav.querySelector("#btn-admin-mode")?.addEventListener("click", async () => {
    if (!state.adminMode) {
      const name = window.prompt("Enter Senior / Reviewer Name to enable Admin / Senior mode:", state.reviewerName || "");
      if (!name || !name.trim()) {
        showToast("Reviewer name is required for Admin / Senior mode.", true);
        return;
      }
      state.reviewerName = name.trim();
      state.adminMode = true;
      try {
        await apiFetch("/api/settings", {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ reviewer_name: state.reviewerName }),
        });
      } catch (_) {}
      showToast(`Admin / Senior mode enabled for ${state.reviewerName}.`);
    } else {
      state.adminMode = false;
      const cur = NAV_ITEMS.find((n) => n.key === state.activeView);
      if (cur?.adminOnly) state.activeView = "new-check";
      showToast("Switched back to standard architect mode.");
    }
    render();
  });
}

function renderHealth() {
  const statusEl = document.getElementById("health-status");
  const ingestEl = document.getElementById("health-ingest");
  const rulesEl = document.getElementById("health-rules");

  if (!state.health) {
    if (statusEl) {
      statusEl.textContent = "Offline";
      statusEl.className = "status-pill status-warn";
    }
    if (ingestEl) ingestEl.textContent = "—";
    if (rulesEl) rulesEl.textContent = "—";
    return;
  }

  if (statusEl) {
    statusEl.textContent = state.health.status === "ok" ? "Online" : "Error";
    statusEl.className = `status-pill ${state.health.status === "ok" ? "status-ok" : "status-warn"}`;
  }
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

  sourceViewer = createSourceViewer(refreshHealth, () => state.adminMode);
  checklistView = createChecklistView(openClauseInSource);
  resultsView = createResultsView(openClauseInSource);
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
  settingsView = createSettingsView(() => state.health, refreshHealth, () => state.adminMode);
  parserDebugView = createParserDebugView(openClauseInSource);
  helpView = createHelpView();

  render();
  refreshHealth();
});
