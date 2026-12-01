import { apiFetch, showToast } from "./api.js?v=4";

function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function fileBasename(fullPath) {
  const clean = String(fullPath || "").trim();
  if (!clean) return "Not configured";
  const parts = clean.split(/[\\/]/);
  return parts[parts.length - 1] || clean;
}

export function createSettingsView(getHealthFn, onRefreshHealth, isAdminFn = () => false) {
  const sState = {
    settings: null,
    odaTestResult: null,
    saving: false,
  };

  async function loadSettings(root) {
    try {
      sState.settings = await apiFetch("/api/settings");
    } catch (err) {
      showToast(err.message, true);
    }
    render(root);
  }

  async function savePartial(payload, successMsg, root) {
    sState.saving = true;
    try {
      sState.settings = await apiFetch("/api/settings", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      showToast(successMsg);
    } catch (err) {
      showToast(err.message, true);
    } finally {
      sState.saving = false;
      render(root);
    }
  }

  async function testOda(pathValue, root) {
    try {
      sState.odaTestResult = await apiFetch("/api/settings/test-oda", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ oda_converter_path: pathValue }),
      });
      showToast(sState.odaTestResult.message, !sState.odaTestResult.found);
    } catch (err) {
      showToast(err.message, true);
    }
    render(root);
  }

  async function triggerReindex() {
    try {
      await apiFetch("/api/ingest/start", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ force: true }),
      });
      showToast("Re-indexing NBC 2026 PDF in background...");
      onRefreshHealth?.();
    } catch (err) {
      showToast(err.message, true);
    }
  }

  function render(root) {
    if (!sState.settings) {
      root.innerHTML = `<div class="card"><div class="empty-state">Loading settings...</div></div>`;
      return;
    }

    const st = sState.settings;
    const health = getHealthFn?.();
    const activePdfPath = st.source_pdf_path || health?.pdf_path || "";
    const odaDetected = Boolean(st.oda_detected_path);
    const isAdmin = Boolean(isAdminFn?.());

    root.innerHTML = `
      <div class="grid-2">
        <div class="card">
          <h2 class="card-title">Reviewer &amp; Guideline Pack</h2>
          <p class="card-desc">Recorded automatically on compliance reports and finding sign-offs.</p>
          <div class="form-grid" style="margin-top:12px;">
            <label class="field">
              <span class="field-label">Reviewer Name</span>
              <input type="text" id="set-reviewer-name" class="input" placeholder="e.g. A. Mehta" value="${escapeHtml(st.reviewer_name)}" />
            </label>
            <label class="field">
              <span class="field-label">Role / Designation</span>
              <input type="text" id="set-reviewer-role" class="input" placeholder="e.g. Project Architect" value="${escapeHtml(st.reviewer_role)}" />
            </label>
          </div>
          <div class="form-actions">
            <button type="button" class="btn btn-primary" id="btn-save-reviewer">Save Reviewer</button>
          </div>
        </div>

        ${
          !isAdmin
            ? `<div class="card">
                 <h2 class="card-title">Advanced Technical Settings</h2>
                 <p class="card-desc">CAD / ODA File Converter test, confidence cutoff, and rule management are hidden in standard mode. Enable <strong>Admin / Senior mode</strong> in the sidebar to view them.</p>
               </div>`
            : `
        <div class="card">
          <h2 class="card-title">AI Assistant (Optional)</h2>
          <p class="card-desc">Off by default. Used only for optional plain-language notes; deterministic Python always decides compliance.</p>
          <div class="form-grid" style="margin-top:12px;">
            <label class="field field-full" style="flex-direction:row;align-items:center;gap:8px;">
              <input type="checkbox" id="set-llm-enabled" ${st.llm_enabled ? "checked" : ""} />
              <span>Enable optional AI explanation assistant</span>
            </label>
            <label class="field">
              <span class="field-label">Provider</span>
              <select id="set-llm-provider" class="input">
                <option value="none" ${st.llm_provider === "none" ? "selected" : ""}>Disabled (Offline)</option>
                <option value="ollama" ${st.llm_provider === "ollama" ? "selected" : ""}>Local Ollama</option>
                <option value="openai" ${st.llm_provider === "openai" ? "selected" : ""}>OpenAI</option>
                <option value="anthropic" ${st.llm_provider === "anthropic" ? "selected" : ""}>Anthropic</option>
                <option value="gemini" ${st.llm_provider === "gemini" ? "selected" : ""}>Google Gemini</option>
              </select>
            </label>
            <label class="field">
              <span class="field-label">Model Name</span>
              <input type="text" id="set-llm-model" class="input" placeholder="e.g. qwen2.5 or gemini-2.5-flash" value="${escapeHtml(st.llm_model)}" />
            </label>
            <label class="field field-full">
              <span class="field-label">
                API Key ${st.llm_api_key_configured ? `<span class="badge badge-pass" style="margin-left:6px;">Saved (${escapeHtml(st.llm_api_key_masked)})</span>` : ""}
              </span>
              <input type="password" id="set-llm-key" class="input" placeholder="Enter new API key (leave blank to keep existing)" value="" />
            </label>
          </div>
          <div class="form-actions">
            <button type="button" class="btn btn-primary" id="btn-save-llm">Save Assistant</button>
            ${st.llm_api_key_configured ? `<button type="button" class="btn btn-sm" id="btn-clear-llm-key">Clear Saved Key</button>` : ""}
          </div>
        </div>

        <div class="card">
          <h2 class="card-title">CAD &amp; Checking Configuration</h2>
          <p class="card-desc">Confidence routing threshold and optional ODA File Converter for direct .dwg uploads.</p>
          <div class="form-grid" style="margin-top:12px;">
            <label class="field">
              <span class="field-label">Low-Confidence Review Cutoff (0.10 - 1.00)</span>
              <input type="number" id="set-confidence" class="input" step="0.05" min="0.1" max="1.0" value="${escapeHtml(st.confidence_threshold)}" />
            </label>
            <div class="field">
              <span class="field-label">ODA File Converter Status</span>
              <div style="height:36px;display:flex;align-items:center;gap:8px;">
                <span class="badge ${odaDetected ? "badge-pass" : "badge-warn"}">${odaDetected ? "Detected" : "Not Found"}</span>
                <span class="muted" style="font-size:12px;">${odaDetected ? "Direct .dwg ready" : "Export as .dxf or install ODA"}</span>
              </div>
            </div>
            <label class="field field-full">
              <span class="field-label">ODAFileConverter.exe Path (Optional)</span>
              <input type="text" id="set-oda-path" class="input" placeholder="Auto-detected in C:\\Program Files\\ODA when installed" value="${escapeHtml(st.oda_converter_path)}" />
            </label>
          </div>
          <div class="form-actions">
            <button type="button" class="btn btn-primary" id="btn-save-cad">Save Checking Settings</button>
            <button type="button" class="btn" id="btn-test-oda">Test Converter</button>
          </div>
          ${
            sState.odaTestResult
              ? `<p class="card-meta" style="margin-top:8px;">${escapeHtml(sState.odaTestResult.message)}</p>`
              : ""
          }
        </div>

        <div class="card">
          <h2 class="card-title">Source Document &amp; System Status</h2>
          <p class="card-desc">Active reference standard and local SQLite compliance database summary.</p>
          <div class="kv-list">
            <div class="kv-row">
              <span class="kv-key">Reference Standard</span>
              <span class="kv-val">${escapeHtml(fileBasename(activePdfPath))}</span>
            </div>
            <div class="kv-row">
              <span class="kv-key">PDF Index Status</span>
              <span class="kv-val">
                <span class="badge ${health?.ingested ? "badge-pass" : "badge-warn"}">${health?.ingested ? "Indexed" : "Pending"}</span>
                ${health?.ingest_meta ? `${health.ingest_meta.clause_count.toLocaleString()} clauses (${health.ingest_meta.page_count} pages)` : ""}
              </span>
            </div>
            <div class="kv-row">
              <span class="kv-key">Rule Library</span>
              <span class="kv-val">${health?.rules_approved ?? 0} approved / ${health?.rules_total ?? 0} total rules</span>
            </div>
            <div class="kv-row">
              <span class="kv-key">Application Version</span>
              <span class="kv-val">v${escapeHtml(health?.version || "0.1.0")} (Offline Localhost)</span>
            </div>
          </div>

          <div class="form-actions">
            <button type="button" class="btn" id="btn-settings-reindex" ${health?.pdf_found ? "" : "disabled"}>Re-index Reference PDF</button>
          </div>

          <details class="advanced-box">
            <summary>Advanced: Source File Path</summary>
            <div class="field" style="margin-top:10px;">
              <span class="field-label">Custom SP 7 PDF Path Override</span>
              <input type="text" id="set-pdf-path" class="input" placeholder="Leave blank for auto-detected SP 7 PDF" value="${escapeHtml(st.source_pdf_path)}" />
            </div>
            <p class="path-code" style="margin:8px 0 6px;">Detected path: ${escapeHtml(health?.pdf_path || "None")}</p>
            <button type="button" class="btn btn-sm" id="btn-save-pdf-path">Update Source Path</button>
          </details>
        </div>
        `
        }
      </div>
    `;

    root.querySelector("#btn-save-reviewer")?.addEventListener("click", () => {
      savePartial(
        {
          reviewer_name: root.querySelector("#set-reviewer-name").value,
          reviewer_role: root.querySelector("#set-reviewer-role").value,
        },
        "Reviewer configuration saved.",
        root
      );
    });

    root.querySelector("#set-llm-provider")?.addEventListener("change", (e) => {
      const chk = root.querySelector("#set-llm-enabled");
      if (chk && e.target.value !== "none") chk.checked = true;
    });
    root.querySelector("#set-llm-key")?.addEventListener("input", (e) => {
      const chk = root.querySelector("#set-llm-enabled");
      if (chk && e.target.value.trim().length > 0) chk.checked = true;
    });
    root.querySelector("#btn-save-llm")?.addEventListener("click", () => {
      const prov = root.querySelector("#set-llm-provider").value;
      const keyVal = root.querySelector("#set-llm-key").value;
      const chkVal = root.querySelector("#set-llm-enabled").checked || (prov !== "none" && keyVal.trim().length > 0);
      savePartial(
        {
          llm_enabled: chkVal,
          llm_provider: prov,
          llm_model: root.querySelector("#set-llm-model").value,
          llm_api_key: keyVal,
        },
        "AI assistant settings saved.",
        root
      );
    });

    root.querySelector("#btn-clear-llm-key")?.addEventListener("click", () => {
      savePartial({ llm_api_key: "", clear_llm_api_key: true }, "Saved API key cleared.", root);
    });

    root.querySelector("#btn-save-cad")?.addEventListener("click", () => {
      savePartial(
        {
          confidence_threshold: Number(root.querySelector("#set-confidence").value),
          oda_converter_path: root.querySelector("#set-oda-path").value,
        },
        "CAD and checking thresholds saved.",
        root
      );
    });

    root.querySelector("#btn-test-oda")?.addEventListener("click", () => {
      testOda(root.querySelector("#set-oda-path").value, root);
    });

    root.querySelector("#btn-settings-reindex")?.addEventListener("click", triggerReindex);

    root.querySelector("#btn-save-pdf-path")?.addEventListener("click", () => {
      savePartial(
        { source_pdf_path: root.querySelector("#set-pdf-path").value },
        "Source PDF path preference updated.",
        root
      );
    });
  }

  return {
    async mount(root) {
      render(root);
      await loadSettings(root);
    },
  };
}
