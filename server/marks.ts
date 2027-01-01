/** Everything you've highlighted, in books, articles and papers. */
import type { Outline } from "./outline";
import { inOrder } from "./papers";
import type { Store } from "./store";
import type { Highlight, Marked } from "./types";

const natural = (a: string, b: string) => a.localeCompare(b, "en", { numeric: true });

/** Source by source, by title, and in reading order within each. */
export async function marked(store: Store, about: (id: string) => Promise<Outline | null>): Promise<Marked[]> {
  const by = new Map<string, Highlight[]>();
  for (const { book, ...h } of store.highlights()) by.set(book, [...by.get(book) ?? [], h]);
  const papers = new Map(store.papers().map((p) => [`papers/${p.id}`, p])), tags = store.tagged(), groups = store.tagged("paper_groups");
  const out: { name: string; items: Marked[] }[] = [];
  for (const [id, all] of by) {
    const paper = papers.get(id);
    const book = paper ? null : await about(id).catch(() => null);
    if (!paper && !book) continue;      // it's in the trash, or can't be read just now
    const name = paper?.title ?? (book!.article || book!.slides ? book!.title : book!.title.split(":")[0]!);
    const kept = (paper ? groups.get(paper.id) : tags.get(id)) ?? [];
    const sections = book?.chapters.flatMap((c) => c.sections.map((s) => ({ ...s, chapter: c.title }))) ?? [], place = new Map(sections.map((s, i) => [s.id, i]));
    // What a newer version of a deck doesn't have comes last.
    const at = (h: Highlight) => (h.was === undefined ? place.get(h.section) : undefined) ?? sections.length;
    const order = paper ? inOrder(all) : [...all].sort((a, b) => at(a) - at(b) || natural(a.spans[0]?.b ?? "", b.spans[0]?.b ?? "") || (a.spans[0]?.s ?? 0) - (b.spans[0]?.s ?? 0));
    out.push({ name, items: order.map((h) => {
      const s = sections[at(h)];
      return {
        id: h.id, book: id, name, kind: paper ? "paper" : book!.article ? "article" : "book", tags: kept,
        // An article has one section, called what it is.
        where: book?.slides && !s ? [book.author, h.was].filter(Boolean).join(", ") : paper || book!.article || !s ? "" : book!.slides ? `${book!.author}, ${s.title}` : s.title || s.chapter, page: paper ? h.spans[0]?.p : undefined,
        to: book?.slides && !s ? `#/${id}` : `#/${id}/${h.section}/${paper ? h.id : h.spans[0]?.b ?? ""}`, ...(book?.slides && !s ? { gone: true as const } : {}),
        text: h.spans.map((x) => x.q).join(" "), note: h.note.trim(), color: h.color, created: h.created,
      };
    }) });
  }
  return out.sort((a, b) => natural(a.name.replace(/^(The|A|An) /, ""), b.name.replace(/^(The|A|An) /, ""))).flatMap((s) => s.items);
}
