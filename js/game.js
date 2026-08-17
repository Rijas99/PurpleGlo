/* Visitor game loop — same page as landing/form so the Figma background never reloads. */
(function (global) {
  function init(opts) {
    opts = opts || {};
    var editing = !!opts.editing;
    var demo = !!opts.demo;
    var onBack = opts.onBack || function () {
      window.location.href = "index.html";
    };

    var OPENING = { cmd: "startanim", name: "START_ANIM" };
    var GAME_SECONDS = 60;
    var GAME_SEQUENCE = [
      { cmd: "crownstart", name: "CROWN_START" },
      { cmd: "triangle", name: "TRIANGLE" },
      { cmd: "cross", name: "CROSS" },
      { cmd: "dpluse", name: "D_PLUS_E" },
    ];

    var dot = document.getElementById("dot");
    var connLabel = document.getElementById("connLabel");
    var hint = document.getElementById("hint");
    var timerEl = document.getElementById("timer");
    var statusLine = document.getElementById("statusLine");
    var btnStart = document.getElementById("btnStart");
    var btnStop = document.getElementById("btnStop");
    var btnRestart = document.getElementById("btnRestart");
    var openingOverlay = document.getElementById("openingOverlay");
    var openingTitle = document.getElementById("openingTitle");
    var openingSub = document.getElementById("openingSub");

    var atHome = false;
    var gameActive = false;
    var ending = false;
    var emergencyActive = false;
    var homingInProgress = false;
    var openingInProgress = false;
    var remaining = GAME_SECONDS;
    var timerId = null;
    var gameDeadline = 0;
    var waiters = [];
    var loopToken = 0;
    var homeRetryTimer = null;
    var sessionId = null;
    var lastScore = "";

    function setStatus(text) {
      if (statusLine) statusLine.textContent = text;
    }

    function updateUi() {
      var canStart =
        ws.connected &&
        atHome &&
        !gameActive &&
        !ending &&
        !emergencyActive &&
        !openingInProgress;
      if (editing) {
        btnStart.disabled = false;
        btnStop.disabled = false;
        if (btnRestart) btnRestart.disabled = false;
        return;
      }
      btnStart.disabled = !canStart;
      btnStop.disabled = !ws.connected || ending;
      if (btnRestart) btnRestart.disabled = ending;
      if (hint) {
        hint.classList.toggle(
          "show",
          ws.connected && !atHome && !gameActive && !emergencyActive && !openingInProgress
        );
      }
      timerEl.classList.toggle("playing", gameActive);
      timerEl.classList.toggle("idle", !gameActive);
      btnStart.classList.toggle("is-playing", gameActive);
    }

    function setAtHome(v) {
      atHome = !!v;
      if (v) homingInProgress = false;
      updateUi();
    }

    function showOpening(title, sub) {
      openingTitle.textContent = title || "GET READY";
      var hasSub = !!(sub && String(sub).trim());
      openingSub.textContent = hasSub ? sub : "";
      openingSub.hidden = !hasSub;
      openingOverlay.classList.toggle("countdown", !hasSub && /^(\d+|GO!)$/i.test(String(title || "")));
      openingOverlay.classList.add("show");
      document.body.classList.add("opening-active");
      updateUi();
    }

    function hideOpening() {
      openingOverlay.classList.remove("show");
      openingOverlay.classList.remove("countdown");
      openingSub.hidden = false;
      document.body.classList.remove("opening-active");
      updateUi();
    }

    function ensureAtHome() {
      if (
        !ws.connected ||
        gameActive ||
        ending ||
        emergencyActive ||
        atHome ||
        homingInProgress ||
        openingInProgress
      ) {
        return;
      }
      homingInProgress = true;
      setAtHome(false);
      setStatus("Getting ready…");
      updateUi();
      if (!ws.send("freehome")) {
        homingInProgress = false;
        scheduleHomeRetry(2500);
        return;
      }
      if (homeRetryTimer) clearTimeout(homeRetryTimer);
      homeRetryTimer = setTimeout(function () {
        if (!atHome && !gameActive && !ending && !emergencyActive) {
          homingInProgress = false;
          ensureAtHome();
        }
      }, 15000);
    }

    function scheduleHomeRetry(ms) {
      if (homeRetryTimer) clearTimeout(homeRetryTimer);
      homeRetryTimer = setTimeout(function () {
        ensureAtHome();
      }, ms || 2000);
    }

    function renderTimer() {
      timerEl.textContent = String(Math.max(0, remaining));
    }

    function clearWaiters(reason) {
      var list = waiters.slice();
      waiters = [];
      list.forEach(function (w) {
        w.reject(reason || "cancelled");
      });
    }

    function waitForMatch(predicate, timeoutMs) {
      return new Promise(function (resolve, reject) {
        var entry = { predicate: predicate, resolve: resolve, reject: reject, timer: null };
        entry.timer = setTimeout(function () {
          waiters = waiters.filter(function (w) {
            return w !== entry;
          });
          reject("timeout");
        }, timeoutMs || 180000);
        waiters.push(entry);
      });
    }

    function dispatchMessage(msg) {
      waiters.slice().forEach(function (w) {
        if (w.predicate(msg)) {
          clearTimeout(w.timer);
          waiters = waiters.filter(function (x) {
            return x !== w;
          });
          w.resolve(msg);
        }
      });

      if (/^(HOME|FREE_HOME) COMPLETED$/.test(msg)) {
        if (homeRetryTimer) {
          clearTimeout(homeRetryTimer);
          homeRetryTimer = null;
        }
        setAtHome(true);
        emergencyActive = false;
        if (!gameActive && !openingInProgress) setStatus("Ready when you are");
        updateUi();
        return;
      }

      if (/^(HOME|FREE_HOME) FAILED OR INTERRUPTED$/.test(msg)) {
        homingInProgress = false;
        setAtHome(false);
        if (!gameActive && !ending && !openingInProgress) {
          setStatus("Getting ready…");
          scheduleHomeRetry(2000);
        }
        updateUi();
        return;
      }

      if (/ started\.$/.test(msg)) {
        if (/^(HOME|FREE_HOME) started\./.test(msg) && homingInProgress) {
          setStatus("Getting ready…");
        }
        setAtHome(false);
        updateUi();
        return;
      }

      if (msg === "STOP COMPLETED") {
        setAtHome(false);
        updateUi();
        return;
      }

      if (/^EMERGENCY/.test(msg)) {
        emergencyActive = true;
        homingInProgress = false;
        openingInProgress = false;
        hideOpening();
        setAtHome(false);
        gameActive = false;
        ending = false;
        stopTimer();
        clearWaiters("emergency");
        loopToken++;
        setStatus("Please ask staff for help");
        updateUi();
        return;
      }

      if (/EMERGENCY RELEASED/i.test(msg)) {
        emergencyActive = false;
        setAtHome(false);
        setStatus("Getting ready…");
        updateUi();
        if (!ending) scheduleHomeRetry(800);
        return;
      }

      if (/Send Home|Free Home/i.test(msg) && /first/i.test(msg)) {
        setAtHome(false);
        updateUi();
        scheduleHomeRetry(500);
      }

      var scoreMatch = msg.match(/^SCORE:\s*(.+)$/i);
      if (scoreMatch) {
        lastScore = scoreMatch[1].trim();
        if (sessionId && window.BoothStorage) {
          BoothStorage.updateSession(sessionId, { score: lastScore });
        }
      }
    }

    function stopTimer() {
      if (timerId) {
        clearInterval(timerId);
        timerId = null;
      }
    }

    function startTimer() {
      stopTimer();
      gameDeadline = Date.now() + GAME_SECONDS * 1000;
      remaining = GAME_SECONDS;
      renderTimer();
      timerId = setInterval(function () {
        remaining = Math.max(0, Math.ceil((gameDeadline - Date.now()) / 1000));
        renderTimer();
        if (remaining <= 0) {
          stopTimer();
          endGame("timer");
        }
      }, 200);
    }

    async function sendThenWait(cmd, predicate, timeoutMs) {
      if (!ws.send(cmd)) return;
      try {
        await waitForMatch(predicate, timeoutMs || 20000);
      } catch (err) {}
    }

    function sendAndWaitPattern(pat) {
      setStatus("Go!");
      if (!ws.send(pat.cmd)) {
        return Promise.reject("send_failed");
      }
      return waitForMatch(function (msg) {
        return (
          msg === pat.name + " COMPLETED" ||
          msg === pat.name + " FAILED OR INTERRUPTED" ||
          msg === "STOP COMPLETED" ||
          /^EMERGENCY/.test(msg)
        );
      }, 180000).then(function (msg) {
        if (msg === "STOP COMPLETED" || /^EMERGENCY/.test(msg)) {
          throw msg;
        }
        if (msg.indexOf("FAILED") !== -1) {
          throw msg;
        }
        return msg;
      });
    }

    function sleep(ms) {
      return new Promise(function (resolve) {
        setTimeout(resolve, ms);
      });
    }

    async function patternLoop(token) {
      var seqIdx = 0;
      while (gameActive && token === loopToken && remaining > 0 && !ending) {
        var pat = GAME_SEQUENCE[seqIdx % GAME_SEQUENCE.length];
        seqIdx += 1;
        try {
          await sendAndWaitPattern(pat);
        } catch (err) {
          return;
        }
        if (!gameActive || token !== loopToken || remaining <= 0 || ending) return;
        await sleep(300);
      }
    }

    async function endGame(reason) {
      if (ending) return;
      var didPlay = gameActive || openingInProgress || !!lastScore;
      ending = true;
      gameActive = false;
      openingInProgress = false;
      hideOpening();
      stopTimer();
      remaining = GAME_SECONDS;
      renderTimer();
      loopToken++;
      clearWaiters("end");
      setAtHome(false);
      homingInProgress = false;
      if (homeRetryTimer) {
        clearTimeout(homeRetryTimer);
        homeRetryTimer = null;
      }
      updateUi();
      if (sessionId && window.BoothStorage) {
        BoothStorage.updateSession(sessionId, {
          endedAt: new Date().toISOString(),
          endReason: reason || "",
          score: lastScore,
          played: didPlay,
        });
      }

      if (reason === "restart") {
        setStatus("Restarting…");
        // After stop the arm is halted — Home only works after Release (r).
        await sendThenWait("stop", function (msg) {
          return msg === "STOP COMPLETED";
        }, 20000);
        await sleep(300);
        await sendThenWait("r", function (msg) {
          return /EMERGENCY RELEASED/i.test(msg);
        }, 20000);
        await sleep(300);
        ws.send("h");
        ws.send("scorereset");
        if (homeRetryTimer) {
          clearTimeout(homeRetryTimer);
          homeRetryTimer = null;
        }
        sessionId = null;
        lastScore = "";
        ending = false;
        onBack();
        return;
      }

      if (reason === "soft") {
        setStatus("Stopped — use console Release, then Home");
        ws.send("stop");
        await sleep(800);
        ending = false;
        onBack();
        return;
      }

      setStatus("Thanks for playing!");
      ws.send("softstop");
      await sleep(1500);
      ending = false;
      onBack();
    }

    function onStop() {
      if (editing) return;
      if (!ws.connected || ending) return;
      endGame("soft");
    }

    function onRestart() {
      if (editing) return;
      if (ending) return;
      endGame("restart");
    }

    async function onStart() {
      if (editing) return;
      if (btnStart.disabled || openingInProgress || gameActive || ending) return;

      if (homeRetryTimer) {
        clearTimeout(homeRetryTimer);
        homeRetryTimer = null;
      }
      homingInProgress = false;
      openingInProgress = true;
      ending = false;
      setAtHome(false);
      updateUi();
      showOpening("GET READY", "Opening show…");
      setStatus("Opening show…");

      lastScore = "";
      if (sessionId && window.BoothStorage) {
        BoothStorage.updateSession(sessionId, {
          startedAt: new Date().toISOString(),
          played: true,
          score: "",
          endReason: "",
          endedAt: "",
        });
      }

      ws.send("scorep");

      if (!ws.send(OPENING.cmd)) {
        openingInProgress = false;
        hideOpening();
        setStatus("Could not start opening");
        scheduleHomeRetry(800);
        updateUi();
        return;
      }

      try {
        var openMsg = await waitForMatch(function (msg) {
          return (
            msg === OPENING.name + " COMPLETED" ||
            msg === OPENING.name + " FAILED OR INTERRUPTED" ||
            msg === "STOP COMPLETED" ||
            /^EMERGENCY/.test(msg)
          );
        }, 180000);

        if (ending || emergencyActive) return;
        if (
          openMsg === "STOP COMPLETED" ||
          /^EMERGENCY/.test(openMsg) ||
          openMsg.indexOf("FAILED") !== -1
        ) {
          openingInProgress = false;
          hideOpening();
          setStatus("Opening interrupted — check console");
          scheduleHomeRetry(800);
          updateUi();
          return;
        }
      } catch (err) {
        if (ending || emergencyActive) return;
        openingInProgress = false;
        hideOpening();
        setStatus("Opening timed out — check console");
        scheduleHomeRetry(800);
        updateUi();
        return;
      }

      if (ending || emergencyActive) return;

      ws.send("scorestart");
      setStatus("Get ready…");
      var n;
      for (n = 3; n >= 1; n--) {
        if (ending || emergencyActive) return;
        showOpening(String(n), "");
        await sleep(1000);
      }
      if (ending || emergencyActive) return;

      showOpening("GO!", "");
      setStatus("Go!");
      await sleep(400);
      if (ending || emergencyActive) return;

      hideOpening();
      openingInProgress = false;
      gameActive = true;
      updateUi();
      startTimer();
      loopToken++;
      patternLoop(loopToken);
    }

    var WsCtor = demo && typeof DemoRobotWS === "function" ? DemoRobotWS : RobotWS;
    var ws = new WsCtor({
      onOpen: function () {
        if (dot) dot.classList.add("on");
        if (connLabel) connLabel.textContent = demo ? "Demo" : "Live";
        setAtHome(false);
        setStatus("Getting ready…");
        updateUi();
        scheduleHomeRetry(600);
      },
      onClose: function () {
        if (dot) dot.classList.remove("on");
        if (connLabel) connLabel.textContent = "Reconnecting…";
        homingInProgress = false;
        setAtHome(false);
        if (homeRetryTimer) {
          clearTimeout(homeRetryTimer);
          homeRetryTimer = null;
        }
        if (gameActive || openingInProgress) {
          gameActive = false;
          openingInProgress = false;
          hideOpening();
          stopTimer();
          loopToken++;
          clearWaiters("disconnect");
          setStatus("Reconnecting…");
        } else if (!ending) {
          setStatus("Getting ready…");
        }
        updateUi();
      },
      onMessage: function (msg) {
        dispatchMessage(msg);
      },
      onStatus: function () {},
    });

    btnStart.addEventListener("click", onStart);
    btnStop.addEventListener("click", onStop);
    if (btnRestart) btnRestart.addEventListener("click", onRestart);

    renderTimer();
    updateUi();
    ws.connect();

    return {
      send: function (cmd) {
        return ws.send(cmd);
      },
      setSession: function (id) {
        sessionId = id || null;
      },
      ws: ws,
    };
  }

  global.BoothGame = { init: init };
})(window);
