const STORAGE_KEY = "shilp_sahi_rough_notepad_v1";

export function createNotepadView() {
  return {
    mount(root) {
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
      pad.focus();
      pad.addEventListener("input", () => {
        try {
          localStorage.setItem(STORAGE_KEY, pad.value);
        } catch (_) {}
      });
    },
  };
}
