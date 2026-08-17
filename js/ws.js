/* Shared WebSocket client for booth pages */
(function (global) {
  var DEFAULT_HOST = "192.168.4.10";
  var PORT = 12345;
  var RETRY_MS = 3000;
  var HOST_KEY = "booth_ws_host";

  function RobotWS(options) {
    options = options || {};
    this.onOpen = options.onOpen || function () {};
    this.onClose = options.onClose || function () {};
    this.onMessage = options.onMessage || function () {};
    this.onStatus = options.onStatus || function () {};
    this.socket = null;
    this.host = this._loadHost(options.host);
    this._intentional = false;
    this._retry = null;
    this.connected = false;
  }

  RobotWS.prototype._loadHost = function (fallback) {
    try {
      var h = localStorage.getItem(HOST_KEY);
      if (h) return h;
    } catch (e) {}
    return fallback || DEFAULT_HOST;
  };

  RobotWS.prototype.setHost = function (host) {
    this.host = (host || "").trim() || DEFAULT_HOST;
    try {
      localStorage.setItem(HOST_KEY, this.host);
    } catch (e) {}
  };

  RobotWS.prototype.connect = function () {
    var self = this;
    this._intentional = false;
    if (this._retry) {
      clearTimeout(this._retry);
      this._retry = null;
    }
    if (this.socket) {
      try {
        this._intentional = true;
        this.socket.close();
      } catch (e) {}
      this.socket = null;
      this._intentional = false;
    }

    var url = "ws://" + this.host + ":" + PORT;
    this.onStatus("Connecting to " + url + "…");
    try {
      this.socket = new WebSocket(url);
    } catch (err) {
      this.connected = false;
      this.onStatus("Connect failed");
      this._scheduleRetry();
      return;
    }

    this.socket.onopen = function () {
      self.connected = true;
      self.onStatus("Connected");
      self.onOpen();
    };
    this.socket.onclose = function () {
      self.connected = false;
      self.onStatus("Disconnected");
      self.onClose();
      if (!self._intentional) self._scheduleRetry();
    };
    this.socket.onerror = function () {
      self.onStatus("WebSocket error");
    };
    this.socket.onmessage = function (ev) {
      self.onMessage(String(ev.data || ""));
    };
  };

  RobotWS.prototype._scheduleRetry = function () {
    var self = this;
    if (this._retry) clearTimeout(this._retry);
    this._retry = setTimeout(function () {
      if (!self.connected) self.connect();
    }, RETRY_MS);
  };

  RobotWS.prototype.send = function (cmd) {
    if (!this.socket || this.socket.readyState !== WebSocket.OPEN) {
      this.onStatus("Not connected — cannot send " + cmd);
      return false;
    }
    this.socket.send(cmd);
    return true;
  };

  RobotWS.prototype.disconnect = function () {
    this._intentional = true;
    if (this._retry) {
      clearTimeout(this._retry);
      this._retry = null;
    }
    if (this.socket) {
      try {
        this.socket.close();
      } catch (e) {}
      this.socket = null;
    }
    this.connected = false;
  };

  RobotWS.DEFAULT_HOST = DEFAULT_HOST;

  /**
   * Offline UI walkthrough — same API as RobotWS, no network.
   * Activate with ?demo=1 (never used in normal booth operation).
   */
  function DemoRobotWS(options) {
    options = options || {};
    this.onOpen = options.onOpen || function () {};
    this.onClose = options.onClose || function () {};
    this.onMessage = options.onMessage || function () {};
    this.onStatus = options.onStatus || function () {};
    this.host = "demo";
    this.socket = null;
    this.connected = false;
    this._timers = [];
    this._score = 0;
  }

  DemoRobotWS.prototype._emit = function (msg, delayMs) {
    var self = this;
    var t = setTimeout(function () {
      self.onMessage(msg);
    }, delayMs || 0);
    this._timers.push(t);
  };

  DemoRobotWS.prototype._clearTimers = function () {
    this._timers.forEach(clearTimeout);
    this._timers = [];
  };

  DemoRobotWS.prototype.connect = function () {
    var self = this;
    this._clearTimers();
    this.onStatus("Demo mode — no robot");
    setTimeout(function () {
      self.connected = true;
      self.onStatus("Demo connected");
      self.onOpen();
    }, 120);
  };

  DemoRobotWS.prototype.send = function (cmd) {
    if (!this.connected) {
      this.onStatus("Demo not ready — cannot send " + cmd);
      return false;
    }
    cmd = String(cmd || "").trim().toLowerCase();
    var map = {
      freehome: { start: "FREE_HOME started.", done: "FREE_HOME COMPLETED", ms: 700 },
      home: { start: "HOME started.", done: "HOME COMPLETED", ms: 700 },
      startanim: { start: "START_ANIM started.", done: "START_ANIM COMPLETED", ms: 2800 },
      crownstart: { start: "CROWN_START started.", done: "CROWN_START COMPLETED", ms: 1100 },
      triangle: { start: "TRIANGLE started.", done: "TRIANGLE COMPLETED", ms: 1100 },
      cross: { start: "CROSS started.", done: "CROSS COMPLETED", ms: 1100 },
      dpluse: { start: "D_PLUS_E started.", done: "D_PLUS_E COMPLETED", ms: 1100 },
      stop: { start: null, done: "STOP COMPLETED", ms: 400 },
      softstop: { start: null, done: "STOP COMPLETED", ms: 500 },
      r: { start: null, done: "EMERGENCY RELEASED. Send Home (h) when ready.", ms: 400 },
      h: { start: "HOME started.", done: "HOME COMPLETED", ms: 700 },
    };
    var entry = map[cmd];
    if (entry) {
      if (entry.start) this._emit(entry.start, 40);
      this._emit(entry.done, entry.ms);
      if (
        cmd === "crownstart" ||
        cmd === "triangle" ||
        cmd === "cross" ||
        cmd === "dpluse"
      ) {
        this._score += 1;
        this._emit("SCORE: " + this._score, Math.floor(entry.ms * 0.55));
      }
      return true;
    }
    if (cmd === "scorestart" || cmd === "scorereset" || cmd === "scorep" || cmd === "scoreh") {
      if (cmd === "scorereset") this._score = 0;
      return true;
    }
    this.onStatus("Demo ignored: " + cmd);
    return true;
  };

  DemoRobotWS.prototype.disconnect = function () {
    this._clearTimers();
    this.connected = false;
    this.onClose();
  };

  DemoRobotWS.prototype.setHost = function () {};

  global.RobotWS = RobotWS;
  global.DemoRobotWS = DemoRobotWS;
})(window);
