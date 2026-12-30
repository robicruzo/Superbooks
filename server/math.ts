/** Equations, drawn by the Typst that's installed on this computer. */
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import type { Drawn, Equation } from "./types";

const KEEP = 2000, AT_ONCE = 8, SIZE = 10;
/** The depth is found by standing the equation beside something very tall, and written down as the width of the first shape. */
const page = (source: string, block: boolean) => `#set page(width: auto, height: auto, margin: 0pt, fill: none)
#set text(size: ${SIZE}pt, top-edge: "bounds", bottom-edge: "bounds")
#show math.equation: set text(font: ("New Computer Modern Math", "Kefa III", "Kefa", "Noto Sans Ethiopic"))
#let eq = math.equation(block: ${block}, eval("${source.replace(/["\\]/g, "\\$&")}", mode: "math"))
#context {
  let depth = measure(box(height: 1000pt) + box(eq)).height - 1000pt
  place(rect(width: depth, height: 1pt, fill: rgb("#010203")))
  eq
}`;

/** Each letter where it's used, so that no drawing leans on another one on the page. Black turns into the color of the text. */
export function tidy(svg: string): Exclude<Drawn, { error: string }> | null {
  const [, width, height] = svg.match(/viewBox="0 0 ([\d.]+) ([\d.]+)"/) ?? [], mark = svg.match(/<path fill="#010203"[^>]* d="M 0 0v -?[\d.]+(?:h (-?[\d.]+))?[^>]*>/);
  if (!width || !height || !mark) return null;
  const letters = new Map([...svg.matchAll(/<symbol id="([^"]+)"[^>]*>(.*?)<\/symbol>/gs)].map((m) => [m[1]!, m[2]!]));
  const body = svg.replace(mark[0], "").replace(/<symbol .*?<\/symbol>/gs, "")
    .replace(/<use xlink:href="#([^"]+)" x="([^"]*)" y="([^"]*)"([^>]*?)\/>/g, (_, id: string, x: string, y: string, rest: string) => `<g transform="translate(${x} ${y})"${rest}>${letters.get(id) ?? ""}</g>`)
    .replace(/<(?!\/?(?:svg|g|path|rect|defs|image|clipPath|mask|pattern|linearGradient|radialGradient|stop)\b)[^>]*>/g, "")
    .replace(/(fill|stroke)="#000000"/g, '$1="currentColor"').replace(/<svg [^>]*>/, `<svg viewBox="0 0 ${width} ${height}" xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">`);
  return { svg: body, width: +width / SIZE, height: +height / SIZE, depth: +(mark[1] ?? 0) / SIZE };
}

let empty: string | undefined;
const NOWHERE = "http://127.0.0.1:9";
async function draw(source: string, block: boolean): Promise<Drawn> {
  const typst = Bun.which("typst");
  if (!typst) return { error: "missing" };
  // It can read only an empty folder, and packages have nowhere to come from: opening a note never contacts another site.
  empty ??= mkdtempSync(join(tmpdir(), "superbooks-math-"));
  // Finding every font on the computer takes longer than the drawing, so it's only for letters that Typst's own fonts lack.
  const fonts = /(?![\p{Script=Latin}\p{Script=Greek}])\p{L}/u.test(source.normalize("NFKC")) ? [] : ["--ignore-system-fonts"];
  const p = Bun.spawn([typst, "compile", ...fonts, "--root", empty, "--package-path", empty, "--package-cache-path", empty, "--diagnostic-format", "short", "--format", "svg", "-", "-"], {
    stdin: new Blob([page(source, block)]), stdout: "pipe", stderr: "pipe", timeout: 4000, killSignal: "SIGKILL",
    env: { ...process.env, HTTPS_PROXY: NOWHERE, HTTP_PROXY: NOWHERE, ALL_PROXY: NOWHERE, https_proxy: NOWHERE, http_proxy: NOWHERE, all_proxy: NOWHERE, NO_PROXY: "", no_proxy: "" },
  });
  const [svg, said, code] = await Promise.all([new Response(p.stdout).text(), new Response(p.stderr).text(), p.exited]);
  if (p.signalCode) return { error: "slow" };
  const error = said.match(/error: (.*)/)?.[1];
  if (error?.startsWith("failed to download package")) return { error: "package" };
  return (code === 0 && tidy(svg)) || { error: error ?? "unknown" };
}

const kept = new Map<string, Promise<Drawn>>(), waiting: (() => void)[] = [];
let busy = 0;
async function inTurn(source: string, block: boolean) {
  if (busy >= AT_ONCE) await new Promise<void>((go) => waiting.push(go)); else busy++;
  try { return await draw(source, block); }
  finally { const next = waiting.shift(); if (next) next(); else busy--; }
}
/** Draws an equation once. What went wrong for another reason than its text is tried again the next time. */
export function equation([source, block]: Equation): Promise<Drawn> {
  const key = `${block}${source}`, old = kept.get(key), made = old ?? inTurn(source, block);
  kept.delete(key); kept.set(key, made);
  if (!old) {
    if (kept.size > KEEP) kept.delete(kept.keys().next().value!);
    made.then((d) => { if ("error" in d && ["missing", "slow", "unknown"].includes(d.error)) kept.delete(key); }, () => kept.delete(key));
  }
  return made;
}
