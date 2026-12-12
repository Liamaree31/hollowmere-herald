/* The Hollowmere Herald: the only script on the site.
   It runs the daylight / candlelight switch in the dock and remembers the choice on this device.
   Every page reads fine without it (the switch just stays hidden).
   base.html has one inline line that applies a saved "candle" choice before the page paints. */
(function () {
  var root = document.documentElement;
  var btn = document.getElementById("light");
  if (!btn) return;

  function label() {
    var candle = root.dataset.light === "candle";
    btn.setAttribute("aria-pressed", candle ? "true" : "false");
    btn.setAttribute("aria-label", candle ? "Read by daylight" : "Read by candlelight");
  }

  btn.hidden = false;
  label();

  btn.addEventListener("click", function () {
    var candle = root.dataset.light === "candle";
    if (candle) delete root.dataset.light;
    else root.dataset.light = "candle";
    try { localStorage.setItem("herald-light", candle ? "day" : "candle"); } catch (e) {}
    label();
  });

  /* keep other open tabs in step */
  window.addEventListener("storage", function (e) {
    if (e.key !== "herald-light") return;
    if (e.newValue === "candle") root.dataset.light = "candle";
    else delete root.dataset.light;
    label();
  });
})();
