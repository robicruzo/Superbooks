/** The notes page: Markdown that is formatted as it's typed. A line shows its symbols only while the cursor is on it. */
import { type Cells, inTable, tables } from "./grid";
import { CALLOUT, Called, commands, isCommand, making, type NewNote, shortcut, todo, tone } from "./commands";
import { diagrams, drawn } from "./figures";
import { Formula, formula, inlineMath, math, opens } from "./math";
import { Cite, citations, cited, citing, papersToCite } from "./citations";
import { plain } from "./quote";
import { tr } from "./lang";
import { acceptCompletion, autocompletion, selectedCompletion, startCompletion, type Completion, type CompletionContext, type CompletionResult } from "@codemirror/autocomplete";
import { defaultKeymap, history, historyKeymap, indentWithTab, insertNewline } from "@codemirror/commands";
import { deleteMarkupBackward, insertNewlineContinueMarkupCommand, markdown, markdownLanguage } from "@codemirror/lang-markdown";
import { ensureSyntaxTree, indentUnit, syntaxTree } from "@codemirror/language";
import { EditorSelection, EditorState, type Range, type StateCommand } from "@codemirror/state";
import { Decoration, type DecorationSet, EditorView, keymap, placeholder, ViewPlugin, type ViewUpdate, WidgetType } from "@codemirror/view";
import type { SyntaxNode } from "@lezer/common";
import type { Heading } from "./outline";
import type { Place } from "./tabs.svelte";
import type { MarkdownParser } from "@lezer/markdown";
import { colors } from "./code";
import type { Target } from "../../../server/types";

class Bullet extends WidgetType {
  override eq() { return true; }
  toDOM() { const el = document.createElement("span"); el.className = "md-mark"; el.textContent = "•"; return el; }
}
class Box extends WidgetType {
  constructor(readonly on: boolean) { super(); }
  override eq(o: Box) { return o.on === this.on; }
  toDOM(view: EditorView) {
    const el = document.createElement("span"), box = document.createElement("input");
    el.className = "md-mark";
    box.type = "checkbox"; box.checked = this.on; box.disabled = view.state.readOnly;
    box.setAttribute("aria-label", tr`Done`);
    box.onmousedown = (e) => e.preventDefault();      // the cursor stays where it was
    box.onclick = (e) => {
      e.preventDefault();
      const from = view.posAtDOM(el), at = view.state.sliceDoc(from, view.state.doc.lineAt(from).to).search(/\[[ xX]\]/);
      if (at >= 0) view.dispatch({ changes: { from: from + at + 1, to: from + at + 2, insert: this.on ? " " : "x" } });
    };
    el.append(box);
    return el;
  }
  override ignoreEvent() { return true; }
}
class Rule extends WidgetType {
  override eq() { return true; }
  toDOM() { const el = document.createElement("span"); el.className = "md-rule"; return el; }
}

const hide = Decoration.replace({}), bullet = Decoration.replace({ widget: new Bullet() }), rule = Decoration.replace({ widget: new Rule() });
const STYLED: Record<string, string> = { StrongEmphasis: "md-strong", Emphasis: "md-em", Strikethrough: "md-strike", InlineCode: "md-code" };
const SAFE = /^(https?:|mailto:|#\/)/i;
const follow = (href: string) => { if (href.startsWith("#/")) location.hash = href; else window.open(href, "_blank", "noopener"); };
const webAddress = (text: string) => (/^www\./i.test(text) ? `https://${text}` : text);

export function dress(view: Pick<EditorView, "state" | "hasFocus" | "visibleRanges">): DecorationSet {
  const { state } = view, { doc } = state, out: Range<Decoration>[] = [];
  const live = view.hasFocus && !state.readOnly;
  const touched = (from: number, to: number) => live && state.selection.ranges.some((r) => r.from <= to && r.to >= from);
  const lineOn = (pos: number) => { const l = doc.lineAt(pos); return touched(l.from, l.to); };
  const cut = (from: number, to: number, how = hide) => { if (to > from) out.push(how.range(from, to)); };
  const spaced = (to: number) => (/[ \t]/.test(doc.sliceString(to, to + 1)) ? to + 1 : to);
  const lines = (from: number, to: number, each: (from: number, to: number) => void) => {
    for (let pos = from; pos <= to;) { const l = doc.lineAt(pos); each(l.from, l.to); pos = l.to + 1; }
  };
  /** In a quote, its marks on the lines after the first of something that's shown as it's written. */
  const unquote = (node: SyntaxNode, but = -1) => {
    let deep = 0;
    for (let p = node.parent; p; p = p.parent) if (p.name === "Blockquote") deep++;
    if (!deep) return;
    const marks = new RegExp(`^(?:\\s*>){1,${deep}} ?`);
    lines(node.from, node.to, (at, end) => { if (at > node.from && at !== but && !touched(at, end)) cut(at, at + (marks.exec(doc.sliceString(at, end))?.[0].length ?? 0)); });
  };
  const depth = new Map<number, number>(), marked = new Set<number>();      // by the start of a line

  for (const { from, to } of view.visibleRanges) syntaxTree(state).iterate({ from, to, enter(node) {
    const { name } = node, parent = node.node.parent;
    if (name === "Image" || name === "Table") {
      if (name === "Table" && !inTable(state, node.from)) lines(node.from, node.to, (at) => out.push(Decoration.line({ class: "md-table" }).range(at)));
      if (name === "Table") unquote(node.node);
      return false;
    }
    if (name in STYLED) out.push(Decoration.mark({ class: STYLED[name]! }).range(node.from, node.to));
    const heading = name.match(/^ATXHeading(\d)$/);
    if (heading) out.push(Decoration.line({ class: `md-h md-h${heading[1]}` }).range(doc.lineAt(node.from).from));
    else if (name === "HeaderMark") {
      if (!lineOn(node.from)) node.from === parent!.from ? cut(node.from, spaced(node.to)) : cut(node.from, node.to);
    } else if (name === "EmphasisMark" || name === "StrikethroughMark" || (name === "CodeMark" && parent?.name === "InlineCode")) {
      if (!lineOn(node.from)) cut(node.from, node.to);
    } else if (name === "Escape") {
      if (!lineOn(node.from)) cut(node.from, node.from + 1);
    } else if (name === "Blockquote") {
      if (parent?.name === "Blockquote") return;
      const first = doc.lineAt(node.from), last = doc.lineAt(node.to), callout = parent?.name === "Document" ? CALLOUT.exec(first.text) : null;
      if (!callout) { lines(node.from, node.to, (at) => out.push(Decoration.line({ class: "md-quote" }).range(at))); return; }
      lines(node.from, node.to, (at) => out.push(Decoration.line({ class: `md-callout md-${tone(callout[1]!)}${at === first.from ? " md-first" : ""}${at === last.from ? " md-last" : ""}` }).range(at)));
      // Words after the name are a title of their own.
      const from = first.from + first.text.indexOf("[!"), to = first.from + callout[0].length;
      if (!lineOn(node.from)) cut(from, to, to < first.to ? hide : Decoration.replace({ widget: new Called(callout[1]!) }));
    } else if (name === "QuoteMark") {
      if (!lineOn(node.from)) cut(node.from, spaced(node.to));
    } else if (name === "ListItem") {
      let deep = 0;
      for (let p = parent; p; p = p.parent) if (p.name === "ListItem") deep++;
      lines(node.from, node.to, (at) => depth.set(at, deep));
    } else if (name === "ListMark") {
      const line = doc.lineAt(node.from), end = spaced(node.to), task = node.node.nextSibling;
      if (/\S/.test(doc.sliceString(line.from, node.from).replace(/>/g, ""))) return;      // "- - x": only the first mark is set apart
      marked.add(line.from);
      if (task?.name === "Task" && !touched(node.from, task.from + 3)) {
        cut(node.from, spaced(task.from + 3), Decoration.replace({ widget: new Box(/x/i.test(doc.sliceString(task.from + 1, task.from + 2))) }));
      } else if (parent?.parent?.name === "BulletList" && !touched(node.from, node.to)) cut(node.from, end, bullet);
      else out.push(Decoration.mark({ class: "md-mark" }).range(node.from, end));
    } else if (name === "HorizontalRule") {
      if (!lineOn(node.from)) cut(node.from, node.to, rule);
    } else if (name === "Math") {
      if (live && state.selection.ranges.some((r) => opens(r, node.from, node.to))) out.push(Decoration.mark({ class: "md-code", attributes: { spellcheck: "false" } }).range(node.from, node.to));
      else cut(node.from, node.to, Decoration.replace({ widget: new Formula(doc.sliceString(node.from + 1, node.to - 1)) }));
      return false;
    } else if (name === "Citation") {
      if (live && state.selection.ranges.some((r) => opens(r, node.from, node.to))) out.push(Decoration.mark({ class: "md-cited", attributes: { spellcheck: "false" } }).range(node.from, node.to));
      else cut(node.from, node.to, Decoration.replace({ widget: new Cite(doc.sliceString(node.from, node.to)) }));
      return false;
    } else if (name === "MathBlock") {
      if (!drawn(state, node.from)) unquote(node.node);
      if (!drawn(state, node.from)) lines(node.from, node.to, (at) => out.push(Decoration.line({ class: "md-pre", attributes: { spellcheck: "false" } }).range(at)));
      return false;
    } else if (name === "FencedCode") {
      if (drawn(state, node.from)) return false;
      const language = node.node.getChild("CodeInfo");
      if (language && node.to - node.from < 50_000) for (const code of node.node.getChildren("CodeText")) {
        for (const [a, b, kind] of colors(doc.sliceString(code.from, code.to), doc.sliceString(language.from, language.to).split(/[\s{,]/)[0]!)) out.push(Decoration.mark({ class: kind }).range(code.from + a, code.from + b));
      }
      const open = touched(node.from, node.to), last = doc.lineAt(node.to), closed = last.from > node.from && /^[\s>]*(`{3,}|~{3,})\s*$/.test(last.text);
      unquote(node.node, closed && !open ? last.from : -1);
      lines(node.from, node.to, (at, end) => {
        out.push(Decoration.line({ class: "md-pre", attributes: { spellcheck: "false" } }).range(at));
        if (!open && (at <= node.from || (closed && at === last.from))) cut(Math.max(at, node.from), end);
      });
      return false;
    } else if (name === "Link") {
      const url = node.node.getChild("URL"), marks = node.node.getChildren("LinkMark");
      if (!url || marks.length < 2) return;
      const href = doc.sliceString(url.from, url.to);
      if (SAFE.test(href)) out.push(Decoration.mark({ class: "md-link", attributes: { "data-href": href } }).range(node.from, node.to));
      if (!lineOn(node.from)) { cut(marks[0]!.from, marks[0]!.to); cut(marks[1]!.from, node.to); }
    } else if (name === "URL" && parent?.name !== "Link") {
      const href = webAddress(doc.sliceString(node.from, node.to));
      if (SAFE.test(href)) out.push(Decoration.mark({ class: "md-link", attributes: { "data-href": href } }).range(node.from, node.to));
    }
  } });

  for (const [at, deep] of depth) {
    out.push(Decoration.line({ class: marked.has(at) ? "md-item" : "md-item md-more", attributes: { style: `--deep: ${deep}` } }).range(at));
    const indent = doc.lineAt(at).text.match(/^[ \t]+/)?.[0].length ?? 0;
    cut(at, at + indent);
  }
  return Decoration.set(out, true);
}

const formatted = ViewPlugin.fromClass(class {
  decorations: DecorationSet;
  held = false;      // while the mouse is down nothing moves, so a click doesn't turn into a selection
  release: () => void;
  constructor(view: EditorView) {
    this.decorations = dress(view);
    this.release = () => { if (this.held) { this.held = false; view.dispatch({}); } };
    addEventListener("mouseup", this.release);
  }
  stale = false;
  update(u: ViewUpdate) {
    const changed = u.docChanged || u.viewportChanged || syntaxTree(u.startState) !== syntaxTree(u.state);
    this.stale ||= changed || u.selectionSet || u.focusChanged;
    if (!this.stale || (this.held && !changed)) return;
    this.decorations = dress(u.view);
    this.stale = false;
  }
  destroy() { removeEventListener("mouseup", this.release); }
}, {
  decorations: (p) => p.decorations,
  provide: (p) => EditorView.atomicRanges.of((view) => view.plugin(p)?.decorations.update({ filter: (_f, _t, d) => !!d.spec.widget || d === hide }) ?? Decoration.none),
  eventHandlers: {
    mousedown(e, view) {
      if (e.button !== 0) return false;
      const link = (e.target as HTMLElement).closest<HTMLElement>(".md-link"), href = link?.dataset.href;
      if (href) {
        // On the line being written, a plain click only moves the cursor.
        const line = view.state.doc.lineAt(view.posAtDOM(link!)), on = view.hasFocus && !view.state.readOnly && view.state.selection.ranges.some((r) => r.from <= line.to && r.to >= line.from);
        if (!on || link!.closest(".md-cite") || e.metaKey || e.ctrlKey) {
          e.preventDefault();
          follow(href);
          return true;
        }
      }
      this.held = true;
      return false;
    },
  },
});

/** Puts a mark on both sides of the selection, or takes it away. */
const wrap = (mark: string) => (view: EditorView) => {
  const { state } = view, n = mark.length;
  view.dispatch(state.changeByRange((r) => {
    const around = state.sliceDoc(r.from - n, r.from) === mark && state.sliceDoc(r.to, r.to + n) === mark;
    // One star of a pair of stars isn't italics.
    const bold = mark === "*" && around && state.sliceDoc(r.from - 2, r.from) === "**" && state.sliceDoc(r.from - 3, r.from) !== "***";
    if (around && !bold) return { changes: [{ from: r.from - n, to: r.from }, { from: r.to, to: r.to + n }], range: EditorSelection.range(r.from - n, r.to - n) };
    // At the end of what was marked, the same keys step out of it.
    if (r.empty && state.sliceDoc(r.from, r.from + n) === mark) return { range: EditorSelection.cursor(r.from + n) };
    return { changes: [{ from: r.from, insert: mark }, { from: r.to, insert: mark }], range: EditorSelection.range(r.from + n, r.to + n) };
  }), { userEvent: "input" });
  return true;
};

/** Whether this is code, math, a diagram or a link, where the lists don't open. */
function unwritten(state: EditorState, pos: number, not = /Code|^Math|^URL$|^Link$/) {
  for (let n: SyntaxNode | null = syntaxTree(state).resolveInner(pos, 1); n; n = n.parent) if (not.test(n.name)) return true;
  return false;
}

/** After "[[", what the note can link to. The link itself is written the usual Markdown way, so it works wherever Markdown does. */
const links = (from: string) => async (c: CompletionContext): Promise<CompletionResult | null> => {
  const typed = c.matchBefore(/\[\[[^[\]\n]*$/);
  if (!typed || unwritten(c.state, typed.from)) return null;
  const abort = new AbortController();
  c.addEventListener("abort", () => abort.abort());
  const found: Target[] = await fetch(`/api/targets?${new URLSearchParams({ q: typed.text.slice(2), from })}`, { signal: abort.signal }).then((r) => (r.ok ? r.json() : [])).catch(() => []);
  const names = { note: tr`Your notes`, book: tr`Books`, paper: tr`Papers`, document: tr`Documents`, chapter: tr`Chapters`, passage: tr`Passages`, highlight: tr`Your highlights` };
  return { from: typed.from, filter: false, options: found.map((t): Completion => ({
    label: t.label, detail: t.where, section: { name: names[t.kind], rank: Object.keys(names).indexOf(t.kind) },
    apply(view, _, from, to) {
      const insert = `[${t.label.replace(/[[\]\\]/g, "\\$&")}](${t.to})`;
      if (view.state.sliceDoc(to, to + 2) === "]]") to += 2;
      view.dispatch({ changes: { from, to, insert }, selection: { anchor: from + insert.length }, userEvent: "input.complete" });
    },
  })) };
};

const cites = papersToCite((c, at) => unwritten(c.state, at, /Code|^Math|^URL$/));

/** After "@", a book. Enter links to it, and Tab goes into it, for its chapters, its passages and your highlights. */
interface Mention extends Completion { into?: (view: EditorView) => void }
function mentions(from: string, cell = false) {
  let inside: { id: string; at: string } | null = null;      // the book that's been gone into
  return async (c: CompletionContext): Promise<CompletionResult | null> => {
    const line = c.state.doc.lineAt(c.pos), before = c.state.sliceDoc(line.from, c.pos);
    const within = inside ? before.lastIndexOf(inside.at) : -1, at = within >= 0 ? within : before.search(/(?<![\p{L}\p{N}_.@/`])@(?!\s)[^@[\]]{0,60}$/u);
    if (at < 0 || (within < 0 && citing(before) !== undefined)) return null;
    if (unwritten(c.state, line.from + at)) return null;
    const q = before.slice(at + (within >= 0 ? inside!.at.length : 1)), start = line.from + at;
    const abort = new AbortController();
    c.addEventListener("abort", () => abort.abort());
    const url = within >= 0 ? `/api/mention/${inside!.id}` : "/api/mention";
    const found: Target[] = await fetch(`${url}?${new URLSearchParams({ q, from })}`, { signal: abort.signal }).then((r) => (r.ok ? r.json() : [])).catch(() => []);
    const name = inside?.at.slice(1, -2) ?? "";
    const names = { highlight: tr`Your highlights`, chapter: tr`Chapters`, passage: tr`Passages`, book: tr`Books`, paper: tr`Papers`, document: tr`Documents`, note: tr`Your notes` };
    return { from: start, filter: false, options: found.map((t): Mention => ({
      label: t.label, detail: t.where, section: { name: names[t.kind], rank: Object.keys(names).indexOf(t.kind) },
      // Inside a book its name goes without saying, though the link has it.
      displayLabel: within >= 0 && t.label.endsWith(`, ${name}`) ? t.label.slice(0, -name.length - 2) : t.label,
      into: t.book === undefined ? undefined : (view) => {
        inside = { id: t.book!, at: `@${t.label}: ` };
        const to = view.state.selection.main.head;
        view.dispatch({ changes: { from: start, to, insert: inside.at }, selection: { anchor: start + inside.at.length }, userEvent: "input" });
        startCompletion(view);
      },
      apply(view, _, from, to) {
        inside = null;
        const link = (label: string) => `[${label.replace(/[[\]\\]/g, "\\$&")}](${t.to})`, { doc } = view.state;
        let insert = link(t.label);
        if (t.quote && cell) insert = `“${plain(t.quote.join(" "))}” (${link([t.where, view.state.sliceDoc(from, to).match(/^@(.*?): /)?.[1]].filter(Boolean).join(", "))})`;
        else if (t.quote) {
          // A quote stands on its own, with where it's from under it.
          const l = doc.lineAt(from), above = l.number > 1 && doc.line(l.number - 1).text.trim(), lead = doc.sliceString(l.from, from).trim();
          const book = view.state.sliceDoc(from, to).match(/^@(.*?): /)?.[1] ?? "";
          insert = `${lead ? "\n\n" : above ? "\n" : ""}${t.quote.map((p) => `> ${plain(p)}`).join("\n>\n")}\n>\n> ${link([t.where, book].filter(Boolean).join(", "))}\n\n`;
          if (!lead) from = l.from;
        }
        view.dispatch({ changes: { from, to, insert }, selection: { anchor: from + insert.length }, userEvent: "input.complete", scrollIntoView: true });
      },
    })) };
  };
}
const goInto = (view: EditorView) => { const m = selectedCompletion(view.state) as Mention | null; m?.into?.(view); return !!m?.into; };
/** The key that goes into a book, on each book in the list. It can also be clicked. */
const door = { position: 90, render(m: Mention, _: EditorState, view: EditorView) {
  if (!m.into) return null;
  const el = document.createElement("button");
  el.className = "md-into"; el.tabIndex = -1; el.textContent = tr`Look inside`;
  el.append(Object.assign(document.createElement("kbd"), { textContent: "Tab" }));
  el.onmousedown = (e) => { e.preventDefault(); e.stopPropagation(); m.into!(view); };
  return el;
} };

// In a cell only words are formatted: a dash or a number at its start isn't a list.
const inline = { remove: ["LinkReference", "IndentedCode", "FencedCode", "Blockquote", "HorizontalRule", "BulletList", "OrderedList", "ATXHeading", "HTMLBlock", "SetextHeading", "Table", "TaskList"] };
const words = (markdownLanguage.parser as MarkdownParser).configure([inline, inlineMath, citations]);
/** A cell that isn't being written in, as it reads. */
function show(text: string): Node {
  const out = document.createDocumentFragment();
  const say = (to: Node, s: string) => s.split("\n").forEach((line, i) => { if (i) to.appendChild(document.createElement("br")); if (line) to.appendChild(document.createTextNode(line)); });
  const within = (to: Node, className: string, href = "") => {
    const el = document.createElement("span");
    el.className = className;
    if (href) el.dataset.href = href;
    return to.appendChild(el);
  };
  const draw = (to: Node, node: SyntaxNode, from: number, end: number) => {
    let pos = from;
    for (let n = node.firstChild; n; n = n.nextSibling) {
      if (n.from < from || n.to > end) continue;
      say(to, text.slice(pos, n.from));
      pos = n.to;
      const url = n.name === "Link" ? n.getChild("URL") : null, marks = url ? n.getChildren("LinkMark") : [];
      if (/^(EmphasisMark|StrikethroughMark|CodeMark)$/.test(n.name)) continue;
      if (n.name === "Escape") say(to, text.slice(n.from + 1, n.to));
      else if (url && marks.length > 1) { const href = text.slice(url.from, url.to); draw(SAFE.test(href) ? within(to, "md-link", href) : to, n, marks[0]!.to, marks[1]!.from); }
      else if (n.name === "Citation") to.appendChild(cited(text.slice(n.from, n.to)));
      else if (n.name === "Math") to.appendChild(formula(text.slice(n.from + 1, n.to - 1)));
      else if (n.name === "URL") { const href = webAddress(text.slice(n.from, n.to)); say(SAFE.test(href) ? within(to, "md-link", href) : to, text.slice(n.from, n.to)); }
      else draw(n.name in STYLED ? within(to, STYLED[n.name]!) : to, n, n.from, n.to);
    }
    say(to, text.slice(pos, end));
  };
  draw(out, words.parse(text).topNode, 0, text.length);
  if (text.endsWith("\n")) out.append(document.createElement("br"));
  return out;
}

const newItem = insertNewlineContinueMarkupCommand({ nonTightLists: false });
/** Enter in a list goes on to the next item, and on an empty item ends the list. An empty first item has no list to end: it stays, and the next one begins under it. */
export const enter: StateCommand = ({ state, dispatch }) => {
  const { main } = state.selection, line = state.doc.lineAt(main.head);
  const mark = /^(?:\s*>)*\s*(?:[-*+]|(\d+)[.)])(?: \[[ xX]\])?(\s*)$/.exec(line.text);
  let item: SyntaxNode | null = mark && syntaxTree(state).resolveInner(line.from + line.text.search(/[^\s>]/), 1);
  while (item && item.name !== "ListItem") item = item.parent;
  if (!mark || !item || !main.empty || main.head !== line.to || state.selection.ranges.length > 1 || item.from < line.from || item.prevSibling || !/^(Document|Blockquote)$/.test(item.parent?.parent?.name ?? "")) return newItem({ state, dispatch });
  // A year at the start of a line isn't a list.
  if (mark[1]?.length > 3) return insertNewline({ state, dispatch });
  // The command goes on from an item that isn't empty, so it's given one that has a letter in it for the moment.
  const filled = state.update({ changes: { from: line.to, insert: mark[2] ? "x" : " x" }, selection: { anchor: line.to + (mark[2] ? 1 : 2) } });
  return newItem({ state: filled.state, dispatch: (next) => {
    const letter = filled.state.selection.main.head - 1, without = next.state.changes({ from: letter, to: letter + 1 });
    dispatch(state.update({ changes: filled.changes.compose(next.changes).compose(without), selection: next.newSelection.map(without), scrollIntoView: true, userEvent: "input" }));
  } });
};

const completion = { icons: false, addToOptions: [door, shortcut], optionClass: isCommand, maxRenderedOptions: 40 };
const attributes = (label: string) => EditorView.contentAttributes.of({ "aria-label": label, spellcheck: "true", autocorrect: "on", autocapitalize: "sentences" });
const marking = [{ key: "Mod-b", run: wrap("**") }, { key: "Mod-i", run: wrap("*") }];
const choosing = [{ key: "Tab", run: goInto }, { key: "Tab", run: acceptCompletion }];
const cells = (from: string): Cells => ({ show, follow, edit: (parent, text, label, keys, changed) => new EditorView({ parent, state: EditorState.create({ doc: text, extensions: [
  markdown({ base: markdownLanguage, completeHTMLTags: false, addKeymap: false, extensions: [inline, inlineMath, citations] }), EditorView.lineWrapping, formatted, attributes(label),
  autocompletion({ override: [links(from), cites, mentions(from, true)], ...completion }),
  keymap.of([...marking, ...choosing]), keys, keymap.of(defaultKeymap), EditorView.updateListener.of(changed),
] }) }) });

// Without these, a line under a dash would turn into a heading, and an indented one into code.
export const writing = () => markdown({ base: markdownLanguage, completeHTMLTags: false, addKeymap: false, extensions: [{ remove: ["SetextHeading", "IndentedCode", "HTMLBlock"] }, math, citations] });

/** The note's headings, apart from those in quotes and lists. None is said if the note couldn't be read in time. */
export function headings(state: EditorState): Heading[] | null {
  const tree = ensureSyntaxTree(state, state.doc.length, 50), found: Heading[] = [];
  if (!tree) return null;
  const words = (n: SyntaxNode): string => {
    let text = "", pos = n.from;
    for (let c = n.firstChild; c; c = c.nextSibling) {
      text += state.sliceDoc(pos, c.from);
      if (c.name === "Escape") text += state.sliceDoc(c.from + 1, c.to);
      else if (!/Mark$|^LinkTitle$/.test(c.name) && !(c.name === "URL" && /^(Link|Image)$/.test(n.name))) text += words(c);
      pos = c.to;
    }
    return text + state.sliceDoc(pos, n.to);
  };
  for (let n = tree.topNode.firstChild; n; n = n.nextSibling) {
    const level = /^ATXHeading(\d)$/.exec(n.name)?.[1], name = level && words(n).replace(/\s+/g, " ").trim();
    if (name) found.push({ level: +level!, name, from: n.from });
  }
  return found;
}
/** How far down the window a place in the note is, and the way to it. The cursor stays where it was. */
export const topOf = (view: EditorView, pos: number) => view.documentTop + view.lineBlockAt(Math.min(pos, view.state.doc.length)).top;
export const goTo = (view: EditorView, pos: number) => view.dispatch({ effects: EditorView.scrollIntoView(pos, { y: "start", yMargin: 64 }) });

/** Where the reader is in a note, when this much of the screen is covered at the top. */
export function placeOf(view: EditorView, covered: number): Omit<Place, "on"> {
  const { anchor, head } = view.state.selection.main;
  if (scrollY < 60) return { anchor, head };
  const { from, top } = view.lineBlockAtHeight(covered + 8 - view.documentTop);
  return { anchor, head, line: from, y: Math.round(view.coordsAtPos(from, 1)?.top ?? top + view.documentTop) };
}
/** Back to a place in a note, which may have been shortened since. */
export function returnTo(view: EditorView, { anchor, head, on, line, y }: Place) {
  const within = (pos: number) => Math.min(pos, view.state.doc.length);
  view.dispatch({ selection: { anchor: within(anchor), head: within(head) }, effects: line === undefined ? [] : EditorView.scrollIntoView(within(line), { y: "start", yMargin: y }) });
  if (on) view.focus();
}

export function edit(parent: HTMLElement, text: string, label: string, hint = "", changed?: (text: string) => void, from = "", make?: NewNote): EditorView {
  return new EditorView({ parent, state: EditorState.create({ doc: text, extensions: [
    writing(), indentUnit.of("    "), EditorView.lineWrapping, formatted, attributes(label), tables(cells(from)), diagrams(),
    changed ? [
      history(), todo, making, placeholder(hint), autocompletion({ override: [links(from), cites, mentions(from), commands(unwritten, make)], ...completion }),
      keymap.of([...marking, { key: "Enter", run: enter }, { key: "Backspace", run: deleteMarkupBackward }, ...choosing, indentWithTab, ...historyKeymap, ...defaultKeymap]),
      EditorView.updateListener.of((u) => { if (u.docChanged) changed(u.state.doc.toString()); }),
    ] : [EditorState.readOnly.of(true), EditorView.editable.of(false)],
  ] }) });
}
