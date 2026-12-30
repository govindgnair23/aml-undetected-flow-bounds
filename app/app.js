"use strict";
let cat, setup, checked = [], result = null, each = null, busy = null, view = null, openScen = new Set(), error = "", runs = [], checkNo = 0;
let helper = { ready: false }, words = "", turns = [], answer = "", proposal = null, asking = false, askError = "", askNo = 0;

const $ = (s) => document.querySelector(s);
/** Build an element. Text is always set as text, never as HTML. */
function h(tag, props, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k === "class") e.className = v;
    else if (k === "style") e.style.cssText = v;
    else if (["value", "checked", "disabled", "hidden", "selected"].includes(k)) e[k] = v;
    else if (v !== null && v !== undefined) e.setAttribute(k, v);
  }
  e.append(...kids.flat(Infinity).filter((x) => x !== null && x !== undefined && x !== false));
  return e;
}
const money = (x) => "$" + Math.round(x).toLocaleString("en-US");
const clone = (x) => JSON.parse(JSON.stringify(x));
const amount = (r) => r.error ? "failed" : r.exact ? money(r.upper) : `${money(r.lower)} – ${money(r.upper)}`;
const typ = () => cat.typologies.find((t) => t.id === setup.typology);
const defaults = (t, seg) => ({ typology: t.id, segment: seg, assumptions: clone(t.assumptions), limits: clone(t.segments[seg].limits), scenarios: [...clone(t.segments[seg].scenarios), ...custom(t.id, seg)] });
const bare = ({ on, basis, source, words, ...r }) => r;
/** Scenarios the user described are kept in this browser, per typology and segment. */
const shelf = (t, seg) => `scenarios:${t}:${seg}`;
function custom(t, seg) { try { const x = JSON.parse(localStorage.getItem(shelf(t, seg)) || "[]"); return Array.isArray(x) ? x.filter((s) => s && cat.types[s.type] && typeof s.id === "string") : []; } catch { return []; } }
function keep(remove) {
  const all = new Map(custom(setup.typology, setup.segment).map((s) => [s.id, s]));
  setup.scenarios.filter((s) => s.source === "custom").forEach((s) => all.set(s.id, s));
  if (remove) all.delete(remove);
  try { localStorage.setItem(shelf(setup.typology, setup.segment), JSON.stringify([...all.values()])); } catch { /* storage is off: they last until reload */ }
}

async function api(path, body) {
  const r = await fetch(path, body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const j = await r.json();
  if (!r.ok) throw new Error(j.error || "The app returned an error");
  return j;
}
const chosen = () => setup.scenarios.filter((s) => s.on).map(bare);
const request = (extra) => ({ typology: setup.typology, segment: setup.segment, assumptions: setup.assumptions, limits: setup.limits, scenarios: chosen(), ...extra });
const signature = () => JSON.stringify(request({}));

/* ---------- setup ---------- */
let timer;
function changed(redraw) {
  keep();
  if (redraw) drawSetup();
  drawResults();
  clearTimeout(timer);
  timer = setTimeout(recheck, 250);
}
async function recheck() {
  const n = ++checkNo;
  try {
    const all = setup.scenarios.map(bare);
    const got = await api("/api/check", { ...request({}), scenarios: all });
    if (n !== checkNo) return;
    checked = got.scenarios; error = "";
  } catch (e) { if (n !== checkNo) return; error = e.message; }
  setup.scenarios.forEach((s, i) => fillScenario(i));
  drawGo();
}
function numberField(label, meta, value, set, help) {
  const pct = meta.unit === "%", id = "f" + Math.random().toString(36).slice(2);
  const input = h("input", { type: "number", id, value: pct ? Math.round(value * 100) : value, min: pct ? 1 : meta.min, max: pct ? 100 : meta.max, step: pct ? 1 : meta.step || 1,
    oninput: (e) => { const v = e.target.value === "" ? null : Number(e.target.value); set(v === null ? null : pct ? v / 100 : v); changed(); } });
  return h("div", { class: "field" }, h("label", { for: id }, label),
    h("div", { class: "unit" }, meta.unit === "$" ? "$" : null, input, pct ? "%" : meta.unit === "days" ? "days" : null), help ? h("small", {}, help) : null);
}
function assumptionField(k, v) {
  const m = cat.assumptions[k], a = setup.assumptions, id = "a_" + k;
  if (m.choice === "bool") return h("div", { class: "field" }, h("label", { for: id }, m.label),
    h("select", { id, onchange: (e) => { a[k] = e.target.value === "yes"; changed(); } }, ["yes", "no"].map((o) => h("option", { value: o, selected: (o === "yes") === v }, o === "yes" ? "Yes" : "No"))), h("small", {}, m.help));
  if (m.choice === "funding") return h("div", { class: "field", role: "group", "aria-label": m.label }, h("div", { class: "label" }, m.label),
    h("div", { class: "checks" }, ["electronic", "cash"].map((o) => h("label", {}, h("input", { type: "checkbox", checked: v.includes(o), onchange: (e) => { a[k] = ["electronic", "cash"].filter((x) => x === o ? e.target.checked : a[k].includes(x)); changed(); } }), o === "cash" ? "Cash" : "Electronic"))));
  if (m.choice) return h("div", { class: "field" }, h("label", { for: id }, m.label),
    h("select", { id, onchange: (e) => { a[k] = e.target.value; changed(); } }, m.choice.map((o) => h("option", { value: o, selected: o === v }, o[0].toUpperCase() + o.slice(1)))), h("small", {}, m.help));
  return numberField(m.label, m, v, (x) => { a[k] = x; }, m.help);
}
/** Published basis, with its markdown links turned into real ones. */
function basisNode(text) {
  const out = [], re = /\[([^\]]+)\]\((https:\/\/[^)\s]+)\)/g; let at = 0, m;
  while ((m = re.exec(text))) { out.push(text.slice(at, m.index), h("a", { href: m[2], target: "_blank", rel: "noreferrer" }, m[1])); at = re.lastIndex; }
  return h("div", { class: "basis" }, "Based on: ", out, text.slice(at));
}
function scenario(s, i) {
  const open = openScen.has(s.id), t = cat.types[s.type], id = "s_" + s.id;
  const labels = { X: s.type === "sender_total" ? "One sender over" : "Amount over", k: s.type === "sender_count" ? "Senders, at least" : "Count, at least", p: s.type === "flow_through" ? "Share, at least" : "Share, over" };
  return h("div", { class: "scen" + (s.on ? "" : " off"), id: "row_" + i },
    h("input", { type: "checkbox", id, checked: s.on, onchange: (e) => { s.on = e.target.checked; $("#row_" + i).classList.toggle("off", !s.on); drawCount(); changed(); } }),
    h("label", { class: "name", for: id }, s.name, h("span", {}, s.id)),
    h("button", { class: "link small", "aria-expanded": String(open), "aria-label": (open ? "Close " : "Edit ") + s.name, onclick: () => { open ? openScen.delete(s.id) : openScen.add(s.id); drawSetup(); $("#row_" + i + " button").focus(); } }, open ? "Close" : "Edit"),
    h("div", { class: "text" }), h("div", { class: "note" }),
    open ? h("div", { class: "edit" }, t.params.map((q) => numberField(labels[q], cat.params[q], s[q], (v) => { s[q] = v; })),
      s.window === "month" ? h("div", { class: "field" }, h("div", { class: "label" }, "Window"), "Calendar month") : numberField("Window", cat.params.window, s.window, (v) => { s.window = v; }),
      s.type === "sender_total" ? null : h("div", { class: "field" }, h("label", { for: id + "w" }, "Checked per"), h("select", { id: id + "w", onchange: (e) => { s.scope = e.target.value; changed(); } },
        ["account", "customer"].map((o) => h("option", { value: o, selected: s.scope === o }, o[0].toUpperCase() + o.slice(1)))))) : null,
    open && s.basis ? basisNode(s.basis) : null,
    open && s.source === "custom" ? h("div", { class: "basis" }, `Your words: “${s.words}” `, h("button", { class: "link small", onclick: () => { setup.scenarios.splice(i, 1); checked.splice(i, 1); openScen.delete(s.id); keep(s.id); changed(true); } }, "Remove")) : null);
}
/* ---------- describing a scenario in words ---------- */
async function ask() {
  if (answer.trim() && proposal && proposal.result === "question") turns.push([proposal.message, answer.trim()]);
  const mine = ++askNo; asking = true; askError = ""; answer = ""; proposal = null; drawDescribe();
  try { const p = await api("/api/describe", { ...request({}), text: words, turns }); if (mine === askNo) proposal = p; }
  catch (e) { if (mine === askNo) askError = e.message; }
  if (mine === askNo) { asking = false; drawDescribe(); }
}
function resetAsk() { askNo++; words = answer = askError = ""; turns = []; proposal = null; asking = false; }
function addProposal() {
  const used = new Set([...setup.scenarios, ...custom(setup.typology, setup.segment)].map((s) => s.id)); let n = 1;
  while (used.has("U" + n)) n++;
  setup.scenarios.push({ ...proposal.scenario, id: "U" + n, on: true, basis: "", source: "custom", words: [words.trim(), ...turns.map((t) => t[1])].join(" / ") });
  checked[setup.scenarios.length - 1] = { text: proposal.text, problem: proposal.problem, note: proposal.note };
  resetAsk(); changed(true); $("#s_U" + n).focus();
}
function drawDescribe() {
  const el = $("#describe"); if (!el) return;
  if (!helper.ready) {
    el.replaceChildren(h("details", {}, h("summary", {}, "Describe a scenario in words (not set up)"),
      h("p", { class: "small muted", style: "margin-top:8px" }, helper.reason || "", " Install the packages with ", h("code", {}, "pip install -r requirements-agent.txt"), ", then start the app with ", h("code", {}, "python3 app.py --model provider:model"), ". The README lists providers, including models that run on your own computer.")));
    return;
  }
  const p = proposal, q = p && p.result === "question", list = (title, items) => items.length ? h("p", { class: "small", style: "margin-top:8px" }, h("strong", {}, title), items.join("; "), ".") : null;
  const start = h("button", { disabled: asking || !words.trim(), onclick: () => { turns = []; ask(); } }, asking ? "Working…" : "Write the scenario");
  const reply = h("input", { type: "text", id: "answer", value: answer, "aria-label": "Your answer", maxlength: 1000, oninput: (e) => { answer = e.target.value; }, onkeydown: (e) => { if (e.key === "Enter" && answer.trim()) ask(); } });
  el.replaceChildren(...[h("h3", {}, h("label", { for: "words" }, "Describe a scenario in words")),
    h("textarea", { id: "words", rows: 3, maxlength: 1000, value: words, disabled: asking, placeholder: "Example: alert when a customer receives more than $8,000 in a week from at least 4 senders", oninput: (e) => { words = e.target.value; start.disabled = !words.trim(); } }),
    h("div", { class: "go", style: "margin-top:8px" }, start, h("span", { class: "muted small" }, `Your description is sent to ${helper.model}.`)),
    askError ? h("p", { class: "alertbox", role: "alert", style: "margin-top:10px" }, askError) : null,
    p ? h("div", { class: "notebox proposal", role: "status" },
      q ? [h("p", {}, p.message), h("div", { class: "go", style: "margin-top:8px" }, reply, h("button", { onclick: () => { if (answer.trim()) ask(); } }, "Answer"))]
        : p.result === "unsupported" ? [h("strong", {}, "This cannot be modelled as described"), h("p", {}, p.message)]
          : [h("strong", {}, p.scenario.name), h("p", {}, p.text),
            list("Not in your description, please check: ", p.unstated), list("In your description but not used: ", p.unused), list("The model assumed: ", p.assumed.map((s) => s.replace(/\.$/, ""))),
            p.problem ? h("p", { class: "problem small", style: "margin-top:8px" }, p.problem) : p.note ? h("p", { class: "small", style: "margin-top:8px" }, p.note) : null,
            h("div", { class: "go", style: "margin-top:10px" }, h("button", { class: "main", onclick: addProposal }, "Add scenario"), h("button", { onclick: () => { resetAsk(); drawDescribe(); } }, "Discard"))]) : null].filter(Boolean));
  if (q) $("#answer").focus();
}
function fillScenario(i) {
  const row = $("#row_" + i), c = checked[i];
  if (!row || !c) return;
  row.querySelector(".text").textContent = c.text;
  const n = row.querySelector(".note");
  n.className = "note" + (c.problem ? " problem" : " muted");
  n.textContent = c.problem || c.note;
}
function drawCount() { $("#count").textContent = `${chosen().length} of ${setup.scenarios.length} on`; }
function drawSetup() {
  const t = typ(), focus = document.activeElement && document.activeElement.id;
  $("#typologies").replaceChildren(...cat.typologies.map((x) => h("button", { "aria-pressed": String(x.id === setup.typology), onclick: () => pick(x, Object.keys(x.segments)[0]) }, x.name.replace(/ \(.*/, ""))));
  const list = (title, note, keep) => {
    const items = setup.scenarios.map((s, i) => keep(s) ? scenario(s, i) : null).filter(Boolean);
    return items.length ? [h("h3", {}, title), note ? h("p", { class: "muted small", style: "margin-bottom:8px" }, note) : null, items] : [];
  };
  const base = t.segments[setup.segment].scenarios, on = new Map(base.map((s) => [s.id, s]));
  $("#setup").replaceChildren(
    h("div", { class: "panel" },
      h("div", { class: "head" }, h("h2", {}, t.name), h("button", { class: "link small", onclick: () => pick(t, setup.segment) }, "Reset to defaults")),
      h("p", { class: "muted", style: "margin-bottom:12px" }, t.question),
      h("div", { class: "seg", role: "group", "aria-label": "Customer segment" }, Object.keys(t.segments).map((s) => h("button", { "aria-pressed": String(s === setup.segment), onclick: () => pick(t, s) }, s)))),
    h("div", { class: "panel" }, h("h2", {}, "Assumptions"),
      setup.assumptions.repeats ? h("p", { class: "muted small", style: "margin-bottom:12px" }, "The same schedule repeats every 30-day month.") : null,
      h("div", { class: "fields" }, Object.keys(cat.assumptions).filter((k) => k in setup.assumptions && !(k === "window_days" && setup.assumptions.repeats)).map((k) => assumptionField(k, setup.assumptions[k]))),
      h("h3", {}, "Customer limits"), h("div", { class: "fields" }, Object.entries(cat.limits).map(([k, m]) => numberField(m.label, m, setup.limits[k], (v) => { setup.limits[k] = v; })))),
    h("div", { class: "panel" }, h("div", { class: "head" }, h("h2", {}, "Scenarios"), h("span", { class: "muted small", id: "count" })),
      h("p", { class: "muted small" }, "Thresholds are illustrative. Replace them with your own."),
      h("div", { id: "describe" }),
      list("Your scenarios", "", (s) => s.source === "custom"),
      list("Specific to this typology", "", (s) => s.source === "typology" && on.get(s.id).on),
      list("General scenarios that apply", "", (s) => s.source === "library" && on.get(s.id).on),
      list("More scenarios to try", "Off by default.", (s) => s.source !== "custom" && !on.get(s.id).on),
      t.missing.length ? h("details", {}, h("summary", {}, "Indicators not supported yet"), h("ul", { class: "small muted" }, t.missing.map((m) => h("li", {}, `${m.name}: needs ${m.needs.toLowerCase()}`)))) : null));
  drawCount(); drawDescribe();
  setup.scenarios.forEach((s, i) => fillScenario(i));
  if (focus && $("#" + focus)) $("#" + focus).focus();
}
function pick(t, seg) {
  setup = defaults(t, seg); checked = []; result = each = null; error = ""; view = t.views.includes("part") ? "part" : t.views[0];
  if (busy) stop();
  resetAsk();
  openScen.clear(); drawSetup(); drawResults(); recheck();
}

/* ---------- running ---------- */
async function follow(id, onUpdate) {
  for (;;) {
    const s = await api("/api/run/" + id);
    onUpdate(s);
    if (s.state !== "running") return s;
    await new Promise((r) => setTimeout(r, 400));
  }
}
async function run() {
  const effort = $("#effort") ? $("#effort").value : "quick", sig = signature(), mine = busy = { kind: "main", done: 0, total: 1 };
  error = ""; each = null;
  const kept = { sig, setup: clone(setup), results: {}, effort };
  result = kept; drawResults();
  try {
    const { id } = await api("/api/run", request({ effort }));
    const s = await follow(id, (s) => { if (busy !== mine) return; kept.results = s.results; mine.done = s.done; mine.total = s.total; drawResults(); });
    if (s.state === "done" && !Object.values(s.results).some((r) => r.error)) { runs.unshift(kept); runs = runs.slice(0, 12); }
  } catch (e) { if (busy === mine) error = e.message; }
  if (busy === mine) { busy = null; drawResults(); }
}
async function testEach() {
  const mine = busy = { kind: "each", done: 0, total: 1 }, main = result, kept = { view, results: {}, names: Object.fromEntries(chosen().map((s) => [s.id, s.name])) };
  error = ""; each = kept; drawResults();
  try {
    const { id } = await api("/api/run", request({ effort: main.effort, test_each: view }));
    await follow(id, (s) => { if (busy !== mine) return; kept.results = s.results; mine.done = s.done; mine.total = s.total; drawResults(); });
  } catch (e) { if (busy === mine) error = e.message; }
  if (busy === mine) { busy = null; drawResults(); }
}
function stop() { busy = null; api("/api/stop", {}).catch(() => {}); drawResults(); }

/* ---------- results ---------- */
function drawGo() {
  const el = $("#go"); if (!el) return;
  const effort = $("#effort") ? $("#effort").value : "quick", stale = result && result.sig !== signature();
  const bad = setup.scenarios.some((s, i) => s.on && checked[i] && checked[i].problem);
  el.replaceChildren(...[h("div", { class: "go" },
    busy ? h("button", { onclick: stop }, "Stop") : h("button", { class: "main", disabled: bad || !!error && !result, onclick: run }, result ? "Run again" : "Find the maximum"),
    h("label", { class: "muted small", for: "effort" }, "Effort"),
    h("select", { id: "effort" }, [["quick", "Quick"], ["thorough", "Thorough"]].map(([v, l]) => h("option", { value: v, selected: v === effort }, l))),
    busy ? h("span", { class: "muted small", role: "status" }, `${busy.done} of ${busy.total} figures done`) : null),
    busy ? h("progress", { max: busy.total, value: busy.done, style: "margin-top:12px", "aria-label": "Progress" }) : null,
    error ? h("p", { class: "alertbox", role: "alert", style: "margin-top:12px" }, error) : null,
    bad && !busy ? h("p", { class: "alertbox", style: "margin-top:12px" }, "Fix or switch off the scenarios marked in red first.") : null,
    stale && !busy && !error ? h("p", { class: "notebox", style: "margin-top:12px" }, "The settings have changed since these results. Run again to update them.") : null].filter(Boolean));
}
function bar(r, top, none) {
  if (!r) return h("div", { class: "track" }, h("span", { class: "muted small" }, busy ? "Working…" : "Not finished"));
  if (r.error) return h("div", { class: "track" }, h("span", { class: "problem small" }, "Could not be worked out: " + r.error));
  const w = (x) => `width:calc((100% - 150px) * ${top ? x / top : 0})`;
  return h("div", { class: "track" }, r.exact ? h("div", { class: "bar" + (none ? " none" : ""), style: w(r.upper) }) : [h("div", { class: "bar lo", style: w(r.lower) }), h("div", { class: "bar gap", style: w(r.upper - r.lower) })], h("span", { class: "val" }, amount(r)));
}
function tip(target, text) {
  const t = $("#tip");
  const show = (e) => { t.textContent = text; t.hidden = false; const b = target.getBoundingClientRect(), x = e.clientX || b.left + b.width / 2; t.style.left = Math.max(8, Math.min(x + 12, innerWidth - t.offsetWidth - 8)) + "px"; t.style.top = Math.max(8, b.top - t.offsetHeight - 6) + "px"; };
  for (const ev of ["mousemove", "focus"]) target.addEventListener(ev, show);
  for (const ev of ["mouseleave", "blur"]) target.addEventListener(ev, () => { t.hidden = true; });
}
function svg(tag, props, ...kids) {
  const e = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(props)) e.setAttribute(k, v);
  e.append(...kids); return e;
}
function nice(x) { const p = 10 ** Math.floor(Math.log10(x)); return [1, 2, 2.5, 5, 10].map((m) => m * p).find((m) => m >= x); }
/** Money in above the line, money out below it, one column pair per day, on one scale. */
function dayChart(plan, repeats, days) {
  const first = repeats ? 0 : Math.min(...plan.map((x) => x.day)), n = repeats ? 30 : days;
  const rows = Array.from({ length: n }, () => ({ electronic: 0, cash: 0, out: 0, count: 0 }));
  plan.forEach((x) => { const r = rows[x.day - first]; r[x.kind] += x.cents / 100; r.count++; });
  const up = nice(Math.max(1, ...rows.map((r) => r.electronic + r.cash))), down = nice(Math.max(1, ...rows.map((r) => r.out)));
  const W = 640, L = 52, T = 10, H = 190, scale = H / (up + down), zero = T + up * scale, band = (W - L) / n, bw = Math.min(24, band - 2);
  const short = (v) => v >= 1000 ? "$" + +(v / 1000).toFixed(1) + "K" : "$" + v, s = svg("svg", { viewBox: `0 0 ${W} ${T + H + 24}`, role: "img", "aria-label": "Money in and out by day" });
  for (const [v, y] of [[up, T], [down, T + H]]) { s.append(svg("line", { x1: L, x2: W, y1: y, y2: y, class: "grid" }), svg("text", { x: L - 8, y: y + 4, "text-anchor": "end" }, short(v))); }
  const column = (x, len, dir, fill) => { if (len <= 0) return; const r = Math.min(4, len, bw / 2), e = zero + dir * len; s.append(svg("path", { d: `M${x},${zero} V${e - dir * r} Q${x},${e} ${x + r},${e} H${x + bw - r} Q${x + bw},${e} ${x + bw},${e - dir * r} V${zero} Z`, style: `fill:var(${fill})` })); };
  rows.forEach((r, i) => {
    const x = L + i * band + (band - bw) / 2, day = `Day ${i + 1}`;
    column(x, (r.electronic + r.cash) * scale, -1, "--in"); column(x, r.out * scale, 1, "--out");
    if (n <= 14 || i % 5 === 4 || i === 0) s.append(svg("text", { x: x + bw / 2, y: T + H + 18, "text-anchor": "middle" }, String(i + 1)));
    const hit = svg("rect", { x: L + i * band, y: T, width: band, height: H, class: "hit" });
    tip(hit, r.count ? `${day}\nElectronic in: ${money(r.electronic)}\nCash in: ${money(r.cash)}\nOut: ${money(r.out)}` : `${day}\nNothing`); s.append(hit);
  });
  s.append(svg("line", { x1: L, x2: W, y1: zero, y2: zero, class: "zero" }), svg("text", { x: L - 8, y: zero + 4, "text-anchor": "end" }, "$0"));
  return s;
}
function planPanel(r, s) {
  const a = s.assumptions, plan = r.plan, sorted = [...plan].sort((x, y) => x.day - y.day || (x.kind === "out") - (y.kind === "out") || x.account - y.account);
  const senders = new Set(plan.filter((x) => x.sender).map((x) => x.sender)).size, first = a.repeats ? 0 : sorted[0].day;
  const cents = (c) => "$" + (c / 100).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const kinds = { out: "Paid out", cash: "Cash in", electronic: "Electronic in" }, sum = (k) => plan.filter((x) => x.kind === k).reduce((t, x) => t + x.cents / 100, 0);
  return h("div", { class: "panel" }, h("div", { class: "head" }, h("h2", {}, "A pattern that stays quiet"), h("div", { class: "legend" }, h("span", {}, h("i", { style: "background:var(--in)" }), "Money in"), h("span", {}, h("i", { style: "background:var(--out)" }), "Money out"))),
    h("p", { class: "muted", style: "margin-bottom:12px" }, `${money(sum("electronic"))} from ${senders} sender${senders === 1 ? "" : "s"}, ${money(sum("cash"))} in cash, ${money(sum("out"))} paid out. Replayed payment by payment against every scenario you chose: no alerts.${r.exact ? " It comes within $100 of the maximum." : ""}`),
    dayChart(plan, a.repeats, a.window_days),
    r.startup.length ? h("p", { class: "notebox", style: "margin-top:12px" }, `Quiet once it is running, but the first month would alert on: ${r.startup.join(", ")}.`) : null,
    h("details", {}, h("summary", {}, `All ${plan.length} payments`), h("div", { class: "tablewrap", style: "max-height:340px;overflow-y:auto" }, h("table", {}, h("thead", {}, h("tr", {}, ["Day", "Account", "Type", "Sender"].map((x) => h("th", {}, x)), h("th", { class: "num" }, "Amount"))),
      h("tbody", {}, sorted.map((x) => h("tr", {}, h("td", {}, String(x.day - first + 1)), h("td", {}, String(x.account)), h("td", {}, kinds[x.kind]), h("td", {}, x.sender ? String(x.sender) : ""), h("td", { class: "num" }, cents(x.cents)))))))));
}
function eachPanel() {
  const base = result.results[view], stale = result.sig !== signature(), show = each && each.view === view;
  const rows = !show ? [] : Object.entries(each.results).map(([k, r]) => ({ id: k.slice(8), r, more: r.error ? -1 : r.exact && base.exact ? Math.max(0, r.upper - base.upper) : null })).sort((a, b) => (b.more ?? 1e15) - (a.more ?? 1e15));
  const helps = rows.filter((x) => x.more !== 0), idle = rows.filter((x) => x.more === 0);
  const say = (x) => x.r.error ? "failed" : x.more !== null ? "+" + money(x.more) : "not settled";
  return h("div", { class: "panel" }, h("div", { class: "head" }, h("h2", {}, "Which scenarios matter"), h("button", { disabled: !!busy || stale || !chosen().length, onclick: testEach }, show ? "Test again" : "Test each one")),
    h("p", { class: "muted small" }, `Removes one scenario at a time and measures how much more could move (${cat.views[view].toLowerCase()}).`),
    helps.length ? h("div", { class: "tablewrap", style: "margin-top:10px" }, h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "Without"), h("th", { class: "num" }, "Maximum becomes"), h("th", { class: "num" }, "Increase"))),
      h("tbody", {}, helps.map((x) => h("tr", {}, h("td", {}, `${each.names[x.id]} (${x.id})`), h("td", { class: "num" }, amount(x.r)), h("td", { class: "num" }, say(x))))))) : null,
    idle.length ? h("p", { class: "small", style: "margin-top:10px" }, h("strong", {}, "No increase on their own: "), idle.map((x) => x.id).join(", "), ". ", h("span", { class: "muted" }, "Another scenario covers for each of these, or it does not limit this pattern.")) : null);
}
function differences(s) {
  const t = cat.typologies.find((x) => x.id === s.typology), d = defaults(t, s.segment), out = [];
  for (const k in s.assumptions) if (JSON.stringify(s.assumptions[k]) !== JSON.stringify(d.assumptions[k])) { const v = s.assumptions[k], m = cat.assumptions[k]; out.push(`${m.label}: ${m.unit === "$" ? (v ? money(v) : "no limit") : v === true ? "yes" : v === false ? "no" : Array.isArray(v) ? v.join(", ") : v}`); }
  for (const k in s.limits) if (s.limits[k] !== d.limits[k]) out.push(`${cat.limits[k].label}: ${s.limits[k].toLocaleString("en-US")}`);
  const off = [], add = [], edit = [];
  const was = new Map(cat.typologies.find((x) => x.id === s.typology).segments[s.segment].scenarios.map((x) => [x.id, x]));
  s.scenarios.forEach((x) => { const b = was.get(x.id); if (!b) { if (x.on) add.push(x.name); return; } if (x.on !== b.on) (x.on ? add : off).push(x.id); if (x.on && JSON.stringify({ ...x, on: 0 }) !== JSON.stringify({ ...b, on: 0 })) edit.push(x.id); });
  if (off.length) out.push("without " + off.join(", ")); if (add.length) out.push("with " + add.join(", ")); if (edit.length) out.push("edited " + edit.join(", "));
  return out.join("; ") || "Defaults";
}
function historyPanel() {
  return h("div", { class: "panel" }, h("h2", {}, "Runs this session"), h("div", { class: "tablewrap" }, h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "Setup"), h("th", { class: "num" }, "No scenarios"), h("th", { class: "num" }, "Passed through"), h("th", {}, ""))),
    h("tbody", {}, runs.map((r) => h("tr", {}, h("td", {}, h("div", {}, `${cat.typologies.find((t) => t.id === r.setup.typology).name.replace(/ \(.*/, "")}, ${r.setup.segment}`), h("div", { class: "muted small" }, differences(r.setup))),
      h("td", { class: "num" }, amount(r.results.none)), h("td", { class: "num" }, amount(r.results.part)),
      h("td", {}, h("button", { class: "link small", disabled: !!busy, onclick: () => { setup = clone(r.setup); result = r; each = null; checked = []; error = ""; if (!r.results[view]) view = "part"; drawSetup(); drawResults(); recheck(); } }, "Open"))))))));
}
function drawResults() {
  const root = $("#results"), openDetails = root.querySelector("details[open]");
  $("#tip").hidden = true;
  const go = h("div", { class: "panel" }, h("div", { id: "go" }));
  const effort = $("#effort") ? $("#effort").value : "quick", out = [go];
  if (!result) out.push(h("div", { class: "panel" }, h("h2", {}, "What you will get"), h("p", { class: "muted" }, "The largest amount that gets past the scenarios you chose, a payment pattern that achieves it, and which scenarios hold it down. This is a worst case, not an expected loss, and says nothing about likelihood.")));
  else {
    const t = cat.typologies.find((x) => x.id === result.setup.typology), res = result.results, none = res.none, r = res[view], top = Math.max(...Object.values(res).map((x) => x.upper || 0));
    const per = result.setup.assumptions.repeats ? "a month" : `in one ${result.setup.assumptions.window_days}-day episode`;
    const lower = r && none && !r.error && !none.error && none.upper ? Math.round(100 * (1 - r.upper / none.upper)) : null;
    out.push(h("div", { class: "panel", "aria-live": "polite" },
      h("p", { class: "muted" }, `${cat.views[view]}, ${per}: the most that raises no alert`),
      h("div", { class: "hero" + (r && !r.exact ? " range" : "") }, r ? amount(r) : busy ? "…" : "Not finished"),
      r && !r.error ? h("p", {}, r.exact ? "Proven maximum." : "The true maximum lies in this range. Choose Thorough effort to narrow it.",
        lower === null ? "" : lower > 0 ? ` These scenarios cut it by ${r.exact ? "" : "at least "}${lower}%.` : r.exact ? " These scenarios do not reduce it at all." : "") : null,
      h("div", { class: "bars" }, h("div", { class: "lab" }, "No scenarios"), bar(none, top, true),
        t.views.map((v) => [h("button", { class: "lab", "aria-pressed": String(v === view), onclick: () => { view = v; drawResults(); } }, cat.views[v]), bar(res[v], top)]))));
    if (r && r.plan && r.plan.length) out.push(planPanel(r, result.setup));
    if (r && !r.error && !(busy && busy.kind === "main")) out.push(eachPanel());
  }
  if (runs.length > 1) out.push(historyPanel());
  root.replaceChildren(...out);
  $("#go").append(h("select", { id: "effort", hidden: true }, h("option", { value: effort, selected: true }, effort)));
  drawGo();
  if (openDetails && root.querySelector("details")) root.querySelector("details").open = true;
}

(async () => {
  try { cat = await api("/api/catalogue"); } catch (e) { $("#results").textContent = "The app could not start: " + e.message; return; }
  helper = await api("/api/agent").catch(() => helper);
  const t = cat.typologies[0]; pick(t, Object.keys(t.segments)[0]);
})();
