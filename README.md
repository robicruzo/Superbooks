# Superbooks

A textbook reader that runs on your own Mac. Highlight passages, write notes in the margin, do the exercises in place, and pick up where you left off.

## Start it

```bash
superbooks
```

Open the link it prints. Press Ctrl+C in the terminal to stop.

## Set it up on a new machine

You need [Bun](https://bun.sh), and [uv](https://docs.astral.sh/uv/) to import a book.

```bash
bun install && bun link
superbooks import "path/to/book.pdf"
```

Superbooks can import two books, and tells them apart by their opening pages:

- *Style: Lessons in Clarity and Grace*, 13th edition
- *The Power of Logic*, 5th edition

Another book needs its own importer that writes the same `book.json` (see `server/types.ts`), plus a line in `importer/import_book.py`.

## Where things are kept

Books and notes live in `~/.superbooks`, outside this repository. `superbooks.db` holds everything you write, so back up that file. To get your notes as Markdown, open **All notes** and choose **Export as Markdown**.

Importing a book again keeps your notes. Highlights find their words again if the text moved within its paragraph.

## Logic symbols

In the chapters on symbolic logic, buttons under each answer insert symbols. You can also type them:

| Type | Get |
| --- | --- |
| `~` | ∼ |
| `&` | • |
| `\/` | ∨ |
| `->` | → |
| `<->` | ↔ |
| `:.` | ∴ |
| `\E` | ∃ |

After you reveal a suggested answer in *The Power of Logic*, mark the item right or missed. **Missed items** in the sidebar collects the ones to redo.

## Keys

| Key | Does |
| --- | --- |
| `/` or `⌘K` | Search the book, your notes and your answers |
| `←` `→` | Previous or next section |
| `Esc` | Close a note or search |

## Work on it

```bash
bun run dev      # interface at localhost:5173, server on 4400
bun test
bun run check
```

`importer/` turns the PDF into `book.json`, `server/` serves it and stores notes, `web/` is the Svelte interface.
