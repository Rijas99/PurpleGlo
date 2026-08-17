/* Portrait tablet app shell: 1200×2000 layout + desktop preview scale + PWA. */
(function () {
  var TABLET_W = 1200;
  var TABLET_H = 2000;
  var params = new URLSearchParams(window.location.search);
  var forcePreview = params.has("preview");
  var forceNative = params.has("native");

  function isStandalone() {
    return (
      window.matchMedia("(display-mode: standalone)").matches ||
      window.matchMedia("(display-mode: fullscreen)").matches ||
      window.navigator.standalone === true
    );
  }

  function isRealTablet() {
    var coarse = window.matchMedia("(pointer: coarse)").matches;
    var portrait = window.matchMedia("(orientation: portrait)").matches;
    var touch = navigator.maxTouchPoints > 0;
    return isStandalone() || ((coarse || touch) && portrait && window.innerWidth <= 1400);
  }

  function shouldPreview() {
    if (forceNative) return false;
    if (isRealTablet()) return false;
    // Desktop debug only — never wrap a real tablet in the scaled bezel.
    return forcePreview;
  }

  function lockPortrait() {
    var orient = screen.orientation;
    if (orient && orient.lock) {
      orient.lock("portrait").catch(function () {});
    }
  }

  function scalePreview(bezel) {
    var pad = 48;
    var availW = Math.max(120, window.innerWidth - pad);
    var availH = Math.max(120, window.innerHeight - pad);
    var s = Math.min(availW / TABLET_W, availH / TABLET_H, 1);
    bezel.style.transform = "scale(" + s + ")";
  }

  function wrapPreview() {
    if (document.documentElement.classList.contains("tablet-preview")) return;
    document.documentElement.classList.add("tablet-preview");
    var stage = document.createElement("div");
    stage.className = "tablet-stage";
    var badge = document.createElement("div");
    badge.className = "tablet-badge";
    badge.textContent = "Tablet preview 1200×2000 portrait";
    var bezel = document.createElement("div");
    bezel.className = "tablet-bezel";
    var screen = document.createElement("div");
    screen.className = "tablet-screen";
    while (document.body.firstChild) {
      screen.appendChild(document.body.firstChild);
    }
    bezel.appendChild(screen);
    stage.appendChild(badge);
    stage.appendChild(bezel);
    document.body.appendChild(stage);
    function fit() {
      scalePreview(bezel);
    }
    fit();
    window.addEventListener("resize", fit);
  }

  function boot() {
    lockPortrait();
    if (shouldPreview()) wrapPreview();
    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("./sw.js").catch(function () {});
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
