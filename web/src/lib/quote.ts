/** Text on its way from a page into a note. */

/** Lines as one paragraph, with words that were broken at the end of a line put back together. */
export const joined = (lines: string[]) => lines.reduce((all, l) => (/\p{L}-$/u.test(all) && /^\p{Ll}/u.test(l.trimStart()) ? all.slice(0, -1) + l.trimStart() : `${all} ${l}`.trimEnd()), "").replace(/\u00ad/g, "").replace(/\s+/g, " ").trim();

/** A passage of a paper for any note: its words, the citation, and a link back to them. "page" is the link's text, since a PDF's pages aren't always numbered as printed. A document isn't cited, so it's given by its title. */
export const cited = (paper: string, h: { id: string; section: string; spans: { q: string }[] }, page: string, title?: string) =>
  `> ${plain(h.spans.map((s) => s.q).join(" "))}\n>\n> ${title === undefined ? `[@${paper}]` : plain(title)}, [${page}](#/papers/${paper}/${h.section}/${h.id})\n\n`;

/** Words as they are, with nothing in them taken for Markdown. */
export const plain = (s: string) => s.replace(/[\\`*_[\]<~$]/g, "\\$&").replace(/^(#|[-+](?=\s)|\d+(?=[.)]\s))/, (m) => (/\d/.test(m) ? m : `\\${m}`)).replace(/^(\d+)([.)]\s)/, "$1\\$2");
