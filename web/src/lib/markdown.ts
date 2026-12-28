/** The notes page: Markdown that is formatted as it's typed. A line shows its symbols only while the cursor is on it. */
import { tr } from "./lang";
import { acceptCompletion, autocompletion, type Completion, type CompletionContext, type CompletionResult } from "@codemirror/autocomplete";
import { defaultKeymap, history, historyKeymap, indentWithTab } from "@codemirror/commands";
import { deleteMarkupBackward, insertNewlineContinueMarkupCommand, markdown, markdownLanguage } from "@codemirror/lang-markdown";
import { indentUnit, syntaxTree } from "@codemirror/language";
import { EditorSelection, EditorState, type Range } from "@codemirror/state";
import { Decoration, type DecorationSet, EditorView, keymap, placeholder, ViewPlugin, type ViewUpdate, WidgetType } from "@codemirror/view";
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

function dress(view: EditorView): DecorationSet {
  const { state } = view, { doc } = state, out: Range<Decoration>[] = [];
  const live = view.hasFocus && !state.readOnly;
  const touched = (from: number, to: number) => live && state.selection.ranges.some((r) => r.from <= to && r.to >= from);
  const lineOn = (pos: number) => { const l = doc.lineAt(pos); return touched(l.from, l.to); };
  const cut = (from: number, to: number, how = hide) => { if (to > from) out.push(how.range(from, to)); };
  const spaced = (to: number) => (/[ \t]/.test(doc.sliceString(to, to + 1)) ? to + 1 : to);
  const lines = (from: number, to: number, each: (from: number, to: number) => void) => {
    for (let pos = from; pos <= to;) { const l = doc.lineAt(pos); each(l.from, l.to); pos = l.to + 1; }
  };
  const depth = new Map<number, number>(), marked = new Set<number>();      // by the start of a line

  for (const { from, to } of view.visibleRanges) syntaxTree(state).iterate({ from, to, enter(node) {
    const { name } = node, parent = node.node.parent;
    if (name === "Image" || name === "Table") {
      if (name === "Table") lines(node.from, node.to, (at) => out.push(Decoration.line({ class: "md-table" }).range(at)));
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
      if (parent?.name !== "Blockquote") lines(node.from, node.to, (at) => out.push(Decoration.line({ class: "md-quote" }).range(at)));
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
    } else if (name === "FencedCode") {
      const code = node.node.getChild("CodeText"), language = node.node.getChild("CodeInfo");
      if (code && language && code.to - code.from < 50_000) {
        for (const [a, b, kind] of colors(doc.sliceString(code.from, code.to), doc.sliceString(language.from, language.to).split(/[\s{,]/)[0]!)) out.push(Decoration.mark({ class: kind }).range(code.from + a, code.from + b));
      }
      const open = touched(node.from, node.to), last = doc.lineAt(node.to);
      lines(node.from, node.to, (at, end) => {
        out.push(Decoration.line({ class: "md-pre" }).range(at));
        if (!open && (at <= node.from || (at === last.from && /^\s*(`{3,}|~{3,})\s*$/.test(last.text)))) cut(Math.max(at, node.from), end);
      });
      return false;
    } else if (name === "Link") {
      const url = node.node.getChild("URL"), marks = node.node.getChildren("LinkMark");
      if (!url || marks.length < 2) return;
      const href = doc.sliceString(url.from, url.to);
      if (SAFE.test(href)) out.push(Decoration.mark({ class: "md-link", attributes: { "data-href": href } }).range(node.from, node.to));
      if (!lineOn(node.from)) { cut(marks[0]!.from, marks[0]!.to); cut(marks[1]!.from, node.to); }
    } else if (name === "URL" && parent?.name !== "Link") {
      const text = doc.sliceString(node.from, node.to), href = /^www\./i.test(text) ? `https://${text}` : text;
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
        if (!on || e.metaKey || e.ctrlKey) {
          e.preventDefault();
          if (href.startsWith("#/")) location.hash = href; else window.open(href, "_blank", "noopener");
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

/** After "[[", what the note can link to. The link itself is written the usual Markdown way, so it works wherever Markdown does. */
const targets = (from: string) => async (c: CompletionContext): Promise<CompletionResult | null> => {
  const typed = c.matchBefore(/\[\[[^[\]\n]*$/);
  if (!typed) return null;
  const abort = new AbortController();
  c.addEventListener("abort", () => abort.abort());
  const found: Target[] = await fetch(`/api/targets?${new URLSearchParams({ q: typed.text.slice(2), from })}`, { signal: abort.signal }).then((r) => (r.ok ? r.json() : [])).catch(() => []);
  const names = { note: tr`Your notes`, book: tr`Books`, chapter: tr`Chapters`, passage: tr`Passages` };
  return { from: typed.from, filter: false, options: found.map((t): Completion => ({
    label: t.label, detail: t.where, section: { name: names[t.kind], rank: Object.keys(names).indexOf(t.kind) },
    apply(view, _, from, to) {
      const insert = `[${t.label.replace(/[[\]\\]/g, "\\$&")}](${t.to})`;
      if (view.state.sliceDoc(to, to + 2) === "]]") to += 2;
      view.dispatch({ changes: { from, to, insert }, selection: { anchor: from + insert.length }, userEvent: "input.complete" });
    },
  })) };
};

export function edit(parent: HTMLElement, text: string, label: string, hint = "", changed?: (text: string) => void, from = ""): EditorView {
  return new EditorView({ parent, state: EditorState.create({ doc: text, extensions: [
    // Without these, a line under a dash would turn into a heading, and an indented one into code.
    markdown({ base: markdownLanguage, completeHTMLTags: false, addKeymap: false, extensions: [{ remove: ["SetextHeading", "IndentedCode", "HTMLBlock"] }] }),
    indentUnit.of("    "), EditorView.lineWrapping, formatted,
    EditorView.contentAttributes.of({ "aria-label": label, spellcheck: "true", autocorrect: "on", autocapitalize: "sentences" }),
    changed ? [
      history(), placeholder(hint), autocompletion({ override: [targets(from)], icons: false, maxRenderedOptions: 40 }),
      keymap.of([{ key: "Mod-b", run: wrap("**") }, { key: "Mod-i", run: wrap("*") }, { key: "Enter", run: insertNewlineContinueMarkupCommand({ nonTightLists: false }) }, { key: "Backspace", run: deleteMarkupBackward }, { key: "Tab", run: acceptCompletion }, indentWithTab, ...historyKeymap, ...defaultKeymap]),
      EditorView.updateListener.of((u) => { if (u.docChanged) changed(u.state.doc.toString()); }),
    ] : [EditorState.readOnly.of(true), EditorView.editable.of(false)],
  ] }) });
}
