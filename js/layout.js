/* Shared booth layout: x/y/rotation/scale applied on visitor pages + layout editor. */
(function (global) {
  var KEY = "purplegloBoothLayout";
  var TABLET_W = 1200;
  var LOGO_W = 483;
  var LOGO_H = 44.41;
  var LOGO_W_PCT = (LOGO_W / TABLET_W) * 100;
  var LOGO_POS = { x: 50, y: 18.8, w: LOGO_W_PCT, rotation: 0, scaleX: 1, scaleY: 1 };

  var DEFAULTS = {
    landing: {
      logo: LOGO_POS,
      touch: { x: 50, y: 52, w: 42, rotation: 0, scaleX: 1, scaleY: 1 },
    },
    form: {
      logo: LOGO_POS,
      name: { x: 50, y: 46, w: 62, rotation: 0, scaleX: 1, scaleY: 1 },
      number: { x: 50, y: 56, w: 62, rotation: 0, scaleX: 1, scaleY: 1 },
      email: { x: 50, y: 66, w: 62, rotation: 0, scaleX: 1, scaleY: 1 },
      continue: { x: 50, y: 80, w: 42, rotation: 0, scaleX: 1, scaleY: 1 },
      back: { x: 16, y: 8, w: 22, rotation: 0, scaleX: 1, scaleY: 1 },
    },
    game: {
      logo: { x: 50, y: 16.5, w: LOGO_W_PCT, rotation: 0, scaleX: 1, scaleY: 1 },
      start: { x: 50, y: 56, w: 46, rotation: 0, scaleX: 1, scaleY: 1 },
      restart: { x: 18, y: 90, w: 22, rotation: 0, scaleX: 1, scaleY: 1 },
      stop: { x: 82, y: 90, w: 22, rotation: 0, scaleX: 1, scaleY: 1 },
    },
  };

  function clone(obj) {
    return JSON.parse(JSON.stringify(obj));
  }

  function normalize(pos) {
    pos = pos || {};
    var scale = pos.scale != null ? pos.scale : 1;
    return {
      x: pos.x != null ? +pos.x : 50,
      y: pos.y != null ? +pos.y : 50,
      w: pos.w != null ? +pos.w : 50,
      rotation: pos.rotation != null ? +pos.rotation : 0,
      scaleX: pos.scaleX != null ? +pos.scaleX : scale,
      scaleY: pos.scaleY != null ? +pos.scaleY : scale,
    };
  }

  function mergeScreen(base, extra) {
    var out = clone(base);
    if (!extra) return out;
    Object.keys(extra).forEach(function (k) {
      out[k] = normalize(Object.assign({}, base[k] || {}, extra[k]));
    });
    return out;
  }

  function load() {
    var data = clone(DEFAULTS);
    try {
      var raw = localStorage.getItem(KEY);
      if (!raw) return data;
      var parsed = JSON.parse(raw);
      Object.keys(DEFAULTS).forEach(function (screen) {
        data[screen] = mergeScreen(DEFAULTS[screen], parsed[screen]);
      });
    } catch (e) {}
    return data;
  }

  function save(data) {
    localStorage.setItem(KEY, JSON.stringify(data));
  }

  function transformCss(pos) {
    pos = normalize(pos);
    return (
      "translate(-50%, -50%) rotate(" +
      pos.rotation +
      "deg) scale(" +
      pos.scaleX +
      ", " +
      pos.scaleY +
      ")"
    );
  }

  function locksAspect(el) {
    return !!(
      el &&
      (el.matches("input") ||
        el.classList.contains("btn-touch") ||
        el.classList.contains("btn-start") ||
        el.classList.contains("live-pill") ||
        el.classList.contains("corner-stop") ||
        el.classList.contains("corner-nav") ||
        el.querySelector(".btn-skin"))
    );
  }

  function applySpot(el, pos) {
    if (!el || !pos) return;
    pos = normalize(pos);
    var isChrome =
      el.classList.contains("corner-stop") || el.classList.contains("corner-nav");
    var isBrand = el.classList.contains("brand");
    /* Brand + corner buttons sit above #openingOverlay; fixed escapes .page stacking */
    el.style.position = isChrome || isBrand ? "fixed" : "absolute";
    el.style.left = pos.x + "%";
    el.style.top = pos.y + "%";
    el.style.right = "auto";
    el.style.bottom = "auto";
    el.style.margin = "0";
    el.style.width = pos.w + "%";
    el.style.height = "auto";
    if (locksAspect(el)) {
      pos.scaleY = pos.scaleX;
      el.style.aspectRatio = el.classList.contains("btn-start") ? "1 / 1" : "571 / 148";
    }
    if (isBrand) {
      pos.w = LOGO_W_PCT;
      pos.scaleX = 1;
      pos.scaleY = 1;
      el.style.width = LOGO_W_PCT + "%";
      el.style.aspectRatio = LOGO_W + " / " + LOGO_H;
    }
    el.style.transform = transformCss(pos);
    el.style.transformOrigin = "center center";
    el.style.zIndex = isChrome ? "60" : isBrand ? "50" : "5";
    el.dataset.rotation = String(pos.rotation);
    el.dataset.scaleX = String(pos.scaleX);
    el.dataset.scaleY = String(pos.scaleY);
  }

  var VIEW = {
    landing: "viewLanding",
    form: "viewForm",
    game: "viewGame",
  };

  function apply(screen) {
    var pack = load()[screen];
    if (!pack) return;
    document.documentElement.classList.add("layout-applied");
    var root = document.getElementById(VIEW[screen]) || document;
    Object.keys(pack).forEach(function (id) {
      var el;
      if (id === "logo") {
        el = document.querySelector(".brand[data-spot='logo']") || document.querySelector("[data-spot='logo']");
        applySpot(el, Object.assign({}, load().landing.logo, { w: LOGO_W_PCT, scaleX: 1, scaleY: 1 }));
        return;
      }
      el = root.querySelector('[data-spot="' + id + '"]');
      if (!el) el = document.querySelector('[data-spot="' + id + '"]');
      applySpot(el, pack[id]);
    });
  }

  function readSpot(el) {
    return normalize({
      x: parseFloat(el.style.left),
      y: parseFloat(el.style.top),
      w: parseFloat(el.style.width),
      rotation: parseFloat(el.dataset.rotation || "0"),
      scaleX: parseFloat(el.dataset.scaleX || "1"),
      scaleY: parseFloat(el.dataset.scaleY || "1"),
    });
  }

  global.BoothLayout = {
    KEY: KEY,
    DEFAULTS: DEFAULTS,
    load: load,
    save: save,
    apply: apply,
    applySpot: applySpot,
    readSpot: readSpot,
    locksAspect: locksAspect,
    normalize: normalize,
    transformCss: transformCss,
    clone: clone,
  };
})(window);
