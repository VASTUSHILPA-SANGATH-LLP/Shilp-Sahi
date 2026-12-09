import { apiFetch } from "./api.js?v=7";

const STORAGE_KEY = "shilp_sahi_rough_notepad_v1";

export function createNotepadView() {
  let saveTimer = null;

  return {
    async mount(root) {
      let saved = "";
      try {
        saved = localStorage.getItem(STORAGE_KEY) || "";
      } catch (_) {}

      root.innerHTML = `
        <textarea
          id="np-pad"
          class="notepad"
          spellcheck="false"
          aria-label="Testing notepad"
          placeholder="Start typing or paste here..."
        ></textarea>
      `;

      const pad = root.querySelector("#np-pad");
      pad.value = saved;

      try {
        const res = await apiFetch("/api/notepad");
        const dbText = typeof res?.content === "string" ? res.content : "";
        if (dbText !== "") {
          pad.value = dbText;
          try {
            localStorage.setItem(STORAGE_KEY, dbText);
          } catch (_) {}
        } else if (saved !== "") {
          await apiFetch("/api/notepad", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ content: saved }),
          });
        }
      } catch (_) {}

      pad.focus();
      pad.addEventListener("input", () => {
        const val = pad.value;
        try {
          localStorage.setItem(STORAGE_KEY, val);
        } catch (_) {}
        if (saveTimer) clearTimeout(saveTimer);
        saveTimer = setTimeout(() => {
          apiFetch("/api/notepad", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ content: val }),
          }).catch(() => {});
        }, 250);
      });
    },
  };
}
