// Shared SVG icons and helpers
(() => {
  const p = {
    ticket: "M3 7h18v3a2 2 0 000 4v3H3v-3a2 2 0 000-4zM12 10v4",
    user: "M12 12a4 4 0 100-8 4 4 0 000 8zM4 21c0-4 4-6 8-6s8 2 8 6",
    cal: "M4 6h16v14H4zM4 10h16M8 3v5M16 3v5",
    pin: "M12 21s7-6 7-11a7 7 0 00-14 0c0 5 7 11 7 11zM12 12a2 2 0 100-4 2 2 0 000 4z",
    home: "M3 11l9-8 9 8M6 9v11h12V9",
    list: "M9 6h12M9 12h12M9 18h12M3 6h1M3 12h1M3 18h1",
    server: "M3 4h18v6H3zM3 14h18v6H3zM7 7h1M7 17h1",
    doc: "M6 3h9l4 4v14H6zM9 12h7M9 16h7",
    gear: "M12 15a3 3 0 100-6 3 3 0 000 6zM12 2v4M12 18v4M2 12h4M18 12h4M5 5l3 3M16 16l3 3M19 5l-3 3M8 16l-3 3",
    out: "M14 4H5v16h9M10 12h11M17 8l4 4-4 4",
    crown: "M3 18h18M4 15L3 6l5 4 4-6 4 6 5-4-1 9z",
    check: "M5 12l5 5 9-10", cross: "M6 6l12 12M18 6L6 18",
    stop: "M6 6h12v12H6z",
    refresh: "M20 11a8 8 0 00-14-5L4 8M4 4v4h4M4 13a8 8 0 0014 5l2-2M20 20v-4h-4",
    clock: "M12 21a9 9 0 100-18 9 9 0 000 18zM12 7v5l4 2",
    net: "M5 5l14 14M19 5L5 19M4 4h2v2H4zM18 4h2v2h-2zM4 18h2v2H4zM18 18h2v2h-2z",
  };
  const symbols = Object.entries(p).map(([k, d]) => `<symbol id="i-${k}" viewBox="0 0 24 24"><path d="${d}"/></symbol>`).join("");
  document.body.insertAdjacentHTML("afterbegin", `<svg style="display:none">${symbols}</svg>`);
})();
const $ = (s) => document.querySelector(s);
// Escape anything that came from the server before putting it into HTML
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const badge = (s) => `<span class="badge ${s === "CONFIRMED" ? "" : s === "CANCELLED" ? "bad" : "wait"}">${esc(s[0] + s.slice(1).toLowerCase())}</span>`;
const say = (text, ok) => { const m = $("#msg"); m.textContent = text; m.className = ok ? "ok" : "err"; };
const newRequestId = () => globalThis.crypto?.randomUUID?.() ?? `${Date.now()}-${Math.random().toString(16).slice(2)}`;
