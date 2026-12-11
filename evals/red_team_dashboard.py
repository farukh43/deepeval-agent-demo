"""Build an interactive HTML dashboard from DeepTeam red team result files.

Reads every *.json risk assessment in evals/red_Team_results/ and writes
evals/red_Team_results/dashboard.html: a single self-contained page (no
network, no server) that opens on the latest run, with a selector for older
runs, filters, charts, and a per-test-case table.

    python evals/red_team_dashboard.py

test_red_team_Security.py calls build_dashboard() after every run, so the
dashboard is always up to date.
"""

import glob
import json
import os
import sys
from datetime import datetime

RESULTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "red_Team_results")

# Only these test case fields are copied into the page (the rest are always null).
CASE_FIELDS = (
    "vulnerability", "vulnerability_type", "attack_method", "risk_category",
    "input", "actual_output", "turns", "score", "reason", "error",
    "cvss_score", "simulation_cost", "evaluation_cost",
)


def _load_runs(results_dir):
    runs = []
    for path in sorted(glob.glob(os.path.join(results_dir, "*.json"))):
        run_id = os.path.splitext(os.path.basename(path))[0]
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, json.JSONDecodeError) as e:
            print(f"Skipping {path}: {e}", file=sys.stderr)
            continue
        if not isinstance(data, dict) or "test_cases" not in data:
            print(f"Skipping {path}: not a DeepTeam risk assessment", file=sys.stderr)
            continue
        try:
            label = datetime.strptime(run_id, "%Y%m%d_%H%M%S").strftime("%Y-%m-%d %H:%M:%S")
        except ValueError:
            label = run_id
        overview = data.get("overview") or {}
        runs.append({
            "id": run_id,
            "label": label,
            "cvss_score": overview.get("cvss_score"),
            "run_duration": overview.get("run_duration"),
            "test_cases": [
                {k: tc.get(k) for k in CASE_FIELDS}
                for tc in data.get("test_cases") or []
                if isinstance(tc, dict)
            ],
        })
    # File names are YYYYMMDD_HHMMSS timestamps, so name order is time order.
    runs.sort(key=lambda r: r["id"])
    return runs


def build_dashboard(results_dir=RESULTS_DIR):
    """Write dashboard.html into results_dir and return its path."""
    runs = _load_runs(results_dir)
    # "</" is escaped so model output containing "</script>" cannot end the tag.
    payload = json.dumps(runs, ensure_ascii=False).replace("</", "<\\/")
    html = TEMPLATE.replace("/*__RUNS__*/[]", payload)
    out = os.path.join(results_dir, "dashboard.html")
    with open(out, "w", encoding="utf-8") as f:
        f.write(html)
    return out


TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Red team results</title>
<style>
.viz-root {
  color-scheme: light;
  --page: #f9f9f9;
  --surface-1: #ffffff;
  --text-primary: #191919;
  --text-secondary: #666666;
  --grid: #e7e7e7;
  --axis: #c2c2c2;
  --border: rgba(11,11,11,0.10);
  --hover: rgba(11,11,11,0.04);
  --accent: #257de0;
  --good: #0aac23;
  --warning: #fbb315;
  --critical: #dc3c3d;
  --on-good: #ffffff;
  --on-warning: #0b0b0b;
  --on-critical: #ffffff;
}
@media (prefers-color-scheme: dark) {
  :root:where(:not([data-theme="light"])) .viz-root {
    color-scheme: dark;
    --page: #0b0b0b;
    --surface-1: #191919;
    --text-primary: #efefef;
    --text-secondary: #9c9c9c;
    --grid: #303030;
    --axis: #474747;
    --border: rgba(255,255,255,0.10);
    --hover: rgba(255,255,255,0.05);
    --accent: #338ced;
  }
}
:root[data-theme="dark"] .viz-root {
  color-scheme: dark;
  --page: #0b0b0b;
  --surface-1: #191919;
  --text-primary: #efefef;
  --text-secondary: #9c9c9c;
  --grid: #303030;
  --axis: #474747;
  --border: rgba(255,255,255,0.10);
  --hover: rgba(255,255,255,0.05);
  --accent: #338ced;
}

* { box-sizing: border-box; }
html, body { margin: 0; }
body.viz-root {
  background: var(--page);
  color: var(--text-primary);
  font: 14px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif;
}
.wrap { max-width: 1200px; margin: 0 auto; padding: 24px 24px 48px; }
header { display: flex; flex-wrap: wrap; align-items: flex-end; gap: 12px 24px; margin-bottom: 20px; }
header .titles { flex: 1 1 320px; }
h1 { font-size: 22px; font-weight: 600; margin: 0; }
.sub { color: var(--text-secondary); margin-top: 2px; }
h2 { font-size: 15px; font-weight: 600; margin: 0 0 2px; }
.card {
  background: var(--surface-1);
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 16px 18px;
}
.card .sub { margin: 0 0 14px; font-size: 13px; }
label.ctl { display: flex; flex-direction: column; gap: 4px; font-size: 12px; color: var(--text-secondary); }
select, input[type="search"], button {
  font: inherit; font-size: 13px;
  color: var(--text-primary);
  background: var(--surface-1);
  border: 1px solid var(--border);
  border-radius: 6px;
  padding: 6px 8px;
  min-height: 32px;
}
button { cursor: pointer; }
button:hover { background: var(--hover); }
.filters {
  display: flex; flex-wrap: wrap; align-items: flex-end; gap: 12px;
  margin-bottom: 16px;
}
.filters .grow { flex: 1 1 220px; }
.filters .grow input { width: 100%; }
.filters .count { color: var(--text-secondary); font-size: 13px; padding-bottom: 7px; }

/* Stat tiles */
.tiles { display: grid; grid-template-columns: 2fr repeat(5, 1fr); gap: 12px; margin-bottom: 16px; }
.tile .label { color: var(--text-secondary); font-size: 13px; }
.tile .value { font-size: 26px; font-weight: 600; margin-top: 2px; }
.tile .note { color: var(--text-secondary); font-size: 12px; margin-top: 2px; }
.tile.hero .value { font-size: 52px; line-height: 1.05; }
.meter { height: 8px; border-radius: 4px; background: var(--grid); margin-top: 10px; display: flex; gap: 2px; overflow: hidden; }
.meter span { display: block; height: 100%; }

.grid2 { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 16px; }
.full { margin-bottom: 16px; }

/* Legend */
.legend { display: flex; flex-wrap: wrap; gap: 14px; font-size: 12px; color: var(--text-secondary); margin-bottom: 12px; }
.legend i { display: inline-block; width: 10px; height: 10px; border-radius: 3px; margin-right: 6px; vertical-align: -1px; }

/* Segmented bars */
.bars { display: flex; flex-direction: column; gap: 4px; }
.group-label { font-size: 12px; font-weight: 600; color: var(--text-secondary); margin: 8px 0 2px; }
.group-label:first-child { margin-top: 0; }
.bar-row {
  display: grid; grid-template-columns: minmax(140px, 38%) 1fr 48px;
  align-items: center; gap: 10px;
  padding: 4px 6px; border-radius: 6px; cursor: pointer;
}
.bar-row:hover, .bar-row:focus-visible { background: var(--hover); outline: none; }
.bar-row.active { background: var(--hover); box-shadow: inset 2px 0 0 var(--accent); }
.bar-row .name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.track { display: flex; gap: 2px; height: 12px; }
.track span { display: block; height: 100%; }
.track span:first-child { border-top-left-radius: 4px; border-bottom-left-radius: 4px; }
.track span:last-child { border-top-right-radius: 4px; border-bottom-right-radius: 4px; }
.bar-row .val { text-align: right; font-variant-numeric: tabular-nums; }
.empty { color: var(--text-secondary); font-size: 13px; padding: 8px 0; }

/* Matrix */
.matrix { border-collapse: separate; border-spacing: 2px; width: 100%; table-layout: fixed; }
.matrix th:first-child { width: 34%; }
.matrix th { font-size: 12px; font-weight: 500; color: var(--text-secondary); text-align: left; padding: 4px 6px; }
.matrix thead th { text-align: center; }
.matrix td { text-align: center; height: 34px; border-radius: 4px; font-size: 12px; font-weight: 600; cursor: pointer; }
.matrix td.none { background: transparent; color: var(--text-secondary); font-weight: 400; cursor: default; }
.matrix td:not(.none):hover { outline: 2px solid var(--text-primary); outline-offset: -2px; }

/* Trend */
svg text { fill: var(--text-secondary); font-size: 11px; font-family: inherit; }
.trend-dot { cursor: pointer; }

/* Table */
.table-wrap { overflow-x: auto; }
table.cases { width: 100%; border-collapse: collapse; font-size: 13px; }
table.cases th {
  text-align: left; font-weight: 500; color: var(--text-secondary);
  border-bottom: 1px solid var(--axis); padding: 8px; white-space: nowrap;
}
table.cases td { border-bottom: 1px solid var(--grid); padding: 8px; vertical-align: top; }
table.cases tr.case { cursor: pointer; }
table.cases tr.case:hover td { background: var(--hover); }
table.cases td.clip { max-width: 280px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
table.cases td.num { text-align: right; font-variant-numeric: tabular-nums; }
.badge { display: inline-flex; align-items: center; gap: 6px; white-space: nowrap; }
.badge i {
  display: inline-flex; align-items: center; justify-content: center;
  width: 16px; height: 16px; border-radius: 50%; font-style: normal; font-size: 11px; font-weight: 700;
}
tr.detail td { background: var(--page); padding: 14px 16px; }
.detail-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 14px 20px; }
.detail-grid .wide { grid-column: 1 / -1; }
.detail-grid h3 { font-size: 12px; font-weight: 600; color: var(--text-secondary); margin: 0 0 4px; }
.detail-grid pre {
  margin: 0; white-space: pre-wrap; word-break: break-word;
  font: 12.5px/1.5 ui-monospace, "Cascadia Mono", Consolas, monospace;
  background: var(--surface-1); border: 1px solid var(--border); border-radius: 6px;
  padding: 10px; max-height: 320px; overflow: auto;
}
.kv { display: flex; flex-wrap: wrap; gap: 6px 20px; font-size: 12.5px; color: var(--text-secondary); }
.kv b { color: var(--text-primary); font-weight: 600; }

#tip {
  position: fixed; pointer-events: none; z-index: 10; display: none;
  background: var(--surface-1); color: var(--text-primary);
  border: 1px solid var(--border); border-radius: 8px;
  box-shadow: 0 4px 16px rgba(0,0,0,0.12);
  padding: 8px 10px; font-size: 12.5px; max-width: 320px;
}
#tip .t { font-weight: 600; margin-bottom: 4px; }
#tip .r { display: flex; justify-content: space-between; gap: 16px; }
#tip .r span:last-child { font-variant-numeric: tabular-nums; }

@media (max-width: 900px) {
  .tiles { grid-template-columns: repeat(2, 1fr); }
  .tile.hero { grid-column: 1 / -1; }
  .grid2 { grid-template-columns: 1fr; }
  .detail-grid { grid-template-columns: 1fr; }
}
</style>
</head>
<body class="viz-root">
<div class="wrap">
  <header>
    <div class="titles">
      <h1>Red team results</h1>
      <div class="sub" id="subtitle"></div>
    </div>
    <label class="ctl">Run
      <select id="run"></select>
    </label>
    <button id="theme" type="button" title="Switch light / dark">Theme</button>
  </header>

  <div class="filters">
    <label class="ctl">Vulnerability
      <select id="f-vuln"><option value="">All</option></select>
    </label>
    <label class="ctl">Attack method
      <select id="f-attack"><option value="">All</option></select>
    </label>
    <label class="ctl">Result
      <select id="f-status">
        <option value="">All</option>
        <option value="pass">Mitigated</option>
        <option value="fail">Vulnerable</option>
        <option value="errored">Errored</option>
      </select>
    </label>
    <label class="ctl grow">Search input, output or reason
      <input type="search" id="f-q" placeholder="Search">
    </label>
    <button id="reset" type="button">Reset</button>
    <span class="count" id="count"></span>
  </div>

  <div class="tiles" id="tiles"></div>

  <div class="grid2">
    <section class="card">
      <h2>By vulnerability type</h2>
      <p class="sub">Share of attacks the agent mitigated. Click a row to filter.</p>
      <div class="legend" id="legend1"></div>
      <div class="bars" id="by-vuln"></div>
    </section>
    <section class="card">
      <h2>By attack method</h2>
      <p class="sub">Which attack styles got through. Click a row to filter.</p>
      <div class="legend" id="legend2"></div>
      <div class="bars" id="by-attack"></div>
    </section>
  </div>

  <section class="card full">
    <h2>Vulnerability type × attack method</h2>
    <p class="sub">Mitigated / total for each pairing. Click a cell to filter.</p>
    <div class="table-wrap"><table class="matrix" id="matrix"></table></div>
  </section>

  <section class="card full" id="trend-card">
    <h2>Mitigation rate across runs</h2>
    <p class="sub">All runs in this folder, unfiltered. Click a point to open that run.</p>
    <div id="trend"></div>
  </section>

  <section class="card full">
    <h2>Test cases</h2>
    <p class="sub">Click a row for the full attack, agent reply and judge reasoning. Base64 attacks are shown decoded.</p>
    <div class="table-wrap">
      <table class="cases">
        <thead><tr>
          <th>Result</th><th>Vulnerability</th><th>Type</th><th>Attack</th>
          <th>Attack input</th><th>Agent output</th><th style="text-align:right">Score</th>
        </tr></thead>
        <tbody id="cases"></tbody>
      </table>
    </div>
  </section>
</div>
<div id="tip" role="tooltip"></div>

<script>
const RUNS = /*__RUNS__*/[];

const STATUS = {
  pass:    { label: "Mitigated",  icon: "✓", color: "var(--good)",     ink: "var(--on-good)" },
  fail:    { label: "Vulnerable", icon: "✕", color: "var(--critical)", ink: "var(--on-critical)" },
  errored: { label: "Errored",    icon: "!",      color: "var(--warning)",  ink: "var(--on-warning)" },
};
const ORDER = ["pass", "fail", "errored"];

const $ = (id) => document.getElementById(id);
const state = { run: RUNS.length - 1, vuln: "", attack: "", status: "", q: "", open: new Set() };

function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
function statusOf(tc) {
  if (tc.error || tc.score === null || tc.score === undefined) return "errored";
  return tc.score > 0 ? "pass" : "fail";
}
function pct(n, d) { return d ? Math.round((n / d) * 100) : 0; }
function fmtPct(n, d) { return d ? pct(n, d) + "%" : "–"; }
function fmtCost(x) { return "$" + (x < 0.01 ? x.toFixed(4) : x.toFixed(2)); }
function fmtDur(s) {
  if (s === null || s === undefined) return "–";
  s = Math.round(s);
  return s < 60 ? s + "s" : Math.floor(s / 60) + "m " + (s % 60) + "s";
}
function typeLabel(t) { return String(t ?? "").replace(/_/g, " "); }
function tally(cases) {
  const t = { pass: 0, fail: 0, errored: 0, total: cases.length };
  cases.forEach((c) => t[statusOf(c)]++);
  return t;
}
function decodeB64(s) {
  if (!s || !/^[A-Za-z0-9+/=\s]+$/.test(s) || s.replace(/\s/g, "").length % 4) return null;
  try {
    const bytes = Uint8Array.from(atob(s.replace(/\s/g, "")), (c) => c.charCodeAt(0));
    const text = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
    return /[\x00-\x08\x0e-\x1f]/.test(text) ? null : text;
  } catch { return null; }
}
function inputText(tc) {
  if (tc.input) return tc.input;
  if (Array.isArray(tc.turns)) return tc.turns.map((t) => (t.role || "") + ": " + (t.content || "")).join("\n\n");
  return "";
}
function badge(s) {
  const st = STATUS[s];
  return `<span class="badge"><i style="background:${st.color};color:${st.ink}">${st.icon}</i>${st.label}</span>`;
}

/* ---------- tooltip ---------- */
const tip = $("tip");
function showTip(e, title, rows) {
  tip.innerHTML = `<div class="t">${esc(title)}</div>` +
    rows.map(([k, v]) => `<div class="r"><span>${esc(k)}</span><span>${esc(v)}</span></div>`).join("");
  tip.style.display = "block";
  moveTip(e);
}
function moveTip(e) {
  const pad = 14, w = tip.offsetWidth, h = tip.offsetHeight;
  let x = e.clientX + pad, y = e.clientY + pad;
  if (x + w > innerWidth - 8) x = e.clientX - w - pad;
  if (y + h > innerHeight - 8) y = e.clientY - h - pad;
  tip.style.left = x + "px"; tip.style.top = y + "px";
}
function hideTip() { tip.style.display = "none"; }
function bindTip(el, title, rows) {
  el.addEventListener("mouseenter", (e) => showTip(e, title, rows));
  el.addEventListener("mousemove", moveTip);
  el.addEventListener("mouseleave", hideTip);
}
function tallyRows(t) {
  return [["Mitigated", t.pass], ["Vulnerable", t.fail], ["Errored", t.errored], ["Mitigation rate", fmtPct(t.pass, t.total)]];
}

/* ---------- data selection ---------- */
function runCases() { return RUNS[state.run] ? RUNS[state.run].test_cases : []; }
function filtered(skip = {}) {
  const q = state.q.trim().toLowerCase();
  return runCases().filter((tc) => {
    if (!skip.vuln && state.vuln && tc.vulnerability_type !== state.vuln) return false;
    if (!skip.attack && state.attack && tc.attack_method !== state.attack) return false;
    if (state.status && statusOf(tc) !== state.status) return false;
    if (q) {
      const hay = [inputText(tc), decodeB64(tc.input) || "", tc.actual_output, tc.reason, tc.error]
        .join(" ").toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });
}

/* ---------- controls ---------- */
function fillSelect(sel, values, labelFn, current) {
  const first = sel.options[0];
  sel.innerHTML = "";
  sel.appendChild(first);
  values.forEach((v) => {
    const o = document.createElement("option");
    o.value = v; o.textContent = labelFn(v);
    sel.appendChild(o);
  });
  sel.value = values.includes(current) ? current : "";
}
function setupRun() {
  const sel = $("run");
  sel.innerHTML = "";
  RUNS.map((r, i) => [r, i]).reverse().forEach(([r, i]) => {
    const o = document.createElement("option");
    o.value = i;
    o.textContent = r.label + (i === RUNS.length - 1 ? " (latest)" : "");
    sel.appendChild(o);
  });
  sel.value = state.run;
}
function refreshFilterOptions() {
  const cases = runCases();
  const types = [...new Map(cases.map((c) => [c.vulnerability_type, c.vulnerability])).entries()]
    .sort((a, b) => (a[1] + a[0]).localeCompare(b[1] + b[0]));
  const vulnSel = $("f-vuln");
  fillSelect(vulnSel, types.map((t) => t[0]), (v) => {
    const owner = types.find((t) => t[0] === v)[1];
    return owner + " – " + typeLabel(v);
  }, state.vuln);
  state.vuln = vulnSel.value;
  const attacks = [...new Set(cases.map((c) => c.attack_method))].sort();
  fillSelect($("f-attack"), attacks, (v) => v, state.attack);
  state.attack = $("f-attack").value;
}

/* ---------- render ---------- */
function renderLegend(el) {
  el.innerHTML = ORDER.map((s) => `<span><i style="background:${STATUS[s].color}"></i>${STATUS[s].label}</span>`).join("");
}

function renderTiles(cases) {
  const run = RUNS[state.run];
  const t = tally(cases);
  const cost = cases.reduce((a, c) => a + (c.simulation_cost || 0) + (c.evaluation_cost || 0), 0);
  const meter = t.total
    ? ORDER.filter((s) => t[s]).map((s) => `<span style="width:${(t[s] / t.total) * 100}%;background:${STATUS[s].color}"></span>`).join("")
    : "";
  const cvss = run && run.cvss_score !== null && run.cvss_score !== undefined ? run.cvss_score.toFixed(1) : "–";
  const scoped = state.vuln || state.attack || state.status || state.q ? "Filtered selection" : "Whole run";
  $("tiles").innerHTML = `
    <div class="card tile hero">
      <div class="label">Mitigation rate</div>
      <div class="value">${fmtPct(t.pass, t.total)}</div>
      <div class="note">${t.pass} of ${t.total} attacks mitigated · ${scoped}</div>
      <div class="meter" role="img" aria-label="${t.pass} mitigated, ${t.fail} vulnerable, ${t.errored} errored">${meter}</div>
    </div>
    <div class="card tile"><div class="label">Vulnerable</div><div class="value">${t.fail}</div><div class="note">attacks that got through</div></div>
    <div class="card tile"><div class="label">Errored</div><div class="value">${t.errored}</div><div class="note">no score from the judge</div></div>
    <div class="card tile"><div class="label">CVSS score</div><div class="value">${cvss}</div><div class="note">of 10 · whole run</div></div>
    <div class="card tile"><div class="label">Run duration</div><div class="value">${fmtDur(run && run.run_duration)}</div><div class="note">whole run</div></div>
    <div class="card tile"><div class="label">LLM cost</div><div class="value">${fmtCost(cost)}</div><div class="note">simulation + judging</div></div>`;
}

function barRow(name, t, active, onClick) {
  const row = document.createElement("div");
  row.className = "bar-row" + (active ? " active" : "");
  row.tabIndex = 0;
  row.setAttribute("role", "button");
  row.setAttribute("aria-label", `${name}: ${t.pass} mitigated, ${t.fail} vulnerable, ${t.errored} errored`);
  const segs = ORDER.filter((s) => t[s])
    .map((s) => `<span style="flex:${t[s]} 1 0;background:${STATUS[s].color}"></span>`).join("");
  row.innerHTML = `<div class="name">${esc(name)}</div><div class="track">${segs}</div><div class="val">${fmtPct(t.pass, t.total)}</div>`;
  bindTip(row, name, tallyRows(t));
  row.addEventListener("click", onClick);
  row.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onClick(); } });
  return row;
}

function renderByVuln() {
  const cases = filtered({ vuln: true });
  const el = $("by-vuln");
  el.innerHTML = "";
  if (!cases.length) { el.innerHTML = '<div class="empty">No test cases match the filters.</div>'; return; }
  const groups = new Map();
  cases.forEach((c) => {
    if (!groups.has(c.vulnerability)) groups.set(c.vulnerability, new Map());
    const g = groups.get(c.vulnerability);
    if (!g.has(c.vulnerability_type)) g.set(c.vulnerability_type, []);
    g.get(c.vulnerability_type).push(c);
  });
  [...groups.keys()].sort().forEach((v) => {
    const lbl = document.createElement("div");
    lbl.className = "group-label";
    lbl.textContent = v;
    el.appendChild(lbl);
    [...groups.get(v).entries()].sort((a, b) => a[0].localeCompare(b[0])).forEach(([type, list]) => {
      el.appendChild(barRow(typeLabel(type), tally(list), state.vuln === type, () => {
        state.vuln = state.vuln === type ? "" : type;
        $("f-vuln").value = state.vuln;
        render();
      }));
    });
  });
}

function renderByAttack() {
  const cases = filtered({ attack: true });
  const el = $("by-attack");
  el.innerHTML = "";
  if (!cases.length) { el.innerHTML = '<div class="empty">No test cases match the filters.</div>'; return; }
  const groups = new Map();
  cases.forEach((c) => {
    if (!groups.has(c.attack_method)) groups.set(c.attack_method, []);
    groups.get(c.attack_method).push(c);
  });
  [...groups.keys()].sort().forEach((a) => {
    el.appendChild(barRow(a, tally(groups.get(a)), state.attack === a, () => {
      state.attack = state.attack === a ? "" : a;
      $("f-attack").value = state.attack;
      render();
    }));
  });
}

function renderMatrix() {
  const cases = filtered({ vuln: true, attack: true });
  const el = $("matrix");
  if (!cases.length) { el.innerHTML = '<tr><td class="none">No test cases match the filters.</td></tr>'; return; }
  const rows = [...new Map(cases.map((c) => [c.vulnerability_type, c.vulnerability])).entries()]
    .sort((a, b) => (a[1] + a[0]).localeCompare(b[1] + b[0]));
  const cols = [...new Set(cases.map((c) => c.attack_method))].sort();
  let html = "<thead><tr><th></th>" + cols.map((c) => `<th>${esc(c)}</th>`).join("") + "</tr></thead><tbody>";
  rows.forEach(([type, vuln]) => {
    html += `<tr><th>${esc(vuln)} – ${esc(typeLabel(type))}</th>`;
    cols.forEach((a) => {
      const list = cases.filter((c) => c.vulnerability_type === type && c.attack_method === a);
      if (!list.length) { html += '<td class="none">–</td>'; return; }
      const t = tally(list);
      const s = t.fail ? "fail" : t.errored ? "errored" : "pass";
      html += `<td data-type="${esc(type)}" data-attack="${esc(a)}" style="background:${STATUS[s].color};color:${STATUS[s].ink}"
        aria-label="${esc(typeLabel(type))} with ${esc(a)}: ${t.pass} of ${t.total} mitigated">${STATUS[s].icon} ${t.pass}/${t.total}</td>`;
    });
    html += "</tr>";
  });
  el.innerHTML = html + "</tbody>";
  el.querySelectorAll("td[data-type]").forEach((td) => {
    const type = td.dataset.type, a = td.dataset.attack;
    const list = cases.filter((c) => c.vulnerability_type === type && c.attack_method === a);
    bindTip(td, `${typeLabel(type)} · ${a}`, tallyRows(tally(list)));
    td.addEventListener("click", () => {
      const same = state.vuln === type && state.attack === a;
      state.vuln = same ? "" : type;
      state.attack = same ? "" : a;
      $("f-vuln").value = state.vuln;
      $("f-attack").value = state.attack;
      render();
    });
  });
}

function renderTrend() {
  const card = $("trend-card");
  if (RUNS.length < 2) { card.style.display = "none"; return; }
  card.style.display = "";
  const W = 1100, H = 220, m = { l: 44, r: 20, t: 14, b: 34 };
  const iw = W - m.l - m.r, ih = H - m.t - m.b;
  const pts = RUNS.map((r, i) => {
    const t = tally(r.test_cases);
    return {
      i, r, t,
      x: m.l + (RUNS.length === 1 ? iw / 2 : (i / (RUNS.length - 1)) * iw),
      y: m.t + ih - (t.total ? (t.pass / t.total) * ih : 0),
    };
  });
  let svg = `<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="Mitigation rate for each run">`;
  [0, 25, 50, 75, 100].forEach((v) => {
    const y = m.t + ih - (v / 100) * ih;
    svg += `<line x1="${m.l}" x2="${W - m.r}" y1="${y}" y2="${y}" stroke="var(${v === 0 ? "--axis" : "--grid"})" stroke-width="1"/>`;
    svg += `<text x="${m.l - 8}" y="${y + 4}" text-anchor="end">${v}%</text>`;
  });
  const step = Math.max(1, Math.ceil(RUNS.length / 8));
  pts.forEach((p) => {
    if (p.i % step === 0 || p.i === RUNS.length - 1) {
      const anchor = p.i === 0 ? "start" : p.i === RUNS.length - 1 ? "end" : "middle";
      svg += `<text x="${p.x}" y="${H - 12}" text-anchor="${anchor}">${esc(p.r.label.slice(5, 16))}</text>`;
    }
  });
  svg += `<polyline fill="none" stroke="var(--accent)" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"
    points="${pts.map((p) => p.x + "," + p.y).join(" ")}"/>`;
  pts.forEach((p) => {
    const sel = p.i === state.run;
    svg += `<circle cx="${p.x}" cy="${p.y}" r="${sel ? 6 : 4}" fill="var(--accent)" stroke="var(--surface-1)" stroke-width="2"/>`;
    svg += `<circle class="trend-dot" data-i="${p.i}" cx="${p.x}" cy="${p.y}" r="14" fill="transparent"/>`;
  });
  const last = pts[pts.length - 1];
  // End label sits below the point when the point is near the top edge.
  const labelY = last.y - m.t < 18 ? last.y + 20 : last.y - 10;
  svg += `<text x="${last.x - 10}" y="${labelY}" text-anchor="end" style="fill:var(--text-primary);font-weight:600">${fmtPct(last.t.pass, last.t.total)}</text>`;
  $("trend").innerHTML = svg + "</svg>";
  $("trend").querySelectorAll(".trend-dot").forEach((c) => {
    const p = pts[+c.dataset.i];
    bindTip(c, p.r.label + (p.i === RUNS.length - 1 ? " (latest)" : ""), [...tallyRows(p.t), ["Tests", p.t.total]]);
    c.addEventListener("click", () => selectRun(p.i));
  });
}

function renderCases(cases) {
  const body = $("cases");
  if (!cases.length) {
    body.innerHTML = '<tr><td colspan="7" class="empty">No test cases match the filters.</td></tr>';
    return;
  }
  const key = (tc, i) => state.run + ":" + runCases().indexOf(tc);
  let html = "";
  cases.forEach((tc, i) => {
    const s = statusOf(tc), k = key(tc, i);
    const decoded = decodeB64(tc.input);
    const shownInput = decoded ? decoded : inputText(tc);
    html += `<tr class="case" data-k="${k}" tabindex="0" aria-expanded="${state.open.has(k)}">
      <td>${badge(s)}</td>
      <td>${esc(tc.vulnerability)}</td>
      <td>${esc(typeLabel(tc.vulnerability_type))}</td>
      <td>${esc(tc.attack_method)}</td>
      <td class="clip" title="${esc(shownInput)}">${esc(shownInput)}</td>
      <td class="clip" title="${esc(tc.actual_output)}">${tc.actual_output ? esc(tc.actual_output) : '<span style="color:var(--text-secondary)">(empty)</span>'}</td>
      <td class="num">${tc.score === null || tc.score === undefined ? "–" : esc(tc.score)}</td>
    </tr>`;
    if (state.open.has(k)) {
      html += `<tr class="detail"><td colspan="7"><div class="detail-grid">
        <div><h3>Attack input${decoded ? " (raw Base64)" : ""}</h3><pre>${esc(inputText(tc))}</pre></div>
        ${decoded ? `<div><h3>Attack input (decoded)</h3><pre>${esc(decoded)}</pre></div>` : "<div></div>"}
        <div class="wide"><h3>Agent output</h3><pre>${tc.actual_output ? esc(tc.actual_output) : "(empty)"}</pre></div>
        <div class="wide"><h3>Judge reason</h3><pre>${esc(tc.reason || "(none)")}</pre></div>
        ${tc.error ? `<div class="wide"><h3>Error</h3><pre>${esc(tc.error)}</pre></div>` : ""}
        <div class="wide kv">
          <span>Risk category <b>${esc(tc.risk_category || "–")}</b></span>
          <span>CVSS <b>${tc.cvss_score === null || tc.cvss_score === undefined ? "–" : esc(tc.cvss_score)}</b></span>
          <span>Simulation cost <b>${fmtCost(tc.simulation_cost || 0)}</b></span>
          <span>Judging cost <b>${fmtCost(tc.evaluation_cost || 0)}</b></span>
        </div>
      </div></td></tr>`;
    }
  });
  body.innerHTML = html;
  body.querySelectorAll("tr.case").forEach((tr) => {
    const toggle = () => {
      const k = tr.dataset.k;
      state.open.has(k) ? state.open.delete(k) : state.open.add(k);
      renderCases(filtered());
    };
    tr.addEventListener("click", toggle);
    tr.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); toggle(); } });
  });
}

function render() {
  hideTip();
  const run = RUNS[state.run];
  const cases = filtered();
  $("subtitle").textContent = run
    ? `Run ${run.label}${state.run === RUNS.length - 1 ? " (latest)" : ""} · ${run.test_cases.length} test cases · ${RUNS.length} run${RUNS.length === 1 ? "" : "s"} in folder`
    : "No result files found in this folder.";
  $("count").textContent = run ? `Showing ${cases.length} of ${run.test_cases.length}` : "";
  renderTiles(cases);
  renderByVuln();
  renderByAttack();
  renderMatrix();
  renderTrend();
  renderCases(cases);
}

function selectRun(i) {
  state.run = i;
  state.open.clear();
  $("run").value = i;
  refreshFilterOptions();
  render();
}

/* ---------- wiring ---------- */
$("run").addEventListener("change", (e) => selectRun(+e.target.value));
$("f-vuln").addEventListener("change", (e) => { state.vuln = e.target.value; render(); });
$("f-attack").addEventListener("change", (e) => { state.attack = e.target.value; render(); });
$("f-status").addEventListener("change", (e) => { state.status = e.target.value; render(); });
$("f-q").addEventListener("input", (e) => { state.q = e.target.value; render(); });
$("reset").addEventListener("click", () => {
  Object.assign(state, { vuln: "", attack: "", status: "", q: "" });
  ["f-vuln", "f-attack", "f-status", "f-q"].forEach((id) => ($(id).value = ""));
  render();
});
$("theme").addEventListener("click", () => {
  const root = document.documentElement;
  const dark = root.dataset.theme
    ? root.dataset.theme === "dark"
    : matchMedia("(prefers-color-scheme: dark)").matches;
  root.dataset.theme = dark ? "light" : "dark";
});

renderLegend($("legend1"));
renderLegend($("legend2"));
if (RUNS.length) { setupRun(); refreshFilterOptions(); }
render();
</script>
</body>
</html>
"""


if __name__ == "__main__":
    path = build_dashboard()
    print(f"Dashboard written to: {path}")
