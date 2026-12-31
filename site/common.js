// Shared helpers for the Results and Log pages. No dependencies.
(function () {
  const cfg = window.SCARYEST || {};
  async function loadResults() {
    if (window.__RESULTS__) return window.__RESULTS__;           // inlined preview
    const r = await fetch(cfg.RESULTS_URL || "data/results.json", { cache: "no-store" });
    if (!r.ok) throw new Error("Could not load results (" + r.status + ")");
    return r.json();
  }
  function h(tag, attrs, ...kids) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v == null || v === false) continue;
      if (k === "class") e.className = v;
      else if (k === "text") e.textContent = v;
      else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
      else e.setAttribute(k, v === true ? "" : v);
    }
    for (const kid of kids.flat()) if (kid != null && kid !== false) e.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
    return e;
  }
  const fmt = (n) => Number(n).toLocaleString("en-US");
  function fmtDate(iso, withYear) {
    if (!iso) return "";
    const [y, m, d] = iso.split("-").map(Number);
    return new Date(y, m - 1, d).toLocaleDateString("en-US", withYear ? { month: "short", day: "numeric", year: "numeric" } : { month: "short", day: "numeric" });
  }
  function updated(iso) {
    const d = new Date(iso);
    return isNaN(d) ? "" : d.toLocaleString("en-US", { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
  }
  function store(k, v) { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch (e) { return null; } }
  window.SC = { cfg, loadResults, h, fmt, fmtDate, updated, store };
})();

// Region-stats style footer (shared by every page)
SC.footer = function (mount) {
  const { h } = SC;
  const col = (title, links) => h("div", {}, h("h4", { text: title }), ...links.map(([t, u]) => h("a", { href: u, text: t })));
  mount.replaceChildren(h("div", { class: "in" },
    h("div", { class: "cols" },
      col("Challenge", [["Leaderboard", "index.html#lb"], ["Individual results", "index.html#card"], ["Challenges", "index.html#ch"], ["Log an achievement", "log.html"]]),
      col("F3 South Cary", [["Region stats", "https://f3southcary.com/stats/"], ["New? Start here", "https://f3southcary.com/what-to-expect"], ["About F3", "https://f3southcary.com/about"], ["f3southcary.com", "https://f3southcary.com/"]])),
    h("div", { class: "fine" }, "\u00A9 " + new Date().getFullYear() + " F3 South Cary \u00B7 Scores refresh daily, and a few minutes after anyone logs an achievement. Participate at your own risk. Consult a physician before beginning any exercise program.")));
};
