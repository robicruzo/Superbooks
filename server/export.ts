import { every } from "./texts";
import { everyone, inOrder, plainCite, type Paper } from "./papers";
import type { Block, Book, Graph, Highlight, PlateLine, Run, Saved } from "./types";

const quote = (s: string) => s.split("\n").map((l) => `> ${l}`).join("\n");

/** A graph in words, since Markdown can't hold the drawing. */
const drawn = (g: Graph) => `Graph of ${g.y || "y"} against ${g.x || "x"}: ${g.items.map((i) => {
  const at = i.p.map(([x, y]) => `(${Math.round(x)}, ${Math.round(y)})`);
  return `${i.t}${i.label ? ` “${i.label}”` : ""} ${i.t === "point" ? "at" : "through"} ${at.join(", ")}`;
}).join("; ") || "nothing drawn yet"}`;

/** Notes, highlights and exercise answers as one Markdown file, in book order: the whole book's, or one chapter's. Links into the library get its full address. */
export function exportMarkdown(book: Book, saved: Saved, only?: string, home = ""): string {
  // Two courses can each have a "Week 1".
  const out = [`# Notes on ${book.title}${book.slides && book.edition ? ` (${book.edition})` : ""}`, ""];
  for (const ch of book.chapters) {
    if (only && ch.id !== only) continue;
    const part: string[] = [];
    const note = saved.notes[ch.id]?.trim();
    if (note) part.push(`### ${ch.label.match(/^(Lesson|Essay|Selection) /)?.[1] ?? (book.slides ? "Deck" : "Chapter")} notes`, "", note.replaceAll("](#/", `](${home}/#/`), "");

    for (const sec of ch.sections) {
      const order = new Map<string, number>();
      const visit = (bs: Block[]) => bs.forEach((b) => { order.set(b.id, order.size); if (b.t === "box") visit(b.blocks); });
      visit(sec.blocks);
      const place = (id: string) => order.get(id) ?? order.get(id.split(".").slice(0, 3).join(".")) ?? 0;

      const marks = saved.highlights.filter((h) => h.section === sec.id && h.was === undefined)
        .sort((a, b) => place(a.spans[0]!.b) - place(b.spans[0]!.b) || a.spans[0]!.s - b.spans[0]!.s);
      const written: string[] = [];
      for (const b of every(sec.blocks)) {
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
    const gone = book.slides ? saved.highlights.filter((h) => h.was !== undefined || !ch.sections.some((s) => s.id === h.section)) : [];
    if (gone.length) part.push("### From an earlier version of the deck", "");
    for (const h of gone) {
      part.push(quote(h.spans.map((s) => s.q).join("\n")), ...h.was ? [">", `> Under “${h.was}”`] : [], "");
      if (h.note.trim()) part.push(h.note.trim(), "");
    }
    if (part.length) out.push(`## ${ch.label ? `${ch.label}: ` : ""}${ch.title}`, "", ...part);
  }
  if (out.length === 2) out.push("Nothing here yet.", "");
  return out.join("\n");
}

/** A paper's citation, your notes on it, and what you highlighted in its PDF. */
export function paperMarkdown(p: Paper, highlights: Highlight[], home = ""): string {
  const out = [`# ${p.title}`, "", ...(p.doc ? [[everyone(p.authors), p.year].filter(Boolean).join(", ")].filter(Boolean) : [plainCite(p, "apa")]), ""];
  if (p.note.trim()) out.push(p.note.trim().replaceAll("](#/", `](${home}/#/`), "");
  if (highlights.length) out.push("## Highlights", "");
  for (const h of inOrder(highlights)) {
    out.push(quote(h.spans.map((s) => s.q).join(" ")), ">", `> Page ${h.spans[0]!.p}`, "");
    if (h.note.trim()) out.push(h.note.trim(), "");
  }
  return out.join("\n");
}

/** Whether anything has been written or highlighted in a book. */
export const hasNotes = (s: Saved) => s.highlights.length > 0 || Object.keys(s.graphs).length > 0 || [...Object.values(s.notes), ...Object.values(s.answers)].some((t) => t.trim());

/** Runs as Markdown. "cite" is given the key of each note that's referred to. */
function inline(runs: Run[], cite: (key: string) => string | null, math: Book["math"] = []): string {
  const parts: [text: string, style: string][] = [];
  for (const [text, marks] of runs) {
    const m = marks.split(" "), key = m.find((x) => x.startsWith("term:"))?.slice(5), out = m.find((x) => x.startsWith("out:"))?.slice(4);
    const note = key && m.includes("sup") ? cite(key) : null;
    if (note) { parts.push([note, ""]); continue; }
    const formula = m.find((x) => x.startsWith("math:"))?.slice(5);
    if (formula) { parts.push([`$${math[Number(formula)]?.t.replace(/\s*\n\s*/g, " ") ?? text}$`, ""]); continue; }
    if (m.includes("code") && !text.includes("`")) { parts.push([`\`${text}\``, ""]); continue; }
    const style = `${m.includes("b") ? "**" : ""}${m.includes("i") ? "*" : ""}`;
    let t = text.replace(/[\\`*_[\]<]/g, "\\$&");
    if (t.trim() && m.includes("sup")) t = `<sup>${t}</sup>`; else if (t.trim() && m.includes("sub")) t = `<sub>${t}</sub>`;
    if (out) t = `[${t}](${out})`;
    if (parts.at(-1)?.[1] === style) parts.at(-1)![0] += t; else parts.push([t, style]);
  }
  // Markdown wants its signs right beside the words, and italics inside what's bold.
  const wrap = (t: string, s: string) => (t.trim() ? t.replace(/^(\s*)([\s\S]*?)(\s*)$/, (_, a, x, z) => a + s + x.replace(/\s*\n\s*/g, `${s}\n${s}`) + s + z) : t);
  let out = "";
  for (let i = 0; i < parts.length;) {
    const bold = parts[i]![1].startsWith("**");
    let held = "";
    for (; i < parts.length && parts[i]![1].startsWith("**") === bold; i++) {
      const [t, style] = parts[i]!, slant = style === "*" || style === "***";
      // Italics that touch bold would run their signs together, so those are written as a tag.
      const meets = !bold && (parts[i - 1]?.[1].startsWith("**") && !/\s$/.test(parts[i - 1]![0]) && !/^\s/.test(t) || parts[i + 1]?.[1].startsWith("**") && !/^\s/.test(parts[i + 1]![0]) && !/\s$/.test(t));
      held += slant && meets && t.trim() ? `<em>${t}</em>` : slant ? wrap(t, "*") : t;
    }
    out += bold ? wrap(held, "**") : held;
  }
  return out;
}

/** A book's whole text as one Markdown file. Notes become footnotes, and a picture leaves its description. */
export function bookMarkdown(book: Book): string {
  const yaml = (s: string) => JSON.stringify(s), out = ["---", `title: ${yaml(book.title)}`, `author: ${yaml(book.author)}`, ...book.edition ? [`edition: ${yaml(book.edition)}`] : [], ...book.article?.url ? [`source: ${yaml(book.article.url)}`] : [], "---", "", `# ${book.title}`, ""];
  const numbers = new Map<string, number>(), waiting: string[] = [];
  const cite = (key: string) => {
    if (!book.terms?.[key]) return null;
    if (!numbers.has(key)) { numbers.set(key, numbers.size + 1); waiting.push(key); }
    return `[^${numbers.get(key)}]`;
  };
  const text = (r: Run[]) => inline(r, cite, book.math).trim();
  const flat = (r: Run[]) => text(r).replace(/\s*\n\s*/g, " ");
  const row = (cells: string[]) => `| ${cells.map((c) => c.replace(/\|/g, "\\|")).join(" | ")} |`;
  const lines = (ls: PlateLine[]) => {
    const rows: PlateLine[][] = [];
    for (const l of [...ls].sort((a, b) => a.y - b.y || a.x - b.x)) if (rows.length && Math.abs(rows.at(-1)![0]!.y - l.y) < 4) rows.at(-1)!.push(l); else rows.push([l]);
    return rows.map((r) => r.sort((a, b) => a.x - b.x).map((l) => l.r.map(([t]) => t).join("").trim()).join("   "));
  };
  const block = (b: Block): string[] => {
    if (b.t === "fig") return b.alt && !b.shut ? [`*[Picture: ${b.alt.replace(/[*[\]]/g, "\\$&")}]*`, ""] : [];
    if (b.t === "code") return [...b.name ? [`\`${b.name}\``, ""] : [], ...b.note ? [`*${b.note}*`, ""] : [], `\`\`\`${b.out ? "" : b.lang}`, ...b.r.map(([t]) => t).join("").split("\n"), "```", ""];
    if (b.t === "plate") return ["```", ...lines(b.lines), "```", ""];
    if (b.t === "table") {
      const wide = Math.max(...b.rows.map((r) => r.length)), rows = b.rows.map((r) => Array.from({ length: wide }, (_, i) => flat(r[i] ?? [])));
      return rows.length ? [row(rows[0]!), row(rows[0]!.map(() => "---")), ...rows.slice(1).map(row), ""] : [];
    }
    if (b.t === "box") return [...b.title.trim() ? [`**${b.from ? `${b.from}: ` : ""}${b.title}**`, ""] : [], ...b.blocks.flatMap(block)].join("\n").trimEnd().split("\n").map((l) => `> ${l}`.trimEnd()).concat("");
    if (b.t === "h2" || b.t === "h3") return [`${b.t === "h2" ? "####" : "#####"} ${flat(b.r)}`, ""];
    const t = text(b.r);
    if (!t) return [];
    if (b.mid || b.gap) return [...b.gap ? ["* * *", ""] : [], ...b.mid && !/[\p{L}\d]/u.test(t) ? ["* * *", ""] : [t.replace(/\n/g, "  \n"), ""]];
    const said = b.mk ? `${b.mk} ${t}` : t;
    return [(b.verse ? said.replace(/\n/g, "  \n") : said.replace(/\s*\n\s*/g, " ")).replace(/^([#>+-]|\d+(?=[.)]\s))/, (c) => (/\d/.test(c) ? c : `\\${c}`)), ""];
  };
  let part: string | null = null;
  for (const c of book.chapters) {
    if (c.part && c.part !== part && c.part !== book.title.split(":")[0]) out.push(`*${c.part}*`, "");
    part = c.part;
    if (!book.article && !book.slides) out.push(`## ${c.label && !c.title.startsWith(c.label) ? `${c.label}: ` : ""}${c.title}`, "");
    if (c.by) out.push(c.by, "");
    for (const e of c.epigraph ?? []) out.push(...`${text(e.q)}\n${text(e.by)}`.trim().split("\n").map((l) => `> ${l}  `), "");
    for (const s of c.sections) {
      if (s.title !== c.title && !book.article) out.push(`### ${s.title}`, "");
      out.push(...s.blocks.flatMap(block));
    }
    // A note can cite another, so the list may grow while it's written.
    for (let key; (key = waiting.shift());) { const t = book.terms![key]!; out.push(`[^${numbers.get(key)}]: ${flat(t.def)}`, ""); }
  }
  const answers = Object.entries(book.answers).filter(([, bs]) => bs.length);
  if (answers.length) out.push("## Answers", "", ...answers.flatMap(([ex, bs]) => [`### ${ex}`, "", ...bs.flatMap(block)]));
  return out.join("\n").trimEnd() + "\n";
}

/** A name that any computer takes for a file. */
export const fileName = (s: string) => s.replace(/[/\\:]+\s*/g, " - ").replace(/[?*"<>|\x00-\x1f]/g, "").replace(/\s+/g, " ").trim().slice(0, 120).replace(/[. ]+$/, "") || "Untitled";
