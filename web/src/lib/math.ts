/** Math in a note, written as Typst: $…$ in a sentence, and $$…$$ on lines of its own. The server draws it. */
import type { InlineParser, MarkdownConfig } from "@lezer/markdown";
import { type EditorView, WidgetType } from "@codemirror/view";
import type { Drawn, Equation } from "../../../server/types";
import { tr } from "./lang";

/** Amounts of money stay as they are: nothing is math with a space just inside a "$", or with a number right after the last one. */
const within: InlineParser = { name: "Math", parse(cx, next, pos) {
  if (next !== 36 || /[\s$]/.test(cx.slice(pos + 1, pos + 2) || " ")) return -1;
  const text = cx.slice(pos + 1, cx.end), at = text.match(/^(?:\\.|[^$\\\n])*\$/)?.[0].length;
  if (!at || /[\s\\]/.test(text[at - 2]!) || /\d/.test(text[at] ?? "")) return -1;
  const end = pos + 1 + at;
  return cx.addElement(cx.elt("Math", pos, end, [cx.elt("MathMark", pos, pos + 1), cx.elt("MathMark", end - 1, end)]));
} };
const nodes = [{ name: "Math" }, { name: "MathMark" }];
const ALONE = /^\$\$\s*$|^\$\$.*\S.*\$\$\s*$/;
export const inlineMath: MarkdownConfig = { defineNodes: nodes, parseInline: [within] };
export const math: MarkdownConfig = { defineNodes: [...nodes, { name: "MathBlock", block: true }], parseInline: [within], parseBlock: [{
  name: "MathBlock", before: "FencedCode",
  parse(cx, line) {
    const text = line.text.slice(line.pos).trimEnd();
    if (line.next !== 36 || !ALONE.test(text)) return false;
    const from = cx.lineStart + line.pos, marks = [cx.elt("MathMark", from, from + 2)];
    let end = from + text.length;
    if (text.length > 2) { marks.push(cx.elt("MathMark", end - 2, end)); cx.nextLine(); }
    else {
      while (cx.nextLine() && (line as unknown as { depth: number }).depth >= cx.depth) {
        end = cx.lineStart + line.text.length;
        if (line.text.slice(line.pos).trim() !== "$$") continue;
        end = cx.lineStart + line.pos + 2;
        marks.push(cx.elt("MathMark", end - 2, end));
        cx.nextLine();
        break;
      }
    }
    cx.addElement(cx.elt("MathBlock", from, end, marks));
    return true;
  },
  endLeaf: (_, line) => line.next === 36 && ALONE.test(line.text.slice(line.pos)),
}] };

const known = new Map<string, Drawn>(), asked = new Map<string, Promise<Drawn>>();
let batch: { all: Equation[]; answer: Promise<Drawn[]> } | null = null;
/** What's asked for at the same time goes in one request. */
function ask(source: string, block: boolean): Drawn | Promise<Drawn> {
  const key = `${block}${source}`, old = known.get(key) ?? asked.get(key);
  if (old) return old;
  if (!batch || batch.all.length >= 100) {
    const all: Equation[] = [];
    batch = { all, answer: new Promise((r) => setTimeout(r)).then(async () => {
      if (batch?.all === all) batch = null;
      const r = await fetch("/api/math", { method: "PUT", body: JSON.stringify(all) });
      if (!r.ok) throw new Error(String(r.status));
      return r.json();
    }) };
  }
  const i = batch.all.push([source, block]) - 1;
  const made = batch.answer.then((d) => d[i]!, () => ({ error: "unknown" })).then((d) => {
    asked.delete(key);
    if (!("error" in d) || !["missing", "slow", "unknown"].includes(d.error)) known.set(key, d);
    if (known.size > 3000) known.delete(known.keys().next().value!);
    return d;
  });
  asked.set(key, made);
  return made;
}
/** Calls back at once with what has been drawn before, so nothing on the page jumps. */
function drawing(source: string, block: boolean, then: (d: Drawn) => void) { const d = ask(source, block); if (d instanceof Promise) void d.then(then); else then(d); }

const say = (error: string) => ({
  missing: tr`Install Typst to see this as math.`, slow: tr`This took too long to draw.`, package: tr`Typst packages can’t be used in notes.`, unknown: tr`The equation couldn’t be drawn.`,
}[error] ?? error);
/** Whether a selection opens what stands between these points. One that takes it in whole leaves it drawn. */
export const opens = (r: { from: number; to: number; empty: boolean }, from: number, to: number) => (r.empty ? from <= r.from && r.from <= to : (from < r.from && r.from < to) || (from < r.to && r.to < to));

const DRAWN = ".md-math, .md-equation";
let count = 0;
/** What an equation is as text, there to be selected and copied but not seen. */
function words(text: string) {
  const el = document.createElement("span");
  el.className = "md-words"; el.textContent = text; el.setAttribute("aria-hidden", "true");
  return el;
}
if (typeof document !== "undefined") {
  const around = (n: Node | null) => (n instanceof Element ? n : n?.parentElement)?.closest(DRAWN), note = (n: Node | null) => (n instanceof Element ? n : n?.parentElement)?.closest(".cm-content, .md-grid");
  const range = () => { const s = getSelection(); return s?.rangeCount && !s.isCollapsed ? s.getRangeAt(0) : null; };
  // Browsers color selected letters, but not drawings. A class on them would do, but the editor drops the selection when anything in it changes.
  const colored = document.head.appendChild(document.createElement("style"));
  document.addEventListener("selectionchange", () => {
    const r = range(), all = r ? [...document.querySelectorAll(DRAWN)].filter((el) => r.intersectsNode(el)).map((el) => `#${el.id} svg`) : [];
    const css = all.length ? `${all.join()} { background: var(--picked); }` : "";
    if (colored.textContent !== css) colored.textContent = css;
  });
  // The editor copies a note's own text. This is for what it doesn't: one equation by itself, a table, and more than one note.
  document.addEventListener("copy", (e) => {
    const r = range(), one = r && around(r.startContainer);
    if (!r || !e.clipboardData || (e.target as Element).closest?.("input, textarea")) return;
    const alone = one && one === around(r.endContainer) ? one.querySelector(".md-words")?.textContent : null, inside = note(r.startContainer);
    if (!alone && ((inside?.matches(".cm-content") && inside === note(r.endContainer)) || ![...document.querySelectorAll(DRAWN)].some((el) => r.intersectsNode(el)))) return;
    e.clipboardData.setData("text/plain", alone ?? getSelection()!.toString());
    e.preventDefault(); e.stopPropagation();
  }, true);
}

const SCALE = 1.08;      // its small letters are then as tall as those of the text
function put(el: HTMLElement, source: string, d: Exclude<Drawn, { error: string }>) {
  el.innerHTML = d.svg;
  const svg = el.querySelector("svg")!, em = (n: number) => `${(n * SCALE).toFixed(3)}em`;
  svg.style.width = em(d.width); svg.style.aspectRatio = `${d.width} / ${d.height}`; svg.style.verticalAlign = em(-d.depth);
  svg.setAttribute("role", "img"); svg.setAttribute("aria-label", source);
}

/** Math in a sentence. What can't be drawn stays as it was typed, and says why. */
export function formula(source: string, done?: () => void): HTMLElement {
  const el = document.createElement("span");
  el.className = "md-math"; el.id = `math-${++count}`; el.textContent = `$${source}$`;
  drawing(source, false, (d) => {
    if ("error" in d) { el.classList.add("md-wrong"); el.title = say(d.error); } else { put(el, source, d); el.append(words(`$${source}$`)); }
    done?.();
  });
  return el;
}
export class Formula extends WidgetType {
  constructor(readonly source: string) { super(); }
  override eq(o: Formula) { return o.source === this.source; }
  toDOM(view: EditorView) {
    const el = formula(this.source, () => view.requestMeasure());
    // Where notes are only read, a click selects it.
    if (view.state.readOnly) el.onclick = () => { if (getSelection()?.isCollapsed) { const anchor = view.posAtDOM(el); view.dispatch({ selection: { anchor, head: anchor + this.source.length + 2 } }); } };
    return el;
  }
  override ignoreEvent() { return false; }
}

/** Math on lines of its own. While it has a mistake, the last one that could be drawn stays. */
export function equation(el: HTMLElement, done: () => void) {
  const area = el.appendChild(document.createElement("div")), note = el.appendChild(document.createElement("p")), copy = el.appendChild(document.createElement("button"));
  copy.type = "button"; copy.className = "md-copy"; copy.textContent = tr`Copy`;
  copy.onclick = async () => {
    await navigator.clipboard.writeText(now!.trim());
    copy.textContent = tr`Copied`;
    setTimeout(() => { copy.textContent = tr`Copy`; }, 1500);
  };
  let now: string | null = null, any = false;
  el.classList.add("md-equation"); el.id = `math-${++count}`;
  return (source: string) => {
    now = source; copy.hidden = !source.trim();
    const tell = (text: string, wrong: boolean) => { note.textContent = text; note.hidden = !text; el.classList.toggle("md-wrong", wrong); done(); };
    if (!source.trim()) { any = false; area.replaceChildren(); tell(tr`Empty equation`, false); return; }
    drawing(source, true, (d) => {
      if (now !== source) return;
      if ("error" in d) { if (!any) area.textContent = source.trim(); tell(say(d.error), true); } else { any = true; put(area, source, d); area.append(words(`$$\n${source.trim()}\n$$`)); tell("", false); }
    });
  };
}
