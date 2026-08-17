/* Booth registration on-screen keyboard. Blocks the iPad keyboard.
 * Physical keyboard still works while a field is active (keydown → insert).
 */
(function (global) {
  /*
   * Shared key unit = 10 equal letter slots across the panel.
   *
   * Name:
   *   Q W E R T Y U I O P
   *    A S D F G H J K L
   *   ⌫-pad Z X C V B N M ⌫
   *        [ space ]
   *
   * Email (digits always on top):
   *   1 2 3 4 5 6 7 8 9 0
   *   Q W E R T Y U I O P
   *    A S D F G H J K L
   *   ⌫-pad Z X C V B N M ⌫
   *   @ _ . [ space ] .com gmail
   *
   * Number:
   *   1 2 3 / 4 5 6 / 7 8 9 / · 0 ⌫
   */
  var LETTER = {
    name: [
      { keys: ["q", "w", "e", "r", "t", "y", "u", "i", "o", "p"], cls: "osk-row-letters" },
      { keys: ["pad-half", "a", "s", "d", "f", "g", "h", "j", "k", "l", "pad-half"], cls: "osk-row-letters" },
      { keys: ["pad-shift", "z", "x", "c", "v", "b", "n", "m", "back"], cls: "osk-row-letters osk-row-z" },
      { keys: ["space"], cls: "osk-row-bottom" },
    ],
    email: [
      { keys: ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0"], cls: "osk-row-letters osk-row-digits" },
      { keys: ["q", "w", "e", "r", "t", "y", "u", "i", "o", "p"], cls: "osk-row-letters" },
      { keys: ["pad-half", "a", "s", "d", "f", "g", "h", "j", "k", "l", "pad-half"], cls: "osk-row-letters" },
      { keys: ["pad-shift", "z", "x", "c", "v", "b", "n", "m", "back"], cls: "osk-row-letters osk-row-z" },
      { keys: ["@", "_", ".", "space", ".com", "gmail"], cls: "osk-row-bottom osk-row-bottom-email" },
    ],
  };

  var NUM = [
    { keys: ["1", "2", "3"], cls: "osk-row-num" },
    { keys: ["4", "5", "6"], cls: "osk-row-num" },
    { keys: ["7", "8", "9"], cls: "osk-row-num" },
    { keys: ["pad", "0", "back"], cls: "osk-row-num" },
  ];

  var FIELD_IDS = { name: true, mobile: true, email: true };
  var SNIPPETS = { gmail: "gmail", ".com": ".com" };

  var root;
  var rowsEl;
  var form;
  var enabled = true;
  var activeId = null;
  var holdTimer = null;
  var holdRepeat = null;
  var ignorePointerId = null;

  function fieldEl(id) {
    return form ? form.querySelector("#" + id) : document.getElementById(id);
  }

  function allFields() {
    return ["name", "mobile", "email"].map(fieldEl).filter(Boolean);
  }

  function lockNative(el) {
    if (!el) return;
    /* Keep editable so the caret shows; inputmode=none blocks the iPad keyboard. */
    el.removeAttribute("readonly");
    el.setAttribute("inputmode", "none");
    el.setAttribute("autocomplete", "off");
    el.setAttribute("autocorrect", "off");
    el.setAttribute("autocapitalize", "off");
    el.setAttribute("spellcheck", "false");
  }

  function caretEnd(el) {
    if (!el) return;
    try {
      var n = el.value.length;
      el.setSelectionRange(n, n);
    } catch (e) {}
  }

  function insert(ch) {
    var el = fieldEl(activeId);
    if (!el) return;
    ch = String(ch);
    if (activeId === "email") {
      if (ch.length === 1 && /[A-Za-z]/.test(ch)) ch = ch.toLowerCase();
    } else if (activeId === "name") {
      if (ch.length === 1 && /[A-Za-z]/.test(ch)) ch = ch.toUpperCase();
    }
    el.value = (el.value || "") + ch;
    caretEnd(el);
    el.dispatchEvent(new Event("input", { bubbles: true }));
  }

  function backspace() {
    var el = fieldEl(activeId);
    if (!el) return;
    el.value = (el.value || "").slice(0, -1);
    caretEnd(el);
    el.dispatchEvent(new Event("input", { bubbles: true }));
  }

  function keyAction(key) {
    if (key === "pad" || key === "pad-shift" || key === "pad-half") return;
    if (key === "back") {
      backspace();
      return;
    }
    if (key === "space") {
      insert(" ");
      return;
    }
    if (SNIPPETS[key]) {
      insert(SNIPPETS[key]);
      return;
    }
    insert(key);
  }

  function clearHold() {
    if (holdTimer) clearTimeout(holdTimer);
    if (holdRepeat) clearInterval(holdRepeat);
    holdTimer = null;
    holdRepeat = null;
  }

  function bindHold(btn, key) {
    function start(ev) {
      ev.preventDefault();
      keyAction(key);
      if (key !== "back") return;
      clearHold();
      holdTimer = setTimeout(function () {
        holdRepeat = setInterval(backspace, 55);
      }, 380);
    }
    btn.addEventListener("pointerdown", start);
    btn.addEventListener("pointerup", clearHold);
    btn.addEventListener("pointerleave", clearHold);
    btn.addEventListener("pointercancel", clearHold);
  }

  function keyClass(key) {
    if (key === "pad") return "osk-key osk-key-pad";
    if (key === "pad-half") return "osk-key osk-key-pad osk-key-pad-half";
    if (key === "pad-shift") return "osk-key osk-key-pad osk-key-pad-shift";
    if (key === "back") return "osk-key osk-key-back";
    if (key === "gmail" || key === ".com") return "osk-key osk-key-snippet";
    if (key === "space") return "osk-key osk-key-space";
    if (key === "@" || key === "_" || key === ".") return "osk-key osk-key-sym";
    if (/^[0-9]$/.test(key)) return "osk-key osk-key-digit";
    return "osk-key";
  }

  function keyLabel(key) {
    if (key === "pad" || key === "pad-shift" || key === "pad-half") return "";
    if (key === "back") return "⌫";
    if (key === "space") return "";
    if (key === "gmail") return "gmail";
    if (key === ".com") return ".com";
    if (activeId === "name" && key.length === 1 && /[a-z]/i.test(key)) return key.toUpperCase();
    return key;
  }

  function makeKey(key) {
    if (key === "pad" || key === "pad-shift" || key === "pad-half") {
      var spacer = document.createElement("div");
      spacer.className = keyClass(key);
      spacer.setAttribute("aria-hidden", "true");
      return spacer;
    }
    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = keyClass(key);
    btn.setAttribute("data-key", key);
    btn.textContent = keyLabel(key);
    if (key === "space") btn.setAttribute("aria-label", "space");
    if (key === "back") btn.setAttribute("aria-label", "delete");
    bindHold(btn, key);
    return btn;
  }

  function currentRows() {
    if (activeId === "mobile") return NUM;
    return LETTER[activeId] || LETTER.name;
  }

  function render() {
    if (!rowsEl || !activeId) return;
    rowsEl.innerHTML = "";
    currentRows().forEach(function (row) {
      var line = document.createElement("div");
      line.className = "osk-row" + (row.cls ? " " + row.cls : "");
      row.keys.forEach(function (key) {
        line.appendChild(makeKey(key));
      });
      rowsEl.appendChild(line);
    });
  }

  function markActive(id) {
    allFields().forEach(function (el) {
      el.classList.toggle("osk-active", el.id === id);
    });
  }

  function show(id) {
    if (!enabled || !root || !FIELD_IDS[id]) return;
    var el = fieldEl(id);
    if (!el) return;
    activeId = id;
    document.documentElement.classList.add("osk-open");
    document.documentElement.setAttribute("data-osk-field", id);
    root.classList.add("is-open");
    root.setAttribute("aria-hidden", "false");
    markActive(id);
    render();
    try {
      el.focus({ preventScroll: true });
    } catch (e) {
      el.focus();
    }
    caretEnd(el);
  }

  function hide() {
    activeId = null;
    clearHold();
    document.documentElement.classList.remove("osk-open");
    document.documentElement.removeAttribute("data-osk-field");
    if (root) {
      root.classList.remove("is-open");
      root.setAttribute("aria-hidden", "true");
    }
    markActive(null);
    allFields().forEach(function (el) {
      try {
        el.blur();
      } catch (e) {}
    });
  }

  function clearIgnorePointer() {
    ignorePointerId = null;
  }

  function shouldIgnorePointer(ev) {
    return ignorePointerId != null && ev.pointerId === ignorePointerId;
  }

  function allowPhysicalChar(ch) {
    if (!activeId || !ch) return false;
    if (activeId === "mobile") return /^[0-9]$/.test(ch);
    if (activeId === "name") return /^[a-zA-Z \-'.]$/.test(ch);
    /* email */
    return /^[\x20-\x7E]$/.test(ch);
  }

  function onPhysicalKey(e) {
    if (!enabled || !activeId) return;
    if (e.ctrlKey || e.metaKey || e.altKey) return;

    if (e.key === "Escape") {
      e.preventDefault();
      hide();
      return;
    }
    if (e.key === "Backspace") {
      e.preventDefault();
      backspace();
      return;
    }
    if (e.key === "Enter") {
      e.preventDefault();
      return;
    }
    if (e.key === "Tab") {
      e.preventDefault();
      var order = ["name", "mobile", "email"];
      var i = order.indexOf(activeId);
      if (i >= 0) show(order[(i + (e.shiftKey ? order.length - 1 : 1)) % order.length]);
      return;
    }
    if (e.key === " ") {
      e.preventDefault();
      if (allowPhysicalChar(" ")) insert(" ");
      return;
    }
    if (e.key.length === 1 && allowPhysicalChar(e.key)) {
      e.preventDefault();
      insert(e.key);
    }
  }

  function onFieldPointer(ev) {
    if (!enabled) return;
    /* Only ignore the finger that just dismissed — next tap opens immediately. */
    if (shouldIgnorePointer(ev)) {
      ev.preventDefault();
      ev.stopPropagation();
      try {
        ev.currentTarget.blur();
      } catch (e) {}
      return;
    }
    ev.preventDefault();
    ev.stopPropagation();
    show(ev.currentTarget.id);
  }

  function onDocPointer(ev) {
    if (!enabled || !activeId) return;
    var t = ev.target;
    if (root.contains(t)) return;
    if (t.closest && t.closest("#" + activeId)) return;
    hide();
    ignorePointerId = ev.pointerId;
  }

  function onPointerEnd(ev) {
    if (ignorePointerId != null && ev.pointerId === ignorePointerId) {
      clearIgnorePointer();
    }
  }

  function build() {
    root = document.createElement("div");
    root.id = "osk";
    root.className = "osk";
    root.setAttribute("aria-hidden", "true");
    root.innerHTML = '<div class="osk-panel"><div class="osk-rows" id="oskRows"></div></div>';
    var page = document.querySelector(".page.figma-page") || document.body;
    page.appendChild(root);
    rowsEl = root.querySelector("#oskRows");
    root.addEventListener("pointerdown", function (ev) {
      ev.preventDefault();
    });
  }

  function init(options) {
    options = options || {};
    form = options.form || document.getElementById("viewForm");
    enabled = options.enabled !== false;
    if (!form) return;
    form.setAttribute("novalidate", "novalidate");
    build();
    allFields().forEach(function (el) {
      lockNative(el);
      el.addEventListener("pointerdown", onFieldPointer);
      el.addEventListener("focus", function () {
        if (!enabled) return;
        if (ignorePointerId != null) {
          try {
            el.blur();
          } catch (e) {}
          return;
        }
        show(el.id);
      });
    });
    document.addEventListener("pointerdown", onDocPointer);
    document.addEventListener("pointerup", onPointerEnd);
    document.addEventListener("pointercancel", onPointerEnd);
    document.addEventListener("keydown", onPhysicalKey);
  }

  global.BoothOSK = {
    init: init,
    show: show,
    hide: hide,
    setEnabled: function (on) {
      enabled = !!on;
      if (!enabled) hide();
    },
  };
})(window);
