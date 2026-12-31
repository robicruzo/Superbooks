/** Papers cited in a note, the way Pandoc has it: [@schotter-2014, p. 12; @rayner-1998]. */
import { type CompletionContext, type CompletionResult } from "@codemirror/autocomplete";
import { type EditorView, WidgetType } from "@codemirror/view";
import type { InlineParser, MarkdownConfig } from "@lezer/markdown";
import { get } from "svelte/store";
import { byline, CITATION, everyone, inText, type Paper, readCitation } from "../../../server/papers";
import { known, refresh } from "./cites";
import { tr } from "./lang";

const parser: InlineParser = { name: "Citation", before: "Link", parse(cx, next, pos) {
  if (next !== 91) return -1;
  const all = cx.slice(pos, cx.end).match(CITATION)?.[0];
  return all && readCitation(all) ? cx.addElement(cx.elt("Citation", pos, pos + all.length)) : -1;
} };
export const citations: MarkdownConfig = { defineNodes: [{ name: "Citation" }], parseInline: [parser] };

function fill(el: HTMLElement) {
  const papers = get(known), text = el.dataset.cite!;
  if (!papers) { el.textContent = text; return; }
  el.replaceChildren("(", ...readCitation(text)!.flatMap((c, i) => {
    const p = papers.get(c.key), part = document.createElement("span");
    part.textContent = p ? inText(p, c) : `@${c.key}`;
    part.className = p ? "md-link" : "md-uncited";
    part.title = p ? [p.title, everyone(p.authors)].filter(Boolean).join("\n") : tr`No paper of yours has this key.`;
    if (p) part.dataset.href = `#/papers/${p.id}`;
    return [i ? "; " : "", c.before && `${c.before} `, part, c.after];
  }), ")");
}
if (typeof document !== "undefined") known.subscribe(() => document.querySelectorAll<HTMLElement>(".md-cite").forEach(fill));

/** A citation as it reads. */
export function cited(text: string): HTMLElement {
  const el = document.createElement("span");
  el.className = "md-cite"; el.dataset.cite = text;
  fill(el);
  if (!get(known)) void refresh();
  return el;
}
export class Cite extends WidgetType {
  constructor(readonly text: string) { super(); }
  override eq(o: Cite) { return o.text === this.text; }
  toDOM() { return cited(this.text); }
  override ignoreEvent() { return false; }
}

/** Whether what's before the cursor is the start of a citation: "[@", or "[@one; @". The match is the key so far. */
export const citing = (before: string) => before.match(/(?<![[\\])\[(?:[^[\]]*[\s;-])?(@[^[\]@;,]*)$/)?.[1];
const fold = (s: string) => s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
/** The papers with these words in their key, title, authors or year, then the others in groups called that. Documents aren't cited. */
export function citable(papers: Iterable<Paper>, typed: string): Paper[] {
  const words = fold(typed).split(/\s+/).filter(Boolean), direct: Paper[] = [], grouped: Paper[] = [];
  for (const p of papers) {
    if (p.doc) continue;
    const text = fold(`${p.id} ${p.title} ${everyone(p.authors)} ${p.year}`), more = `${text} ${fold((p.groups ?? []).join(" "))}`;
    if (words.every((w) => text.includes(w))) direct.push(p); else if (words.every((w) => more.includes(w))) grouped.push(p);
  }
  return [...direct, ...grouped];
}
/** After "[@", your papers. */
export const papersToCite = (closed: (c: CompletionContext, at: number) => boolean) => async (c: CompletionContext): Promise<CompletionResult | null> => {
  const typed = citing(c.state.sliceDoc(c.state.doc.lineAt(c.pos).from, c.pos));
  if (typed === undefined || closed(c, c.pos - typed.length)) return null;
  if (typed === "@" || !get(known)) await refresh();
  const found = citable(get(known)?.values() ?? [], typed.slice(1));
  return found.length ? { from: c.pos - typed.length, filter: false, options: found.slice(0, 40).map((p) => ({
    label: p.title, detail: [byline(p.authors), p.year].filter(Boolean).join(", "),
    apply(view: EditorView, _: unknown, from: number, to: number) {
      // The bracket is closed here unless it already is, further along.
      const rest = view.state.sliceDoc(to, view.state.doc.lineAt(to).to), shut = /^[^[\]]*\]/.test(rest), insert = `@${p.id}${shut ? "" : "]"}`;
      view.dispatch({ changes: { from, to, insert }, selection: { anchor: from + insert.length + (rest[0] === "]" ? 1 : 0) }, userEvent: "input.complete" });
    },
  })) } : null;
};
