/** What the server keeps in memory of every book: enough to list it, name its parts and say what's left to read. */
import { size, type Size } from "./pace";
import type { Book, Chapter, Section } from "./types";

type Facts = Pick<Book, "id" | "title" | "author" | "edition" | "reference" | "course" | "programming" | "folder" | "paper" | "article" | "epub" | "calibre">;
export interface Outline extends Facts {
  chapters: (Pick<Chapter, "id" | "label" | "title"> & { sections: Pick<Section, "id" | "title" | "extra">[] })[];
  size: Size;
}

export const outline = (b: Book): Outline => ({
  id: b.id, title: b.title, author: b.author, edition: b.edition, reference: b.reference, course: b.course, programming: b.programming, folder: b.folder, paper: b.paper, article: b.article, epub: b.epub, calibre: b.calibre,
  chapters: b.chapters.map(({ id, label, title, sections }) => ({ id, label, title, sections: sections.map(({ id, title, extra }) => ({ id, title, extra })) })),
  size: size(b),
});
