/* Event guest log — disk on the booth PC is the real store. */
(function (global) {
  var KEY_LAST = "booth_last_guest";
  var KEY_SESSIONS = "booth_sessions";
  var KEY_EVENT = "booth_event_name";
  var MAX_SESSIONS = 5000;
  var API = "/api/guest";
  var API_LIST = "/api/guests";

  function nowIso() {
    return new Date().toISOString();
  }

  function uid() {
    return "g-" + Date.now().toString(36) + "-" + Math.random().toString(36).slice(2, 8);
  }

  function getEventName() {
    try {
      return (localStorage.getItem(KEY_EVENT) || "").trim();
    } catch (e) {
      return "";
    }
  }

  function setEventName(name) {
    try {
      localStorage.setItem(KEY_EVENT, (name || "").trim());
    } catch (e) {}
  }

  function readList() {
    try {
      var list = JSON.parse(localStorage.getItem(KEY_SESSIONS) || "[]");
      return Array.isArray(list) ? list : [];
    } catch (e) {
      return [];
    }
  }

  function writeList(list) {
    localStorage.setItem(KEY_SESSIONS, JSON.stringify(list));
  }

  function cacheLocal(entry) {
    try {
      localStorage.setItem(KEY_LAST, JSON.stringify(entry));
      var list = readList().filter(function (row) {
        return !row || row.id !== entry.id;
      });
      list.unshift(entry);
      if (list.length > MAX_SESSIONS) list = list.slice(0, MAX_SESSIONS);
      writeList(list);
    } catch (e) {}
  }

  function persistToDisk(entry) {
    if (!entry || !entry.id) {
      return Promise.reject(new Error("guest id required"));
    }
    var body = JSON.stringify({ guest: entry });
    function attempt() {
      return fetch(API, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: body,
        cache: "no-store",
        keepalive: true,
      }).then(function (res) {
        if (!res.ok) throw new Error("save failed");
        return res.json();
      }).then(function (data) {
        if (!data || !data.ok) throw new Error((data && data.error) || "save failed");
        return data;
      });
    }
    return attempt()
      .catch(function () {
        return new Promise(function (resolve) {
          setTimeout(resolve, 250);
        }).then(attempt);
      })
      .catch(function () {
        return new Promise(function (resolve) {
          setTimeout(resolve, 500);
        }).then(attempt);
      });
  }

  function persistAll(list) {
    return Promise.all((list || readList()).map(function (entry) {
      return persistToDisk(entry).catch(function () {
        return null;
      });
    }));
  }

  function saveGuest(data) {
    var entry = {
      id: uid(),
      event: getEventName(),
      name: (data.name || "").trim(),
      email: (data.email || "").trim(),
      mobile: (data.mobile || "").trim(),
      savedAt: nowIso(),
      startedAt: "",
      endedAt: "",
      score: "",
      endReason: "",
      played: false,
    };
    cacheLocal(entry);
    return persistToDisk(entry)
      .then(function () {
        return { guest: entry, savedToDisk: true };
      })
      .catch(function () {
        return { guest: entry, savedToDisk: false };
      });
  }

  function updateSession(id, patch) {
    if (!id || !patch) return Promise.resolve(null);
    var updated = null;
    try {
      var list = readList();
      for (var i = 0; i < list.length; i++) {
        if (list[i] && list[i].id === id) {
          list[i] = Object.assign({}, list[i], patch);
          updated = list[i];
          break;
        }
      }
      if (updated) writeList(list);
      var last = getLastGuest();
      if (last && last.id === id) {
        updated = Object.assign({}, last, patch);
        localStorage.setItem(KEY_LAST, JSON.stringify(updated));
      }
    } catch (e) {}
    if (!updated) return Promise.resolve(null);
    return persistToDisk(updated)
      .then(function () {
        return updated;
      })
      .catch(function () {
        return updated;
      });
  }

  function getLastGuest() {
    try {
      return JSON.parse(localStorage.getItem(KEY_LAST) || "null");
    } catch (e) {
      return null;
    }
  }

  function getSessions() {
    return readList();
  }

  function fetchServerGuests() {
    return fetch(API_LIST, { cache: "no-store" })
      .then(function (res) {
        if (!res.ok) throw new Error("api");
        return res.json();
      })
      .then(function (data) {
        return data && Array.isArray(data.guests) ? data.guests : [];
      });
  }

  function csvEscape(v) {
    var s = v == null ? "" : String(v);
    if (/[",\n]/.test(s)) return '"' + s.replace(/"/g, '""') + '"';
    return s;
  }

  function toCsv(list) {
    var cols = ["id", "event", "name", "email", "mobile", "savedAt", "startedAt", "endedAt", "score", "endReason", "played"];
    var rows = [cols.join(",")];
    (list || getSessions()).forEach(function (row) {
      rows.push(
        cols
          .map(function (k) {
            return csvEscape(row[k]);
          })
          .join(",")
      );
    });
    return rows.join("\n");
  }

  function downloadCsv(list) {
    var event = getEventName() || "event";
    var stamp = nowIso().slice(0, 10);
    var blob = new Blob([toCsv(list)], { type: "text/csv;charset=utf-8" });
    var a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "purpleglo-" + event.replace(/[^\w-]+/g, "-") + "-" + stamp + ".csv";
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(function () {
      URL.revokeObjectURL(a.href);
    }, 1000);
  }

  function clearSessions() {
    try {
      localStorage.removeItem(KEY_SESSIONS);
    } catch (e) {}
  }

  global.BoothStorage = {
    saveGuest: saveGuest,
    updateSession: updateSession,
    persistToDisk: persistToDisk,
    persistAll: persistAll,
    getLastGuest: getLastGuest,
    getSessions: getSessions,
    fetchServerGuests: fetchServerGuests,
    getEventName: getEventName,
    setEventName: setEventName,
    toCsv: toCsv,
    downloadCsv: downloadCsv,
    clearSessions: clearSessions,
  };
})(window);
