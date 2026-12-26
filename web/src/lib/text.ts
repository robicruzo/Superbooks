import type { Block, Book, Highlight, Run, Section, Span } from "../../../server/types";
import { NOTE, sentences } from "./sentences";

export const plain = (runs: Run[]) => runs.map(([t]) => t).join("");

/** Every stretch of selectable text in a section, as [container id, text]. */
export function texts(section: Section): [string, string][] {
  const out: [string, string][] = [];
  const visit = (b: Block) => {
    if (b.t === "box") b.blocks.forEach(visit);
    else if (b.t === "table") b.rows.forEach((row, r) => row.forEach((c, i) => c.length && out.push([`${b.id}.r${r}.c${i}`, plain(c)])));
    else if (b.t === "plate") b.lines.forEach((l, i) => out.push([`${b.id}.l${i}`, plain(l.r)]));
    else if (b.t === "fig") out.push([b.id, b.alt]);
    else out.push([b.id, plain(b.r)]);
  };
  section.blocks.forEach(visit);
  return out;
}

/** Where a saved span sits now. If a re-import shifted the text, find the words again. */
export function locate(text: string, span: Span): [number, number] | null {
  if (text.slice(span.s, span.e) === span.q) return [span.s, span.e];
  const at = text.indexOf(span.q);
  return at < 0 ? null : [at, at + span.q.length];
}

export interface Piece { text: string; off?: boolean; marks: string; h?: Highlight; ref?: string; lead?: boolean; tail?: boolean }

export const PAGE_REF = /\bpp?\. (\d{1,3})(?:[–-]\d{1,3})?/g;
export const SECTION_REF = /\b[Ss]ection (\d{1,2}\.\d)\b/g;
/** In a reference book: "§11.4.1", "§§7.2 and 7.3", "Section 7.5", "Table 27.7", "Map 3", "Chapter 12". */
export const HEADING_REF = /(?<=§§?\s?|\bSections? |§§?[\d., –]*(?:,|and|–|&) ?)\d{1,2}(?:\.\d{1,2})+|\b(?:Table|Figure) \d{1,2}\.\d{1,2}|\b(?:Map|Chapter) \d{1,2}\b/g;
/** In a textbook: "Figure 3.6", "Figure A5.1", "Table 14.2", "Chapter 4". */
export const PLACE_REF = /\b(?:Table|Figure) (?:A\.?)?\d{1,2}(?:\.\d{1,2})?|\bChapter \d{1,2}\b/g;
/** Page numbers in an index: "7", "71t", "119–20", but not the note number in "113n.4". */
export const INDEX_REF = /(?<!n\.|\d)\d{1,4}(?:–\d{1,4})?(?=[tfm]?(?:[,;\s]|$)|n\.)/g;

/** Cut runs at every highlight edge and cross-reference, so each piece has one look. */
export function pieces(id: string, runs: Run[], highlights: Highlight[], links: RegExp | null, slide?: { s: number; e: number } | null): Piece[] {
  const text = plain(runs);
  const marks = highlights.flatMap((h) => h.spans.filter((s) => s.b === id).flatMap((s) => {
    const at = locate(text, s);
    return at ? [{ h, s: at[0], e: at[1], tail: s === h.spans.at(-1) }] : [];
  }));
  const refs = links ? [...text.matchAll(links)].map((m) => ({ s: m.index, e: m.index + m[0].length, to: m[1] ?? m[0] })) : [];
  const cuts = new Set([0, text.length]);
  let n = 0;
  for (const [t] of runs) cuts.add((n += t.length));
  for (const r of [...marks, ...refs]) { cuts.add(r.s); cuts.add(r.e); }
  if (slide) { cuts.add(Math.min(slide.s, text.length)); cuts.add(Math.min(slide.e, text.length)); }
  const edges = [...cuts].sort((a, b) => a - b);

  const out: Piece[] = [];
  let run = 0, end = runs[0]?.[0].length ?? 0;
  for (let i = 0; i < edges.length - 1; i++) {
    const [s, e] = [edges[i]!, edges[i + 1]!];
    while (s >= end && run < runs.length - 1) end += runs[++run]![0].length;
    const m = marks.findLast((m) => m.s <= s && m.e >= e);
    out.push({
      text: text.slice(s, e), off: !!slide && (e <= slide.s || s >= slide.e), marks: runs[run]![1], h: m?.h, lead: m?.s === s, tail: m?.tail && m.e === e,
      ref: refs.find((r) => r.s <= s && r.e >= e)?.to,
    });
  }
  return out;
}

/** The current selection as spans of book text, or null if it holds none. */
export function selectedSpans(root: HTMLElement): Span[] | null {
  const sel = getSelection();
  if (!sel || sel.isCollapsed || !sel.rangeCount) return null;
  const range = sel.getRangeAt(0);
  if (!root.contains(range.startContainer) && !root.contains(range.endContainer)) return null;
  const out: Span[] = [];
  for (const el of root.querySelectorAll<HTMLElement>("[data-b]")) {
    if (!range.intersectsNode(el)) continue;
    const text = el.textContent ?? "";
    const offset = (node: Node, at: number, fallback: number) => {
      if (!el.contains(node)) return fallback;
      const r = document.createRange();
      r.selectNodeContents(el); r.setEnd(node, at);
      return r.toString().length;
    };
    let s = offset(range.startContainer, range.startOffset, 0);
    let e = offset(range.endContainer, range.endOffset, text.length);
    while (s < e && /\s/.test(text[s]!)) s++;
    while (e > s && /\s/.test(text[e - 1]!)) e--;
    if (e > s) out.push({ b: el.dataset.b!, s, e, q: text.slice(s, e) });
  }
  return out.length ? out : null;
}

export function* nodes(el: HTMLElement): Generator<Text> {
  const walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
  while (walk.nextNode()) yield walk.currentNode as Text;
}
/** A paragraph's text, with the numbers of its notes masked. */
export const masked = (el: HTMLElement) => [...nodes(el)].map((n) => (n.parentElement!.closest(".sup") && n.parentElement!.closest(".term, .ref") ? NOTE.repeat(n.length) : n.data)).join("");

/** A selected word or short phrase, with the sentence it's in. Null for anything longer. */
export function picture(root: HTMLElement, spans: Span[]): { form: string; sentence: string } | null {
  const [span] = spans, form = span!.q.replace(/^[^\p{L}]+|[^\p{L}]+$/gu, "");
  if (spans.length > 1 || !form || form.length > 60 || form.split(/\s+/).length > 4) return null;
  const el = root.querySelector<HTMLElement>(`[data-b="${CSS.escape(span!.b)}"]`);
  if (!el) return null;
  const text = masked(el), [s, e] = sentences(text).find(([, e]) => e > span!.s) ?? [0, text.length];
  // From a very long sentence, the part around the word.
  const long = e - s > 420, from = long ? Math.max(s, span!.s - 200) : s, to = long ? Math.min(e, span!.e + 200) : e;
  let part = text.slice(from, to);
  if (from > s) part = `…${part.replace(/^\S*\s/, "")}`;
  if (to < e) part = `${part.replace(/\s\S*$/, "")}…`;
  return { form, sentence: part.replaceAll(NOTE, "").replace(/\s+/g, " ").trim() };
}

/** "The Economist, December 24, 2026, 6 min" */
export const credits = (a: { site: string; date: string; words: number }) => [a.site,
  a.date && new Date(`${a.date}T12:00`).toLocaleDateString("en-US", { month: "long", day: "numeric", year: "numeric" }),
  `${Math.max(1, Math.round(a.words / 230))} min`].filter(Boolean).join(", ");

const fold = (s: string) => s.toLowerCase().replace(/[’‘]/g, "'").replace(/[“”]/g, '"').replace(/[–—]/g, "-");

/** Two characters, or one that isn't plain A–Z: a single "ʤ" or "ጨ" is worth looking up. */
export const searchable = (query: string) => query.trim().length > 1 || /[^\x00-\x7f]/.test(query.trim());

export interface Hit { section: string; block: string; where: string; kind: "book" | "note" | "answer"; before: string; match: string; after: string }

export function search(book: Book, saved: { highlights: Highlight[]; notes: Record<string, string>; answers: Record<string, string> }, query: string, max = 80): { hits: Hit[]; total: number } {
  const q = fold(query.trim().normalize("NFC"));
  if (!searchable(query)) return { hits: [], total: 0 };
  const hits: Hit[] = [];
  let total = 0;
  const add = (text: string, at: Pick<Hit, "section" | "block" | "where" | "kind">) => {
    const i = fold(text).indexOf(q);
    if (i < 0) return;
    total++;
    if (hits.length >= max) return;
    const from = Math.max(0, i - 60);
    hits.push({ ...at, before: (from ? "…" : "") + text.slice(from, i), match: text.slice(i, i + q.length), after: text.slice(i + q.length, i + q.length + 90).replace(/\s+\S*$/, (tail) => (i + q.length + 90 < text.length ? "…" : tail)) });
  };
  for (const c of book.chapters) {
    const label = c.label || c.title;
    if (saved.notes[c.id]) add(saved.notes[c.id]!, { section: `${c.id}.notes`, block: "", where: `${label}, your notes`, kind: "note" });
    for (const s of c.sections) for (const h of saved.highlights) {
      if (h.section === s.id && h.note) add(h.note, { section: s.id, block: h.spans[0]!.b, where: `${label}, note on “${h.spans[0]!.q.slice(0, 40)}”`, kind: "note" });
    }
    for (const s of c.sections) for (const b of s.blocks) {
      if (b.t === "box" && b.ex) for (const [k, v] of Object.entries(saved.answers)) {
        if (k.startsWith(`${b.ex}:`)) add(v, { section: s.id, block: b.id, where: `Your answer, ${b.title}`, kind: "answer" });
      }
    }
  }
  for (const c of book.chapters) for (const s of c.sections) {
    const where = `${c.label || c.title}${s.title !== c.title ? `, ${s.title}` : ""}`;
    add(s.title, { section: s.id, block: "", where, kind: "book" });
    for (const [id, t] of texts(s)) add(t, { section: s.id, block: id, where, kind: "book" });
  }
  return { hits, total };
}
