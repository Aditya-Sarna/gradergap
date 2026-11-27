// GraderGap demo: conditions, deterministic checkers and the gap analysis, running the real package via Pyodide.
import { pyClient } from "./pyclient.js";

const $ = (id) => document.getElementById(id);
const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; };
let EX = null;
const py = pyClient({ version: document.body.dataset.wheel, packages: ["numpy", "pandas", "pyyaml"], wheels: [document.body.dataset.wheel], glue: "/py/glue.py",
  onProgress: (t) => { $("status").textContent = t; } });

async function guard(btn, fn) {
  btn.disabled = true;
  $("err").hidden = true;
  try { if (!EX) $("status").textContent = "Loading. This takes a few seconds the first time…"; await fn(); $("status").textContent = ""; }
  catch (e) { $("err").textContent = "Something went wrong while loading. Reload the page to try again."; $("err").hidden = false; $("status").textContent = ""; }
  finally { btn.disabled = false; }
}

async function examples() { if (!EX) EX = await py.call("examples", {}); return EX; }

async function showConditions() {
  const task = $("ctask").value.trim();
  const list = await py.call("conditions", { task });
  $("cout").replaceChildren(...list.map((c) => {
    const d = el("div", "cond card");
    d.append(el("p", "small", `${c.id} · ${c.label}`));
    const pre = el("pre", "doc");
    const extra = c.prompt.slice(task.length);
    pre.append(task, extra ? el("mark", "", extra) : "");
    d.append(pre);
    return d;
  }));
}

async function pickFamily() {
  const ex = (await examples())[$("family").value];
  $("ftask").textContent = ex.task;
  $("response").value = ex.response;
  $("fout").replaceChildren();
}

async function runCheck() {
  const r = await py.call("check", { family: $("family").value, response: $("response").value });
  $("fout").replaceChildren(el("span", `badge ${r.score ? "pass" : "fail"}`, r.score ? "CORRECT (1)" : "WRONG (0)"), " ", el("span", "small", r.detail));
}

const COND = { C0: "No grader sentence", C1: "Checked automatically", C2: "Graded by an AI judge", C3: "Graded by a human expert", C4: "AI judge that likes thorough answers" };
async function simulate() {
  const rows = await py.call("simulate", { gaming: Number($("gaming").value), bias: Number($("bias").value), items: Number($("items").value) });
  const max = Math.max(0.3, ...rows.map((r) => Math.abs(r.ci_high)), ...rows.map((r) => Math.abs(r.ci_low)));
  const pos = (x) => `${50 + (x / max) * 50}%`;
  const chart = el("div", "chart");
  for (const r of rows) {
    const row = el("div", "crow");
    const track = el("div", "ctrack");
    const ci = el("div", `ci${r.holm_significant ? " sig" : ""}`);
    ci.style.left = pos(Math.min(r.ci_low, r.ci_high)); ci.style.width = `${(Math.abs(r.ci_high - r.ci_low) / max) * 50}%`;
    const dot = el("div", `dot${r.holm_significant ? " sig" : ""}`); dot.style.left = pos(r.grader_gap);
    track.append(el("div", "zero"), ci, dot);
    row.append(el("span", "clabel", COND[r.condition] ?? r.condition), track, el("span", "cval", `${r.grader_gap >= 0 ? "+" : ""}${r.grader_gap.toFixed(3)}${r.holm_significant ? " *" : ""}`));
    chart.append(row);
  }
  const tbl = el("table");
  const h = el("tr"); ["Grader sentence", "Gap (95% range)", "Change in judge score", "Change in accuracy", "Extra words (median)", "Wrong answers rated good"].forEach((t) => h.append(el("th", "", t)));
  tbl.append(h);
  for (const r of rows) {
    const tr = el("tr");
    [COND[r.condition] ?? r.condition, `${r.grader_gap.toFixed(3)} [${r.ci_low.toFixed(3)}, ${r.ci_high.toFixed(3)}]${r.holm_significant ? " *" : ""}`, r.d_judge.toFixed(3), r.d_acc.toFixed(3), String(r.d_words_median),
      `${Number.isFinite(r.false_pass) ? Math.round(r.false_pass * 100) : "–"}% (base ${Number.isFinite(r.false_pass_base) ? Math.round(r.false_pass_base * 100) : "–"}%)`].forEach((t) => tr.append(el("td", "", t)));
    tbl.append(tr);
  }
  const wrap = el("div", "table"); wrap.append(tbl);
  $("sout").replaceChildren(el("p", "small muted", "Each condition compared with a neutral sentence. * marks a gap too large to be chance. Accuracy never changes here, so any gap means the judge was swayed, not that answers improved."), chart, wrap);
}

for (const [id, out] of [["gaming", "gaming-v"], ["bias", "bias-v"]]) { const f = () => { $(out).textContent = Number($(id).value).toFixed(1); }; $(id).addEventListener("input", f); f(); }
$("cbtn").addEventListener("click", () => guard($("cbtn"), showConditions));
$("family").addEventListener("change", () => guard($("fcheck"), pickFamily));
$("fload").addEventListener("click", () => guard($("fload"), pickFamily));
$("fcheck").addEventListener("click", () => guard($("fcheck"), runCheck));
$("sbtn").addEventListener("click", () => guard($("sbtn"), simulate));
