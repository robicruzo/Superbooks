import type { Block, Book, Graph, Saved } from "./types";

const quote = (s: string) => s.split("\n").map((l) => `> ${l}`).join("\n");

/** A graph in words, since Markdown can't hold the drawing. */
const drawn = (g: Graph) => `Graph of ${g.y || "y"} against ${g.x || "x"}: ${g.items.map((i) => {
  const at = i.p.map(([x, y]) => `(${Math.round(x)}, ${Math.round(y)})`);
  return `${i.t}${i.label ? ` “${i.label}”` : ""} ${i.t === "point" ? "at" : "through"} ${at.join(", ")}`;
}).join("; ") || "nothing drawn yet"}`;

/** Notes, highlights and exercise answers as one Markdown file, in book order: the whole book's, or one chapter's. Links into the library get its full address. */
export function exportMarkdown(book: Book, saved: Saved, only?: string, home = ""): string {
  const out = [`# Notes on ${book.title}`, ""];
  for (const ch of book.chapters) {
    if (only && ch.id !== only) continue;
    const part: string[] = [];
    const note = saved.notes[ch.id]?.trim();
    if (note) part.push(`### ${ch.label.match(/^(Lesson|Essay|Selection) /)?.[1] ?? "Chapter"} notes`, "", note.replaceAll("](#/", `](${home}/#/`), "");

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
        const keys = new Set([...Object.keys(saved.answers).filter((k) => saved.answers[k]!.trim()), ...Object.keys(saved.graphs)]);
        const mine = [...keys].filter((k) => k.startsWith(`${b.ex}:`)).map((k) => [k, [saved.answers[k]?.trim(), saved.graphs[k] && drawn(saved.graphs[k])].filter(Boolean).join("\n\n")] as const)
          .sort(([x], [y]) => x.localeCompare(y, "en", { numeric: true }));
        if (!mine.length) continue;
        written.push(`**${b.title}**`, "");
        for (const [k, v] of mine) {
          const item = k.slice(b.ex.length + 1);
          const keyed = book.answers[b.ex]?.length || !book.graphs;
          const mark = saved.marks[k] ? ` (${keyed ? saved.marks[k] : saved.marks[k] === "right" ? "confident" : "come back to this"})` : "";
          written.push((item ? `${item}. ${v}` : v) + mark, "");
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
