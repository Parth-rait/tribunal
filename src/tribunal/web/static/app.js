(function () {
  "use strict";

  var REFRESH_MS = 3000;
  var timer = null;
  var reloading = false;
  var verdictKeptHandler = null;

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
      element.textContent = element.hasAttribute("data-with-date")
        ? fullDateText(moment) + ", " + shortText
        : shortText;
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

  function padClock(value) {
    return value < 10 ? "0" + value : String(value);
  }

  function clockText(seconds) {
    var whole = Math.max(0, Math.floor(seconds));
    return Math.floor(whole / 60) + ":" + padClock(whole % 60);
  }

  function setupClock() {
    var clocks = document.querySelectorAll("[data-clock]");
    Array.prototype.forEach.call(clocks, function (clock) {
      var started = clock.getAttribute("data-started");
      if (!started) {
        return;
      }
      var startedMs = Date.parse(started);
      if (isNaN(startedMs)) {
        return;
      }
      function tick() {
        var elapsed = (Date.now() - startedMs) / 1000;
        clock.textContent = clockText(elapsed);
      }
      tick();
      window.setInterval(tick, 1000);
    });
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

  function decideFirstKey() {
    return "tribunal-decide-first:" + window.location.pathname;
  }

  function readDecideFirst() {
    try {
      return window.sessionStorage.getItem(decideFirstKey()) === "on";
    } catch (error) {
      return false;
    }
  }

  function writeDecideFirst(on) {
    try {
      if (on) {
        window.sessionStorage.setItem(decideFirstKey(), "on");
      } else {
        window.sessionStorage.removeItem(decideFirstKey());
      }
      return true;
    } catch (error) {
      return false;
    }
  }

  function hasKeptVerdict() {
    try {
      var raw = window.localStorage.getItem(yourVerdictKey());
      return typeof raw === "string" && raw.length > 0;
    } catch (error) {
      return true;
    }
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
      error.classList.add("is-shown");
    } else {
      error.hidden = true;
      error.classList.remove("is-shown");
    }
  }

  function fillVerdict(section, verdict) {
    var radios = section.querySelectorAll('input[type="radio"]');
    Array.prototype.forEach.call(radios, function (radio) {
      radio.checked = verdict.choice === radio.value;
    });
    var reason = section.querySelector("[data-your-verdict-reason]");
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
    var reason = section.querySelector("[data-your-verdict-reason]");
    if (reason) {
      verdict.reason = reason.value.slice(0, 2000);
    }
    return verdict;
  }

  function setupYourVerdict() {
    var sections = document.querySelectorAll(
      "section.your-verdict:not(.view)"
    );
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
          if (verdictKeptHandler) {
            verdictKeptHandler();
          }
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

  function setupDecideFirstChoice() {
    var sections = document.querySelectorAll("[data-decide-first]");
    Array.prototype.forEach.call(sections, function (section) {
      var box = section.querySelector("[data-decide-first-choice]");
      if (!box) {
        return;
      }
      section.hidden = false;
      box.checked = readDecideFirst();
      box.addEventListener("change", function () {
        writeDecideFirst(box.checked);
      });
    });
  }

  function failOpen(workbench) {
    var views = workbench.querySelectorAll("section.view[data-view]");
    Array.prototype.forEach.call(views, function (view) {
      view.hidden = false;
      var body = view.querySelector("[data-view-body]");
      if (body) {
        body.hidden = false;
      }
      var cover = view.querySelector("[data-view-cover]");
      if (cover) {
        cover.classList.remove("is-shown");
      }
    });
    document.body.classList.remove("decide-first-on");
  }

  function setupWorkbench() {
    var workbench = document.querySelector("[data-workbench]");
    if (!workbench) {
      return;
    }
    try {
      buildWorkbench(workbench);
    } catch (error) {
      failOpen(workbench);
    }
  }

  function buildWorkbench(workbench) {
    var views = Array.prototype.slice.call(
      workbench.querySelectorAll("section.view[data-view]")
    );
    var nav = workbench.querySelector("nav.views");
    if (!views.length || !nav) {
      return;
    }
    var links = Array.prototype.slice.call(
      nav.querySelectorAll('a[href^="#"]')
    );
    var coverOn = false;

    function findView(id) {
      for (var index = 0; index < views.length; index += 1) {
        if (views[index].id === id) {
          return views[index];
        }
      }
      return null;
    }

    function viewContaining(element) {
      for (var index = 0; index < views.length; index += 1) {
        if (views[index] === element || views[index].contains(element)) {
          return views[index];
        }
      }
      return null;
    }

    function headingFor(view) {
      return (
        view.querySelector('h2[tabindex="-1"]') || view.querySelector("h2")
      );
    }

    function paint(id) {
      Array.prototype.forEach.call(views, function (view) {
        view.hidden = view.id !== id;
      });
      Array.prototype.forEach.call(links, function (link) {
        if (link.getAttribute("href") === "#" + id) {
          link.setAttribute("aria-current", "true");
        } else {
          link.removeAttribute("aria-current");
        }
      });
    }

    function pickPaper(card) {
      if (!card) {
        return;
      }
      var column = card.closest(".argument-column");
      if (!column) {
        return;
      }
      var cards = column.querySelectorAll(".advocates-pair > .role");
      Array.prototype.forEach.call(cards, function (other) {
        other.hidden = other !== card;
      });
      var picker = column.querySelector(".paper-picker");
      if (picker) {
        var buttons = picker.querySelectorAll("[data-pick]");
        Array.prototype.forEach.call(buttons, function (button) {
          var picked =
            button.getAttribute("data-pick") ===
            card.getAttribute("data-role-id");
          button.setAttribute("aria-pressed", picked ? "true" : "false");
        });
      }
    }

    function applyCover() {
      Array.prototype.forEach.call(views, function (view) {
        var cover = view.querySelector("[data-view-cover]");
        if (!cover) {
          return;
        }
        var body = view.querySelector("[data-view-body]");
        if (body) {
          body.hidden = true;
        }
        cover.classList.add("is-shown");
      });
      document.body.classList.add("decide-first-on");
      coverOn = true;
    }

    function clearCover() {
      Array.prototype.forEach.call(views, function (view) {
        var cover = view.querySelector("[data-view-cover]");
        if (cover) {
          cover.classList.remove("is-shown");
        }
        var body = view.querySelector("[data-view-body]");
        if (body) {
          body.hidden = false;
        }
      });
      document.body.classList.remove("decide-first-on");
      coverOn = false;
    }

    function targetForHash(hash) {
      if (!hash || hash.charAt(0) !== "#" || hash.length < 2) {
        return null;
      }
      var raw = hash.slice(1);
      var id = raw;
      try {
        id = decodeURIComponent(raw);
      } catch (error) {
        id = raw;
      }
      return document.getElementById(id);
    }

    function navigate(hash, options) {
      var opts = options || {};
      var target = targetForHash(hash);
      var view = target ? viewContaining(target) : null;
      if (!view) {
        view =
          findView(opts.defaultId || (coverOn ? "arguments" : "rulings")) ||
          views[0];
      }
      paint(view.id);
      if (target && target !== view && view.contains(target)) {
        if (
          target.matches &&
          target.matches(".argument-column .role")
        ) {
          pickPaper(target);
        }
        if (target.scrollIntoView) {
          target.scrollIntoView({ block: "start" });
        }
        if (opts.focus && target.focus) {
          try {
            target.focus({ preventScroll: true });
          } catch (error) {
            target.focus();
          }
        }
        return view;
      }
      if (opts.focus) {
        var heading = headingFor(view);
        if (heading && heading.focus) {
          heading.focus();
        }
      }
      return view;
    }

    function goTo(id) {
      var hash = "#" + id;
      if (window.location.hash === hash) {
        navigate(hash, { focus: true });
      } else {
        window.location.hash = hash;
      }
    }

    var columns = document.querySelectorAll(
      "[data-arguments] .argument-column"
    );
    Array.prototype.forEach.call(columns, function (column) {
      var cards = column.querySelectorAll(".advocates-pair > .role");
      if (cards.length) {
        pickPaper(cards[0]);
      }
      var buttons = column.querySelectorAll("[data-pick]");
      Array.prototype.forEach.call(buttons, function (button) {
        button.addEventListener("click", function () {
          var id = button.getAttribute("data-pick");
          Array.prototype.forEach.call(cards, function (card) {
            if (card.getAttribute("data-role-id") === id) {
              pickPaper(card);
            }
          });
        });
      });
    });
    var argumentsViews = document.querySelectorAll("[data-arguments]");
    Array.prototype.forEach.call(argumentsViews, function (section) {
      section.classList.add("js-pick");
    });

    var state = workbench.getAttribute("data-run-state");
    var coverApplies = false;
    try {
      coverApplies =
        (state === "complete" || state === "incomplete") &&
        readDecideFirst() &&
        !hasKeptVerdict();
    } catch (error) {
      coverApplies = false;
    }
    if (coverApplies) {
      applyCover();
    }

    Array.prototype.forEach.call(
      workbench.querySelectorAll("[data-write-verdict]"),
      function (button) {
        button.addEventListener("click", function () {
          goTo("your-verdict");
        });
      }
    );
    Array.prototype.forEach.call(
      workbench.querySelectorAll("[data-break-seal]"),
      function (button) {
        button.addEventListener("click", function () {
          writeDecideFirst(false);
          clearCover();
          goTo("rulings");
        });
      }
    );

    verdictKeptHandler = function () {
      if (!coverOn) {
        return;
      }
      writeDecideFirst(false);
      clearCover();
      goTo("rulings");
    };

    workbench.addEventListener("click", function (event) {
      var link =
        event.target && event.target.closest
          ? event.target.closest('a[href^="#"]')
          : null;
      if (!link) {
        return;
      }
      var href = link.getAttribute("href");
      var target = targetForHash(href);
      if (!target) {
        return;
      }
      event.preventDefault();
      if (window.location.hash === href) {
        navigate(href, { focus: true });
      } else {
        window.location.hash = href;
      }
    });

    window.addEventListener("hashchange", function () {
      navigate(window.location.hash, { focus: true });
    });

    navigate(window.location.hash, {
      focus: false,
      defaultId: coverOn ? "arguments" : "rulings",
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    localiseTimes(document);
    document.addEventListener("click", onDocumentClick);
    setupClock();
    setupDecideFirstChoice();
    setupYourVerdict();
    setupWorkbench();
    startPolling();
  });
})();
