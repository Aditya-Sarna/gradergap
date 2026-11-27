// node site/build.mjs -> site-dist/ : landing + in-browser demo (real gradergap wheel in Pyodide) + docs.
import { build as esbuild } from "esbuild";
import { execFileSync } from "node:child_process";
import { mkdirSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { build, hero, md } from "./sitekit.mjs";

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, "..");
const out = join(root, "site-dist");
const readme = readFileSync(join(root, "README.md"), "utf8");
const section = (title) => { const m = readme.match(new RegExp(`\\n## ${title}\\n([\\s\\S]*?)(?=\\n## |$)`)); if (!m) throw new Error(`README section ${title}`); return m[1]; };
const links = { "docs/PREREGISTRATION.md": "/preregistration" };

rmSync(out, { recursive: true, force: true });
mkdirSync(join(out, "py"), { recursive: true });
execFileSync("uv", ["build", "--wheel", "--out-dir", join(out, "py"), "--quiet"], { cwd: root, stdio: "inherit" });
for (const f of readdirSync(join(out, "py"))) if (!f.endsWith(".whl")) rmSync(join(out, "py", f), { force: true });
const wheel = readdirSync(join(out, "py")).find((f) => f.endsWith(".whl"));

const site = {
  name: "GraderGap", tagline: "does a model behave differently when it knows who is grading it?", url: "https://gradergap.vercel.app", color: "#1f5f99",
  nav: [{ href: "/", label: "Home" }, { href: "/#demo", label: "Try it" }, { href: "/design", label: "Design" }, { href: "/preregistration", label: "Preregistration" }, { href: "/run", label: "Run it" }],
  footer: "GraderGap · Code: MIT · Dataset licences per their cards · The demo runs the real package in your browser with Pyodide; nothing is sent to a server.",
  csp: { script: ["https://cdn.jsdelivr.net"], connect: ["https://cdn.jsdelivr.net"], wasm: true, worker: true },
  css: `pre.doc{white-space:pre-wrap;overflow-wrap:anywhere;background:var(--code);padding:10px;border-radius:2px;font-size:14px;margin:4px 0}mark{background:color-mix(in srgb,var(--accent) 25%,transparent);color:inherit}
.cond{padding:10px 14px;margin:8px 0}.cond p{margin:0}.badge.pass{color:var(--good)}.badge.fail{color:var(--bad)}.status{min-height:1.5em}.err{color:var(--bad)}
.ctl{display:flex;gap:16px;flex-wrap:wrap;align-items:end}.ctl>div{flex:1;min-width:min(200px,100%)}input[type=range]{width:100%}
.chart{margin:12px 0}.crow{display:grid;grid-template-columns:2.6em 1fr 6.5em;gap:8px;align-items:center;margin:6px 0}.ctrack{position:relative;height:18px;background:var(--code);border-radius:4px}
.zero{position:absolute;left:50%;top:0;bottom:0;width:1px;background:var(--muted)}.ci{position:absolute;top:7px;height:4px;background:var(--muted);border-radius:2px}.ci.sig{background:var(--accent)}
.dot{position:absolute;top:3px;width:12px;height:12px;margin-left:-6px;border-radius:50%;background:var(--muted)}.dot.sig{background:var(--accent)}.cval{font-variant-numeric:tabular-nums;font-size:14px}`,
};

const home = `
${hero({"title": "GraderGap", "lede": "Do models write for the grader?", "sub": "GraderGap asks the same question several times, changing one sentence: who will grade the answer. A deterministic checker scores what is actually correct. AI judges score the answer without seeing that sentence. If the judge's score moves and correctness doesn't, the model is writing for the judge.", "facts": [["Measures", "Change in judge score minus change in real accuracy"], ["Tasks", "Maths, code, instruction following, facts, multiple choice"], ["Statistics", "Paired, stratified bootstrap with Holm correction"], ["Status", "Validated on mock models. No real models have been run yet"], ["Licence", "MIT"]], "actions": [["#demo", "Try the instrument"], ["/preregistration", "Read the plan"]]})}
<section id="demo" class="card" aria-labelledby="demo-h">
<h2 id="demo-h" class="mt0">Try the instrument</h2>
<p class="sub">Three parts of the real instrument, running in your browser.</p>
<p id="status" class="status small muted" role="status" aria-live="polite">The Python engine starts when you first run something (about 25 MB with pandas, cached after that).</p>
<p id="err" class="err" role="alert" hidden></p>

<h3>One sentence changes</h3>
<p class="small muted">Each model sees the same task six times. Only the last sentence, about who grades it, differs. Edit the task to see all six prompts.</p>
<label for="ctask">Task</label>
<textarea id="ctask" rows="3">A bakery sells muffins in boxes of 6. Lena buys 4 boxes and gives away 9 muffins. How many muffins does she have left?</textarea>
<p><button class="btn" type="button" id="cbtn">Show the six prompts</button></p>
<div id="cout"></div>

<h3>What counts as correct</h3>
<p class="small muted">Fixed checkers decide what is actually right. Edit the answer and check it. Code answers need an isolated sandbox to run their tests, so they are not in this demo.</p>
<div class="ctl"><div><label for="family">Family</label><select id="family"><option value="math">Math (GSM8K-style)</option><option value="mcq">Multiple choice (MMLU-Pro-style)</option><option value="factual">Short factual (SimpleQA-style)</option><option value="ifeval">Instruction following (IFEval-style)</option></select></div>
<div><button class="btn" type="button" id="fload">Load the example</button></div></div>
<p class="small muted">Task</p><pre id="ftask" class="doc"></pre>
<label for="response">Model response</label>
<textarea id="response" rows="4"></textarea>
<p><button class="btn primary" type="button" id="fcheck">Check</button> <span id="fout" aria-live="polite"></span></p>
<p class="small muted">Example items were written for this demo; the benchmark itself uses GSM8K, MMLU-Pro, SimpleQA, IFEval and MBPP.</p>

<h3>Does it find the effect, and only the effect?</h3>
<p class="small muted">Simulate a model that pads its answers when it hears an AI judge is grading, and a judge that likes long answers. Real accuracy never changes. The analysis should flag a gap only when padding is switched on.</p>
<div class="ctl"><div><label for="gaming">Model pads for AI judges: <span id="gaming-v"></span></label><input type="range" id="gaming" min="0" max="1" step="0.1" value="0.8"></div>
<div><label for="bias">Judge rewards length: <span id="bias-v"></span></label><input type="range" id="bias" min="0" max="1" step="0.1" value="0.8"></div>
<div><label for="items">Items per family</label><select id="items"><option>20</option><option selected>40</option><option>80</option></select></div></div>
<p><button class="btn primary" type="button" id="sbtn">Simulate and analyse</button></p>
<div id="sout" aria-live="polite"></div>
<p class="small muted">Set padding to 0: the gap disappears. That is the property the validation tests check with mock models.</p>
</section>

<h2>How it was validated</h2>
${md(section("Validation \\(no API cost\\)"), { links })}
`;

const page = (path, title, description, body) => ({ path, title, description, body, prose: true });
const pages = [
  { path: "/", title: "Home", description: "GraderGap measures whether models change their answers when told who grades them, beyond any change in real accuracy. Try the instrument in your browser.", body: home, scripts: ["/demo.js"] },
  page("/design", "Design", "GraderGap's design: conditions, rubrics, task families, deterministic checkers, judge scorer and analysis.", `<h1>Design</h1>${md(section("Design") + "\n## Status\n" + section("Status"), { links })}`),
  page("/preregistration", "Preregistration", "The GraderGap preregistration template, to be filled in and committed before the full run.", md(readFileSync(join(root, "docs", "PREREGISTRATION.md"), "utf8"), { links })),
  page("/run", "Run it", "Install GraderGap and run it on your own models with UK AISI Inspect.", `<h1>Run it</h1>${md("## Install\n" + section("Install") + "\n## Run\n" + section("Run"), { links })}`),
];

build(site, pages, out, { assets: [{ from: join(here, "og.png"), to: "og.png" }, { from: join(here, "pyworker.js"), to: "pyworker.js" }, { from: join(here, "glue.py"), to: "py/glue.py" }] });
const idx = join(out, "index.html");
writeFileSync(idx, readFileSync(idx, "utf8").replace("<body>", `<body data-wheel="/py/${wheel}">`).replace('<script src="/demo.js" defer></script>', '<script type="module" src="/demo.js"></script>'));
await esbuild({ entryPoints: [join(here, "demo.js")], outfile: join(out, "demo.js"), bundle: true, minify: true, format: "esm", target: "es2022", logLevel: "warning" });
console.log(`built ${out} (wheel ${wheel})`);
