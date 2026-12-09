import { ICONS } from "./icons.js?v=7";
import { apiFetch, showToast } from "./api.js?v=7";
import { createSourceViewer } from "./source_viewer.js?v=9";
import { createNewCheckView } from "./new_check.js?v=28";
import { createResultsView } from "./results.js?v=28";
import { createRuleLibraryView } from "./rule_library.js?v=11";
import { createReportsView } from "./reports.js?v=8";
import { createSettingsView } from "./settings.js?v=8";
import { createHelpView } from "./help.js?v=8";
import { createFormulasView } from "./formulas.js?v=3";
import { createNotepadView } from "./notepad.js?v=3";
import { initCustomSelects } from "./dropdown.js?v=1";

const NAV_ITEMS = [
  { key: "new-check", label: "New check", tip: "Extract live Archicad BIM geometry and run compliance check", icon: ICONS.newCheck },
  { key: "results", label: "Results", tip: "Inspect findings, rule table, and export reports", icon: ICONS.results },
  { key: "reports", label: "Reports", tip: "Compliance run history and Excel/PDF exports", icon: ICONS.reports },
  { key: "rules", label: "Rule library", tip: "Browse all 86 NBCS 2026 rules and SP 7 tables", icon: ICONS.rules },
  { key: "formulas", label: "Formulas", tip: "Plain-English explanations and exact BIM & NBC formulas", icon: ICONS.formulas },
  { key: "notepad", label: "Notepad", tip: "Auto-saved testing scratchpad", icon: ICONS.notepad },
  { key: "source", label: "Source viewer", tip: "Search SP 7 clauses and inspect PDF pages", icon: ICONS.source },
  { key: "settings", label: "Settings", tip: "Reviewer name and SP 7 index status", icon: ICONS.settings },
  { key: "help", label: "Help", tip: "Compliance statuses and SP 7 2026 scope notes", icon: ICONS.help },
];

const state = {
  activeView: "new-check",
  health: null,
};

let sourceViewer = null;
let newCheckView = null;
let resultsView = null;
let ruleLibraryView = null;
let reportsView = null;
let settingsView = null;
let helpView = null;
let formulasView = null;
let notepadView = null;

function renderNav() {
  const nav = document.getElementById("nav-list");
  nav.innerHTML = NAV_ITEMS.map((item) => {
    const activeClass = state.activeView === item.key ? "is-active" : "";
    return `
      <button type="button" class="nav-btn ${activeClass}" data-nav="${item.key}" title="${item.label} — ${item.tip}" aria-label="${item.label}" aria-current="${state.activeView === item.key ? "page" : "false"}">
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
  const ingestEl = document.getElementById("health-ingest");
  const rulesEl = document.getElementById("health-rules");
  if (!state.health) {
    if (ingestEl) ingestEl.textContent = "Offline";
    if (rulesEl) rulesEl.textContent = "—";
    return;
  }
  if (ingestEl) {
    ingestEl.textContent = state.health.ingested
      ? `${state.health.ingest_meta?.clause_count?.toLocaleString() || ""} clauses`
      : "Not indexed";
  }
  if (rulesEl) {
    rulesEl.textContent = `${state.health.rules_total} active`;
  }
}

function renderView() {
  const meta = NAV_ITEMS.find((n) => n.key === state.activeView) || NAV_ITEMS[0];
  document.getElementById("page-title").textContent = meta.label;

  const root = document.getElementById("view-root");
  if (state.activeView === "source") sourceViewer.mount(root);
  else if (state.activeView === "new-check") newCheckView.mount(root);
  else if (state.activeView === "results") resultsView.mount(root);
  else if (state.activeView === "rules") ruleLibraryView.mount(root);
  else if (state.activeView === "reports") reportsView.mount(root);
  else if (state.activeView === "settings") settingsView.mount(root);
  else if (state.activeView === "help") helpView.mount(root);
  else if (state.activeView === "formulas") formulasView.mount(root);
  else if (state.activeView === "notepad") notepadView.mount(root);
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
  const sidebarEl = document.getElementById("sidebar");
  const toggleBtn = document.getElementById("sidebar-toggle");
  const SIDEBAR_KEY = "shilp_sahi_sidebar_collapsed";
  const applySidebarState = (collapsed) => {
    if (!sidebarEl || !toggleBtn) return;
    sidebarEl.classList.toggle("is-collapsed", collapsed);
    toggleBtn.setAttribute("aria-expanded", collapsed ? "false" : "true");
  };
  if (sidebarEl && toggleBtn) {
    applySidebarState(localStorage.getItem(SIDEBAR_KEY) === "1");
    toggleBtn.addEventListener("click", () => {
      const next = !sidebarEl.classList.contains("is-collapsed");
      localStorage.setItem(SIDEBAR_KEY, next ? "1" : "0");
      applySidebarState(next);
    });
  }

  document.addEventListener("click", (e) => {
    const link = e.target?.closest?.('a[href*="/api/reports/"][href$="/excel"], a[href*="/api/reports/"][href$="/pdf"]');
    if (!link) return;
    const orig = link.dataset.origLabel || link.textContent.trim();
    link.dataset.origLabel = orig;
    if (link._dlTimer1) clearTimeout(link._dlTimer1);
    if (link._dlTimer2) clearTimeout(link._dlTimer2);
    link.textContent = "Downloading...";
    link._dlTimer1 = setTimeout(() => {
      link.textContent = "Downloaded";
      link._dlTimer2 = setTimeout(() => {
        link.textContent = orig;
      }, 2500);
    }, 350);
  });

  const openClauseInSource = async (pageNum, clauseId) => {
    await sourceViewer.openTarget(pageNum, clauseId);
    state.activeView = "source";
    render();
  };

  sourceViewer = createSourceViewer(refreshHealth);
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
  settingsView = createSettingsView(() => state.health, refreshHealth);
  helpView = createHelpView();
  formulasView = createFormulasView();
  notepadView = createNotepadView();

  initCustomSelects();
  render();
  refreshHealth();
});
