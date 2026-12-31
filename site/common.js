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

// Site chrome behaviour (mobile menu, Workouts dropdown, theme toggle), as on the stats site.
SC.chrome = function () {
  const $ = (s) => document.querySelector(s);
  const y = $("#year"); if (y) y.textContent = new Date().getFullYear();
  const f = $("#freshness"); if (f) f.textContent = "Scores refresh daily, and a few minutes after anyone logs an achievement.";
  const tog = $(".site-nav-toggle"), nav = $("#site-nav");
  if (tog && nav) tog.addEventListener("click", () => { const o = nav.classList.toggle("open"); tog.setAttribute("aria-expanded", String(o)); });
  const dd = $(".nav-drop");
  if (dd) { dd.addEventListener("click", () => dd.setAttribute("aria-expanded", String(dd.getAttribute("aria-expanded") !== "true")));
    document.addEventListener("click", (e) => { if (!e.target.closest(".nav-group")) dd.setAttribute("aria-expanded", "false"); }); }
  const root = document.documentElement, btn = $("#theme-toggle");
  if (!btn) return;
  const ICONS = {
    auto: '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5"><circle cx="8" cy="8" r="6"/><path d="M8 2a6 6 0 0 1 0 12z" fill="currentColor"/></svg>',
    light: '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"><circle cx="8" cy="8" r="3"/><path d="M8 1v1.5M8 13.5V15M1 8h1.5M13.5 8H15M3 3l1 1M12 12l1 1M3 13l1-1M12 4l1-1"/></svg>',
    dark: '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"><path d="M13.5 9.5A5.5 5.5 0 0 1 6.5 2.5a5.5 5.5 0 1 0 7 7z"/></svg>' };
  const NEXT = { auto: "light", light: "dark", dark: "auto" };
  const cur = () => root.dataset.theme || "auto";
  const paint = () => { btn.innerHTML = ICONS[cur()]; btn.title = "Theme: " + cur() + " (click to change)"; btn.setAttribute("aria-label", btn.title); };
  btn.addEventListener("click", () => { const n = NEXT[cur()]; if (n === "auto") delete root.dataset.theme; else root.dataset.theme = n; try { localStorage.setItem("theme", n); } catch (e) {} paint(); });
  paint();
};
