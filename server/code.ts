/** Where the code and equations in a note are, for what only counts outside them: citations, links and names. */

/** A line with its tabs as spaces, so that its indent can be counted. */
const spaces = (line: string) => { let out = ""; for (const c of line) out += c === "\t" ? " ".repeat(4 - (out.length % 4)) : c; return out; };

/** Whether each line is in a block of code or an equation. A block ends with the quote or list item it's in. */
function blocks(lines: string[]): boolean[] {
  let inside: (">" | number)[] = [], open = "";      // the quotes and items around a line; an item is known by how far its text is set in
  return lines.map((line) => {
    let rest = line.includes("\t") ? spaces(line) : line, deep = 0;
    for (const at of inside) {
      const quote = at === ">" && /^ {0,3}> ?/.exec(rest)?.[0];
      if (quote) rest = rest.slice(quote.length);
      else if (at !== ">" && (!rest.trim() || rest.search(/\S/) >= at)) rest = rest.slice(at);
      else break;
      deep++;
    }
    if (open && deep === inside.length) {
      const end = rest.trim();
      if (end.startsWith(open) && !end.replaceAll(open[0]!, "") && rest.search(/\S/) < 4) open = "";
      return true;
    }
    open = "";
    inside = inside.slice(0, deep);
    for (;;) {
      const quote = /^ {0,3}> ?/.exec(rest)?.[0], item = quote ? undefined : /^ {0,3}(?:[-*+]|\d{1,9}[.)])(?: {1,4}(?=\S)| |$)/.exec(rest)?.[0];
      if (quote) inside.push(">"); else if (item) inside.push(item.length); else break;
      rest = rest.slice((quote ?? item)!.length);
    }
    open = /^ {0,3}(`{3,}(?=[^`]*$)|~{3,}|\$\$(?=\s*$))/.exec(rest)?.[1] ?? "";
    return !!open;
  });
}
/** It ends with as many backticks as it begins with, and can have more or fewer of them inside. */
const INLINE = /(?<![\\`])(`+)(?!`).+?(?<!`)\1(?!`)/g;

/** A note without its code and equations. It keeps its lines, so that they can still be counted. */
export function uncoded(note: string): string {
  const lines = note.split("\n"), code = blocks(lines);
  return lines.map((l, i) => (code[i] ? "" : l.replace(INLINE, ""))).join("\n");
}
/** The note with a change made to everything but its code and equations. */
export function outsideCode(note: string, change: (text: string) => string): string {
  const lines = note.split("\n"), code = blocks(lines);
  return lines.map((l, i) => {
    if (code[i]) return l;
    let out = "", at = 0;
    for (const m of l.matchAll(INLINE)) { out += change(l.slice(at, m.index)) + m[0]; at = m.index + m[0].length; }
    return out + change(l.slice(at));
  }).join("\n");
}
