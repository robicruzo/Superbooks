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
superbooks import "path/to/Style.pdf"
```

The importer is written for one book: the 13th edition of *Style: Lessons in Clarity and Grace*. Another book needs its own importer that writes the same `book.json` (see `server/types.ts`).

## Where things are kept

Books and notes live in `~/.superbooks`, outside this repository. `superbooks.db` holds everything you write, so back up that file. To get your notes as Markdown, open **All notes** and choose **Export as Markdown**.

Importing a book again keeps your notes. Highlights find their words again if the text moved within its paragraph.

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
