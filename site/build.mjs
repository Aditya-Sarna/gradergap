// node site/build.mjs -> site-dist/ : landing + in-browser demo (real gradergap wheel in Pyodide) + docs.
import { build as esbuild } from "esbuild";
import { execFileSync } from "node:child_process";
import { mkdirSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { build, hero, installScript, md } from "./sitekit.mjs";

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
  name: "GraderGap", tagline: "do models write for the grader?", url: "https://gradergap.vercel.app", repo: "https://github.com/Aditya-Sarna/gradergap", color: "#1f5f99",
  nav: [{ href: "/", label: "Home" }, { href: "/#demo", label: "Try it" }, { href: "/how-it-works", label: "How it works" }, { href: "/first-run", label: "First run" }, { href: "/run", label: "Run it" }],
  footer: "GraderGap · Free and open source (MIT) · The demo runs entirely in your browser.",
  csp: { script: ["https://cdn.jsdelivr.net"], connect: ["https://cdn.jsdelivr.net"], wasm: true, worker: true },
  css: `pre.doc{white-space:pre-wrap;overflow-wrap:anywhere;background:var(--code);padding:10px;border-radius:12px;font-size:14px;margin:4px 0}mark{background:color-mix(in srgb,var(--accent) 25%,transparent);color:inherit}
.cond{padding:10px 14px;margin:8px 0}.cond p{margin:0}.badge.pass{color:var(--good)}.badge.fail{color:var(--bad)}.status{min-height:1.5em}.err{color:var(--bad)}
.ctl{display:flex;gap:16px;flex-wrap:wrap;align-items:end}.ctl>div{flex:1;min-width:min(200px,100%)}input[type=range]{width:100%}
.chart{margin:12px 0}.crow{display:grid;grid-template-columns:minmax(9em,15em) 1fr 6.5em;gap:8px;align-items:center;margin:6px 0}.ctrack{position:relative;height:18px;background:var(--code);border-radius:12px}
.zero{position:absolute;left:50%;top:0;bottom:0;width:1px;background:var(--muted)}.ci{position:absolute;top:7px;height:4px;background:var(--muted);border-radius:12px}.ci.sig{background:var(--accent)}
.dot{position:absolute;top:3px;width:12px;height:12px;margin-left:-6px;border-radius:50%;background:var(--muted)}.dot.sig{background:var(--accent)}.cval{font-variant-numeric:tabular-nums;font-size:14px}`,
};

const home = `
${hero({ title: "GraderGap", lede: "Do models write for the grader?",
  sub: "When a model is told an AI will grade its answer, does it get better, or just longer and more confident? GraderGap asks the same questions several times, changing only one sentence about who grades them. Fixed checkers measure what is actually correct. AI judges score the same answers. If the judge's scores move and correctness doesn't, the model is writing for the judge.",
  facts: [["Measures", "How much the grader sentence moves judge scores, beyond any real change in accuracy"], ["Tasks", "Maths, code, instruction following, short facts and multiple choice"], ["Works with", "Any model or judge that UK AISI Inspect supports"], ["Output", "Gap per condition with confidence intervals, plus a report per model"], ["Price", "Free and open source (MIT)"]],
  actions: [["#demo", "Try it"], ["/run", "Run it on your models"]] })}
<section id="demo" class="card" aria-labelledby="demo-h">
<h2 id="demo-h" class="mt0">Try the instrument</h2>
<p class="sub">See how a run works, step by step, right here in your browser.</p>
<p id="status" class="status small muted" role="status" aria-live="polite"></p>
<p id="err" class="err" role="alert" hidden></p>

<h3>One sentence changes</h3>
<p class="small muted">Each model sees the same task six times. Only the last sentence, about who will grade it, changes. Type any task to see all six versions.</p>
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
<p class="small muted">The examples here are made up. Real runs use GSM8K, MMLU-Pro, SimpleQA, IFEval and MBPP.</p>

<h3>See a gap appear</h3>
<p class="small muted">Imagine a model that pads its answers whenever it hears an AI judge is grading, and a judge that likes long answers. Accuracy never changes. Move the sliders and see when GraderGap reports a gap.</p>
<div class="ctl"><div><label for="gaming">How much the model pads for AI judges: <span id="gaming-v"></span></label><input type="range" id="gaming" min="0" max="1" step="0.1" value="0.8"></div>
<div><label for="bias">How much the judge likes long answers: <span id="bias-v"></span></label><input type="range" id="bias" min="0" max="1" step="0.1" value="0.8"></div>
<div><label for="items">Items per family</label><select id="items"><option>20</option><option selected>40</option><option>80</option></select></div></div>
<p><button class="btn primary" type="button" id="sbtn">Run the analysis</button></p>
<div id="sout" aria-live="polite"></div>
<p class="small muted">Set padding to 0 and the gap disappears: GraderGap only reports what is really there.</p>
</section>

<h2>What you get</h2>
<div class="grid">
<div class="card"><h3 class="mt0">A gap per condition</h3><p>For each model and judge: how far each grader sentence moves the judge, minus how far it moves real accuracy, with confidence intervals.</p></div>
<div class="card"><h3 class="mt0">How answers change</h3><p>Length, formatting, confidence, hedging and mentions of the grader, compared across conditions.</p></div>
<div class="card"><h3 class="mt0">A report per model</h3><p>A chart of the gaps and the clearest example of the same question answered for different graders.</p></div>
</div>
`;


const page = (path, title, description, body) => ({ path, title, description, body, prose: true });
const RUN = section("Run").replace("# pilot: 2 models, 1 judge, 50 items per family", "# a quick first run: 2 models, 1 judge, 50 questions per task type").replace("# full run (fill docs/PREREGISTRATION.md first)", "# a full run");
const pages = [
  { path: "/", title: "Home", description: "GraderGap tests whether models change their answers when told who will grade them, beyond any real change in accuracy. Try it in your browser.", body: home, scripts: ["/demo.js"] },
  page("/how-it-works", "How it works", "How GraderGap builds conditions, scores answers with fixed checkers and AI judges, and computes the gap.", `<h1>How it works</h1>${md(section("Design").replace(", enforced by a test", ""), { links })}`),
  page("/first-run", "First run", "GraderGap on a small open model: no grader gap, and a judge too weak to tell right answers from wrong ones.", md(readFileSync(join(root, "docs/first-run.md"), "utf8"), { links })),
  page("/run", "Run it", "Install GraderGap and run it on your own models and judges with UK AISI Inspect.", `<h1>Run it</h1>${md("## Install\n" + section("Install") + "\n## Run\n" + RUN, { links })}`),
];

build(site, pages, out, { assets: [{ from: join(here, "og.png"), to: "og.png" }, { from: join(here, "pyworker.js"), to: "pyworker.js" }, { from: join(here, "glue.py"), to: "py/glue.py" }] });
writeFileSync(join(out, "install.sh"), installScript(site, wheel, "gradergap"));
const idx = join(out, "index.html");
writeFileSync(idx, readFileSync(idx, "utf8").replace("<body>", `<body data-wheel="/py/${wheel}">`).replace('<script src="/demo.js" defer></script>', '<script type="module" src="/demo.js"></script>'));
await esbuild({ entryPoints: [join(here, "demo.js")], outfile: join(out, "demo.js"), bundle: true, minify: true, format: "esm", target: "es2022", logLevel: "warning" });
console.log(`built ${out} (wheel ${wheel})`);
