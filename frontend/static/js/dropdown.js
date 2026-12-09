let activeMenu = null;
let activeTrigger = null;
let activeSelect = null;
let focusedIdx = -1;

const CHEVRON_SVG = `<svg class="cs-chevron" width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 6l4 4 4-4"/></svg>`;
const CHECK_SVG = `<svg class="cs-check" width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3.5 8.5L6.5 11.5L12.5 4.5"/></svg>`;

export function closeCustomSelect(returnFocus = false) {
  if (activeMenu) {
    activeMenu.remove();
    activeMenu = null;
  }
  if (activeTrigger) {
    activeTrigger.setAttribute("aria-expanded", "false");
    activeTrigger.classList.remove("is-open");
    if (returnFocus) activeTrigger.focus();
  }
  activeTrigger = null;
  activeSelect = null;
  focusedIdx = -1;
}

function positionMenu(menu, trigger) {
  const rect = trigger.getBoundingClientRect();
  const margin = 8;
  const maxMenuH = 220;
  const spaceBelow = window.innerHeight - rect.bottom - margin;
  const spaceAbove = rect.top - margin;

  menu.style.minWidth = `${Math.max(rect.width, 120)}px`;
  menu.style.maxWidth = `${Math.max(rect.width, window.innerWidth - margin * 2)}px`;
  menu.style.maxHeight = `${maxMenuH}px`;

  const naturalH = Math.min(maxMenuH, menu.scrollHeight || maxMenuH);
  const flipUp = spaceBelow < Math.min(naturalH, 160) && spaceAbove > spaceBelow;

  if (flipUp) {
    const avail = Math.min(maxMenuH, Math.max(80, spaceAbove - 4));
    menu.style.maxHeight = `${avail}px`;
    menu.style.top = `${Math.max(margin, rect.top - Math.min(naturalH, avail) - 4)}px`;
  } else {
    const avail = Math.min(maxMenuH, Math.max(80, spaceBelow - 4));
    menu.style.maxHeight = `${avail}px`;
    menu.style.top = `${rect.bottom + 4}px`;
  }

  const menuW = menu.offsetWidth || rect.width;
  const left = Math.max(margin, Math.min(rect.left, window.innerWidth - menuW - margin));
  menu.style.left = `${left}px`;
}

function openCustomSelect(sel, trigger) {
  if (activeTrigger === trigger) {
    closeCustomSelect(false);
    return;
  }
  closeCustomSelect(false);

  const opts = Array.from(sel.options);
  if (!opts.length) return;

  const menu = document.createElement("div");
  menu.id = "cs-portal-menu";
  menu.className = "cs-menu";
  menu.setAttribute("role", "listbox");

  focusedIdx = Math.max(0, opts.findIndex((o) => o.value === sel.value));

  const renderOptions = () => {
    menu.innerHTML = "";
    opts.forEach((o, idx) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "cs-option";
      btn.setAttribute("role", "option");
      const isSel = o.value === sel.value;
      btn.setAttribute("aria-selected", isSel ? "true" : "false");
      if (isSel) btn.classList.add("is-selected");
      if (idx === focusedIdx) btn.classList.add("is-focused");
      if (o.disabled) btn.disabled = true;

      const lbl = document.createElement("span");
      lbl.className = "cs-opt-label";
      lbl.textContent = o.textContent || "";
      btn.appendChild(lbl);

      if (isSel) {
        const chk = document.createElement("span");
        chk.innerHTML = CHECK_SVG;
        btn.appendChild(chk.firstElementChild);
      }

      btn.addEventListener("mouseenter", () => {
        focusedIdx = idx;
        menu.querySelectorAll(".cs-option").forEach((el, i) => el.classList.toggle("is-focused", i === idx));
      });
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        if (o.disabled) return;
        selectOption(sel, trigger, o);
      });
      menu.appendChild(btn);
    });
  };

  renderOptions();
  document.body.appendChild(menu);
  activeMenu = menu;
  activeTrigger = trigger;
  activeSelect = sel;
  trigger.setAttribute("aria-expanded", "true");
  trigger.classList.add("is-open");
  positionMenu(menu, trigger);

  const selectedEl = menu.querySelector(".cs-option.is-selected");
  if (selectedEl) selectedEl.scrollIntoView({ block: "nearest" });
}

function selectOption(sel, trigger, opt) {
  const changed = sel.value !== opt.value;
  sel.value = opt.value;
  const labelEl = trigger.querySelector(".cs-trigger-label");
  if (labelEl) labelEl.textContent = opt.textContent || "";
  closeCustomSelect(true);
  if (changed) {
    sel.dispatchEvent(new Event("change", { bubbles: true }));
  }
}

function syncTriggerFromSelect(sel, trigger) {
  const selectedOpt = sel.options[sel.selectedIndex] || sel.options[0];
  const labelEl = trigger.querySelector(".cs-trigger-label");
  if (labelEl) labelEl.textContent = selectedOpt ? selectedOpt.textContent : "";
  trigger.classList.toggle("input-error", sel.classList.contains("input-error"));
  trigger.disabled = Boolean(sel.disabled);
}

export function enhanceCustomSelects(root = document.body) {
  if (!root || typeof root.querySelectorAll !== "function") return;
  const selects = root.querySelectorAll("select");
  selects.forEach((sel) => {
    if (sel.dataset.csEnhanced === "1") {
      const next = sel.nextElementSibling;
      if (next && next.classList.contains("cs-wrap")) {
        const trg = next.querySelector(".cs-trigger");
        if (trg) syncTriggerFromSelect(sel, trg);
      }
      return;
    }
    sel.dataset.csEnhanced = "1";
    sel.style.display = "none";

    const wrap = document.createElement("div");
    wrap.className = "cs-wrap";
    if (sel.classList.contains("w-full") || sel.style.width === "100%") wrap.classList.add("w-full");
    if (sel.classList.contains("grow")) wrap.classList.add("grow");
    if (sel.classList.contains("select-part")) wrap.classList.add("select-part");

    const trigger = document.createElement("button");
    trigger.type = "button";
    trigger.className = "cs-trigger";
    if (sel.classList.contains("input-error")) trigger.classList.add("input-error");
    trigger.setAttribute("aria-haspopup", "listbox");
    trigger.setAttribute("aria-expanded", "false");
    if (sel.getAttribute("aria-label")) {
      trigger.setAttribute("aria-label", sel.getAttribute("aria-label"));
    }

    const labelSpan = document.createElement("span");
    labelSpan.className = "cs-trigger-label";
    trigger.appendChild(labelSpan);

    const chevWrap = document.createElement("span");
    chevWrap.innerHTML = CHEVRON_SVG;
    trigger.appendChild(chevWrap.firstElementChild);

    syncTriggerFromSelect(sel, trigger);

    // Forward focus & scrollIntoView from hidden <select> to visible trigger
    sel.focus = (opts) => trigger.focus(opts);
    sel.scrollIntoView = (opts) => trigger.scrollIntoView(opts);

    if (sel.id) {
      const lbl = document.querySelector(`label[for="${CSS.escape(sel.id)}"]`);
      if (lbl && lbl.dataset.csBound !== "1") {
        lbl.dataset.csBound = "1";
        lbl.addEventListener("click", (e) => {
          e.preventDefault();
          trigger.focus();
        });
      }
    }

    trigger.addEventListener("click", (e) => {
      e.stopPropagation();
      if (sel.disabled) return;
      openCustomSelect(sel, trigger);
    });

    trigger.addEventListener("keydown", (e) => {
      if (sel.disabled) return;
      if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        e.preventDefault();
        if (activeTrigger !== trigger) {
          openCustomSelect(sel, trigger);
        } else if (activeMenu) {
          const btns = Array.from(activeMenu.querySelectorAll(".cs-option"));
          if (!btns.length) return;
          focusedIdx = e.key === "ArrowDown"
            ? Math.min(btns.length - 1, focusedIdx + 1)
            : Math.max(0, focusedIdx - 1);
          btns.forEach((b, i) => b.classList.toggle("is-focused", i === focusedIdx));
          btns[focusedIdx]?.scrollIntoView({ block: "nearest" });
        }
      } else if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        if (activeTrigger === trigger && activeMenu && focusedIdx >= 0) {
          const opt = sel.options[focusedIdx];
          if (opt && !opt.disabled) selectOption(sel, trigger, opt);
        } else {
          openCustomSelect(sel, trigger);
        }
      } else if (e.key === "Escape") {
        if (activeTrigger === trigger) {
          e.preventDefault();
          closeCustomSelect(true);
        }
      } else if (e.key === "Tab") {
        if (activeTrigger === trigger) closeCustomSelect(false);
      }
    });

    wrap.appendChild(trigger);
    sel.insertAdjacentElement("afterend", wrap);
  });
}

let initialized = false;
export function initCustomSelects() {
  if (initialized) return;
  initialized = true;

  document.addEventListener("click", (e) => {
    if (activeMenu && !activeMenu.contains(e.target) && (!activeTrigger || !activeTrigger.contains(e.target))) {
      closeCustomSelect(false);
    }
  });

  window.addEventListener(
    "scroll",
    (e) => {
      if (activeMenu && e.target !== activeMenu && !activeMenu.contains(e.target)) {
        closeCustomSelect(false);
      }
    },
    true
  );

  window.addEventListener("resize", () => {
    if (activeMenu) closeCustomSelect(false);
  });

  const observer = new MutationObserver(() => {
    if (activeMenu && activeTrigger && !document.body.contains(activeTrigger)) {
      closeCustomSelect(false);
    }
    enhanceCustomSelects(document.body);
  });
  observer.observe(document.body, { childList: true, subtree: true });
  enhanceCustomSelects(document.body);
}
