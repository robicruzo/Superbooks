/** What the server keeps in memory of every book: enough to list it, name its parts and say what's left to read. */
import { drills } from "./drills";
import { size, type Size } from "./pace";
import type { Book, Chapter, Section } from "./types";

type Facts = Pick<Book, "id" | "title" | "author" | "edition" | "reference" | "course" | "programming" | "folder" | "paper" | "article" | "epub" | "calibre" | "slides">;
export interface Outline extends Facts {
  chapters: (Pick<Chapter, "id" | "label" | "title" | "deck"> & { /** How many it has to rehearse, in a primer. */ problems?: number; sections: Pick<Section, "id" | "title" | "extra">[] })[];
  size: Size;
}

export function outline(b: Book): Outline {
  const problems = b.course && !b.slides ? Map.groupBy(drills(b), (d) => d.chapter) : undefined;
  return {
    id: b.id, title: b.title, author: b.author, edition: b.edition, reference: b.reference, course: b.course, programming: b.programming, folder: b.folder, paper: b.paper, article: b.article, epub: b.epub, calibre: b.calibre, slides: b.slides,
    chapters: b.chapters.map(({ id, label, title, deck, sections }) => ({ id, label, title, deck, sections: sections.map(({ id, title, extra }) => ({ id, title, extra })), ...(problems && { problems: problems.get(id)?.length ?? 0 }) })),
    size: size(b),
  };
}
