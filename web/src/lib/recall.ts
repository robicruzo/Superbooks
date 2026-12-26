/** "What was this section about?", asked at its end, with the answers kept in the chapter's notes. */
import type { Book, Chapter, Section } from "../../../server/types";
import { texts } from "./text";

/** The switch is the book's own. Articles share one, since each is read once. */
export const recallKey = (b: Book) => `recall:${b.article ? "articles" : b.id}`;
export const draftKey = (b: Book, s: Section) => `recall-draft:${b.id}:${s.id}`;

/** Not in books for looking things up, or after a page or less. */
export const askable = (b: Book, s: Section) => !b.reference && !s.extra && texts(s).reduce((n, [, t]) => n + (t.match(/\S+/g)?.length ?? 0), 0) >= 200;

/** The heading an answer goes under. A chapter of one section needs none. */
export const heading = (c: Chapter, s: Section) => (c.sections.length === 1 ? "" : `### ${/^(\d+|[IVXLC]+)$/.test(s.title) ? `Section ${s.title}` : s.title}`);

/** The notes with an answer added: at the end of what's under its heading, if that's there already. */
export function withAnswer(notes: string, head: string, answer: string): string {
  const lines = notes.trimEnd().split("\n"), at = head ? lines.findIndex((l) => l.trim() === head) : -1;
  if (at < 0) return [notes.trimEnd(), [head, answer.trim()].filter(Boolean).join("\n")].filter(Boolean).join("\n\n");
  const next = lines.findIndex((l, i) => i > at && /^#{1,6} /.test(l)), end = next < 0 ? lines.length : next;
  const after = lines.slice(end);
  return [lines.slice(0, end).join("\n").trimEnd(), ...(lines.slice(at + 1, end).some((l) => l.trim()) ? [""] : []), answer.trim(), ...(after.length ? ["", ...after] : [])].join("\n");
}
