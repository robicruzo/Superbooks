/** After "/", what can be put into a note, and the callouts among it. */
import { closeCompletion, type Completion, type CompletionContext, type CompletionResult } from "@codemirror/autocomplete";
import { isolateHistory } from "@codemirror/commands";
import { ensureSyntaxTree, syntaxTree } from "@codemirror/language";
import { type EditorState, StateEffect, StateField, type TransactionSpec } from "@codemirror/state";
import { EditorView, WidgetType } from "@codemirror/view";
import type { SyntaxNode } from "@lezer/common";
import { newDiagram, newEquation } from "./figures";
import { newTable, place } from "./grid";
import { tr } from "./lang";

/** Makes a note beside this one, and says where it is. If it's no longer "wanted" once it's there, it's taken away again. */
export type NewNote = (wanted: () => boolean) => Promise<{ name: string; to: string; open(): void } | null>;
type Run = (view: EditorView, from: number, to: number) => void;
interface Command extends Completion { key?: string }

/** The quotes a line is in, with the list items those are in; its indent; and the mark of what it is now. */
const LEAD = /^((?:(?:\s*(?:[-*+]|\d+[.)])(?=\s))*\s*>)*)(\s*)(?:#{1,6}(?:\s+|$)|(?:[-*+]|\d+[.)])(?:\s+|$)(?:\[[ xX]\](?:\s+|$))?)?/;
export const CALLOUT = /^\s*>[ \t]?\[!([\p{L}-]+)\][-+]?[ \t]*/u;

/** Makes the line into a heading, a list item, a quote or a callout. What was typed between "from" and "to" goes. */
export function turn(state: EditorState, from: number, to: number, mark: string): TransactionSpec {
  const { doc } = state, line = doc.lineAt(from), before = doc.sliceString(line.from, from), text = before + doc.sliceString(to, line.to);
  const [all, quote, indent] = LEAD.exec(text)! as unknown as [string, string, string], list = /^([-*+]|\d+\.)/.test(mark), quoting = mark.startsWith(">");
  const space = list ? indent || (quote && " ") : quote && " ", above = line.number > 1 ? doc.line(line.number - 1).text : "";
  // A numbered list goes on from the line above.
  const last = mark === "1. " && above.startsWith(quote + space) && /^(\d{1,3})[.)]\s/.exec(above.slice((quote + space).length))?.[1];
  const lead = quote + space + (last ? `${+last + 1}. ` : mark), words = text.slice(all.length);
  // A line straight under a quote would be taken into it, and one straight above a callout would take it in.
  const next = quoting && line.number < doc.lines && doc.line(line.number + 1).text.trim() ? "\n" : "", gap = quoting && !quote && /^\s*>/.test(above) ? "\n" : "";
  return {
    changes: { from: line.from, to: line.to, insert: gap + lead + words + next },
    selection: { anchor: line.from + gap.length + lead.length + Math.max(0, before.length - all.length) },
    userEvent: "input.complete", scrollIntoView: true,
  };
}
const into = (mark: string): Run => (view, from, to) => view.dispatch(turn(view.state, from, to, mark));

const newRule: Run = (view, from, to) => { place(view, from, to, "---", 4); };
/** Where a new note's link will go. What was typed stays there until the note is made, and moves with the text around it. */
interface Place { id: number; from: number; to: number; typed: string }
const begin = StateEffect.define<Place>(), end = StateEffect.define<number>();
let count = 0;
export const making = StateField.define<Place[]>({
  create: () => [],
  update(all, t) {
    if (t.docChanged) all = all.map((at) => ({ ...at, from: t.changes.mapPos(at.from, 1), to: t.changes.mapPos(at.to, -1) }));
    for (const e of t.effects) if (e.is(begin)) all = [...all, e.value]; else if (e.is(end)) all = all.filter((at) => at.id !== e.value);
    // The others were undone, or written over.
    return all.filter((at) => t.state.sliceDoc(at.from, at.to) === at.typed);
  },
});
const link = (make: NewNote): Run => (view, from, to) => {
  const id = ++count, place = { id, from, to, typed: view.state.sliceDoc(from, to) };
  let at: Place | undefined;
  closeCompletion(view);
  view.dispatch({ effects: begin.of(place) });
  void make(() => view.dom.isConnected && !!(at = view.state.field(making, false)?.find((p) => p.id === id))).then((made) => {
    if (!made) { if (view.dom.isConnected) view.dispatch({ effects: end.of(id) }); return; }
    const insert = `[${made.name.replace(/[[\]\\]/g, "\\$&")}](${made.to})`, { head } = view.state.selection.main;
    view.dispatch({
      changes: { from: at!.from, to: at!.to, insert }, selection: head === at!.to ? { anchor: at!.from + insert.length } : undefined,
      effects: end.of(id), userEvent: "input.complete", annotations: isolateHistory.of("full"),
    });
    made.open();
  });
};

/** Whether this is in a quote, however deep, or on a line that goes on with one without its mark. */
function inQuote(state: EditorState, pos: number) {
  for (let n: SyntaxNode | null = (ensureSyntaxTree(state, pos, 50) ?? syntaxTree(state)).resolveInner(pos, 1); n; n = n.parent) if (n.name === "Blockquote") return true;
  return false;
}

/** The words are looked for in English too. */
export const commands = (unwritten: (state: EditorState, pos: number) => boolean, make?: NewNote) => (c: CompletionContext): CompletionResult | null => {
  const typed = c.matchBefore(/(?<!\S)\/[\p{L}-]*$/u);
  if (!typed || unwritten(c.state, typed.from)) return null;
  const text = tr`Text`, lists = tr`Lists`, callouts = tr`Callouts`, more = tr`Insert`;
  const quoted = inQuote(c.state, typed.from);
  const all: [section: string, label: string, names: string, run: Run, key?: string][] = [
    [text, tr`Heading`, "heading title", into("# "), "#"],
    ...(quoted ? [] : [[text, tr`Quote`, "quote", into("> "), ">"] as [string, string, string, Run, string]]),
    [text, tr`Divider`, "divider line rule", newRule, "---"],
    [lists, tr`To-do list`, "to-do todo list task checkbox", into("- [ ] "), "[]"],
    [lists, tr`Bulleted list`, "bulleted bullets list", into("- "), "-"],
    [lists, tr`Numbered list`, "numbered numbers list", into("1. "), "1."],
    ...(quoted ? [] : KINDS.map((k): [string, string, string, Run] => [callouts, called(k), `${k} callout`, into(`> [!${k}]\n> `)])),
    [more, tr`Table`, "table", newTable],
    [more, tr`Diagram`, "diagram", newDiagram],
    [more, tr`Equation`, "equation math", newEquation],
    ...(make ? [[more, tr`New note`, "new note page", link(make)] as [string, string, string, Run]] : []),
  ];
  const q = typed.text.slice(1).toLowerCase(), order = [text, lists, callouts, more];
  const options = all.filter(([section, label, names]) => [label, section, ...label.split(" "), ...names.split(" ")].some((n) => n.toLowerCase().startsWith(q)))
    .map(([section, label, , run, key]): Command => ({ label, key, type: "command", section: { name: section, rank: order.indexOf(section) }, apply: (view, _, from, to) => run(view, from, to) }));
  return options.length ? { from: typed.from, filter: false, options } : null;
};
export const isCommand = (c: Completion) => (c.type === "command" ? "md-command" : "");
/** What can be typed in place of choosing it. */
export const shortcut = { position: 90, render: (c: Command) => (c.key ? Object.assign(document.createElement("kbd"), { textContent: c.key }) : null) };

/** "[] " at the start of a line begins a to-do list. */
export const todo = EditorView.inputHandler.of((view, from, to, text) => {
  if (text !== " " || from !== to || view.composing) return false;
  const line = view.state.doc.lineAt(from), lead = /^((?:\s*>)*\s*)(?:[-*+] )?\[\]$/.exec(line.text.slice(0, from - line.from));
  if (!lead) return false;
  const insert = `${lead[1]}- [ ] `;
  view.dispatch({ changes: { from: line.from, to: from, insert }, selection: { anchor: line.from + insert.length }, userEvent: "input", annotations: isolateHistory.of("full") });
  return true;
});

const KINDS = ["note", "important", "question"];
/** The name of a kind of callout. Those that other apps have keep the name they came with. */
const called = (kind: string) => ({ note: tr`Note`, important: tr`Important`, question: tr`Question` })[kind.toLowerCase()] ?? kind[0]!.toUpperCase() + kind.slice(1).toLowerCase();
/** Its color goes by what it's for. */
export const tone = (kind: string) => (/^(important|warning|caution|danger|error|bug|failure|attention)$/i.test(kind) ? "important" : /^(question|help|faq)$/i.test(kind) ? "question" : "note");
/** The name of a callout, in place of its "[!note]". */
export class Called extends WidgetType {
  constructor(readonly kind: string) { super(); }
  override eq(o: Called) { return o.kind === this.kind; }
  toDOM() { return Object.assign(document.createElement("span"), { textContent: called(this.kind) }); }
}
