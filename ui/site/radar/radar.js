// Progressive enhancement only: every value is already in the page (labels or table view).
(() => {
  const d = document, $ = (s, r = d) => [...r.querySelectorAll(s)];
  // On a phone the menu scrolls sideways: bring the current section into view without moving the page.
  const nav = d.querySelector(".top nav"), here = nav && nav.querySelector("[aria-current]");
  if (here) nav.scrollLeft = here.offsetLeft - nav.offsetLeft - (nav.clientWidth - here.offsetWidth) / 2;
  let tip;
  const hide = () => { if (tip) { tip.remove(); tip = null; } };
  const show = (host, x, y, fill) => {
    hide();
    tip = d.createElement("div"); tip.className = "tip"; fill(tip); host.append(tip);
    const w = host.clientWidth, t = tip.offsetWidth;
    tip.style.left = Math.max(0, Math.min(x + 12, w - t)) + "px"; tip.style.top = Math.max(0, y - tip.offsetHeight - 10) + "px";
  };
  $("[data-tip]").forEach((el) => {
    const host = el.closest(".chart,.bars,.cols,.dumb,.stk"); if (!host) return;
    if (getComputedStyle(host).position === "static") host.style.position = "relative";
    const at = (e) => { const b = host.getBoundingClientRect(); show(host, e.clientX - b.left, e.clientY - b.top, (t) => { t.textContent = el.dataset.tip; }); };
    el.addEventListener("pointermove", at); el.addEventListener("pointerleave", hide);
  });
  $(".chart[data-line]").forEach((c) => {
    const m = JSON.parse(c.dataset.line);
    $("svg", c).forEach((svg) => {
      const g = svg.querySelector(".gr"); if (!g) return;
      const x1 = +g.getAttribute("x1"), x2 = +g.getAttribute("x2"), vb = svg.viewBox.baseVal, lo = m.x[0], hi = m.x[m.x.length - 1];
      const cross = d.createElementNS("http://www.w3.org/2000/svg", "line"); cross.setAttribute("class", "cross"); cross.setAttribute("y1", 14); cross.setAttribute("y2", vb.height - 26); cross.style.display = "none"; svg.append(cross);
      svg.addEventListener("pointermove", (e) => {
        const b = svg.getBoundingClientRect(), u = (e.clientX - b.left) / b.width * vb.width, v = lo + (u - x1) / (x2 - x1) * (hi - lo);
        let k = 0; m.x.forEach((x, i) => { if (Math.abs(x - v) < Math.abs(m.x[k] - v)) k = i; });
        const px = x1 + (m.x[k] - lo) / ((hi - lo) || 1) * (x2 - x1); cross.setAttribute("x1", px); cross.setAttribute("x2", px); cross.style.display = "";
        const h = c.getBoundingClientRect();
        show(c, e.clientX - h.left, e.clientY - h.top, (t) => {
          const y = m.x[k], head = d.createElement("div"); head.textContent = Number.isInteger(y) ? y : Math.floor(y) + ", mes " + (Math.round((y % 1) * 12) + 1); t.append(head);
          m.s.forEach((s, i) => { const r = d.createElement("div"), key = d.createElement("i"), val = d.createElement("b"); key.style.background = s.c; val.textContent = m.t[i][k]; r.append(key, val, " " + s.n); t.append(r); });
        });
      });
      svg.addEventListener("pointerleave", () => { cross.style.display = "none"; hide(); });
    });
  });
  $("[data-until]").forEach((el) => { const n = Math.round((new Date(el.dataset.until + "T12:00") - new Date().setHours(12, 0, 0, 0)) / 864e5); if (n >= 0) el.textContent = n > 1 ? `faltan ${n} días` : n ? "es mañana" : "es hoy"; });
  const val = (td) => { const r = td.dataset.v ?? td.textContent.trim(); const n = /^\d{4}-\d\d/.test(r) ? NaN : td.dataset.v != null || td.classList.contains("n") ? parseFloat(String(td.dataset.v ?? r.replace(/\./g, "").replace(",", ".").replace("\u2212", "-"))) : NaN; return Number.isNaN(n) ? r.toLowerCase() : n; };
  $("table[data-sort]").forEach((t) => $("thead th", t).forEach((th, i) => {
    th.tabIndex = 0;
    const go = () => {
      const up = th.getAttribute("aria-sort") === "descending"; $("th", t).forEach((o) => o.removeAttribute("aria-sort")); th.setAttribute("aria-sort", up ? "ascending" : "descending");
      const b = t.tBodies[0], rows = [...b.rows].map((r) => [val(r.cells[i]), r]);
      rows.sort(([a], [z]) => (typeof a === typeof z ? (typeof a === "number" ? a - z : a.localeCompare(z, "es")) : typeof a === "number" ? 1 : -1) * (up ? 1 : -1)); b.append(...rows.map((r) => r[1]));
    };
    th.addEventListener("click", go); th.addEventListener("keydown", (e) => { if (e.key === "Enter") go(); });
  }));
  // A ban that ended since the page was built leaves it: first its line, then the row if it was the last one.
  const today = new Date().toISOString().slice(0, 10);
  $("[data-ends]").forEach((el) => { if (el.dataset.ends && el.dataset.ends < today) { const row = el.closest("tr,li"); el.remove(); if (row && !row.querySelector("[data-ends]")) row.remove(); } });
  const fold = (s) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  $("input[data-filter]").forEach((inp) => { const rows = [...inp.closest(".tw").querySelectorAll("tbody tr")].map((r) => [fold(r.textContent), r]); inp.addEventListener("input", () => { const q = fold(inp.value.trim()); rows.forEach(([t, r]) => { r.hidden = !t.includes(q); }); }); });
  // Town index (name, province, path, inhabitants, map x, map y): loads on first use of the finder or the map.
  const cache = {}, towns = (src) => (cache[src] ??= fetch(src).then((r) => r.json()).then((a) => a.map(([n, p, u, h, x, y]) => ({ n, p, u, h, x, y, k: fold(n + " " + p) }))));
  $(".map").forEach((m) => {
    const svg = m.querySelector("svg"); let all, cur;
    const on = async (e) => {
      all ??= await towns(m.dataset.index); cur = null;
      const b = svg.getBoundingClientRect(), x = (e.clientX - b.left) / b.width * 1000, y = (e.clientY - b.top) / b.height * 930; let best = 700;
      for (const t of all) { const q = (t.x - x) ** 2 + (t.y - y) ** 2; if (q < best) { best = q; cur = t; } }
      svg.style.cursor = cur ? "pointer" : ""; if (!cur) { hide(); return; }
      const h = m.getBoundingClientRect(), t0 = cur;
      show(m, e.clientX - h.left, e.clientY - h.top, (t) => { const a = d.createElement("a"); a.href = m.dataset.base + t0.u + "/"; a.textContent = t0.n; t.append(a, " " + t0.p); });
    };
    svg.addEventListener("pointermove", (e) => { if (e.pointerType === "mouse") on(e); });
    svg.addEventListener("pointerleave", (e) => { if (e.pointerType === "mouse") hide(); });
    svg.addEventListener("click", (e) => { if (e.pointerType === "mouse" && cur) location.href = m.dataset.base + cur.u + "/"; else on(e); });
  });
  $(".finder").forEach((f) => {
    const inp = f.querySelector("input"), ul = f.querySelector("ul"), load = () => towns(f.dataset.index);
    inp.addEventListener("focus", load, { once: true });
    inp.addEventListener("input", async () => {
      const q = fold(inp.value.trim()); if (q.length < 2) { ul.replaceChildren(); return; }
      const all = await load(), hit = all.filter((r) => r.k.includes(q)).sort((a, b) => (b.k.startsWith(q) - a.k.startsWith(q)) || b.h - a.h).slice(0, 12);
      ul.replaceChildren(...hit.map((r) => { const li = d.createElement("li"), a = d.createElement(r.u ? "a" : "span"), s = d.createElement("small"); if (r.u) a.href = f.dataset.base + r.u + "/"; a.textContent = r.n + " "; s.textContent = r.p; a.append(s); li.append(a); return li; }));
    });
    f.addEventListener("submit", (e) => { e.preventDefault(); const a = ul.querySelector("a"); if (a) location.href = a.href; });
  });
})();
