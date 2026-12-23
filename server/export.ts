import type { Block, Book, Saved } from "./types";

const quote = (s: string) => s.split("\n").map((l) => `> ${l}`).join("\n");

/** Notes, highlights and exercise answers as one Markdown file, in book order. */
export function exportMarkdown(book: Book, saved: Saved): string {
  const out = [`# Notes on ${book.title}`, ""];
  for (const ch of book.chapters) {
    const part: string[] = [];
    const note = saved.notes[ch.id]?.trim();
    if (note) part.push(`### ${ch.label.startsWith("Lesson") ? "Lesson" : "Chapter"} notes`, "", note, "");

    for (const sec of ch.sections) {
      const order = new Map<string, number>();
      const visit = (bs: Block[]) => bs.forEach((b) => { order.set(b.id, order.size); if (b.t === "box") visit(b.blocks); });
      visit(sec.blocks);
      const place = (id: string) => order.get(id) ?? order.get(id.split(".").slice(0, 3).join(".")) ?? 0;

      const marks = saved.highlights.filter((h) => h.section === sec.id)
        .sort((a, b) => place(a.spans[0]!.b) - place(b.spans[0]!.b) || a.spans[0]!.s - b.spans[0]!.s);
      const written: string[] = [];
      for (const b of sec.blocks) {
        if (b.t !== "box" || !b.ex) continue;
        const mine = Object.entries(saved.answers).filter(([k, v]) => k.startsWith(`${b.ex}:`) && v.trim())
          .sort(([x], [y]) => x.localeCompare(y, "en", { numeric: true }));
        if (!mine.length) continue;
        written.push(`**${b.title}**`, "");
        for (const [k, v] of mine) {
          const item = k.slice(b.ex.length + 1);
          const mark = saved.marks[k] ? ` (${saved.marks[k]})` : "";
          written.push((item ? `${item}. ${v.trim()}` : v.trim()) + mark, "");
        }
      }
      if (!marks.length && !written.length) continue;
      part.push(`### ${sec.title}`, "");
      for (const h of marks) {
        part.push(quote(h.spans.map((s) => s.q).join("\n")), "");
        if (h.note.trim()) part.push(h.note.trim(), "");
      }
      part.push(...written);
    }
    if (part.length) out.push(`## ${ch.label ? `${ch.label}: ` : ""}${ch.title}`, "", ...part);
  }
  if (out.length === 2) out.push("Nothing here yet.", "");
  return out.join("\n");
}
