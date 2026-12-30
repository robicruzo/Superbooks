/** Diagrams in a note, written as Mermaid. Each is drawn in place of its text, and under it while the cursor is in the text. */
import { ensureSyntaxTree, syntaxTree } from "@codemirror/language";
import { type EditorState, type Extension, type Range, StateEffect, StateField } from "@codemirror/state";
import { Decoration, type DecorationSet, EditorView, keymap, ViewPlugin, WidgetType } from "@codemirror/view";
import type { Mounted } from "pele/lazy";
import { place } from "./grid";
import { tr } from "./lang";

/** "code" and "end" are where the text between the fences begins and ends. */
interface Spot { id: number; from: number; to: number; code: number; end: number; source: string }
let count = 0;

function look(state: EditorState, was: Spot[], map: (pos: number, side: 1 | -1) => number = (pos) => pos): Spot[] {
  const { doc } = state, out: Spot[] = [], tree = ensureSyntaxTree(state, doc.length, 60) ?? syntaxTree(state);
  tree.iterate({ enter({ name, node }) {
    if (name !== "FencedCode") return;
    const first = doc.lineAt(node.from), last = doc.lineAt(node.to), info = node.getChild("CodeInfo"), indent = node.from - first.from;
    // One that isn't closed yet would take in the rest of the note.
    if (node.getChildren("CodeMark").length < 2 || !info || !/^mermaid\b/i.test(doc.sliceString(info.from, info.to)) || doc.sliceString(first.from, node.from).trim()) return false;
    const empty = last.number === first.number + 1, code = empty ? first.to : first.to + 1, end = empty ? first.to : last.from - 1;
    const source = doc.sliceString(code, end).split("\n").map((l) => l.slice(Math.min(indent, l.search(/\S|$/)))).join("\n");
    const id = was.find((s) => map(s.from, 1) === first.from || map(s.from, -1) === first.from)?.id;
    out.push({ id: id !== undefined && !out.some((s) => s.id === id) ? id : ++count, from: first.from, to: last.to, code, end, source });
    return false;
  } });
  return out;
}

let pele: Promise<typeof import("pele/lazy")> | undefined;
class Figure {
  dom = document.createElement("div");
  private area = this.dom.appendChild(document.createElement("div"));
  private mounted?: Mounted;
  private text = "";
  private gone = false;

  constructor(private view: EditorView, private id: number, text: string) {
    this.dom.className = "md-figure";
    let at = [0, 0];
    this.dom.onpointerdown = (e) => { at = [e.clientX, e.clientY]; };
    this.dom.onmousedown = (e) => e.preventDefault();      // the cursor stays where it was
    this.dom.onclick = (e) => {
      const el = e.target as Element, link = el.closest("a")?.getAttribute("href");
      if (link) { e.preventDefault(); if (/^#\//.test(link)) location.hash = link; else if (/^(https?|mailto):/i.test(link)) window.open(link, "_blank", "noopener"); return; }
      // Dragging a diagram that's been enlarged isn't a click on it.
      if (el.closest("button") || this.view.state.readOnly || Math.hypot(e.clientX - at[0]!, e.clientY - at[1]!) > 4) return;
      const s = figures(this.view.state).find((s) => s.id === this.id);
      if (s && !isOpen(this.view.state, s)) go(this.view, s.end);
    };
    void this.draw(text);
  }

  async draw(text: string) {
    this.text = text;
    try {
      const { detectType, load, mount } = await (pele ??= import("pele/lazy"));
      let type = null;
      try { type = detectType(text); } catch { /* It says so where the diagram would be. */ }
      await load(type);
      if (this.gone || this.text !== text) return;
      if (this.mounted) this.mounted.update(text);
      // Pictures would be fetched from other sites by only opening a note.
      else this.mounted = mount(this.area, text, { images: false, zoom: { labels: { zoomIn: tr`Zoom in`, zoomOut: tr`Zoom out`, reset: tr`Fit to the page` } }, onRender: () => this.view.requestMeasure() });
    } catch {
      pele = undefined;
      if (!this.gone && !this.mounted) this.area.textContent = tr`The diagram couldn’t be drawn. Reload the page to try again.`;
    }
    this.view.requestMeasure();
  }

  destroy() { this.gone = true; this.mounted?.destroy(); }
}

const drawings = new WeakMap<HTMLElement, Figure>();
class Shown extends WidgetType {
  constructor(readonly spot: Spot) { super(); }
  override eq(o: Shown) { return o.spot.id === this.spot.id && o.spot.source === this.spot.source; }
  override get estimatedHeight() { return 160; }
  toDOM(view: EditorView) { const f = new Figure(view, this.spot.id, this.spot.source); drawings.set(f.dom, f); return f.dom; }
  override updateDOM(dom: HTMLElement, _: EditorView, from: WidgetType) {
    const f = drawings.get(dom);
    if (!f || (from as Shown).spot.id !== this.spot.id) return false;
    void f.draw(this.spot.source);
    return true;
  }
  override destroy(dom: HTMLElement) { drawings.get(dom)?.destroy(); }
  override ignoreEvent() { return true; }
}

let pressed = false;
addEventListener("mousedown", () => { pressed = true; }, true);
addEventListener("mouseup", () => { pressed = false; }, true);
const focused = StateEffect.define<{ on: boolean; held: boolean }>(), released = StateEffect.define<null>();

/** While the mouse is down nothing opens or closes, so what's being clicked doesn't move away. */
interface Found { spots: Spot[]; on: boolean; held: boolean; open: number | undefined; shown: DecorationSet; hidden: DecorationSet }
function find(state: EditorState, spots: Spot[], was: { on: boolean; held: boolean; open?: number }): Found {
  const { head } = state.selection.main, open = was.held ? was.open : was.on && !state.readOnly ? spots.find((s) => s.from <= head && head <= s.to)?.id : undefined;
  const hidden: Range<Decoration>[] = [], under: Range<Decoration>[] = [];
  for (const s of spots) {
    const widget = new Shown(s);
    if (s.id === open) under.push(Decoration.widget({ widget, block: true, side: 1 }).range(s.to));
    else hidden.push(Decoration.replace({ widget, block: true }).range(s.from, s.to));
  }
  return { spots, on: was.on, held: was.held, open, shown: Decoration.set([...hidden, ...under], true), hidden: Decoration.set(hidden) };
}
const field = StateField.define<Found>({
  create: (state) => find(state, look(state, []), { on: false, held: false }),
  update(was, t) {
    let { on, held } = was;
    if (t.isUserEvent("select.pointer")) held = true;
    for (const e of t.effects) if (e.is(focused)) { on = e.value.on; held ||= e.value.held; } else if (e.is(released)) held = false;
    const changed = t.docChanged || syntaxTree(t.startState) !== syntaxTree(t.state);
    if (!changed && !t.selection && on === was.on && held === was.held) return was;
    const spots = changed ? look(t.state, was.spots, (pos, side) => t.changes.mapPos(pos, side)) : was.spots;
    return find(t.state, spots, { on, held, open: was.open });
  },
  provide: (f) => [EditorView.decorations.from(f, (x) => x.shown), EditorView.atomicRanges.of((v) => v.state.field(f).hidden)],
});
const figures = (state: EditorState) => state.field(field, false)?.spots ?? [];
const isOpen = (state: EditorState, s: Spot) => state.field(field).open === s.id;
/** Whether this place in the text is behind a diagram. */
export const drawn = (state: EditorState, pos: number) => figures(state).some((s) => s.from <= pos && pos <= s.to && !isOpen(state, s));

function go(view: EditorView, anchor: number) { view.focus(); view.dispatch({ selection: { anchor }, scrollIntoView: true }); return true; }
/** To the line under a diagram. One is made if there isn't any. */
function leave(view: EditorView, s: Spot) {
  view.dispatch({ changes: s.to === view.state.doc.length ? { from: s.to, insert: "\n" } : [], selection: { anchor: s.to + 1 }, scrollIntoView: true });
  return true;
}

/** Puts a small diagram where the cursor is, to be written over. */
export function newDiagram(view: EditorView, from: number, to: number) {
  const text = `\`\`\`mermaid\nflowchart LR\n    A[${tr`First`}] --> B[${tr`Second`}]\n\`\`\``;
  place(view, from, to, text, text.length - 4);
}

export function diagrams(): Extension {
  const beside = (view: EditorView, below: boolean) => {
    const { main } = view.state.selection, line = view.state.doc.lineAt(main.head);
    const s = main.empty ? figures(view.state).find((s) => !isOpen(view.state, s) && (below ? s.from === line.to + 1 : s.to + 1 === line.from)) : undefined;
    return s && { s, head: main.head, line };
  };
  const within = (view: EditorView) => { const { main } = view.state.selection; return main.empty ? figures(view.state).find((s) => s.from <= main.head && main.head <= s.to) : undefined; };
  const along = (below: boolean) => (view: EditorView) => {
    const inside = below && within(view);
    if (inside && inside.to === view.state.doc.length && view.state.selection.main.head >= view.state.doc.lineAt(inside.to).from) return leave(view, inside);
    const b = beside(view, below), here = b && view.coordsAtPos(b.head), end = b && view.coordsAtPos(below ? b.line.to : b.line.from);
    if (!b || (here && end && Math.abs(here.top - end.top) > 5)) return false;
    return go(view, below ? b.s.code : b.s.end);
  };
  const past = (below: boolean) => (view: EditorView) => { const b = beside(view, below); return !!b && b.head === (below ? b.line.to : b.line.from) && go(view, below ? b.s.code : b.s.end); };
  /** Deleting next to a diagram goes into its text, and in one with no text left it takes the diagram away. */
  const back = (view: EditorView) => {
    const inside = within(view);
    if (inside && !inside.source.trim()) { view.dispatch({ changes: { from: inside.from, to: inside.to }, selection: { anchor: inside.from }, userEvent: "delete" }); return true; }
    const b = beside(view, false);
    if (!b || b.head !== b.line.from) return false;
    if (!b.line.text && b.line.number < view.state.doc.lines) view.dispatch({ changes: { from: b.line.from, to: b.line.to + 1 }, userEvent: "delete" });
    return go(view, b.s.end);
  };
  const ahead = (view: EditorView) => !!beside(view, true)?.line.text && past(true)(view);
  return [field, EditorView.focusChangeEffect.of((_, on) => focused.of({ on, held: pressed })),
    ViewPlugin.define((view) => {
      const up = () => { if (view.state.field(field).held) view.dispatch({ effects: released.of(null) }); };
      addEventListener("mouseup", up);
      return { destroy: () => removeEventListener("mouseup", up) };
    }),
    keymap.of([
      { key: "ArrowDown", run: along(true) }, { key: "ArrowUp", run: along(false) }, { key: "ArrowRight", run: past(true) }, { key: "ArrowLeft", run: past(false) },
      { key: "Backspace", run: back }, { key: "Alt-Backspace", run: back }, { key: "Mod-Backspace", run: back }, { key: "Delete", run: ahead }, { key: "Alt-Delete", run: ahead },
      { key: "Escape", run: (view) => { const s = within(view); return !!s && leave(view, s); } },
    ]),
    EditorView.domEventHandlers({ mousedown(e, view) {
      const s = figures(view.state).at(-1), dom = view.contentDOM.lastElementChild;
      if (view.state.readOnly || e.target !== view.contentDOM || !s || s.to !== view.state.doc.length || !dom || e.clientY < dom.getBoundingClientRect().bottom) return false;
      e.preventDefault();
      view.focus();
      return leave(view, s);
    } })];
}
