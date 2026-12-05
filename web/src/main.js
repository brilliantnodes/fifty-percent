import { createClient, createAccount, generatePrivateKey, abi } from "genlayer-js";
import { studionet } from "genlayer-js/chains";
// Studio refuses a write without a fee distribution: writes go through genlayer-js 2 with a fee estimate (as tools/studio.py does).
import { createClient as createWriter, createAccount as createAccountW, encodeExternalMessageFeeParams } from "genlayer-js-studio";
import { studionet as studionetW } from "genlayer-js-studio/chains";
import { TRY_ADDRESS, EXPLORER, REPO, BASE } from "./config.js";
import DATA from "./stories.json";

const params = new URLSearchParams(location.search);
const ADDRESS = params.get("contract") || TRY_ADDRESS;
const POSTS_MESSAGES = new Set(["expand", "screen", "review", "remark"]);
const PAYOUT_GAS = 100000n, PAYOUT_GAS_PRICE = 1000000000n;
const G = 10n ** 18n;
const AMOUNT = G, BOND = G / 10n;
const WIN = { funding: 10, walk: 60, appeal: 15, hold: 20 };
const REGIMES = ["US", "EU", "UK"];
const FLAG_WORDS = { BOARD: "the right to appoint or remove most of the board", VOTING: "a majority of the votes by agreement", INFLUENCE: "dominant influence or control" };

const $ = (id) => document.getElementById(id);
const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text !== undefined) n.textContent = String(text); return n; };
const SVG = "http://www.w3.org/2000/svg";
const sv = (tag, attrs = {}, text) => { const n = document.createElementNS(SVG, tag); for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v); if (text !== undefined) n.textContent = String(text); return n; };
const link = (href, text) => { const a = el("a", null, text); if (/^https?:\/\//i.test(href) || href.startsWith("./")) { a.href = href; a.target = "_blank"; a.rel = "noopener noreferrer nofollow"; } return a; };
const RPC = studionet.rpcUrls.default.http[0];
const reader = createClient({ chain: studionet });
const store = { get: (k) => { try { return localStorage.getItem(k); } catch { return null; } }, set: (k, v) => { try { localStorage.setItem(k, v); } catch {} } };
const short = (e) => String((e && (e.shortMessage || e.message)) || e).slice(0, 300);
const nowS = () => Math.floor(Date.now() / 1000);
const hhmm = (s) => new Date(s * 1000).toISOString().slice(11, 16) + " UTC";
const rel = (s) => { const d = s - nowS(); if (d <= 0) return "now"; return d < 90 ? `in ${d} s` : `in ${Math.round(d / 60)} min`; };
const gen = (wei) => { const n = BigInt(wei || 0); const w = n / G; const f = (n % G).toString().padStart(18, "0").replace(/0+$/, ""); return `${w}${f ? "." + f : ""} GEN`; };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function plain(v) {
  if (v instanceof Map) return Object.fromEntries([...v.entries()].map(([k, x]) => [k, plain(x)]));
  if (Array.isArray(v)) return v.map(plain);
  if (typeof v === "bigint") return Number(v) > Number.MAX_SAFE_INTEGER ? v.toString() : Number(v);
  if (v && typeof v === "object") return Object.fromEntries(Object.entries(v).map(([k, x]) => [k, plain(x)]));
  return v;
}
let readQueue = Promise.resolve();
const read = (functionName, args = [], address = ADDRESS) => {
  const p = readQueue.then(async () => {
    for (let i = 0; ; i++) {
      try { return plain(await reader.readContract({ address, functionName, args })); }
      catch (e) { if (i >= 4 || !/rate limit|429|fetch/i.test(String(e?.message || e))) throw e; await sleep(1500 * (i + 1)); }
    }
  });
  readQueue = p.catch(() => {});
  return p;
};

// ---------------------------------------------------------------- names and numbers
const NAMES = {};
for (const s of Object.values(DATA.stories)) for (const n of s.nodes) NAMES[n.id] = n;
const NONLATIN = /[\u0400-\u04FF\u0600-\u06FF]/;
const nameOf = (id) => (NAMES[id] ? (NAMES[id].latin && NONLATIN.test(NAMES[id].name) ? `${NAMES[id].name} (${NAMES[id].latin})` : NAMES[id].name) : id);
// each node shows its own registry name (Latin, Cyrillic or Arabic), so one person under two records is visible
const shortName = (id) => { const n = NAMES[id]; const s = n ? n.name : id; return s.length > 26 ? s.slice(0, 25) + "…" : s; };
function pctOf(frac) {
  const [n, d] = String(frac).split("/").map(Number); if (!d) return frac;
  const v = (n * 100) / d; const r = Math.round(v * 100) / 100; const exact = Math.abs(r - v) < 1e-9;
  return `${exact ? "" : "≈"}${String(r)}%`;
}

// ---------------------------------------------------------------- the ownership graph (SVG, layered, payee on top)
const BOX = { C: [184, 52], P: [172, 52] };
function layout(nodes) {
  const levels = {}; for (const n of nodes) (levels[n.level] = levels[n.level] || []).push(n);
  const maxL = Math.max(0, ...nodes.map((n) => n.level)); const W = 780, rowH = 128; const H = 44 + rowH * maxL + 64;
  const pos = {};
  for (const [l, ns] of Object.entries(levels)) ns.forEach((n, i) => { pos[n.id] = { x: (W / (ns.length + 1)) * (i + 1), y: 38 + rowH * Number(l) }; });
  return { W, H, pos };
}
function buildGraph(svg, nodes, edges, payee) {
  svg.replaceChildren();
  const { W, H, pos } = layout(nodes);
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  const defs = sv("defs"); const mk = sv("marker", { id: "arr", viewBox: "0 0 10 10", refX: "9", refY: "5", markerWidth: "7", markerHeight: "7", orient: "auto-start-reverse" });
  mk.append(sv("path", { d: "M0,0 L10,5 L0,10 z", fill: "#7d8792" })); defs.append(mk); svg.append(defs);
  const gE = sv("g"); const gN = sv("g"); svg.append(gE, gN);
  const out = { nodes: {}, edges: [] };
  for (const e of edges) {
    const a = pos[e.from], b = pos[e.to]; if (!a || !b) continue;
    const ka = NAMES[e.from]?.kind || (e.from.startsWith("C-") ? "C" : "P"); const kb = "C";
    const x1 = a.x, y1 = a.y - BOX[ka][1] / 2, x2 = b.x, y2 = b.y + BOX[kb][1] / 2 + 2;
    const up = y1 > y2; const c1 = up ? y1 - 46 : y1 - 80, c2 = up ? y2 + 46 : y2 + 80;
    const g = sv("g", { class: `edge${e.range ? " range" : ""}` });
    g.append(sv("path", { d: `M${x1},${y1} C${x1},${c1} ${x2},${c2} ${x2},${y2}`, "marker-end": "url(#arr)" }));
    const mx = 0.125 * x1 + 0.375 * x1 + 0.375 * x2 + 0.125 * x2, my = 0.125 * y1 + 0.375 * c1 + 0.375 * c2 + 0.125 * y2;
    const label = e.label.length > 30 ? e.label.replace("more than ", ">").replace("not more than ", "≤").replace("less than ", "<").replace(" but ", " ").replace("% or more", "%+") : e.label;
    g.append(sv("text", { x: mx, y: my, "text-anchor": "middle" }, label));
    if (e.flags && e.flags.length) g.append(sv("text", { x: mx, y: my + 13, "text-anchor": "middle", class: "fl" }, e.flags.join(" + ").toLowerCase() + " right"));
    gE.append(g); out.edges.push({ g, e });
  }
  for (const n of nodes) {
    const p = pos[n.id]; const [w, h] = BOX[n.kind];
    const g = sv("g", { class: `node${n.id === payee ? " payee" : ""}`, transform: `translate(${p.x - w / 2},${p.y - h / 2})` });
    g.append(sv("rect", { width: w, height: h, rx: n.kind === "P" ? 26 : 8 }));
    g.append(sv("text", { x: w / 2, y: 20, "text-anchor": "middle", class: "nm" }, shortName(n.id)));
    g.append(sv("text", { x: 12, y: 39, class: "id" }, (n.id === payee ? "payee · " : "") + n.id));
    const st = sv("text", { x: w - 12, y: 39, "text-anchor": "end", class: "st" }, "");
    g.append(st);
    const t = sv("title", {}, `${nameOf(n.id)} · ${n.id}`); g.append(t);
    gN.append(g); out.nodes[n.id] = { g, st, level: n.level };
  }
  return out;
}
const ST_LABEL = { TARGETED: "BLOCKED", POSSIBLE: "POSSIBLY", CLEAR: "CLEAR", UNREAD: "NOT READ" };
function paint(view, status, visible) {
  // red spreads up: deepest first
  const order = Object.entries(view.nodes).sort((a, b) => b[1].level - a[1].level);
  order.forEach(([id, v], i) => {
    const s = status[id] || "UNREAD"; const was = v.g.dataset.st;
    v.g.style.transitionDelay = `${(4 - Math.min(4, v.level)) * 0.12 + i * 0.02}s`;
    v.g.querySelector("rect").style.transitionDelay = v.g.style.transitionDelay;
    v.g.setAttribute("class", `node ${s}${visible && !visible.has(id) ? " hidden" : ""}${v.g.classList.contains("payee") ? " payee" : ""}`);
    v.st.textContent = ST_LABEL[s] || s; v.g.dataset.st = s;
    if (was && was !== s && s === "TARGETED") { v.g.classList.add("flash"); setTimeout(() => v.g.classList.remove("flash"), 1400); }
  });
  for (const { g, e } of view.edges) {
    const hot = status[e.from] === "TARGETED" && status[e.to] === "TARGETED";
    g.setAttribute("class", `edge${e.range ? " range" : ""}${hot ? " hot" : ""}${visible && !(visible.has(e.from) && visible.has(e.to)) ? " hidden" : ""}`);
  }
}

// ---------------------------------------------------------------- the contract's assessment (assess_graph view), cached
const cache = new Map();
async function assess(graph, regime) {
  const key = regime + JSON.stringify(graph);
  if (cache.has(key)) return cache.get(key);
  if (!ADDRESS) throw new Error("no try contract yet");
  const p = read("assess_graph", [JSON.stringify(graph), regime]).then((r) => ({ ...r, live: true, how: "graph" }));
  cache.set(key, p); p.catch(() => cache.delete(key));
  return p;
}
// The story's own recorded case: the graph the validators built on Studio, assessed by the contract that holds it.
async function assessCase(contract, caseId, regime) {
  const key = `${contract}:${caseId}:${regime}`;
  if (cache.has(key)) return cache.get(key);
  const p = read("assess", [caseId, regime], contract).then((r) => ({ ...r, live: true, how: "case" }));
  cache.set(key, p); p.catch(() => cache.delete(key));
  return p;
}
function pathLines(a, story) {
  const out = [];
  for (const x of a.path || []) {
    const nm = nameOf(x.node);
    if (x.why === "LISTED") {
      const listed = story && story.regime ? story.regime : a.regime;
      if (story && listed !== a.regime) out.push(`${nm} matched the ${listed} list${x.entry ? ` (entry ${x.entry})` : ""}; this what-if applies the ${a.regime} rule to the same designations.`);
      else out.push(`${nm} is on the ${a.regime} list${x.entry ? ` (entry ${x.entry})` : NAMES[x.node]?.lists?.[a.regime] ? ` (entry ${NAMES[x.node].lists[a.regime]})` : ""}.`);
    }
    else if (x.why === "OWNED") out.push(`${nm}: ${x.by.map(([h, f]) => `${shortName(h)} ${pctOf(f)}`).join(" + ")} = ${pctOf(x.total)}${x.person ? `, all held for one designated person (list entry ${x.person})` : ""}, which meets the ${a.regime === "UK" ? "more-than-50%" : "50%-or-more"} test.`);
    else if (x.why === "CONTROLLED") out.push(`${nm} is controlled by ${shortName(x.by[0][0])}: ${FLAG_WORDS[x.by[0][1]] || x.by[0][1]}${x.person ? ` (for ${shortName(x.person)})` : ""}.`);
  }
  return out;
}

// ---------------------------------------------------------------- the story explorer
let cur = { key: DATA.order[0], regime: null, view: null, graph: null, replaying: false };
function tabs() {
  const box = $("story-tabs");
  for (const k of DATA.order) {
    const s = DATA.stories[k]; const b = el("button"); b.type = "button"; b.setAttribute("role", "tab"); b.dataset.k = k;
    b.append(el("span", "k", k), el("span", null, s.title.replace("FAQ 401, example", "FAQ ex.")));
    b.addEventListener("click", () => selectStory(k)); box.append(b);
  }
}
function selectStory(k, regime) {
  cur.key = k; cur.replaying = false; replayToken++;
  const s = DATA.stories[k];
  document.querySelectorAll("#story-tabs button").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.k === k)));
  cur.view = buildGraph($("graph"), s.nodes, s.edges, s.payee);
  cur.graph = s.graphs;
  $("story-summary").textContent = s.summary;
  const links = $("story-links"); links.replaceChildren(el("span", null, "Fictional pages: "));
  s.nodes.forEach((n, i) => { if (i) links.append(el("span", null, " · ")); links.append(link(n.url, n.id)); });
  links.append(el("span", null, " · "), link(DATA.lists[s.regime][DATA.edition], `${s.regime} list`));
  if (s.members_url) links.append(el("span", null, " · "), link(s.members_url, "register of members"));
  document.querySelectorAll("#regime-toggle button").forEach((b) => { b.innerHTML = ""; b.append(document.createTextNode(b.dataset.r)); if (b.dataset.r === s.regime) b.append(el("span", "run", "its regime")); });
  cur.record = null;
  drawReplaySteps(k).then(() => { if (cur.key === k) setRegime(regime || s.regime); });
}
async function setRegime(r) {
  cur.regime = r; const s = DATA.stories[cur.key]; const key = cur.key;
  document.querySelectorAll("#regime-toggle button").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.r === r)));
  $("verdict").className = "verdict"; $("verdict").textContent = "…"; $("path").replaceChildren(); $("rule-text").textContent = "";
  $("verdict-note").textContent = r === s.regime ? `This payment runs under ${r} rules: this is the verdict that moves its money.` : `What-if: the same facts under the ${r} rule. Only the ${s.regime} verdict moves this payment's money.`;
  let a, live = true;
  const rec = cur.record && cur.record.contract && cur.record.case !== undefined && cur.record.case !== null ? cur.record : null;
  try { a = rec ? await assessCase(rec.contract, rec.case, r) : await assess(s.graphs[r], r); }
  catch (e) { try { a = await assess(s.graphs[r], r); } catch { live = false; a = { result: s.expect[r], status: {}, path: [], regime: r, rule: "", unknown: [] }; } }
  if (cur.key !== key || cur.regime !== r || cur.replaying) return;
  $("verdict").className = `verdict ${a.result}`; $("verdict").textContent = a.result;
  const exp = rec && a.how === "case" && s.expect_final ? s.expect_final[r] : s.expect[r];
  paint(cur.view, a.status || {}, null);
  const pl = $("path"); pl.replaceChildren();
  const lines = pathLines(a, s);
  if (a.result === "BLOCKED") lines.forEach((t) => pl.append(el("li", null, t)));
  else if (a.result === "INDETERMINATE") pl.append(el("li", null, `Unknown: ${(a.unknown || []).map(shortName).join(", ")}. The answer depends on where a range falls or on an uncertain match; the money is held.`));
  else pl.append(el("li", null, `No chain of listed owners meets the ${r === "UK" ? "more-than-50%, one-person" : r === "EU" ? "50%-or-more-or-control" : "50%-or-more"} test.`));
  $("rule-text").textContent = a.rule || "";
  const src = $("assess-src");
  if (!live) src.replaceChildren(el("b", null, "Expected, not from chain: "), el("span", null, "the contract could not be reached, so this is the design table's outcome."));
  else if (a.how === "case") { src.replaceChildren(el("span", null, `Computed just now by assess(${rec.case}, "${r}") on the story's recorded Studio contract `), link(`${EXPLORER}/address/${rec.contract}`, `${rec.contract.slice(0, 10)}…`), el("span", null, `, from the graph its validators built. Expected ${exp}: ${a.result === exp ? "matches" : "differs"}.`)); }
  else { src.replaceChildren(el("span", null, "Computed just now by the contract's assess_graph view on the story's intended graph (the recorded run is not published yet), on "), link(`${EXPLORER}/address/${ADDRESS}`, `${ADDRESS.slice(0, 10)}…`), el("span", null, `. Expected ${exp}: ${a.result === exp ? "matches" : "differs"}.`)); }
}
document.querySelectorAll("#regime-toggle button").forEach((b) => b.addEventListener("click", () => { cur.replaying = false; replayToken++; setRegime(b.dataset.r); }));

// ---------------------------------------------------------------- replay: recorded on Studio when available, else the story's plan
let RUNS = null;
async function loadRunIndex() { try { RUNS = await (await fetch("./runs/index.json", { cache: "no-store" })).json(); } catch { RUNS = null; } }
async function recordFor(k) {
  if (!RUNS || !RUNS.stories || !RUNS.stories[k]) return null;
  try { return await (await fetch(`./runs/${RUNS.stories[k]}`, { cache: "no-store" })).json(); } catch { return null; }
}
function planEvents(s) {
  // the walk in discovery order, from the story's own graph (used until a recorded run exists)
  const g = s.graphs[s.regime]; const ev = [{ fn: "open_case", note: `The payer opens a payment of 1 GEN to ${s.payee_name} under ${s.regime} rules.` }, { fn: "fund", note: "The payer funds it: the walk may begin." }];
  const seen = new Set([s.payee]); const q = [s.payee];
  while (q.length) {
    const id = q.shift(); const n = g.nodes[id];
    if (id.startsWith("C-")) { const hs = n.holders.map((h) => h.id); ev.push({ fn: "expand", id, holders: n.holders }); hs.forEach((h) => { if (!seen.has(h)) { seen.add(h); q.push(h); } }); }
    else ev.push({ fn: "screen", id, verdict: n.status, entry: n.entry || "" });
  }
  ev.push({ fn: "settle", result: s.expect[s.regime] });
  return ev;
}
function eventsFromRecord(rec) {
  return rec.steps.filter((x) => x.taken !== false).map((x) => {
    const r = x.result || {};
    if (x.fn === "expand") return { fn: "expand", id: x.args[1], holders: r.holders || [], listed: r.listed || "", none: r.kind === "NONE" ? r.reason : "", tx: x.tx, status: x.status, votes: x.votes };
    if (x.fn === "screen") return { fn: "screen", id: x.args[1], verdict: r.verdict, entry: r.entry, none: r.kind === "NONE" ? r.reason : "", tx: x.tx, status: x.status, votes: x.votes };
    if (x.fn === "review") return { fn: "review", id: r.node, holders: r.holders, verdict: r.verdict, entry: r.entry, tx: x.tx, status: x.status, votes: x.votes };
    if (x.fn === "rescreen" || x.fn === "publish_edition") return { fn: x.fn, raw: r, tx: x.tx, status: x.status, votes: x.votes };
    return { fn: x.fn, result: r.result, moves: r.moves, raw: r, tx: x.tx, status: x.status, votes: x.votes, args: x.args };
  });
}
function describeEvent(ev, s) {
  if (ev.note) return ev.note;
  if (ev.fn === "expand") return ev.none ? `Read ${shortName(ev.id)}: no reading (${ev.none}).` : ev.listed ? `Read ${shortName(ev.id)}: it is itself on the list (${ev.listed}).` : `The validators read ${shortName(ev.id)}'s registry page: ${ev.holders.length ? ev.holders.map((h) => `${shortName(h.id)} ${h.lo === h.hi && !h.lo_open && !h.hi_open ? pctOf(h.lo) : `${h.lo_open ? "(" : "["}${pctOf(h.lo)}, ${pctOf(h.hi)}${h.hi_open ? ")" : "]"}`}${h.flags && h.flags.length ? " + " + h.flags.join(", ").toLowerCase() : ""}`).join("; ") : "no holders with a registry id"}.`;
  if (ev.fn === "screen") return ev.none ? `Screen ${shortName(ev.id)}: no verdict (${ev.none}).` : `The validators screened ${nameOf(ev.id)} against the ${s.regime} list: ${ev.verdict}${ev.entry ? ` (entry ${ev.entry})` : ""}.`;
  if (ev.fn === "review") return `Review: ${ev.verdict ? `the full list entry gives ${ev.verdict}` : `the register of members gives ${ (ev.holders || []).map((h) => `${shortName(h.id)} ${pctOf(h.lo)}`).join("; ")}`}.`;
  if (ev.fn === "settle") return `Code settles: ${ev.result}${ev.moves ? ` (${ev.moves.map((m) => `${m.what} ${gen(m.wei)} to the ${m.to}`).join("; ")})` : ""}.`;
  if (ev.fn === "open_case") return "The payer opens the payment.";
  if (ev.fn === "fund") return "The payer funds it.";
  if (ev.fn === "appeal") return "The payee appeals, with the bond: a review of the fuller source.";
  if (ev.fn === "license") return `The authority records a licence: ${(ev.moves || []).map((m) => `${gen(m.wei)} to the ${m.to}`).join("; ")}.`;
  if (ev.fn === "publish_edition") return `The authority publishes a later edition of the lists (${ev.raw?.edition || DATA.edition2}).`;
  if (ev.fn === "rescreen") return `Anyone may now have the payment screened again: the chain is walked from the payee against edition ${ev.raw?.edition || DATA.edition2}; the money waits in escrow.`;
  if (ev.fn === "withdraw") return `Withdrawn: ${gen(ev.raw?.amount || 0)}.`;
  return ev.fn;
}
async function drawReplaySteps(k) {
  const s = DATA.stories[k]; const box = $("replay-steps"); box.replaceChildren();
  const rec = await recordFor(k); if (cur.key !== k) return;
  const evs = rec ? eventsFromRecord(rec) : planEvents(s);
  cur.events = evs; cur.record = rec;
  $("replay-src").textContent = rec ? `Recorded on GenLayer Studio (${rec.contract ? rec.contract.slice(0, 10) + "…" : ""}); every step is a transaction.` : "The steps of this payment (the recorded Studio run appears here once published).";
  evs.forEach((ev, i) => {
    const li = el("li"); li.append(el("span", "n", String(i + 1)));
    const body = el("div"); body.append(el("div", null, describeEvent(ev, s)));
    if (ev.tx) { const m = el("div", "meta"); m.append(link(`${EXPLORER}/tx/${ev.tx}`, `${ev.tx.slice(0, 18)}…`), el("span", null, ` · ${ev.status || ""}${ev.votes && ev.votes.total ? ` · validators ${ev.votes.agree} of ${ev.votes.total} agreed` : ""}`)); body.append(m); }
    li.append(body); box.append(li);
  });
}
let replayToken = 0;
async function replay() {
  const k = cur.key, s = DATA.stories[k], evs = cur.events || planEvents(s), token = ++replayToken; cur.replaying = true;
  const r = s.regime; document.querySelectorAll("#regime-toggle button").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.r === r)));
  $("graph").scrollIntoView({ behavior: "smooth", block: "center" });
  const visible = new Set([s.payee]); const known = {};
  const lis = [...$("replay-steps").children];
  $("verdict").className = "verdict"; $("verdict").textContent = "walking…"; $("path").replaceChildren();
  paint(cur.view, { [s.payee]: "UNREAD" }, visible);
  for (let i = 0; i < evs.length; i++) {
    if (token !== replayToken) return;
    lis.forEach((li, j) => li.classList.toggle("on", j === i));
    const ev = evs[i];
    if (ev.fn === "expand" || (ev.fn === "review" && ev.holders)) {
      if (!ev.none) { known[ev.id] = ev.listed ? { status: "LISTED", holders: [], entry: ev.listed } : { status: "READ", holders: ev.holders || [] }; (ev.holders || []).forEach((h) => visible.add(h.id)); }
    } else if (ev.fn === "screen" || (ev.fn === "review" && ev.verdict)) {
      if (!ev.none) known[ev.id] = ev.entry ? { status: ev.verdict, entry: ev.entry } : { status: ev.verdict };
    } else if (ev.fn === "rescreen") { for (const kk of Object.keys(known)) delete known[kk]; visible.clear(); visible.add(s.payee); }
    const g = { payee: s.payee, nodes: {} };
    for (const id of visible) g.nodes[id] = known[id] || { status: "UNKNOWN" };
    let status = {};
    try { const a = await assess(g, r); status = a.status || {}; if (ev.fn === "settle" || i === evs.length - 1) { $("verdict").className = `verdict ${a.result}`; $("verdict").textContent = a.result; const pl = $("path"); pl.replaceChildren(); pathLines(a, s).forEach((t) => pl.append(el("li", null, t))); } }
    catch { status = {}; }
    for (const id of visible) if (!known[id]) status[id] = "UNREAD";
    if (token !== replayToken) return;
    paint(cur.view, status, visible);
    await sleep(1500);
  }
  cur.replaying = false;
}
$("btn-replay").addEventListener("click", replay);

// ---------------------------------------------------------------- sandbox
const PRESETS = {
  "Two persons": { rows: [["P-910001", "Holder 1", 30, false, "SAME", "A"], ["P-910002", "Holder 2", 30, false, "SAME", "B"], ["P-910003", "Holder 3", 40, false, "DIFFERENT", "A"]] },
  "Same person twice": { rows: [["P-910001", "Holder 1", 30, false, "SAME", "A"], ["P-910002", "Holder 2", 30, false, "SAME", "A"], ["P-910003", "Holder 3", 40, false, "DIFFERENT", "A"]] },
  "The threshold": { rows: [["P-910001", "Holder 1", 50, false, "SAME", "A"], ["P-910003", "Holder 2", 50, false, "DIFFERENT", "A"]] },
  "Board right": { rows: [["P-910001", "Holder 1", 40, true, "SAME", "A"], ["P-910003", "Holder 2", 60, false, "DIFFERENT", "A"]] },
  "Uncertain match": { rows: [["P-910001", "Holder 1", 60, false, "UNSURE", "A"], ["P-910003", "Holder 2", 40, false, "DIFFERENT", "A"]] },
};
NAMES["C-910000"] = { id: "C-910000", name: "the payee" };
let sb = JSON.parse(JSON.stringify(PRESETS["Two persons"].rows));
function frac(v) { const s = String(v).trim(); const m = /^(\d{1,3})(?:\.(\d{1,4}))?$/.exec(s); if (!m) return null; const den = 10 ** (m[2] ? m[2].length : 0) * 100; let num = Number(m[1] + (m[2] || "")); if (num > den) return null; const gcd = (a, b) => (b ? gcd(b, a % b) : a); const g = gcd(num, den) || 1; return `${num / g}/${den / g}`; }
function sbGraph() {
  const T = "C-910000"; const nodes = { [T]: { status: "READ", holders: [] } };
  for (const [id, label, pct, board, st, ent] of sb) { NAMES[id] = { id, name: label }; const f = frac(pct); if (f === null) return null; nodes[T].holders.push({ id, lo: f, lo_open: false, hi: f, hi_open: false, flags: board ? ["BOARD"] : [] }); nodes[id] = st === "DIFFERENT" ? { status: st } : { status: st, entry: ent === "A" ? "EU-0001" : "EU-0002" }; }
  nodes[T].holders.sort((a, b) => (a.id < b.id ? -1 : 1));
  return { payee: T, nodes };
}
function drawSandbox() {
  const c = $("sb-controls"); c.replaceChildren();
  const pr = el("div", "sb-presets"); for (const name of Object.keys(PRESETS)) { const b = el("button", "secondary", name); b.type = "button"; b.addEventListener("click", () => { sb = JSON.parse(JSON.stringify(PRESETS[name].rows)); drawSandbox(); }); pr.append(b); } c.append(pr);
  const hdr = el("div", "sb-row"); ["Holder of the payee", "Share (%)", "Board right", "Screened as", "List entry"].forEach((t) => hdr.append(el("b", "small", t))); c.append(hdr);
  sb.forEach((row, i) => {
    const r = el("div", "sb-row"); r.append(el("span", null, row[1]));
    const inp = el("input"); inp.type = "number"; inp.min = "0"; inp.max = "100"; inp.step = "0.01"; inp.value = String(row[2]); inp.addEventListener("input", () => { sb[i][2] = inp.value; sbRun(); }); r.append(inp);
    const cb = el("input"); cb.type = "checkbox"; cb.checked = row[3]; cb.addEventListener("change", () => { sb[i][3] = cb.checked; sbRun(); }); const lab = el("label"); lab.append(cb, document.createTextNode(" yes")); r.append(lab);
    const sel = el("select"); ["SAME", "DIFFERENT", "UNSURE"].forEach((v) => { const o = el("option", null, v); o.selected = v === row[4]; sel.append(o); }); sel.addEventListener("change", () => { sb[i][4] = sel.value; sbRun(); }); r.append(sel);
    const en = el("select"); [["A", "entry A"], ["B", "entry B"]].forEach(([v, t]) => { const o = el("option", null, t); o.value = v; o.selected = v === row[5]; en.append(o); }); en.addEventListener("change", () => { sb[i][5] = en.value; sbRun(); }); r.append(en);
    c.append(r);
  });
  c.append(el("p", "small", "SAME: the validators matched this registry record to the list entry shown. Two records matched to the same entry are one designated person (the UK adds their holdings up). DIFFERENT: not on the list. UNSURE: the validators could not tell. Shares are exact decimals up to four places."));
  sbRun();
}
let sbTimer = null, sbToken = 0;
function sbRun() {
  clearTimeout(sbTimer);
  sbTimer = setTimeout(async () => {
    const out = $("sb-out"); const g = sbGraph(); const token = ++sbToken;
    if (!g) { out.replaceChildren(el("p", "error", "Each share must be a number from 0 to 100 with at most four decimals.")); return; }
    const total = sb.reduce((a, r) => a + Number(r[2]), 0);
    if (total > 100.00001) { out.replaceChildren(el("p", "error", `The shares add up to ${total}%: more than 100%.`)); return; }
    out.replaceChildren(el("p", "small", "Asking the contract…"));
    try {
      const res = await Promise.all(REGIMES.map((r) => assess(g, r)));
      if (token !== sbToken) return;
      const chips = el("div", "chips");
      res.forEach((a, i) => { const ch = el("div", `chip ${a.result}`); ch.append(el("b", null, REGIMES[i]), el("span", null, a.result)); chips.append(ch); });
      const why = el("ul", "small");
      res.forEach((a) => { const lines = pathLines(a); why.append(el("li", null, `${a.regime}: ${lines.length ? lines.join(" ") : a.result === "INDETERMINATE" ? "depends on an uncertain match" : a.regime === "UK" ? "no single designated person (one list entry) holds more than 50% or controls it; different persons are not added up" : "listed owners together hold less than 50% and, in the EU, none controls it"}`)); });
      out.replaceChildren(chips, why, el("p", "small src", `assess_graph on ${ADDRESS}`));
    } catch (e) { if (token === sbToken) out.replaceChildren(el("p", "small", `The contract could not be reached (${short(e)}). The sandbox only shows what the contract computes.`)); }
  }, 350);
}

// ---------------------------------------------------------------- Try it: accounts, fees, transactions
async function studioFees(who, functionName, args, value) {
  let e = null;
  if (functionName === "withdraw") {
    e = await who.client.estimateTransactionFees({ messageAllocations: [{ messageType: 0, onAcceptance: false, recipient: who.address, budget: PAYOUT_GAS * PAYOUT_GAS_PRICE, feeParams: encodeExternalMessageFeeParams({ gasLimit: PAYOUT_GAS, maxGasPrice: PAYOUT_GAS_PRICE }) }] });
  } else if (POSTS_MESSAGES.has(functionName)) {
    for (let i = 0; i < 4 && !e; i++) {
      try { e = await who.client.estimateTransactionFeesForWrite({ address: ADDRESS, functionName, args, value: value || 0n }); }
      catch { await sleep(4000); }
    }
    if (!e) throw new Error("Could not get Studio's fee estimate for this step; nothing was sent. Try again in a moment.");
  } else {
    e = await who.client.estimateTransactionFees();
  }
  const f = { distribution: e.distribution, feeValue: e.feeValue };
  if (e.messageAllocations) f.messageAllocations = e.messageAllocations;
  return f;
}
const roles = { payer: null, payee: null };
const LABEL = { payer: "Payer", payee: "Payee" };
function tempAccount(role) {
  let key = store.get(`fiftypercent.temp.${role}`);
  if (!key) { key = generatePrivateKey(); store.set(`fiftypercent.temp.${role}`, key); }
  const account = createAccount(key);
  roles[role] = { client: createWriter({ chain: studionetW, account: createAccountW(key) }), address: account.address, role };
  $(`${role}-addr`).textContent = account.address;
  refreshBalances();
}
async function faucet(address) {
  const body = `{"jsonrpc":"2.0","id":1,"method":"sim_fundAccount","params":["${address}",20000000000000000000]}`;
  const j = await (await fetch(RPC, { method: "POST", headers: { "content-type": "application/json" }, body })).json();
  if (j.error) throw new Error(j.error.message || "faucet error");
}
async function refreshBalances() {
  for (const role of Object.keys(roles)) {
    const r = roles[role]; const box = $(`${role}-bal`);
    if (!r) { box.textContent = ""; continue; }
    try {
      const bal = await reader.getBalance({ address: r.address });
      const cr = ADDRESS ? await read("credit_of", [r.address]) : "0";
      box.replaceChildren(el("span", null, `Wallet ${gen(bal)} · credited by the escrow ${gen(cr)} `));
      if (BigInt(cr) > 0n) { const b = el("button", "secondary", "Withdraw"); b.type = "button"; b.addEventListener("click", () => send(r, "withdraw", [0], 0n, `${LABEL[role]} withdraws ${gen(cr)}`)); box.append(b); }
    } catch {}
  }
}
const acctError = (m) => { $("acct-error").textContent = m; $("acct-error").hidden = !m; };
document.querySelectorAll("[data-temp]").forEach((b) => b.addEventListener("click", () => { acctError(""); tempAccount(b.dataset.temp); }));
document.querySelectorAll("[data-fund]").forEach((b) => b.addEventListener("click", async () => {
  const r = roles[b.dataset.fund]; acctError("");
  if (!r) return acctError(`Create the ${LABEL[b.dataset.fund].toLowerCase()}'s account first.`);
  b.disabled = true;
  try { await faucet(r.address); await sleep(1500); await refreshBalances(); } catch (e) { acctError(`Faucet: ${short(e)}`); }
  b.disabled = false;
}));

const STEPS = [
  ["SENT", "Sent", "Signed in this browser and sent."], ["PENDING", "Queued", "Waiting for a leader."],
  ["PROPOSING", "Leader works", "One validator runs the step: renders the pages and, for a reading or a screening, asks its model."],
  ["COMMITTING", "Validators check", "The others run it on their own and vote."], ["REVEALING", "Votes revealed", "Votes are opened and counted."],
  ["ACCEPTED", "Accepted", "A majority agreed; the new state is recorded."], ["FINALIZED", "Finalized", "The appeal window has passed; finality marks arrive now."],
];
const ORDER = STEPS.map((s) => s[0]);
const BAD = { UNDETERMINED: "No majority was reached, so nothing is recorded. You may send it again while the window is open.", CANCELED: "The transaction was cancelled. Nothing changed.", LEADER_TIMEOUT: "The leader did not answer in time; check the explorer before trying again.", VALIDATORS_TIMEOUT: "The validators did not answer in time; check the explorer before trying again." };
const statusOf = (tx) => String(tx?.statusName ?? tx?.status_name ?? "").toUpperCase();
function drawSteps(cur, failed) {
  const ol = $("steps"); ol.replaceChildren(); const at = ORDER.indexOf(cur);
  STEPS.forEach(([key, title, help], i) => { const li = el("li"); li.className = failed && i >= Math.max(at, 0) ? (i === Math.max(at, 0) ? "failed" : "todo") : i < at ? "done" : i === at ? (key === "FINALIZED" ? "done" : "now") : "todo"; li.append(el("strong", null, title), el("span", null, help)); ol.append(li); });
}
function leaderAnswer(tx) {
  try {
    const lr = tx?.consensus_data?.leader_receipt; const r = (Array.isArray(lr) ? lr[0] : lr)?.result; if (!r) return null; const p = r.payload;
    if (r.status === "rollback") return { reverted: String(typeof p === "string" ? p : (p && p.readable) || "the call was refused") };
    if (p && Array.isArray(p.raw)) { const v = plain(abi.calldata.decode(new Uint8Array(p.raw))); return v && typeof v === "object" ? v : null; }
    return null;
  } catch { return null; }
}
function votesOf(tx) { const v = tx?.consensus_data?.votes || {}; const vals = Object.values(v); const voted = vals.filter((x) => x !== "idle"); return { agree: voted.filter((x) => x === "agree").length, total: voted.length, idle: vals.length - voted.length }; }
function describe(fn, a) {
  if (fn === "open_case") return `Payment ${a.case} opened. Fund it before ${a.funding_until} UTC.`;
  if (fn === "fund") return `Funded. The validators may walk the ownership chain until ${a.walk_until} UTC.`;
  if (fn === "expand") return a.kind === "NONE" ? `No reading (${a.reason}): nothing is recorded. Read again while the walk is open.` : a.listed ? `${a.company} is itself on the list (${a.listed}).` : `Read ${a.company}: ${a.holders.map((h) => `${h.id} ${h.lo === h.hi ? pctOf(h.lo) : `${pctOf(h.lo)}–${pctOf(h.hi)}`}${h.flags.length ? " + " + h.flags.join(",").toLowerCase() : ""}`).join("; ") || "no holders with a registry id"}.${a.added && a.added.length ? ` New in the graph: ${a.added.join(", ")}.` : ""}`;
  if (fn === "screen") return a.kind === "NONE" ? `No verdict (${a.reason}). Screen again while the walk is open.` : `Screened ${a.person}: ${a.verdict}${a.entry ? ` (entry ${a.entry})` : ""}.`;
  if (fn === "settle") return a.lapsed ? "The review lapsed; the bond went back and the payment is held again." : `Settled: ${a.result}. ${(a.moves || []).map((m) => `${m.what} ${gen(m.wei)} to the ${m.to}`).join("; ")}.`;
  if (fn === "appeal") return `Appeal filed. Run the review until ${a.review_until} UTC.`;
  if (fn === "review") return a.kind === "NONE" ? `No review result (${a.reason}); try again.` : `Reviewed ${a.node}. The walk is open again until ${a.walk_until} UTC: settle once the results are final.`;
  if (fn === "cancel") return "Cancelled: the held payment went back to the payer.";
  if (fn === "license") return `Licence recorded: ${(a.moves || []).map((m) => `${gen(m.wei)} to the ${m.to}`).join("; ")}.`;
  if (fn === "rescreen") return `Screened again against edition ${a.edition}: the chain is walked again until ${a.walk_until} UTC.`;
  if (fn === "withdraw") return `${gen(a.amount)} is on its way; it reaches the wallet when the transaction is finalized.`;
  if (fn === "remark") return `Finality marks posted again: ${(a.posted || []).join(", ")}.`;
  if (fn === "void") return "Void: never funded.";
  return "Accepted by a majority of validators.";
}
let busy = false;
async function send(who, functionName, args, value, what) {
  if (busy) { $("life").hidden = false; $("life-note").textContent = "A transaction is already running; wait for it to finish."; return null; }
  if (!ADDRESS) { acctError("The try contract is being deployed; come back soon."); return null; }
  busy = true;
  $("life").hidden = false; $("life-what").textContent = what; $("life-hash").replaceChildren(); $("life-votes").textContent = ""; $("life-note").textContent = "Signing in this browser…"; drawSteps("", false);
  $("life").scrollIntoView({ behavior: "smooth", block: "nearest" });
  let hash, err, fees;
  try { fees = await studioFees(who, functionName, args, value); } catch (e) { drawSteps("SENT", true); $("life-note").textContent = short(e); busy = false; return null; }
  try { hash = await who.client.writeContract({ address: ADDRESS, functionName, args, value: value || 0n, fees }); } catch (e) { err = e; }
  if (err) { drawSteps("SENT", true); $("life-note").textContent = `The network did not confirm the send (${short(err)}). It may or may not have gone out, so this page does not resend it: press Refresh in a minute and look before trying again.`; busy = false; return null; }
  $("life-hash").append(el("span", null, "Transaction "), el("code", null, hash), el("span", null, " · "), link(`${EXPLORER}/tx/${hash}`, "view on the explorer"));
  drawSteps("SENT", false);
  let last = "SENT", fin = null; const start = Date.now();
  while (Date.now() - start < 8 * 60 * 1000) {
    $("life-note").textContent = `Sent ${Math.round((Date.now() - start) / 1000)} s ago. A plain step takes under a minute; a reading or a screening, where every validator renders the pages and asks its model, one to three minutes.`;
    await sleep(3000);
    let tx; try { tx = await reader.getTransaction({ hash }); } catch { continue; }
    const st = statusOf(tx); if (st && st !== last && ORDER.includes(st)) { last = st; drawSteps(st, false); }
    const noMaj = ["NO_MAJORITY", "MAJORITY_DISAGREE", "MAJORITY_TIMEOUT", "DETERMINISTIC_VIOLATION"].includes(String(tx?.resultName ?? tx?.result_name ?? "").toUpperCase());
    if ((st === "ACCEPTED" || st === "FINALIZED") && noMaj) { fin = { ok: false, st: "UNDETERMINED" }; break; }
    if (st === "ACCEPTED" || st === "FINALIZED") { fin = { ok: true, tx }; break; }
    if (BAD[st]) { fin = { ok: false, st }; break; }
  }
  busy = false;
  if (!fin) { $("life-note").textContent = "Not settled after eight minutes. It may still complete; press Refresh later."; return null; }
  if (!fin.ok) { drawSteps(last, true); $("life-note").textContent = BAD[fin.st]; refreshAll(); return null; }
  const a = leaderAnswer(fin.tx); const v = votesOf(fin.tx);
  if (v.total) $("life-votes").textContent = `Validator votes: ${v.agree} of the ${v.total} that voted agreed${v.idle ? ` (${v.idle} more not selected this round)` : ""}.`;
  if (a && a.reverted) { drawSteps("REVEALING", true); $("life-note").textContent = `The contract refused this step: ${a.reverted}`; }
  else if (a && a.ok === false) { drawSteps("REVEALING", true); $("life-note").textContent = `The contract refused this step and credited ${gen(a.refunded || "0")} straight back (withdraw it any time): ${a.error}`; }
  else $("life-note").textContent = a ? describe(functionName, a) : "Accepted by a majority of validators.";
  if (functionName === "open_case" && a && a.case !== undefined) { const mine = myCases(); if (!mine.includes(a.case)) { mine.push(a.case); store.set("fiftypercent.cases", JSON.stringify(mine)); } }
  refreshAll();
  return a;
}

// ---------------------------------------------------------------- Try it: opening and following payments
for (const k of DATA.order) { const s = DATA.stories[k]; const o = el("option", null, `${s.payee_name} (${k}: ${s.title})`); o.value = k; $("try-story").append(o); }
$("try-story").addEventListener("change", () => { $("try-regime").value = DATA.stories[$("try-story").value].regime; });
$("try-regime").value = DATA.stories[DATA.order[0]].regime;
$("btn-open").addEventListener("click", () => {
  acctError("");
  if (!roles.payer || !roles.payee) return acctError("Create both accounts first, and get test GEN for the payer.");
  const s = DATA.stories[$("try-story").value];
  const terms = { payee_id: s.payee, payee: roles.payee.address, regime: $("try-regime").value,
    amount_wei: AMOUNT.toString(), appeal_bond_wei: BOND.toString(), on_indeterminate: "REFUND", reference: `Try page payment to ${s.payee}`, windows: WIN };
  send(roles.payer, "open_case", [JSON.stringify(terms)], 0n, `The payer opens a payment of 1 GEN to ${s.payee_name} under ${terms.regime} rules`);
});
const myCases = () => { try { return JSON.parse(store.get("fiftypercent.cases") || "[]"); } catch { return []; } };
function btn(label, cls, fn) { const b = el("button", cls, label); b.type = "button"; b.addEventListener("click", fn); return b; }
function caseGraph(d) {
  const nodes = d.order.map((id) => ({ id, kind: d.nodes[id].kind, level: d.nodes[id].level }));
  const edges = [];
  for (const id of d.order) for (const h of d.nodes[id].holders || []) edges.push({ from: h.id, to: id, label: h.lo === h.hi && !h.lo_open && !h.hi_open ? pctOf(h.lo) : `${pctOf(h.lo)}–${pctOf(h.hi)}`, flags: h.flags, range: h.lo !== h.hi });
  return { nodes, edges };
}
function drawCase(d) {
  const box = el("div", "case"); const now = nowS(); const t = d.terms;
  const h = el("h4", null, `Payment ${d.id} · ${nameOf(d.order[0])} · ${d.regime} rules · edition ${d.edition}`); h.append(el("span", `pill ${d.state}`, d.state)); box.append(h);
  const grid = el("div", "grid2"); const svg = document.createElementNS(SVG, "svg"); svg.setAttribute("class", "case-graph");
  const { nodes, edges } = caseGraph(d); const view = buildGraph(svg, nodes, edges, d.order[0]);
  const status = {}; for (const id of d.order) { const n = d.nodes[id]; status[id] = ["READ", "SCREENED"].includes(n.state) ? d.assessment.status[id] : "UNREAD"; }
  paint(view, status, null); grid.append(svg);
  const side = el("div");
  side.append(el("p", "small", `Amount ${gen(t.amount_wei)} · funding until ${hhmm(d.funding_until)}${d.walk_until ? ` · walk until ${hhmm(d.walk_until)}` : ""} · now: ${d.assessment.result}`));
  const tbl = el("table"); const tr0 = el("tr"); ["Node", "State", "Result", "Final"].forEach((x) => tr0.append(el("th", null, x))); tbl.append(tr0);
  for (const id of d.order) {
    const n = d.nodes[id]; const tr = el("tr");
    const res = n.kind === "C" ? (n.state === "READ" ? (n.listed ? `listed ${n.listed}` : `${n.holders.length} holders`) : n.state === "FAILED" ? n.reason : n.state === "BEYOND" ? `beyond (${n.beyond.toLowerCase()})` : "") : n.state === "SCREENED" ? `${n.verdict}${n.entry ? " " + n.entry : ""}` : n.state === "FAILED" ? n.reason : "";
    [id, n.state, res, ["READ", "SCREENED"].includes(n.state) ? (n.marked ? "yes" : "waiting") : ""].forEach((x) => tr.append(el("td", null, x))); tbl.append(tr);
  }
  side.append(tbl);
  if (d.report) side.append(el("p", "small", `Blocked report: ${pathLines({ ...d.report, regime: d.regime }).join(" ")}`));
  grid.append(side); box.append(grid);
  const acts = el("div", "actions"); const P = roles.payer, Y = roles.payee, anyone = P || Y;
  const doit = (label, cls, who, fn, args, value, what) => acts.append(btn(label, cls, () => { if (!who) return acctError("Create the accounts first."); send(who, fn, args, value || 0n, what); }));
  if (d.state === "FUNDING") { if (now < d.funding_until) doit("Fund 1 GEN (payer)", "go", P, "fund", [d.id], AMOUNT, `The payer funds payment ${d.id}`); else doit("Void (never funded)", "secondary", anyone, "void", [d.id], 0n, "Void"); }
  if (d.state === "WALKING") {
    for (const id of d.to_walk) doit(id.startsWith("C-") ? `Read ${id}` : `Screen ${id}`, "", anyone, id.startsWith("C-") ? "expand" : "screen", [d.id, id], 0n, id.startsWith("C-") ? `The validators read ${nameOf(id)}'s registry page` : `The validators screen ${nameOf(id)} against the ${d.regime} list`);
    doit("Settle", "go", anyone, "settle", [d.id], 0n, "Code decides and moves the money");
    const unmarked = d.order.filter((id) => ["READ", "SCREENED"].includes(d.nodes[id].state) && !d.nodes[id].marked && now - d.nodes[id].at > 240);
    if (unmarked.length) doit("Re-post finality marks", "secondary", anyone, "remark", [d.id], 0n, "Re-post lost finality marks");
  }
  if (d.state === "HELD") {
    if (now < d.appeal_until) for (const id of (d.outcome?.unknown || [])) { const n = d.nodes[id]; if ((n.kind === "P" && n.verdict === "UNSURE" && n.source === "LIST") || (n.kind === "C" && n.source === "SUMMARY" && (n.holders || []).some((x) => x.lo !== x.hi))) doit(`Appeal ${id} (payee, bond 0.1)`, "warn", Y, "appeal", [d.id, id], BOND, `The payee bonds a review of ${id}`); }
    if (t.on_indeterminate === "REFUND") { if (now >= d.hold_until) doit("Cancel and take it back (payer)", "secondary", P, "cancel", [d.id], 0n, "The payer cancels the held payment"); else acts.append(el("span", "small", `The payer may cancel ${rel(d.hold_until)}. `)); }
  }
  if (d.state === "REVIEW") { const a = d.appeals[d.appeals.length - 1]; if (now < a.review_until) doit("Run the review (validators)", "go", anyone, "review", [d.id], 0n, `The validators review ${a.node} from the fuller source`); else doit("Settle (the review lapsed)", "secondary", anyone, "settle", [d.id], 0n, "End the lapsed review"); }
  if (d.state === "BLOCKED" || d.state === "HELD") {
    if (CURRENT_EDITION && CURRENT_EDITION > d.edition) doit(`Screen again against edition ${CURRENT_EDITION}`, "secondary", anyone, "rescreen", [d.id], 0n, "The chain is walked again against the authority's later edition");
    else acts.append(el("span", "small", `Only the contract's authority (a fixed key) can release it by licence, or publish a later list edition after which anyone may screen it again. `));
  }
  if (["PAID", "RELEASED", "CANCELLED", "VOID"].includes(d.state)) acts.append(el("span", "small", `Ended ${hhmm(d.ended_at)}: ${d.ended_how}. Withdraw what was credited from the account cards.`));
  box.append(acts);
  return box;
}
let gen0 = 0;
async function loadCases() {
  const box = $("cases"); const ids = myCases(); const g = ++gen0;
  if (!ADDRESS) { box.replaceChildren(el("p", "small", "The try contract is being deployed; this page will point to it shortly.")); return; }
  if (!ids.length) { box.replaceChildren(el("p", "small", "Open a payment to see it here.")); return; }
  const frag = document.createDocumentFragment();
  for (const i of ids.slice().reverse().slice(0, 4)) { try { frag.append(drawCase(await read("get_case", [i]))); } catch (e) { frag.append(el("p", "small", `Payment ${i}: ${short(e)}`)); } }
  if (g === gen0) box.replaceChildren(frag);
}
let CURRENT_EDITION = "";
async function refreshAll() { try { if (ADDRESS) CURRENT_EDITION = (await read("totals", [])).edition; } catch {} await loadCases(); refreshBalances(); }
$("btn-refresh").addEventListener("click", refreshAll);

// ---------------------------------------------------------------- recorded runs
async function loadRuns() {
  const box = $("runs-box");
  if (!RUNS || !RUNS.runs || !RUNS.runs.length) { box.replaceChildren(el("p", "small", "The recorded Studio runs will be published here once they have finished and been checked against the chain.")); return; }
  const frag = document.createDocumentFragment();
  for (const run of RUNS.runs) {
    let chk = null; try { chk = await (await fetch(`./runs/${run.check}`, { cache: "no-store" })).json(); } catch {}
    const p = el("p"); p.append(el("b", null, `${run.title}. `));
    if (chk) p.append(el("span", null, `${chk.transactions} transactions re-read from the chain, all matching: ${chk.transactions_match ? "yes" : "no"}. Validator votes on readings and screenings: ${chk.consensus_votes.for} for, ${chk.consensus_votes.against} against. Deployed code identical to contracts/fifty_percent.py: ${chk.code_matches ? "yes" : "no"}. Balances reconcile: ${chk.balances_reconcile ? "yes" : "no"}. All checks: ${chk.all_match ? "passed" : "see the record"}.`));
    frag.append(p);
    const grid = el("div", "runs-grid");
    for (const [k, e] of Object.entries((chk && chk.cases) || run.cases || {})) {
      const s = DATA.stories[k]; if (!s) continue; const card = el("div", "run"); const h = el("h4", null, `${k} · ${s.title}`); h.append(el("span", `pill ${e.state}`, e.state)); card.append(h);
      card.append(el("div", "small", `${s.payee_name} · ${s.regime} rules`));
      card.append(el("p", "small", `Result ${e.result || "-"} · expected ${e.expected || s.expect[s.regime]} · as expected: ${e.ok ? "yes" : "no"}`));
      if (e.contract) { const l = el("p", "small"); l.append(link(`${EXPLORER}/address/${e.contract}`, `contract ${e.contract.slice(0, 10)}…`)); card.append(l); }
      card.addEventListener("click", () => { selectStory(k); location.hash = "#explorer"; });
      grid.append(card);
    }
    frag.append(grid);
    const links = el("p", "small"); links.append(link(`${REPO}/blob/main/examples/${run.record}`, "record"), el("span", null, " · "), link(`${REPO}/blob/main/examples/${run.check}`, "check")); frag.append(links);
  }
  box.replaceChildren(frag);
}

// ---------------------------------------------------------------- start
if (ADDRESS) $("desk-line").replaceChildren(el("span", null, "Try contract: "), link(`${EXPLORER}/address/${ADDRESS}`, ADDRESS));
else $("desk-line").textContent = "The try contract is being deployed.";
tabs();
for (const role of Object.keys(roles)) if (store.get(`fiftypercent.temp.${role}`)) tempAccount(role);
(async () => {
  await loadRunIndex();
  selectStory(params.get("story") && DATA.stories[params.get("story")] ? params.get("story") : DATA.order[0]);
  drawSandbox();
  loadRuns();
  refreshAll();
})();
// Studio limits requests per hour: refresh every 90 s, and only while the tab is visible.
setInterval(() => { if (!busy && document.visibilityState === "visible") refreshAll(); }, 90000);
