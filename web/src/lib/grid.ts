/** Tables in a note. Each is shown in place of its Markdown, and the cell being written in is a small editor of its own. */
import { redo, undo } from "@codemirror/commands";
import { ensureSyntaxTree, syntaxTree } from "@codemirror/language";
import { Annotation, EditorSelection, EditorState, type Extension, Facet, StateField, Transaction, type TransactionSpec } from "@codemirror/state";
import { Decoration, type DecorationSet, EditorView, keymap, type ViewUpdate, WidgetType } from "@codemirror/view";
import { addColumn, addRow, blankTable, cellAt, clear, copyColumn, copyRow, dropColumn, dropRow, encode, moveColumn, moveRow, readTable, type Table, writeTable } from "../../../server/table";
import { tr } from "./lang";

/** What a cell needs from the notes page: its text as it reads, and an editor for it. */
export interface Cells {
  show(text: string): Node;
  edit(parent: HTMLElement, text: string, label: string, keys: Extension, changed: (u: ViewUpdate) => void): EditorView;
  follow(href: string): void;
}

/** "end" takes in the empty line that has to follow a table, so that nothing is typed into it by mistake. */
interface Spot { id: number; from: number; to: number; end: number; source: string }
let count = 0;
const howCells = Facet.define<Cells, Cells>({ combine: (all) => all[0]! });
const fromNote = Annotation.define<boolean>();

function look(state: EditorState, was: Spot[], map: (pos: number, side: 1 | -1) => number = (pos) => pos): Spot[] {
  const { doc } = state, tree = ensureSyntaxTree(state, doc.length, 60) ?? syntaxTree(state), left = new Set(was);
  /** A table keeps its number while the text around it changes, and its cells stay on the page. */
  const same = (from: number) => { const s = [...left].find((s) => map(s.from, 1) === from) ?? [...left].find((s) => map(s.from, -1) === from); if (s) left.delete(s); return s?.id; };
  return tree.topNode.getChildren("Table").flatMap((node) => {
    const first = doc.lineAt(node.from), last = doc.lineAt(node.to);
    if (doc.sliceString(first.from, node.from).trim()) return [];
    const next = last.number + 1 < doc.lines ? doc.line(last.number + 1) : null;
    return [{ id: same(first.from) ?? ++count, from: first.from, to: last.to, end: next && !next.text.trim() ? next.to : last.to, source: doc.sliceString(first.from, last.to) }];
  });
}

const grids = new WeakMap<HTMLElement, Grid>();
class Shown extends WidgetType {
  constructor(readonly spot: Spot) { super(); }
  override eq(o: Shown) { return o.spot.id === this.spot.id && o.spot.source === this.spot.source; }
  override get estimatedHeight() { return (this.spot.source.split("\n").length - 1) * 42 + 30; }
  toDOM(view: EditorView) { const g = new Grid(view, this.spot, view.state.facet(howCells)); grids.set(g.dom, g); return g.dom; }
  override updateDOM(dom: HTMLElement, _: EditorView, from: WidgetType) {
    const g = grids.get(dom);
    if (!g || (from as Shown).spot.id !== this.spot.id) return false;
    g.update(this.spot.source);
    return true;
  }
  override destroy(dom: HTMLElement) { grids.get(dom)?.destroy(); }
  override ignoreEvent() { return true; }
}

interface Found { spots: Spot[]; shown: DecorationSet }
const show = (spots: Spot[]): Found => ({ spots, shown: Decoration.set(spots.map((s) => Decoration.replace({ widget: new Shown(s), block: true }).range(s.from, s.end))) });
const field = StateField.define<Found>({
  create: (state) => show(look(state, [])),
  update: (was, t) => (t.docChanged || syntaxTree(t.startState) !== syntaxTree(t.state) ? show(look(t.state, was.spots, (pos, side) => t.changes.mapPos(pos, side))) : was),
  provide: (f) => [EditorView.decorations.from(f, (x) => x.shown), EditorView.atomicRanges.of((v) => v.state.field(f).shown)],
});
const spots = (state: EditorState) => state.field(field, false)?.spots ?? [];
/** Whether this place in the text is inside a table that's shown as one. */
export const inTable = (state: EditorState, pos: number) => spots(state).some((s) => s.from <= pos && pos <= s.to);

type At = [row: number, column: number];
type Edge = "start" | "end" | { x: number; top: boolean };

class Grid {
  dom = document.createElement("div");
  private scroller = document.createElement("div");
  private table = document.createElement("table");
  private rowGrip?: HTMLButtonElement; private columnGrip?: HTMLButtonElement;
  private data: Table;
  private open: { at: At; editor: EditorView } | null = null;
  private own = false;      // while what's typed in a cell goes into the note
  private hover: At | null = null;
  private menu: (() => void) | null = null;

  constructor(private view: EditorView, private spot: Pick<Spot, "id" | "source">, private cells: Cells) {
    this.data = readTable(spot.source);
    this.dom.className = "md-grid"; this.dom.contentEditable = "false";
    this.scroller.className = "md-scroll";
    this.scroller.append(this.table); this.dom.append(this.scroller);
    this.build();
    this.dom.onmousedown = (e) => this.press(e);
    if (view.state.readOnly) return;
    const button = (name: string, label: string, run: (b: HTMLButtonElement) => void) => {
      const b = document.createElement("button");
      b.type = "button"; b.className = name; b.title = label; b.setAttribute("aria-label", label);
      b.onmousedown = (e) => { e.preventDefault(); e.stopPropagation(); };
      b.onclick = () => run(b);
      this.dom.append(b);
      return b;
    };
    button("md-plus md-plus-column", tr`Add a column`, () => this.put(addColumn(this.data, this.data.rules.length)));
    button("md-plus md-plus-row", tr`Add a row`, () => this.put(addRow(this.data, this.data.cells.length)));
    this.rowGrip = button("md-grip md-grip-row", tr`Change this row`, (b) => this.rowMenu(b));
    this.columnGrip = button("md-grip md-grip-column", tr`Change this column`, (b) => this.columnMenu(b));
    for (const g of [this.rowGrip, this.columnGrip]) { g.hidden = true; g.setAttribute("aria-haspopup", "menu"); }
    this.dom.onpointermove = (e) => { const at = this.at(e.target); if (at && !this.menu) { this.hover = at; this.grips(); } };
    this.dom.onpointerleave = () => { if (!this.menu) { this.hover = null; this.grips(); } };
    this.scroller.onscroll = () => this.grips();
  }

  is(id: number) { return this.spot.id === id; }
  private at(target: EventTarget | null): At | null {
    const td = (target as Element | null)?.closest?.<HTMLTableCellElement>("th, td");
    return td && this.table.contains(td) ? [(td.parentElement as HTMLTableRowElement).rowIndex, td.cellIndex] : null;
  }
  private td([r, c]: At) { return this.table.rows[r]!.cells[c]!; }

  private build() {
    this.close();
    const head = document.createElement("thead"), body = document.createElement("tbody");
    this.data.cells.forEach((row, r) => {
      const line = document.createElement("tr");
      row.forEach((text, c) => {
        const td = document.createElement(r ? "td" : "th"), rule = this.data.rules[c]!;
        if (!r) td.setAttribute("scope", "col");
        if (rule.endsWith(":")) td.style.textAlign = rule.startsWith(":") ? "center" : "end";
        td.append(this.cells.show(text));
        line.append(td);
      });
      (r ? body : head).append(line);
    });
    this.table.replaceChildren(head, body);
  }

  /** The note changed: here, by undoing, or somewhere else. */
  update(source: string) {
    const old = this.data, now = readTable(source);
    this.spot = { id: this.spot.id, source }; this.data = now;
    if (old.cells.length !== now.cells.length || String(old.rules) !== String(now.rules)) { this.build(); this.hover = null; }
    else now.cells.forEach((row, r) => row.forEach((text, c) => {
      const open = this.open?.at[0] === r && this.open.at[1] === c ? this.open.editor : null;
      if (!open) { if (text !== old.cells[r]![c]) this.td([r, c]).replaceChildren(this.cells.show(text)); }
      else if (!this.own && open.state.doc.toString().trim() !== text) open.dispatch({ ...difference(open.state.doc.toString(), text), annotations: fromNote.of(true) });
    }));
    this.view.requestMeasure({ read: () => this.grips() });
  }

  private place() { return spots(this.view.state).find((s) => s.id === this.spot.id); }

  /** Writes the table anew, or takes it away, and goes to a cell. */
  private put(table: Table | null, to?: At) {
    const s = this.place();
    if (!s) return;
    if (!table) {
      this.view.dispatch({ changes: { from: s.from, to: s.end }, selection: { anchor: s.from }, userEvent: "delete" });
      this.view.focus();
      return;
    }
    const at = to ?? this.open?.at;
    this.view.dispatch({ changes: { from: s.from, to: s.to, insert: writeTable(table) }, userEvent: "input" });
    if (at) this.focus(at);
  }

  /** What's typed in a cell goes into the note at once, as the smallest change there is, so it can be undone like other typing. */
  private typed(u: ViewUpdate) {
    if (!u.docChanged || u.transactions.some((t) => t.annotation(fromNote))) return;
    const s = this.place(), { at } = this.open!, text = u.state.doc.toString(), where = s && cellAt(s.source, ...at);
    if (!s) return;
    const userEvent = u.transactions.map((t) => t.annotation(Transaction.userEvent)).find(Boolean) ?? "input";
    this.own = true;
    try {
      if (where) {
        const { changes } = difference(s.source.slice(...where), ` ${encode(text)} `), by = s.from + where[0];
        this.view.dispatch({ changes: { from: by + changes.from, to: by + changes.to, insert: changes.insert }, userEvent });
      } else {
        const cells = this.data.cells.map((row, r) => row.map((c, i) => (r === at[0] && i === at[1] ? text : c)));
        this.view.dispatch({ changes: { from: s.from, to: s.to, insert: writeTable({ ...this.data, cells }) }, userEvent });
      }
    } finally { this.own = false; }
  }

  private press(e: MouseEvent) {
    if (e.button !== 0) return;
    const at = this.at(e.target), link = (e.target as Element).closest<HTMLElement>(".md-link")?.dataset.href;
    if (this.open?.editor.dom.contains(e.target as Node)) return;
    if (link) { e.preventDefault(); this.cells.follow(link); return; }
    if (!at || this.view.state.readOnly) return;
    e.preventDefault();
    if (this.open?.at[0] !== at[0] || this.open.at[1] !== at[1]) this.focus(at);
    // The editor that's now under the mouse takes the press, so dragging from here selects.
    this.open?.editor.contentDOM.dispatchEvent(new MouseEvent("mousedown", { bubbles: true, cancelable: true, clientX: e.clientX, clientY: e.clientY, detail: e.detail, button: 0, buttons: 1, shiftKey: e.shiftKey }));
  }

  focus(to: At, edge: Edge = "end") {
    const s = this.place();
    if (!s) return;
    const at: At = [Math.min(to[0], this.data.cells.length - 1), Math.min(to[1], this.data.rules.length - 1)];
    if (this.open?.at[0] !== at[0] || this.open.at[1] !== at[1]) {
      this.close();
      // The note's own cursor waits at the table.
      if (this.view.state.selection.main.head !== s.from || !this.view.state.selection.main.empty) this.view.dispatch({ selection: { anchor: s.from } });
      const td = this.td(at);
      td.replaceChildren();
      const editor = this.cells.edit(td, this.data.cells[at[0]]![at[1]]!, tr`Row ${at[0] + 1}, column ${at[1] + 1}`, this.keys(), (u) => this.typed(u));
      this.open = { at, editor };
      editor.contentDOM.addEventListener("blur", () => setTimeout(() => { if (this.open?.editor === editor && document.activeElement !== editor.contentDOM) this.close(); }));
    }
    const { editor } = this.open!, { length } = editor.state.doc;
    editor.contentDOM.focus({ preventScroll: true });
    this.td(at).scrollIntoView({ block: "nearest", inline: "nearest" });
    const box = editor.contentDOM.getBoundingClientRect();
    const anchor = edge === "start" ? 0 : edge === "end" ? length : editor.posAtCoords({ x: edge.x, y: edge.top ? box.top + 4 : box.bottom - 4 }, false);
    editor.dispatch({ selection: { anchor } });
    this.grips();
  }

  private close() {
    if (!this.open) return;
    const { at, editor } = this.open;
    this.open = null;
    editor.destroy();
    this.table.rows[at[0]]?.cells[at[1]]?.replaceChildren(this.cells.show(this.data.cells[at[0]]?.[at[1]] ?? ""));
    this.grips();
  }

  /** Out of the table, to the line above it or below it. One is made if there isn't any. */
  private leave(down: boolean) {
    const s = this.place();
    if (!s) return;
    const { length } = this.view.state.doc, more = down ? s.end >= length : !s.from;
    const spec: TransactionSpec = !more ? { selection: { anchor: down ? s.end + 1 : s.from - 1 } }
      : down ? { changes: { from: s.end, insert: "\n\n" }, selection: { anchor: s.end + 2 } } : { changes: { from: 0, insert: "\n" }, selection: { anchor: 0 } };
    this.view.focus();
    this.view.dispatch({ ...spec, scrollIntoView: true });
  }

  private keys(): Extension {
    const last = () => [this.data.cells.length - 1, this.data.rules.length - 1] as const;
    const go = (r: number, c: number, edge?: Edge) => {
      if (r < 0 || r > last()[0]) this.leave(r > 0); else this.focus([r, c], edge);
      return true;
    };
    const side = (by: 1 | -1, edge?: Edge, grow = false) => () => {
      const [r, c] = this.open!.at, n = r * (last()[1] + 1) + c + by, to: At = [Math.floor(n / (last()[1] + 1)), (n + last()[1] + 1) % (last()[1] + 1)];
      if (grow && to[0] > last()[0]) { this.put(addRow(this.data, to[0]), [to[0], 0]); return true; }
      return go(to[0], to[1], edge);
    };
    const along = (by: 1 | -1) => (v: EditorView) => {
      const { main } = v.state.selection, from = v.coordsAtPos(main.head), end = v.coordsAtPos(by > 0 ? v.state.doc.length : 0);
      if (!main.empty || (from && end && Math.abs(from.top - end.top) > 5)) return false;
      const [r, c] = this.open!.at;
      return go(r + by, c, from ? { x: from.left, top: by > 0 } : "end");
    };
    const past = (by: 1 | -1) => (v: EditorView) => {
      const { main } = v.state.selection;
      return main.empty && main.head === (by > 0 ? v.state.doc.length : 0) && side(by, by > 0 ? "start" : "end")();
    };
    const history = (run: typeof undo) => () => {
      const at = this.open!.at;
      run(this.view);
      if (this.dom.isConnected) this.focus(at); else this.view.focus();
      return true;
    };
    return keymap.of([
      { key: "Tab", run: side(1, "end", true), shift: () => { const [r, c] = this.open!.at; return r + c ? side(-1)() : true; } },
      { key: "Enter", run: () => go(this.open!.at[0] + 1, this.open!.at[1]), shift: (v) => { v.dispatch(v.state.replaceSelection("\n"), { userEvent: "input", scrollIntoView: true }); return true; } },
      { key: "ArrowDown", run: along(1) }, { key: "ArrowUp", run: along(-1) }, { key: "ArrowRight", run: past(1) }, { key: "ArrowLeft", run: past(-1) },
      { key: "Mod-z", run: history(undo), preventDefault: true }, { key: "Mod-Shift-z", run: history(redo), preventDefault: true }, { key: "Mod-y", run: history(redo), preventDefault: true },
    ]);
  }

  /** The handles stand at the edge of the row and column that's pointed at, or else written in. */
  private grips() {
    const at = this.hover ?? this.open?.at, row = this.rowGrip, column = this.columnGrip;
    if (!row || !column) return;
    row.hidden = column.hidden = !at || !this.table.rows[at[0]]?.cells[at[1]];
    if (row.hidden) return;
    const td = this.td(at!).getBoundingClientRect(), box = this.dom.getBoundingClientRect(), seen = this.scroller.getBoundingClientRect();
    row.style.top = `${td.top - box.top + td.height / 2}px`;
    const middle = td.left + td.width / 2;
    column.style.left = `${middle - box.left}px`;
    column.hidden = middle < seen.left || middle > seen.right;
  }

  private rowMenu(by: HTMLElement) {
    const [r, c] = this.hover ?? this.open!.at, t = this.data, n = t.cells.length;
    this.ask(by, [r, c], [
      [tr`Insert above`, () => this.put(addRow(t, r), [r, c])], [tr`Insert below`, () => this.put(addRow(t, r + 1), [r + 1, c])],
      r > 0 && [tr`Move up`, () => this.put(moveRow(t, r, r - 1), [r - 1, c])], r < n - 1 && [tr`Move down`, () => this.put(moveRow(t, r, r + 1), [r + 1, c])],
      [tr`Duplicate`, () => this.put(copyRow(t, r), [r + 1, c])], [tr`Clear`, () => this.put(clear(t, r, null), [r, c])], null,
      [tr`Delete row`, () => this.put(dropRow(t, r), [r, c])], [tr`Delete table`, () => this.put(null)],
    ]);
  }
  private columnMenu(by: HTMLElement) {
    const [r, c] = this.hover ?? this.open!.at, t = this.data, n = t.rules.length;
    this.ask(by, [r, c], [
      [tr`Insert left`, () => this.put(addColumn(t, c), [r, c])], [tr`Insert right`, () => this.put(addColumn(t, c + 1), [r, c + 1])],
      c > 0 && [tr`Move left`, () => this.put(moveColumn(t, c, c - 1), [r, c - 1])], c < n - 1 && [tr`Move right`, () => this.put(moveColumn(t, c, c + 1), [r, c + 1])],
      [tr`Duplicate`, () => this.put(copyColumn(t, c), [r, c + 1])], [tr`Clear`, () => this.put(clear(t, null, c), [r, c])], null,
      [tr`Delete column`, () => this.put(dropColumn(t, c), [r, c])], [tr`Delete table`, () => this.put(null)],
    ]);
  }

  private ask(by: HTMLElement, at: At, choices: (readonly [string, () => void] | false | null)[]) {
    this.menu?.();
    const el = document.createElement("div"), r = by.getBoundingClientRect(), stop = new AbortController(), { signal } = stop;
    const done = () => { stop.abort(); el.remove(); this.menu = null; this.hover = null; this.grips(); };
    this.menu = done;
    el.className = "menu-pop"; el.setAttribute("role", "menu");
    for (const choice of choices) {
      if (choice === false) continue;
      if (!choice) { el.append(document.createElement("hr")); continue; }
      const b = document.createElement("button");
      b.type = "button"; b.setAttribute("role", "menuitem"); b.textContent = choice[0];
      b.onclick = () => { done(); choice[1](); };
      el.append(b);
    }
    document.body.append(el);
    el.style.left = `${Math.max(8, Math.min(r.right + 4, innerWidth - el.offsetWidth - 8))}px`;
    el.style.top = `${Math.max(8, Math.min(r.bottom + 4, innerHeight - el.offsetHeight - 8))}px`;
    const all = [...el.querySelectorAll("button")];
    all[0]!.focus({ preventScroll: true });
    el.addEventListener("keydown", (e) => {
      e.stopPropagation();
      if (e.key === "Escape" || e.key === "Tab") { e.preventDefault(); done(); this.focus(at); return; }
      const i = all.indexOf(document.activeElement as HTMLButtonElement), to = e.key === "ArrowDown" ? i + 1 : e.key === "ArrowUp" ? i - 1 + all.length : -1;
      if (to >= 0) { e.preventDefault(); all[to % all.length]!.focus(); }
    });
    addEventListener("pointerdown", (e) => { if (!el.contains(e.target as Node)) done(); }, { capture: true, signal });
    addEventListener("scroll", (e) => { if (!el.contains(e.target as Node)) done(); }, { capture: true, signal });
    addEventListener("resize", done, { signal });
  }

  destroy() { this.menu?.(); const editor = this.open?.editor; this.open = null; editor?.destroy(); }
}

/** The one change that turns a text into another, with the cursor after it. */
function difference(a: string, b: string) {
  let from = 0, end = 0;
  while (from < a.length && from < b.length && a[from] === b[from]) from++;
  while (end < a.length - from && end < b.length - from && a[a.length - 1 - end] === b[b.length - 1 - end]) end++;
  const insert = b.slice(from, b.length - end);
  return { changes: { from, to: a.length - end, insert }, selection: { anchor: from + insert.length } };
}

function cellNear(t: Table, source: string, pos: number): At {
  for (let r = 0; r < t.cells.length; r++) for (let c = 0; c < t.rules.length; c++) if ((cellAt(source, r, c)?.[1] ?? -1) >= pos) return [r, c];
  return [t.cells.length - 1, t.rules.length - 1];
}

function enter(view: EditorView, s: Spot, at: (t: Table) => At, edge: Edge): boolean {
  const dom = [...view.contentDOM.querySelectorAll<HTMLElement>(".md-grid")].find((d) => grids.get(d)?.is(s.id));
  if (!dom) return false;
  grids.get(dom)!.focus(at(readTable(s.source)), edge);
  return true;
}

/** Puts a table or a diagram where the cursor is, in place of what's between these points, on lines of its own. Gives back where it begins. */
export function place(view: EditorView, from: number, to: number, text: string, cursor = 0): number {
  const { doc } = view.state, line = doc.lineAt(from), rest = doc.sliceString(line.from, from) + doc.sliceString(to, line.to);
  const alone = /^[\s>]*([-*+]|\d+[.)])?\s*$/.test(rest), above = alone ? line.number > 1 && doc.line(line.number - 1).text.trim() : rest;
  const next = line.number < doc.lines ? doc.line(line.number + 1) : null;
  const before = (alone ? "" : "\n") + (above ? "\n" : ""), after = !next ? "\n\n" : next.text.trim() || next.number === doc.lines ? "\n" : "";
  const kept = alone ? "" : rest.trimEnd(), at = line.from + kept.length + before.length;
  view.dispatch({ changes: { from: line.from, to: line.to, insert: kept + before + text + after }, selection: { anchor: at + cursor }, userEvent: "input.complete", scrollIntoView: true });
  return at;
}

/** Puts in an empty table, and goes into its first cell. */
export function newTable(view: EditorView, from: number, to: number) {
  const at = place(view, from, to, writeTable(blankTable(3, 2))), s = spots(view.state).find((s) => s.from === at);
  if (s) enter(view, s, () => [0, 0], "start");
}

export function tables(cells: Cells): Extension {
  const beside = (view: EditorView, below: boolean) => {
    const { main } = view.state.selection, line = view.state.doc.lineAt(main.head);
    const s = main.empty ? spots(view.state).find((s) => (below ? s.from === line.to + 1 : s.end + 1 === line.from)) : undefined;
    return s && { s, head: main.head, line };
  };
  const along = (below: boolean) => (view: EditorView) => {
    const b = beside(view, below), here = b && view.coordsAtPos(b.head), end = b && view.coordsAtPos(below ? b.line.to : b.line.from);
    if (!b || (here && end && Math.abs(here.top - end.top) > 5)) return false;
    return enter(view, b.s, (t) => [below ? 0 : t.cells.length - 1, 0], here ? { x: here.left, top: below } : "end");
  };
  const past = (below: boolean) => (view: EditorView) => {
    const b = beside(view, below);
    return !!b && b.head === (below ? b.line.to : b.line.from) && enter(view, b.s, (t) => (below ? [0, 0] : [t.cells.length - 1, t.rules.length - 1]), below ? "start" : "end");
  };
  /** Deleting next to a table goes into it, rather than taking it apart. */
  const back = (view: EditorView) => {
    const b = beside(view, false);
    if (!b || b.head !== b.line.from) return false;
    if (!b.line.text && b.line.number < view.state.doc.lines) view.dispatch({ changes: { from: b.line.from, to: b.line.to + 1 }, userEvent: "delete" });
    return enter(view, b.s, (t) => [t.cells.length - 1, t.rules.length - 1], "end");
  };
  const ahead = (view: EditorView) => !!beside(view, true)?.line.text && past(true)(view);
  return [howCells.of(cells), field, keymap.of([
    { key: "ArrowDown", run: along(true) }, { key: "ArrowUp", run: along(false) }, { key: "ArrowRight", run: past(true) }, { key: "ArrowLeft", run: past(false) },
    { key: "Backspace", run: back }, { key: "Alt-Backspace", run: back }, { key: "Mod-Backspace", run: back }, { key: "Delete", run: ahead }, { key: "Alt-Delete", run: ahead },
  ]),
  // A line right under a table would be one of its rows, so what's typed on the last line gets an empty one before it.
  EditorState.transactionFilter.of((t) => {
    if (!t.docChanged || !t.isUserEvent("input")) return t;
    const { doc } = t.startState, s = spots(t.startState).at(-1);
    if (!s || s.end !== s.to || s.to === doc.length || doc.lineAt(s.to + 1).text.trim()) return t;
    const at = t.changes.mapPos(s.to + 1, -1);
    return at <= t.newDoc.length && t.newDoc.lineAt(at).from === at && t.newDoc.lineAt(at).text.trim() ? [t, { changes: { from: at, insert: "\n" }, sequential: true }] : t;
  }),
  // Coming back by keyboard or undoing can leave the cursor in the text behind a table, so it goes into the cell there.
  EditorView.updateListener.of(({ view, selectionSet, focusChanged }) => {
    if (selectionSet || focusChanged) setTimeout(() => {
      const { main } = view.state.selection, s = main.empty && view.hasFocus && !view.state.readOnly && spots(view.state).find((s) => s.from <= main.head && main.head <= s.end);
      if (s) enter(view, s, (t) => cellNear(t, s.source, main.head - s.from), "end");
    });
  }),
  EditorView.domEventHandlers({ mousedown(e, view) {
    const { doc, readOnly } = view.state, s = spots(view.state).at(-1), dom = view.contentDOM.lastElementChild;
    if (readOnly || e.target !== view.contentDOM || !s || s.end !== doc.length || !dom || e.clientY < dom.getBoundingClientRect().bottom) return false;
    e.preventDefault();
    view.focus();
    view.dispatch({ changes: { from: s.end, insert: "\n\n" }, selection: EditorSelection.cursor(s.end + 2) });
    return true;
  } })];
}
