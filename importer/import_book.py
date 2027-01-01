# /// script
# requires-python = ">=3.11"
# dependencies = ["pymupdf", "pyobjc-framework-Vision; sys_platform == 'darwin'", "numpy", "lxml"]
# ///
"""Work out which book a PDF or EPUB is, then import it.

Usage: uv run importer/import_book.py <book.pdf or .epub, or folder of books or OCR text> <books-dir>
"""
import sys
from pathlib import Path
import pymupdf

def main():
    if len(sys.argv) != 3: sys.exit(__doc__)
    pdf, shelf = sys.argv[1], Path(sys.argv[2])
    import import_albo
    if import_albo.find(pdf): return report(import_albo.Albo(pdf, shelf).run())
    import import_primers
    if import_primers.find(pdf):
        for book in import_primers.run(pdf, shelf): report(book)
        return
    import import_tutorials
    if import_tutorials.find(pdf): return report(import_tutorials.run(pdf, shelf))
    import import_dostoyevsky
    if import_dostoyevsky.find(pdf):
        for book in import_dostoyevsky.run(pdf, shelf): report(book)
        return
    import import_hirschman
    if import_hirschman.find(pdf):
        for book in import_hirschman.run(pdf, shelf): report(book)
        return
    import import_overy
    if import_overy.find(pdf): return report(import_overy.Importer(pdf, shelf).run())
    import import_knowhow
    if import_knowhow.find(pdf): return report(import_knowhow.Importer(pdf, shelf).run())
    import import_orwell
    if import_orwell.find(pdf):
        for book in import_orwell.run(pdf, shelf): report(book)
        return
    import import_hemingway
    if import_hemingway.find(pdf):
        for book in import_hemingway.run(pdf, shelf): report(book)
        return
    import import_camus, import_dorner, import_hazlitt, import_imagined, import_kafka, import_meadows, import_scott, import_taleb, import_toulmin, import_weber, import_weston
    if (books := next((m for m in (import_camus, import_kafka) if m.find(pdf)), None)):
        for book in books.run(pdf, shelf): report(book)
        return
    if import_imagined.find(pdf): return report(import_imagined.Imagined(pdf, shelf).run())
    if import_weber.find(pdf): return report(import_weber.Weber(pdf, shelf).run())
    if import_scott.find(pdf): return report(import_scott.Scott(pdf, shelf).run())
    if import_weston.find(pdf): return report(import_weston.Weston(pdf, shelf).run())
    if import_toulmin.find(pdf): return report(import_toulmin.Toulmin(pdf, shelf).run())
    if import_meadows.find(pdf): return report(import_meadows.Meadows(pdf, shelf).run())
    if import_dorner.find(pdf): return report(import_dorner.Dorner(pdf, shelf).run())
    if import_taleb.find(pdf): return report(import_taleb.Taleb(pdf, shelf).run())
    if import_hazlitt.find(pdf): return report(import_hazlitt.Hazlitt(pdf, shelf).run())
    import import_genealogy, import_sosis, import_tanner, import_tetlock, import_tooze
    if import_tanner.find(pdf): return report(import_tanner.Tanner(pdf, shelf).run())
    if import_genealogy.find(pdf): return report(import_genealogy.Genealogy(pdf, shelf).run())
    if import_sosis.find(pdf): return report(import_sosis.Sosis(pdf, shelf).run())
    if import_tetlock.find(pdf): return report(import_tetlock.Tetlock(pdf, shelf).run())
    if import_tooze.find(pdf): return report(import_tooze.Tooze(pdf, shelf).run())
    import import_abir, import_ancients, import_austen, import_bewketu, import_chekroun, import_elements, import_ethics, import_hanson, import_hobbit, import_ideas, import_james, import_king, import_lolita, import_novels, import_numbers, import_scans, import_short, import_sowell, import_stories, import_words, import_worlds
    if import_king.find(pdf): return report(import_king.King(pdf, shelf).run())
    if import_lolita.find(pdf): return report(import_lolita.Lolita(pdf, shelf).run())
    if import_bewketu.find(pdf): return report(import_bewketu.Beyond(pdf, shelf).run())
    if book := import_novels.find(pdf) or import_ideas.find(pdf) or import_worlds.find(pdf) or import_ancients.find(pdf) or import_ethics.find(pdf) or import_elements.find(pdf) or import_scans.find(pdf) or import_hanson.find(pdf) or import_abir.find(pdf) or import_words.find(pdf) or import_numbers.find(pdf) or import_short.find(pdf) or import_chekroun.find(pdf) or import_stories.find(pdf) or import_sowell.find(pdf) or import_hobbit.find(pdf): return report(book(pdf, shelf).run())
    if import_austen.find(pdf):
        for book in import_austen.run(pdf, shelf): report(book)
        return
    if import_james.find(pdf):
        for book in import_james.run(pdf, shelf): report(book)
        return
    import import_econbooks
    if book := import_econbooks.find(pdf): return report(book(pdf, shelf).run())
    if Path(pdf).is_dir():
        import import_berlin
        if import_berlin.find(pdf):
            for book in import_berlin.run(pdf, shelf): report(book)
            return
        if not any("oromo newspaper reader" in p.parent.name.lower() for p in Path(pdf).glob("*/markdown.md")): sys.exit("Superbooks doesn't know this folder. It can import a folder of Isaiah Berlin's, Dostoyevsky's or Hirschman's books, or the Oromo Newspaper Reader's three parts as Mistral OCR saves them.")
        import import_oromo
        return report(import_oromo.Importer(pdf, shelf / "oromo").run())
    try: doc = pymupdf.open(pdf)
    except Exception: sys.exit(f"Couldn't open {pdf} as a book.")
    opening = " ".join(" ".join(doc[i].get_text() for i in range(min(12, len(doc)))).split()).lower()

    if "the power of logic" in opening and len(doc) == 675: import import_logic as importer; name = "logic"
    elif "lessons in clarity and grace" in opening: import import_style as importer; name = "style"
    elif "handbook of ethiopian languages" in opening.replace("the oxford ", "") and len(doc) == 1415: import import_ethiopian as importer; name = "ethiopian"
    elif len(doc) == 946 and "modern principles of economics" in (doc.metadata.get("title") or "").lower(): import import_economics as importer; name = "economics"      # its text is scrambled
    elif "working with concepts" in opening and len(doc) == 528: import import_concepts as importer; name = "concepts"
    elif "how to think about abstract algebra" in opening and len(doc) == 307: import import_algebra as importer; name = "algebra"
    elif len(doc) == 460 and "strangers in the land" in (doc.metadata.get("title") or "").lower(): import import_higham as importer; name = "higham"
    else: sys.exit("Superbooks doesn't know this book yet. Each book needs its own importer, because every PDF is laid out differently.")

    book = importer.Importer(pdf, shelf / name).run()
    report(book)


def report(book):
    print(f"{book['title']} is in your library: {len(book['chapters'])} chapters, {sum(len(c['sections']) for c in book['chapters'])} sections.")


# Some importers read pages in several processes, and each one loads this file again.
if __name__ == "__main__": main()
