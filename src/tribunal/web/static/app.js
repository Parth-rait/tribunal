(function () {
  "use strict";

  var REFRESH_MS = 3000;
  var timer = null;
  var reloading = false;

  function liveRegion() {
    return document.getElementById("changing");
  }

  function runIsWorking(state) {
    return state === "arguing" || state === "judging";
  }

  function stopPolling() {
    if (timer !== null) {
      window.clearInterval(timer);
      timer = null;
    }
  }

  function localTimeText(moment) {
    return moment.toLocaleTimeString([], {
      hour: "2-digit",
      minute: "2-digit",
    });
  }

  function fullDateText(moment) {
    return moment.toLocaleDateString([], {
      weekday: "long",
      year: "numeric",
      month: "long",
      day: "numeric",
    });
  }

  function localiseTimes(root) {
    if (!root || !root.querySelectorAll) {
      return;
    }
    var times = root.querySelectorAll("time[datetime]");
    Array.prototype.forEach.call(times, function (element) {
      var raw = element.getAttribute("datetime");
      if (!raw) {
        return;
      }
      var moment = new Date(raw);
      if (isNaN(moment.getTime())) {
        return;
      }
      var shortText = localTimeText(moment);
      element.textContent = shortText;
      element.title = fullDateText(moment) + ", " + shortText;
    });
  }

  function openLinkedSheet(link) {
    var href = link.getAttribute("href") || "";
    if (href.charAt(0) !== "#") {
      return;
    }
    var target = document.getElementById(href.slice(1));
    if (!target) {
      return;
    }
    var details = target.closest("details");
    if (details && !details.open) {
      details.open = true;
    }
  }

  function updateStatedElements(region, incoming) {
    var incomingNodes = incoming.querySelectorAll(
      "[data-role-id][data-role-state]"
    );
    Array.prototype.forEach.call(incomingNodes, function (node) {
      var id = node.getAttribute("data-role-id");
      var state = node.getAttribute("data-role-state");
      var current = region.querySelector(
        '[data-role-id="' + id + '"]'
      );
      if (!current) {
        return;
      }
      if (current.getAttribute("data-role-state") === state) {
        return;
      }
      var replacement = document.importNode(node, true);
      if (current.parentNode) {
        current.parentNode.replaceChild(replacement, current);
      }
      localiseTimes(replacement);
    });
  }

  function updateLiveText(region, incoming) {
    var incomingNodes = incoming.querySelectorAll("[data-live]");
    Array.prototype.forEach.call(incomingNodes, function (node) {
      var key = node.getAttribute("data-live");
      var current = region.querySelector('[data-live="' + key + '"]');
      if (current && current.textContent !== node.textContent) {
        current.textContent = node.textContent;
      }
    });
  }

  function reloadFinishedOnce() {
    if (reloading) {
      return;
    }
    reloading = true;
    stopPolling();
    window.location.reload();
  }

  async function pollOnce() {
    var region = liveRegion();
    if (!region) {
      stopPolling();
      return;
    }
    var url = region.dataset.statusUrl;
    if (!url) {
      stopPolling();
      return;
    }
    try {
      var response = await fetch(url, {
        headers: { Accept: "text/html" },
        cache: "no-store",
      });
      if (!response.ok) {
        return;
      }
      var text = await response.text();
      var parsed = new DOMParser().parseFromString(text, "text/html");
      var incoming = parsed.getElementById("changing");
      if (!incoming) {
        return;
      }
      var nextState = incoming.dataset.runState || "";
      if (!nextState) {
        return;
      }
      if (!runIsWorking(nextState)) {
        reloadFinishedOnce();
        return;
      }
      region.dataset.runState = nextState;
      updateStatedElements(region, incoming);
      updateLiveText(region, incoming);
    } catch (error) {
      // Keep asking while the page is open; a reload also works.
    }
  }

  function startPolling() {
    var region = liveRegion();
    if (!region) {
      return;
    }
    if (!runIsWorking(region.dataset.runState)) {
      stopPolling();
      return;
    }
    if (timer === null) {
      timer = window.setInterval(pollOnce, REFRESH_MS);
    }
  }

  function onDocumentClick(event) {
    var link = event.target && event.target.closest
      ? event.target.closest("a.fact-link")
      : null;
    if (link) {
      openLinkedSheet(link);
    }
  }

  function yourVerdictKey() {
    return (
      "tribunal-your-verdict:" +
      window.location.pathname +
      window.location.search
    );
  }

  function setVerdictStatus(section, message) {
    var status = section.querySelector("[data-your-verdict-status]");
    if (status) {
      status.textContent = message;
    }
  }

  function setVerdictError(section, message) {
    var error = section.querySelector("[data-your-verdict-error]");
    if (!error) {
      return;
    }
    if (message) {
      error.textContent = message;
      error.hidden = false;
    } else {
      error.hidden = true;
    }
  }

  function fillVerdict(section, verdict) {
    var radios = section.querySelectorAll('input[type="radio"]');
    Array.prototype.forEach.call(radios, function (radio) {
      radio.checked = verdict.choice === radio.value;
    });
    var reason = section.querySelector("#your-verdict-reason");
    if (reason) {
      reason.value =
        typeof verdict.reason === "string" ? verdict.reason.slice(0, 2000) : "";
    }
  }

  function clearVerdict(section) {
    fillVerdict(section, { choice: null, reason: "" });
  }

  function collectVerdict(section) {
    var verdict = { choice: null, reason: "" };
    var radios = section.querySelectorAll('input[type="radio"]');
    Array.prototype.forEach.call(radios, function (radio) {
      if (radio.checked) {
        verdict.choice = radio.value;
      }
    });
    var reason = section.querySelector("#your-verdict-reason");
    if (reason) {
      verdict.reason = reason.value.slice(0, 2000);
    }
    return verdict;
  }

  function setupYourVerdict() {
    var sections = document.querySelectorAll("section.your-verdict");
    Array.prototype.forEach.call(sections, function (section) {
      var key = yourVerdictKey();
      var keepButton = section.querySelector("[data-your-verdict-keep]");
      var removeButton = section.querySelector("[data-your-verdict-remove]");
      try {
        var raw = window.localStorage.getItem(key);
        if (raw) {
          var stored = JSON.parse(raw);
          if (stored && typeof stored === "object") {
            fillVerdict(section, stored);
            setVerdictStatus(section, "Your verdict is kept in this browser.");
          }
        }
      } catch (error) {
        setVerdictError(
          section,
          "Your verdict could not be kept in this browser."
        );
      }
      if (keepButton) {
        keepButton.addEventListener("click", function () {
          var verdict = collectVerdict(section);
          if (!verdict.choice) {
            setVerdictError(
              section,
              "Choose JUSTIFIED or NOT JUSTIFIED first."
            );
            return;
          }
          try {
            window.localStorage.setItem(key, JSON.stringify(verdict));
          } catch (error) {
            setVerdictError(
              section,
              "Your verdict could not be kept in this browser."
            );
            return;
          }
          setVerdictError(section, "");
          setVerdictStatus(section, "Your verdict is kept in this browser.");
        });
      }
      if (removeButton) {
        removeButton.addEventListener("click", function () {
          try {
            window.localStorage.removeItem(key);
          } catch (error) {
            setVerdictError(
              section,
              "Your verdict could not be kept in this browser."
            );
            return;
          }
          clearVerdict(section);
          setVerdictError(section, "");
          setVerdictStatus(section, "Your verdict is not kept in this browser.");
        });
      }
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    localiseTimes(document);
    document.addEventListener("click", onDocumentClick);
    setupYourVerdict();
    startPolling();
  });
})();
