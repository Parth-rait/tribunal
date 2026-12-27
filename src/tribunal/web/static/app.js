(function () {
  "use strict";

  var REFRESH_MS = 3000;

  function liveRegion() {
    return document.getElementById("changing");
  }

  function runIsWorking(state) {
    return state === "arguing" || state === "judging";
  }

  var timer = null;

  function stopPolling() {
    if (timer !== null) {
      window.clearInterval(timer);
      timer = null;
    }
  }

  function adoptFragment(region, incoming) {
    var replacement = region.ownerDocument.createDocumentFragment();
    Array.prototype.slice.call(incoming.childNodes).forEach(function (node) {
      replacement.appendChild(document.importNode(node, true));
    });
    region.replaceChildren(replacement);
    if (incoming.dataset.runState) {
      region.dataset.runState = incoming.dataset.runState;
    }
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
      adoptFragment(region, incoming);
      if (!runIsWorking(region.dataset.runState)) {
        stopPolling();
      }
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

  document.addEventListener("DOMContentLoaded", startPolling);
})();
