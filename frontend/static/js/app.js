import { ICONS } from "./icons.js";
import { apiFetch, showToast } from "./api.js";

const NAV_ITEMS = [
  {
    key: "new-check",
    label: "New Check",
    subtitle: "Upload Excel, DXF, or PDF drawings and run deterministic NBC 2026 compliance checks.",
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
    subtitle: "Review, edit, and approve NBC 2026 rules derived from SP 7 text and tables.",
    icon: ICONS.rules,
  },
  {
    key: "source",
    label: "Source Viewer",
    subtitle: "Search SP 7 clauses, inspect extracted tables, and view original PDF pages.",
    icon: ICONS.source,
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
];

const state = {
  activeView: "new-check",
  health: null,
};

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
  ingestEl.textContent = state.health.ingested ? "Ready" : "Pending Ingest";
  rulesEl.textContent = `${state.health.rules_approved} / ${state.health.rules_total}`;
}

function renderView() {
  const meta = NAV_ITEMS.find((n) => n.key === state.activeView) || NAV_ITEMS[0];
  document.getElementById("page-title").textContent = meta.label;
  document.getElementById("page-subtitle").textContent = meta.subtitle;

  const root = document.getElementById("view-root");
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
        <p class="card-desc">${state.health?.ingested ? "Indexed in SQLite FTS5" : "Awaiting Phase 2 ingestion"}</p>
      </div>
      <div class="card">
        <h2 class="card-title">Rule Engine</h2>
        <p class="card-desc">Deterministic Python evaluator (${state.health?.rules_approved ?? 0} approved rules)</p>
      </div>
    </div>
    <div class="card">
      <h2 class="card-title">${meta.label} Module</h2>
      <p class="card-desc">
        Phase 1 workspace shell is online. Select a section from the sidebar to explore modules as they are enabled.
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
  renderView();
}

document.addEventListener("DOMContentLoaded", () => {
  document.getElementById("brand-icon").innerHTML = ICONS.building;
  render();
  refreshHealth();
});
