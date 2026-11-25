/* Portfolio v2: what the browser does on its own, with no server trip.
 *
 * Re-creating a component whose pattern id a callback uses costs about a second in this app
 * (Dash recomputes its callback graph), so hiding a line and picking a card never redraw the
 * cards or the legend: they only change props of what is on the page.
 *
 * - Clientside callbacks (namespace `pv2`, wired in ui/portfolio/callbacks/browser.py):
 *   `figure` restyles the server figure, `legend` flips the eyes, `highlight` marks the card,
 *   `excluded` greys the switched-off cards and chips.
 * - A click anywhere on a strategy card picks it (sets the store `pv2-highlight`), except a click
 *   on its own controls (switch, trash, (?)). The name button is a control too, but it picks:
 *   it keeps the card reachable by the keyboard.
 *
 * Every style value comes from the server, in each trace's `meta.look`
 * (ui/portfolio/figures.py); this file only chooses between them.
 */
(function () {
  var NO_UPDATE = function () { return window.dash_clientside.no_update; };
  // names shared with the Python side; tests/ui_portfolio/test_browser_wiring.py checks they match
  var CUT_PREFIX = "pv2-cut:";  // figures.CUT_PREFIX
  var COMBINED_KEY = "combined";  // figures.COMBINED_KEY
  var HIGHLIGHT_STORE = "pv2-highlight";  // ids.STORE_HIGHLIGHT
  var SLOT_CLASS = "pv2-comb-slot";  // cards.SLOT_CLASS
  var CONTROLS = "button, input, label, a, select, textarea, [role='button'], [tabindex]";

  function hiddenKeys(hidden, openData) {
    var key = String((openData || {}).portfolio_id);
    return new Set(((hidden || {})[key] || []).map(String));
  }

  function pickedKey(highlighted, traces) {
    if (highlighted === null || highlighted === undefined) return null;
    var key = String(highlighted);
    var known = traces.some(function (t) { return t.meta && t.meta.line === key; });
    return known ? key : null;
  }

  function restyled(trace, hidden, picked) {
    var meta = trace.meta || {};
    var look = meta.look;
    if (!look) return trace;
    var out = Object.assign({}, trace, {visible: !hidden.has(meta.line)});
    var faded = picked !== null && meta.line !== picked;
    out.opacity = faded ? look.faded : look.opacity;
    if (trace.line && look.width !== null) {
      var width = picked !== null && meta.line === picked ? look.picked_width : look.width;
      out.line = Object.assign({}, trace.line, {width: width});
    }
    return out;
  }

  function restyledShapes(shapes, hidden) {
    return (shapes || []).map(function (shape) {
      var name = shape.name || "";
      if (name.indexOf(CUT_PREFIX) !== 0) return shape;
      return Object.assign({}, shape, {visible: !hidden.has(name.slice(CUT_PREFIX.length))});
    });
  }

  function figure(base, hidden, highlighted, openData) {
    if (!base || !base.data) return NO_UPDATE();
    var keys = hiddenKeys(hidden, openData);
    var picked = pickedKey(highlighted, base.data);
    var data = base.data.map(function (t) { return restyled(t, keys, picked); });
    var layout = Object.assign({}, base.layout || {});
    layout.shapes = restyledShapes(layout.shapes, keys);
    var lines = data.filter(function (t) { return t.meta && t.meta.look; });
    var note = (layout.meta || {}).all_hidden;
    if (note && lines.length && lines.every(function (t) { return t.visible === false; })) {
      layout.annotations = (layout.annotations || []).concat([note]);
    }
    return {data: data, layout: layout};
  }

  function legend(hidden, chipIds, shownTitles, hiddenTitles, openData) {
    var keys = hiddenKeys(hidden, openData);
    var pressed = [], titles = [];
    chipIds.forEach(function (id, i) {
      var shown = !keys.has(String(id.index));
      pressed.push(shown ? "true" : "false");
      titles.push(shown ? shownTitles[i] : hiddenTitles[i]);
    });
    return [pressed, titles];
  }

  function syncPickButtons(picked) {
    // aria-pressed of the name buttons: they carry no id (a pattern id would cost a redraw)
    document.querySelectorAll("#pv2-panel .pv2-scard[data-variant]").forEach(function (card) {
      var button = card.querySelector(".pv2-card-pick");
      if (!button) return;
      var key = card.getAttribute("data-variant");
      var on = picked === null ? key === COMBINED_KEY : key === picked;
      button.setAttribute("aria-pressed", on ? "true" : "false");
    });
  }

  function highlight(highlighted, boxIds, classNames) {
    var key = highlighted === null || highlighted === undefined ? null : String(highlighted);
    if (!boxIds.some(function (id) { return String(id.index) === key; })) key = null;
    var classes = boxIds.map(function (id, i) { return withClass(classNames[i], "pv2-sel", String(id.index) === key); });
    syncPickButtons(key);
    return [classes, SLOT_CLASS + (key === null ? " pv2-sel" : "")];
  }

  function withClass(classes, name, on) {
    var rest = (classes || "").split(" ").filter(function (c) { return c && c !== name; });
    if (on) rest.push(name);
    return rest.join(" ");
  }

  function excluded(store, boxIds, boxClasses, chipIds, chipClasses, openData) {
    var key = String((openData || {}).portfolio_id);
    var off = new Set(((store || {})[key] || []).map(String));
    var boxes = boxIds.map(function (id, i) { return withClass(boxClasses[i], "pv2-excl", off.has(String(id.index))); });
    var chips = chipIds.map(function (id, i) {
      if (id.index === COMBINED_KEY) return chipClasses[i];
      return withClass(chipClasses[i], "pv2-excl", off.has(String(id.index)));
    });
    return [boxes, chips];
  }

  function pickFromClick(event) {
    var target = event.target;
    var card = target.closest && target.closest("#pv2-panel .pv2-scard[data-variant]");
    if (!card || card.classList.contains("pv2-off")) return;
    var control = target.closest(CONTROLS);
    if (control && card.contains(control) && !control.classList.contains("pv2-card-pick")) return;
    var key = card.getAttribute("data-variant");
    // the combined card, or the picked card again, clears the pick
    var value = key === COMBINED_KEY || card.classList.contains("pv2-sel") ? null : parseInt(key, 10);
    window.dash_clientside.set_props(HIGHLIGHT_STORE, {data: value});
  }

  window.dash_clientside = window.dash_clientside || {};
  window.dash_clientside.pv2 = {figure: figure, legend: legend, highlight: highlight, excluded: excluded};
  document.addEventListener("click", pickFromClick);
})();
