/* Tap brand/logo 5 times quickly → developer console */
(function (global) {
  function attachDevUnlock(options) {
    options = options || {};
    var target = options.href || "console.html";
    var tapsNeeded = options.taps || 5;
    var windowMs = options.windowMs || 2000;
    var el =
      options.el ||
      document.querySelector(options.selector || ".brand") ||
      null;
    var taps = [];

    if (!el) {
      el = document.createElement("button");
      el.type = "button";
      el.className = "dev-hotspot";
      el.setAttribute("aria-label", "Developer unlock");
      document.body.appendChild(el);
    } else {
      el.style.cursor = "pointer";
      el.setAttribute("role", "button");
      el.setAttribute("aria-label", "Brand");
    }

    function onTap(e) {
      if (e && e.preventDefault) e.preventDefault();
      var now = Date.now();
      taps.push(now);
      taps = taps.filter(function (t) {
        return now - t <= windowMs;
      });
      if (taps.length >= tapsNeeded) {
        taps = [];
        window.location.href = target;
      }
    }

    el.addEventListener("click", onTap);
    el.addEventListener(
      "touchend",
      function (e) {
        // Prefer touch on tablets; avoid double-firing with click
        if (e.cancelable) e.preventDefault();
        onTap(e);
      },
      { passive: false }
    );
  }

  global.attachDevUnlock = attachDevUnlock;
})(window);
