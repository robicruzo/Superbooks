# Superbooks

A textbook reader that runs on your own Mac. Highlight passages, write notes in the margin, do the exercises in place, and pick up where you left off.

## Start it

```bash
superbooks
```

Open the link it prints. Press Ctrl+C in the terminal to stop.

## Set it up on a new machine

You need a Mac with [Git](https://git-scm.com) and [Bun](https://bun.sh).

```bash
git clone https://github.com/robicruzo/Superbooks.git
cd Superbooks
bun install && bun link
superbooks
```

The first start builds the app, then prints its link. The library is empty until you add something. Books, notes and papers aren't in this repository: to bring a library from another Mac, stop Superbooks there and copy its `~/.superbooks` folder.

To add EPUBs from the shelf, you also need a Python with lxml and Pillow:

```bash
python3 -m pip install lxml pillow
```

Some Pythons, such as Homebrew's, only allow this in a virtual environment. [What it needs](#what-it-needs) says how to point Superbooks to one.

To have books read aloud, on a Mac with an Apple chip, you need [uv](https://docs.astral.sh/uv/) and about 1 GB:

```bash
superbooks voice on
```

### Update it

In the same folder:

```bash
git pull && bun install && bun run build
```

Then restart Superbooks. If it runs in the background, `superbooks autostart on` restarts it.

### Books with their own importer

These need [uv](https://docs.astral.sh/uv/):

```bash
superbooks import "path/to/book.pdf"
```

Superbooks can import these books, and works out which one you gave it:

- *Style: Lessons in Clarity and Grace*, 13th edition
- *The Power of Logic*, 5th edition
- *The Oxford Handbook of Ethiopian Languages*, 2023
- *Modern Principles of Economics*, 3rd edition (needs a Mac: some lines are stored as pictures, and macOS reads them)
- *Working with Concepts: Foundational Essays by David Collier*, 2026
- *How to Think About Abstract Algebra*, 2021
- Dostoyevsky's *Crime and Punishment* (tr. Oliver Ready) and *The Gambler and Other Stories* (tr. Ronald Meyer), from Penguin's EPUBs, *The Brothers Karamazov* and *The Idiot* (tr. Michael R. Katz), from Liveright's, and *Notes from Underground* (also Katz's), from Norton's. Give it any of the files, or a folder that holds them: `superbooks import "Dostoyevsky, Fyodor"`
- Albert O. Hirschman's *Exit, Voice, and Loyalty* and *The Rhetoric of Reaction*, from Harvard's EPUBs. Give it either file, or a folder that holds them
- John Higham's *Strangers in the Land*, second edition, from the Internet Archive's scan (the 460-page PDF, not a text file made from it). The pages are pictures, so the Mac reads them again. That takes about five minutes the first time, and needs a Mac
- Richard Overy's *Blood and Ruins*, from Penguin's EPUB
- J. Adam Carter and Ted Poston's *A Critical Introduction to Knowledge-How*, from Bloomsbury's EPUB
- George Orwell's complete works, from Delphi Classics' EPUB. The one file becomes eleven books in a folder of their own: the six novels, the three memoirs, the poems, and the essays
- Ernest Hemingway's complete works, from Delphi Classics' EPUB, as seventeen books in a folder of their own: the seven novels, four books of stories, *The Fifth Column*, the poems, *Death in the Afternoon*, *Green Hills of Africa*, *A Moveable Feast* and the journalism
- Jane Austen's complete works, from Delphi Classics' EPUB, as fourteen books in a folder of their own: the six novels, *Lady Susan*, *The Watsons*, *Sanditon*, the juvenilia, the letters, ten essays on her, her nephew's *Memoir* and the family's *Life and Letters*
- John Steinbeck's *East of Eden*, Alexandre Dumas's *The Count of Monte Cristo* (tr. Robin Buss, Penguin Classics) with its introduction and notes, and Victor Hugo's *Les Misérables* (tr. Isabel F. Hapgood, Project Gutenberg) with its illustrations and notes, each from its EPUB
- Bewketu Seyoum's *ከአሜን ባሻገር*, in Amharic, from an EPUB made with Mistral's OCR, with its photographs and notes
- Berhanu Dinke's *አልቦ ዘመድ*, in Amharic. Give it the folder that holds the corrected text of its scan: `superbooks import scan-albo`
- Albert Camus's collected works, from Delphi Classics' EPUB, as eleven books in a folder of their own: the three novels, the stories, the plays, the essays, *The Myth of Sisyphus* and *The Rebel*
- Henry James's complete works, from Delphi Classics' EPUB, as fifty-one books in a folder of their own: the novels, the tales, the plays, the travels, the essays, the memoirs, the letters, and what others wrote on him
- Franz Kafka, from an EPUB that joins four editions, as four books in a folder of their own: *The Trial*, *The Castle*, *Amerika* and *The Complete Stories*
- *Imagined Communities* by Benedict Anderson, revised edition, 2006, from its EPUB
- Max Weber's *Politics as a Vocation*, translated by H. H. Gerth and C. Wright Mills, from the Internet Archive's EPUB
- James C. Scott's *Seeing Like a State*, Yale's Veritas edition of 2020, from its EPUB
- Anthony Weston's *A Rulebook for Arguments*, Hackett's fifth edition, from its EPUB
- Stephen Toulmin's *The Uses of Argument*, Cambridge's updated edition of 2003, from an EPUB made out of a PDF
- Donella Meadows's *Thinking in Systems*, from Chelsea Green's EPUB
- Dietrich Dörner's *The Logic of Failure*, from an EPUB that is an uncorrected scan
- Nassim Nicholas Taleb's *Skin in the Game*, from Allen Lane's EPUB
- Friedrich Nietzsche's *On the Genealogy of Morality*, Cambridge's revised student edition of 2007, from its PDF, and Michael Tanner's *Nietzsche: A Very Short Introduction*, from Oxford's EPUB. Both go in a folder called Friedrich Nietzsche
- Cliff Sosis's *Too Weird to Believe, Too Plausible to Deny*, from its EPUB
- *Counterfactual Thought Experiments in World Politics*, edited by Philip E. Tetlock and Aaron Belkin, from its EPUB
- Adam Tooze's *The Wages of Destruction*, from its EPUB
- Six introductions to economics, in a folder called Economics: *Economics Without Illusions* by Joseph Heath, *Economics: The User's Guide* by Ha-Joon Chang, *Good Economics for Hard Times* by Abhijit V. Banerjee and Esther Duflo, *The Worldly Philosophers* by Robert L. Heilbroner and *Economics in One Lesson* by Henry Hazlitt, from EPUBs, and *The Market System* by Charles E. Lindblom, from a PDF
- Leo Tolstoy's *War and Peace* (tr. Anthony Briggs), from Penguin's EPUB
- F. A. Hayek's *The Road to Serfdom* (The Definitive Edition, ed. Bruce Caldwell), from Chicago's EPUB
- Raymond Aron's *The Opium of the Intellectuals* (tr. Terence Kilmartin), from Transaction's EPUB
- John Lewis Gaddis's *The Landscape of History*, from Oxford's EPUB
- Peter Zeihan's *The End of the World Is Just the Beginning*, from its EPUB
- Branko Milanović's *Capitalism, Alone*, from Harvard's EPUB, in the Economics folder
- Eckart Frahm's *Assyria: The Rise and Fall of the World's First Empire*, from its EPUB
- Two of the Cambridge Elements, from their PDFs: Jacob McNulty's *Hegel and Marx* and Botakoz Kassymbekova's *Imperial Innocence*
- David Papineau's *Causation: Science, Statistics and Metaphysics*, from the PDF of the author's preprint
- Helen Sword's *The Writer's Diet*, from the Internet Archive's scan. The test passages keep the five pencil colors that mark their verbs, nouns, prepositions, ad-words and waste words
- Joseph L. Graves Jr.'s *The Emperor's New Clothes: Biological Theories of Race at the Millennium*, from the Internet Archive's scan
- Eric H. Cline's *1177 B.C.: The Year Civilization Collapsed*, from Princeton's EPUB, and Roderick Beaton's *The Greeks: A Global History*, from its EPUB
- Bernard Williams's *Ethics and the Limits of Philosophy*, from Routledge's PDF, with A. W. Moore's commentary
- Herbert M. and Della Hanson's *For God and Emperor*, from the Internet Archive's scan. The photographs bound into the middle are gathered at the end
- Mordechai Abir's *Ethiopia: The Era of the Princes*, from the Internet Archive's scan. The first import reads every page twice and takes some minutes
- Amélie Chekroun's *The Conquest of Ethiopia*, from the English EPUB of our own translation. The translation and what builds the EPUB are in `~/.superbooks/translations`
- Simon Blackburn's *Think*, from the Internet Archive's scan. As with Higham, the first import takes some minutes
- Stephen King's *On Writing*, from Scribner's EPUB
- Vladimir Nabokov's *Lolita*, from an EPUB that had lost some 800 of its dashes. `importer/lolita_repairs.py` puts them back
- Tolstoy's *The Death of Ivan Ilyich and Other Stories* (Penguin Classics), from its EPUB. The file has no cover, so the importer draws one
- *The Portable Edgar Allan Poe* (ed. J. Gerald Kennedy), from Penguin's EPUB, with the turned-over lines of verse made whole
- Natsume Sōseki's *Botchan* (tr. J. Cohn) and Daniel Keyes's *Flowers for Algernon*, from their EPUBs
- J. R. R. Tolkien's *The Hobbit*, from an EPUB that is an uncorrected scan. The importer mends its dashes, quotation marks and the misread words that were found
- Thomas Sowell's *Basic Economics*, fourth edition, in the Economics folder, and *The Thomas Sowell Reader*, from Basic Books' EPUBs
- Lane Greene's *You Are What You Speak* and *Talk on the Wild Side*, James Turner's *Philology*, and *Roget's Thesaurus of Words for Writers*, from their EPUBs
- Charles Wheelan's *Naked Economics* and *Naked Money*, in the Economics folder, and David Spiegelhalter's *The Art of Statistics*, from their EPUBs
- Five of Oxford's Very Short Introductions: Ritchie Robertson's *Kafka* and Jonathan Culler's *Literary Theory*, from their PDFs, and Roger Scruton's *Kant*, David Miller's *Political Philosophy* and Steve Bruce's *Sociology*, from EPUBs. *Kafka* goes in the Franz Kafka folder, and the rest in one called Very Short Introductions
- Isaiah Berlin's works, ten of them. Give it the folder that holds them: `superbooks import berlin`
- *Oromo Newspaper Reader, Grammar Sketch, and Lexicon*, 1996. Give it the folder that holds the three parts as Mistral OCR saved them: `superbooks import "Oromo newspaper reader"`

- Your course primers. Give it one primer, or the folder that holds them: see [Courses](#courses)
- A programming tutorial built with Quarto or mdBook. Give it the tutorial's folder: see [Programming](#programming)

Any other EPUB can be added [from the shelf](#adding-an-epub-from-the-shelf). Another PDF needs its own importer that writes the same `book.json` (see `server/types.ts`), plus a line in `importer/import_book.py`.

## Adding an EPUB from the shelf

Press `A` on the shelf, click **Add book**, or drop an EPUB on the page. It opens as it will look in the reader, under a bar with its title, author and folder. `⌘↵` adds it. Nothing joins your library before that, and your EPUB file isn't changed. An EPUB you leave without adding waits on the shelf until a week after you last opened it. If files are missing from it, or a picture had to move below its paragraph, the bar says so.

To leave out what you don't need, such as the title page or the contents, point at a chapter or section in the sidebar and click its ×. The × on a chapter removes all of it. Notes and the EPUB's cover still work when their pages are removed, and `⌘Z` brings a section back.

To make one page of several sections, click **Select sections** in the sidebar, tick them and click **Join**. A tick on a chapter takes all of it, and Shift-click takes everything in between. The sections have to follow each other. Their headings stay in the text. A whole chapter keeps its name, and numbered sections are named after the first and last, such as "3–5".

**Cover** offers six designs in twelve colors, drawn from the title and author, beside the EPUB's own cover if it has one. The same title, author, design and color always give the same cover. `importer/covers.py` draws them, and also gives a book without a cover one of its own.

If a paragraph came out as the wrong thing, press `C`, move to it with `↑` and `↓`, and press `↵` to say what it is. Where others in the book are set the same way, the menu offers to change those too and lists them first. `⌘Z` takes a change back. Right-clicking a paragraph opens the same menu.

### From Calibre

**From Calibre** on the shelf shows the EPUBs in the [Calibre](https://calibre-ebook.com) library on this computer. A click on a book opens its EPUB as a preview, with the title, author and cover it has in Calibre. Books with only a PDF are on a page of their own, in [Documents](#documents). A book that's already here says **In your library**, and **Hide books you have** leaves those out. What you add or change in Calibre shows when you come back to the page.

Superbooks reads Calibre's `metadata.db` and the files beside it, whether Calibre is open or not, and never changes them. It finds the library that Calibre last opened. To name another, put `{ "calibre": "path/to/library" }` in `~/.superbooks/import.json`.

### What it needs

This needs a Python with lxml and Pillow. A classifier that tells quotes, verse, captions and notes apart is optional, and needs a Python with NumPy:

```bash
superbooks model path/to/classifier
```

That copies the classifier to `~/.superbooks/models`. Without one, the EPUB's own markup decides. Superbooks looks for the two Pythons itself. To name them, put `{ "reads": "path/to/python", "counts": "path/to/python" }` in `~/.superbooks/import.json`: `reads` is the one with lxml, and `counts` the one with NumPy.

Your corrections are kept in `~/.superbooks/corrections`, one file for each book. Nothing is trained on them by itself.

## Picking up where you left off

The top of the library shows the last four books or articles you were reading. Each opens at the paragraph you were on. A book joins the row once you've spent 15 seconds in a section or moved through it by sentence, so a quick look doesn't count, and leaves it when it's finished.

## Tabs

Every book, primer or article you open gets a tab across the top, beside **Library** and **Courses**. A tab keeps the page and paragraph you were on, and the tabs are still there after a restart. Opening a book that has a tab goes to the tab.

- `⌘`-click a book, or a link to another book, to open it in a tab behind the page you're on.
- `⌥1` to `⌥9` go to a tab. A middle click closes one.
- The tabs hide while you read one sentence at a time, full screen or as slides.

### Side by side

To compare two things, point at a tab and click **Open beside**, or `⌥`-click any link: a book next to its endnotes, a translation next to the original, a chapter next to a note. The same book can be in both halves.

- Drag the line between the halves to change their widths. A double click makes them equal.
- Tabs, links in the strip and keys go to the half you clicked last. Going to a tab that the other half shows takes you to that half.
- The × at the end of the strip closes the right half. Closing the tab of a half closes that half.
- The two scroll on their own. Only one reads aloud at a time, and reading time is counted once. With one book in both, your place in it is the left half's.
- A window narrower than 900 pixels shows only the half you were in, until you make it wider.

## Courses

**Courses** lists your course primers and lecture slides by term, apart from the library's shelves. You can search them from the library, and they count in **Reading time**.

The Quarto files stay the master. To bring in a primer, or what you've changed in one, render it with Quarto and import it (again):

```bash
superbooks import "FablePrimers copy"
```

- Your notes, highlights and answers stay on their paragraphs when you import a primer again, also when paragraphs around them were added, moved within the section or reworded. If you delete a paragraph from a primer, its highlight stays in **All notes**.
- Each solution stays covered, with a box for your own try. Mark yourself right or missed: what you missed collects under **Missed items**.
- Definitions become flashcards at the end of their chapter. While they're on the screen, `Space` shows a definition, `→` is **I knew it** and `←` is **Not yet**.
- Formulas are text. A highlight takes a formula whole, and an export writes it as LaTeX.
- **Copy**, on a piece of code, leaves out what the code printed. Code doesn't run here.
- Exam reviews come after the chapters. A few lines before a chapter's first heading share a page with its first section.
- To add a course, add its code, title and term to `COURSES` in `importer/import_primers.py`.

The importer reads the rendered pages in `_book`. It needs `quarto` for the formulas, and Xcode's command line tools to draw flowcharts.

### What's due

The top of **Courses** is your week: what's overdue, then seven days from today with your classes and deadlines, then the exams after that and everything later. Tick things off there. When something is due today or tomorrow, a line in the library says so.

- **Brightspace** brings in your deadlines. Paste your private calendar link once (in Brightspace: **Calendar**, then **Subscribe**), and they're updated when you open Courses, at most every half hour, or when you choose **Update now**. Or add a calendar file (`.ics`) whenever you like. Dates your instructors move are moved here too, and your ticks and chapters stay.
- The link works like a password. It's kept in `~/.superbooks/calendar.json`, which only you can read, and is used only to fetch the calendar. **Forget the link** deletes it and keeps the deadlines. To make the old link useless, get a new one in Brightspace.
- What's already past when it comes goes under **Done**. When something becomes available, or stops being, is left out, and surveys are shown quietly.
- Courses are matched by name. What's due in the first three weeks of a term can belong to a course from the term before, as with a Fall paper due in January. If one is wrong, choose the right one under **Brightspace**.
- **Add what's due** is for what Brightspace doesn't have. You can edit those freely. Of what came from Brightspace, you choose the kind and the chapters.
- Under **Details** or **Edit**, tick the chapters or decks to read for it. You then see how many are left and how long they'll take. A **Reading** is done once its chapters are, and a quiz or an exam once it's over, unless you tick or untick it yourself.
- **Class times** holds when and where each course meets, since calendars from Brightspace don't say.

### Rehearsing for an exam

**Rehearse**, beside an exam, makes practice out of its course's primer. Tick the chapters that are on the exam, and they're saved with it. A course with no exam to come has **Rehearse for an exam** under its primer.

- Choose 5 problems, 10 or all of them. Ones you missed come first, then ones you haven't tried, spread across the chapters, then ones you got right, the longest ago first. In each group, problems from exams go before the others. Flashcards you don't know yet are a warm-up, at most as many as the problems you chose.
- Problems come one at a time, without saying which chapter they're from. Work on paper or type, press `Space` for the solution (`⌘↵` from the box), then `→` if you got it right or `←` if you missed it. `Esc` leaves the box. What you type isn't kept after that.
- A missed problem comes back once before the end, but the first answer is the one that counts. The marks are the ones in the primer.
- You can leave and go on later, in the same browser. At the end, each chapter has its score, the weakest first.
- A problem that goes on from another shows that one too. Solutions whose question can't be found are left out, as are answers to a whole list of short questions.

### Lecture slides

Drop PowerPoint decks (`.pptx` or `.pptm`) on **Courses**, or press `A` there. Choose the course or name a new one, look the slides over, and press `⌘↵`. Nothing is added before that, and your decks aren't changed.

A course works like a folder: its primer comes first, with its decks under it. In the primer, they're listed under its chapters. A course can also have only decks. Each deck has a section for each topic, and its own notes, highlights and progress.

- Slides that are in the course already, or in another deck you're adding, are marked **Repeated** and left out unless you tick them. So are slides the deck hides.
- Titles, bullets, tables, code, formulas and pictures become text you can highlight and search. Speaker notes sit under their slide. Animations, sound and video don't come along.
- Arrows, charts and other drawings can't be read from the deck. To see them, export the deck as a PDF in PowerPoint, one slide to a page, and drop that too. Drawn slides then show their picture, and under each of the others **Slide 5**, say, opens it. Without the PDF, a line says that the drawing isn't there.
- To bring in a newer version of a deck, drop it again. It replaces the one in the course with the same file name, and for another name you choose which. Notes and highlights stay on the paragraphs that are still there. If a paragraph is gone, its highlight stays in **All notes**.
- Decks you don't add wait on **Courses** for a week.
- **Rename or move**, at the bottom of a deck's sidebar, gives it another name or puts it in another course. **Delete deck** takes out only that one.
- Importing a primer again, or deleting it, doesn't touch its course's decks.

It needs Python with `lxml` and `Pillow`, like adding an EPUB. A deck with a password, or an old `.ppt`, can't be read: save it as `.pptx` first.

## Programming

**Programming** lists your tutorials on languages and libraries, apart from the library's shelves, in the same way as Courses.

The tutorial's own files stay the master. To bring one in, or what you've changed in one, build it (`quarto render` or `mdbook build`) and import it (again). Your notes stay on their paragraphs, as with primers.

```bash
superbooks import gleamings
```

- A question to predict or review has a box for your own try, and its answer stays covered until you ask.
- "Try it" exercises have a box under each question. Code you type there isn't run.
- **Copy** leaves out prompts and what the computer printed.
- A skill map remembers your levels, and shows the same ones at the end of each chapter.
- A tutorial is named by what its title or description says it's about. That's the list `ABOUT` in `importer/import_tutorials.py`.

## Reading one sentence at a time

Press `F` in any section, or choose **Read one sentence at a time** in the sidebar. The sentence you're on stays lit and the rest of the page goes faint.

| Key | Does |
| --- | --- |
| `Space` or `→` | Next sentence |
| `←` | Previous sentence |
| `↑` | Start of the paragraph, then the paragraph before |
| `N` | At the end of a paragraph, write down its point in the chapter's notes |
| `P` | Turn the stop after each paragraph off or on |
| `B` | Bigger or normal text |
| `G` | Set a goal: 5 or 10 paragraphs, or 5 or 15 minutes |
| `;` | Read the note the sentence refers to, and close it again |
| `Esc` | Leave |

After a paragraph of some length, all of it lights up, so you can check that you got its point. If you'd rather go straight on, press `P`; `N` then works on a paragraph's last sentence. Click any sentence to go to it. Figures, tables, formulas and verse each count as one step. Footnotes are skipped; press `;` or click a note's number to read it.

If a sentence has several notes, `;` opens them together. `Space`, `←` and `→` close them too. Choose the size of the window and of its text in **Settings**, under **Text of your books**. `↑` and `↓` move through a note that's too long for its window. A voice that's reading waits, and goes on from the same word when you close the note.

With a goal, the top corner shows how far you are while you move the mouse, and reading stops at the end of a paragraph once you meet it. `Space` then reads as much again and `Esc` stops. The clock runs only while you're reading this way. The goal starts afresh each time you open the app, until you choose **no goal**.

Each section remembers the sentence you stopped at. That place and your choices with `P`, `B` and `G` are kept in your browser, not in `superbooks.db`.

## Saying what a section was about

At the end of a section, choose **Ask me what each section was about**, or press `A` there when reading by sentence. From then on, each section of that book ends with the question. Your answer goes into the chapter's notes under the section's title when you go on. Leave it empty to skip.

By sentence and on slides, the text is hidden while you answer. `Return` saves and goes on, `Shift` `Return` starts a new line, and `Esc` brings the text back. Sections under 200 words, indexes and reference books don't ask. The choice is kept in your browser for each book, with one for all articles.

## Reading the page full screen

Press `D` in any section, or choose **Read the page full screen** in the sidebar. The whole section fills the screen, with no scroll bar, tabs or sidebar. Scroll it as you like: all the text can be read.

`Space` lights the first sentence in view, and the keys of the other two ways of reading work from there, except `B`. The page keeps still while the lit sentence is well in view. Scroll away from it and the light goes out; `Space` then lights what's in view and `←` goes back to where you were.

`R` hides the text you're not on, `T` shows what you've read, and the choices for hidden text in **Settings** count here too. While text is hidden, it stays hidden as you scroll. `+` and `-` change the size, which is kept apart from the slides'. `S` goes to slides and back to the page with `D`. `Esc` or `D` leaves, where you are.

## Reading as slides

Press `S` in any section, or choose **Read as slides** in the sidebar. The page fills the screen and shows one paragraph at a time, in large text. The keys are the ones above, except `B`. `+` and `-` change the size of the text. `Esc` or `S` takes you back to the page, where you left off. Move the mouse to see the keys listed; they hide when it’s still.

`R` hides the sentences that aren’t lit, so that only the one you’re on can be read. Press it again to show them, or hold it to see them only until you let go. While they’re hidden, `T` shows the ones you’ve already read, in faint text, and hides only what’s still to come. Both choices are remembered.

To go a line at a time instead of a sentence, choose **A line** in **Settings**, under **Text on slides**. `Space` and `←` then move by line. The lines break in the same places at every slide size. Pictures, tables and code still show whole, and the choice holds whether or not the rest is hidden.

Choose what stands in for the hidden text there too: bars, nothing, a ■ where the paragraph ends (there from the start, or only at the last sentence or line), or a box around the paragraph. The choice is kept in your browser.

A paragraph of more than 100 words is split between sentences, and the corner shows which part you're on (1/2). Headings stay with the paragraph after them, and pictures and tables with their captions. If a table is too tall for the screen, `Space` moves down it first.

## Listening

Press `L` in any section, or choose **Listen** in the sidebar. Reading starts at the paragraph you're on. The sentence being read is marked, and the page follows it. This needs a Mac with an Apple chip and a one-time setup:

```bash
superbooks voice on
```

It downloads about 1 GB. After that everything runs on your Mac, offline, and nothing you read is sent anywhere. `superbooks voice off` removes the voice and all the audio.

- Click a sentence to go on from there. If you scroll away the page stays put, and the player has a link back.
- The player at the bottom has pause, back and forward a sentence, speed and a time to stop, and says about how long is left of the section. `,` says the sentence again from its beginning; pressed right away again, it goes to the one before, even in the section before. `.` goes to the next one, and `<` and `>` change the speed. `L` pauses and goes on too, and so do your keyboard's media keys. After a pause of half a minute or more, the voice goes a few words back, so that you can pick up the thread.
- It works by sentence, on slides and full screen too. `L` starts at the lit sentence, and the light moves with the voice. Step or click, and the voice goes there. It doesn't stop after paragraphs, but it does when you meet a goal. The voice passes over pictures and tables; step onto one and it waits until you press `L`. If you show a line at a time, the whole sentence shows while it's read.
- `H` puts a color on the line being read, by sentence, on slides and full screen. It moves down with the voice, and the rest of the sentence stays lit. It's also in **Settings**, under **Listening**.
- `W` picks the word you've just heard, and the voice waits. Without the voice, it's the first word of the sentence or line that's lit. `←` and `→` go to another word, `↑` and `↓` to another sentence. `V` adds the word to your vocab, `E` shows where it came up before, `S` fixes how it sounds, and `Tab` goes to the highlight colors. When you're done, or press `Esc`, the voice goes on from the very point where it stopped. A new sound counts from the next sentence.
- At the end of a section it goes on to the next, introductions too, but not into notes, bibliographies or an index. Those have the button as well, if you want them. You can open other pages, or another book, while it reads.
- Your place is kept as you listen, for reading as well. If you reload the page, divide the window or come back another day, the player waits at the very point where the voice stopped. Close the player to be done with it. A time to stop is kept too, until it has passed.
- What's written short is said in full: `Henry VIII`, `World War II`, `c. 1850`, `cf.`, `1914–18`, `5 km`.
- Headings and text are read. Note numbers are skipped, and so are footnotes, pictures and their captions, tables, code, equations, exercises, proofs and solutions. Words in scripts other than Latin and Greek are left out.
- Listening doesn't mark a section complete.

If a word sounds wrong, select it and choose **Fix how it sounds**. Write it the way it sounds, like `denyed` for `denied`, choose **Hear it** or **In its sentence** to try, then save. If it was being read, that sentence is read again with the new sound. It counts in every book, and for the word with an *s* too. A name in capitals, like `US`, counts only in capitals.

**Settings**, under **Listening**, has five voices, and the list of the words you've fixed, where you can add names too: write `Argobba`, then the way it sounds. Audio is kept once it's made, about 30 MB for an hour, so it plays at once the next time. Settings shows how much there is and can clear it.

## Theme and color

**Settings** is in the library, in sections: theme and color, text of your books, listening, reading by sentence, text on slides, library size, and language. **Library size** shows how much room your books, papers, articles and notes take, and what the search index, saved audio and deleted books add. Each has its own address, so you can keep a link to it.

Under **Theme and color**, choose light or dark, a background (plain, cream, slate, or black and white) and a color for section titles, buttons, your progress and your bookmarks. Each background and color has a light and a dark version. The choices are kept in your browser. Highlights, links and code keep their own colors.

## Font and size

The theme, and the choices you make with `P`, `B`, `R` and `T`, are in **Settings** too. A key and its setting are the same choice, so changing one changes the other. Your other windows, and the other half of a split one, follow without a reload.

**Text of your books** has the font and size of your books' text, with a **Default** button for each. They apply to every book, article and primer. Slides use the font but fit the size to the screen; change that with `+` and `-`. The fonts come with your Mac, except Libron, which is listed only if you've installed it. The choice is kept in your browser.

## Folders

Choose **New folder** in the library, name it, and tick the books to put in it. Open a folder to add or remove books, rename it, delete it, or make another folder inside it.

- A book is in one folder at a time, so adding it to a folder moves it there.
- Deleting a folder never deletes books. What it holds moves up a level.
- Folders that came with an import work the same way. Your arrangement is kept in `superbooks.db`, so importing a book again doesn't undo it.

A shelf with more than 20 books and folders goes on over pages. The numbers above and below it turn them. Vocab, Papers, Documents, Articles, Highlights and Reading time have the same numbers once their lists are long, 50 words or 20 of the others to a page. **Sort by**, on the right, puts books in order of title, author, date added, last read, length, time left or time spent. Choose the words beside it to turn the order around. The choice covers the library and every folder, and is kept in your browser.

## Favorites and tags

To delete a book, open it and choose **Delete book** at the bottom of its sidebar. **Undo** in the library brings it back with your notes and highlights. Until you delete it yourself, it stays in `~/.superbooks/.trash`.

The star on a cover, or beside a book's title when it's open, makes it a favorite. A book can also have any number of tags. Add them under its title, or choose **Tags** in the library to put one on many books at once, rename it or delete it.

- The row above the shelves shows **Favorites** and your tags. Pick one to see its books from every folder, and another to see only the books with both. The number is how many books you'd get. The count beside **Sort by** is every book you have, or the ones with what you picked.
- Searching for a tag's name finds its books too.
- Capitals don't make a new tag: "philosophy" joins "Philosophy".
- Both are kept in `superbooks.db`, so importing a book again doesn't undo them. Courses, Programming and articles don't have them.

## Highlights

**Highlights**, at the top right of the library, gathers everything you've highlighted in books, articles and papers, with the notes you wrote on it. Click one to go to its place, and come back to where you were in the list.

- Search looks through the highlighted words, your notes on them, and the titles of the book and section. When one is left, `Enter` opens it.
- Choose one book, article or paper from the list, or pick colors and tags. With two colors you see both; with two tags, only what has both.
- **Newest first** lists them by month. **Title** puts each book's together, in reading order.

## Bookmarks and going back

Point at a chapter in the sidebar and click its ribbon to bookmark it. Your bookmarks are listed above the contents; click **Bookmarks** to fold the list away. They're kept in `superbooks.db`.

The button with three lines, at the top left of a book, hides the sidebar with its table of contents and brings it back. So does `M`. It stays that way in every book until you change it. Other open windows keep theirs as they are, and a new window starts with your last choice. In a narrow window the contents open over the page.

The arrows at the top of the sidebar go back to the page you were on before in this book, at the place where you left it, and forward again. Point at one to see where it leads. Each book has its own, for as long as its tab is open in this window.

## Reading time

The sidebar shows how long the book will still take you, how long you've spent on it, and how long one of its paragraphs takes you. **Reading time**, at the top right of the library, lists this for every book, with your words a minute beside the average reader's.

- Time left starts from 238 words a minute, the average for adults reading nonfiction in English (Brysbaert, 2019). It moves to your own pace as you read, first in all your books and then in each one.
- The clock runs while a section is open and on the screen. After three minutes without a key, a scroll or a movement of the mouse, it takes it that you've left, and doesn't count the gap.
- By sentence and on slides, each paragraph is timed. On the page, a section is timed when you choose **Complete and continue**, or **Finish book**. What was skipped through isn't counted towards your pace.
- Below **Next**, at the end of a section, is about how long the next one will take. It's left out where the next one has exercises.
- Footnotes, exercises, solutions, what code prints, front matter and indexes aren't part of the time left. Reference books show only the time you've spent.
- Nothing from before this was added is included. The times are kept in `superbooks.db`.

## Exporting

**Export**, in the library or a folder, downloads a zip with one Markdown file for each book, in the same folders. Choose **Notes and highlights** for the books you've written in, or **Full text** for the books themselves. From the library, both include your articles. In the full text, notes become footnotes, and a picture leaves only its description.

## Earlier mentions

Select a name or a short phrase while reading and choose **Earlier mentions** to see where it came up before: the first time, then the latest. Nothing from your paragraph on is looked at, so it can't give away what's ahead. Choose a passage to go to it; the back arrow brings you back. While reading by sentence the passages are only shown, so that you keep your place. A capital counts, so "Will" doesn't find "will".

## Vocab

Select a word or short phrase while reading and choose **Add to vocab**. On a Mac, its meanings come from the Mac's own dictionary; pick one or write your own. The word is saved with its sentence and a link back to it. **Vocab**, at the top right of the library, has the whole list.

- **Flashcards** and **Multiple choice** share one schedule. A word comes back after 1 day, then 3 days, 1 week, 2 weeks, 1 month and 3 months. Miss it and it's back the next day. The day changes at 4 in the morning.
- A sitting has at most 10 words. Imported words start as new and come in five a day; you can ask for more.
- **Already know it** takes a word out of the schedule and keeps it in the list.
- **Import** reads CSV files and Anki's **Notes in Plain Text**. You match the columns and see the first words before anything is saved. Words already in the list are left as they are, and missing meanings are looked up.

| Key | Does |
| --- | --- |
| `Space` | Show the meaning, or go to the next question |
| `→` or `Space` | Once the meaning shows: I knew it |
| `←` or `Shift` `Space` | Once the meaning shows: Not yet |
| `1` to `4` | Choose an answer |

## Articles

**Articles**, at the top right of the library, keeps articles from the web. Choose **Add article** and paste the link. Superbooks fetches the page, and you check the text before saving. Click a line in the preview to leave it out.

- For The Economist, The Atlantic, the Financial Times, The New York Times, Bloomberg and The Wall Street Journal, a box opens for the article's text. In Firefox, turn on Reader View (`⌥⌘R`), select all, copy, and paste it there. The site and the original link come along with the text, so you can also choose **Paste the text instead** without a link. The same box opens for any other site that refuses or sends only the start of an article.
- Superbooks fetches pages without your sign-ins and never reads your browser's.
- Only the text is kept. Where it recognizes a chart, a line links to the original.
- Focus mode, highlights, notes and **Add to vocab** work as they do in books.
- Finishing an article moves it to the **Archive**, which you can search. Deleting one also deletes your highlights and notes on it. Words you saved from it stay in Vocab.

## Papers

**Papers**, at the top right of the library, is a catalogue of journal articles and other papers. Paste a DOI, or a link with one in it, and choose **Add paper**. The title, authors, journal and the rest are filled in.

For a book, paste its ISBN and choose **Find book**. You see the title, authors, publisher and year first, then choose **Add this book** or **Cancel**, since an ISBN is sometimes on record as a different book.

To read a paper here, drop its PDF on the page, or choose **Add PDFs**. Superbooks looks for the DOI on its first pages and fills in the details. If it finds none, the paper is added with its title as best it can tell, and you can paste the DOI there. For a paper that's already in the catalogue, drop the PDF on its page.

The PDF opens as its real pages, in a tab, at the place you left it:

- Select text to highlight it, add a note, or choose **Quote in notes**, which copies it into the paper's notes with a link back to the spot. Click a highlight to change or remove it.
- Your notes and highlights are beside the pages. **Notes** hides them. In a narrow window they cover the pages, and `Esc` leads back.
- `⌘F` finds words in the paper, and the library's search covers its text. **Dark pages** turns the colors over.
- A link to a reference or figure leaves a **Back to page** button.
- **Contents** lists the paper's sections beside the pages, from the PDF's own contents or, without one, from its headings.
- Focus mode, slides and redaction don't work on PDFs. A scan can be read, but its text can't be selected or searched. A PDF locked with a password can't be added.

### Documents

**Documents**, the second tab on the Papers page, is for PDFs you read but don't cite, such as reports, manuals and handouts. They open in the same reader and have the same notes, highlights and groups.

- A PDF goes to the tab you add it from. Superbooks doesn't look up a document, so nothing is sent to doi.org.
- **From Calibre** lists the books in Calibre that have a PDF and no EPUB. A click copies the PDF into Documents, with its title, authors, year and ISBN, and opens it. Nothing is looked up.
- A document has a title, authors, a year and, for a book, an ISBN. It has no citation, isn't offered after `[@`, and isn't in **Export BibTeX**. A note that cited it before it was moved still has it in its own BibTeX. `@` and `[[` still link to it.
- **Move to Documents** and **Move to Papers**, in **Details**, keep its notes, highlights and links. A paper's journal and other details are kept too, for if you move it back.

### The text view

**Text** shows the same paper as one column in your font and theme, with **−** and **+** for the size of the text:

- Running headers and page numbers are left out, broken words and paragraphs are put back together, and footnotes are set apart after the text of their page.
- Figures, tables and equations are shown as pictures of the page.
- The numbers beside the text are the PDF's pages. Click one, or a picture, to see it as it was printed. **Pages** and **Text** keep the same place.
- To highlight, go back to **Pages**.
- The text is worked out from the PDF each time it's opened, so it can have mistakes, and the PDF itself is never changed. A scan, or a PDF whose text is too mixed up, has no text view, and Superbooks says so until you close the line.

### Groups and citations

Groups work the way tags do for books. A paper can be in several, and papers and documents can share one. Choose **Groups** to make one and tick what goes in it, or **Add to a group** on a paper's page. Pick a group above the list to see its papers. The search in **Groups** finds journals too.

To cite a paper in any of your notes, type `[@` and choose it. The name of a group finds the papers in it. The note keeps its key, as in `[@schotter-2014]`, and shows *(Schotter et al., 2014)*, which opens the paper.

- Move the cursor into a citation to change it. `[@schotter-2014, p. 12]` adds a page, `[@schotter-2014; @rayner-1998]` cites two papers, `[see @schotter-2014]` puts a word before it, and `[-@schotter-2014]` leaves out the names.
- The papers a note cites are listed under it in APA, Chicago or MLA, ready to copy or to export as BibTeX. In the text, a citation is always the names and the year.
- A key that none of your papers has shows in red.
- This is Pandoc's own way of writing citations, with the same keys as the BibTeX file, so Pandoc can turn a note and its `.bib` into a document.

About the catalogue:

- The details come from doi.org, which is sent only the DOI. arXiv and JSTOR addresses work too, as long as the paper has a DOI.
- A book's details come from [Open Library](https://openlibrary.org), which is sent only the ISBN, and only when you press the button. It lists editors and translators among the authors. When it has the title page's own words, such as “edited by”, they're shown too.
- **Edit details** has **Fetch by ISBN**, for papers and documents. It shows what you have beside what was found, and changes only what you leave ticked. Nothing is kept until you choose **Save**.
- Records have gaps: an abstract is often missing, and JSTOR's may give only the first page. **Edit details** corrects them, and **Add by hand** is for papers without a DOI or ISBN. What you've filled in stays until you save it, cancel or reload.
- Each paper has its own notes. `@` and `[[` find papers from any note, and **Linked from** lists the notes that mention one.
- **Copy** puts the citation on the clipboard in APA, Chicago or MLA, with its italics. Titles keep the capitals they came with, so APA's may need lowering.
- **Export BibTeX** downloads every paper, or only the group you picked. Your notes on papers are in the library's **Export**, under **Notes and highlights**.
- Papers are kept in `superbooks.db`, and their PDFs in `~/.superbooks/papers`. Superbooks doesn't download PDFs for you. To delete a paper, choose **Delete** beside it in the list or in its **Details**. **Undo** brings it back with its PDF, notes and highlights, until you leave the page. If the same paper has been added again by then, delete that one first. The PDF goes to `papers/.trash`.

## Writing notes

Each chapter has a notes page that takes Markdown and formats it as you type. A line shows its symbols only while your cursor is on it.

- `# ` starts a heading, `- ` or `1. ` a list, `- [ ] ` a checkbox, and `> ` a quote. `Tab` indents a list item.
- `⌘B` is bold and `⌘I` italics. Paste a link over selected words to link them.
- `@` and part of a title or author lists your books. `Enter` links to the book. `Tab` goes inside it, to its chapters, its passages and your highlights in it; type to narrow them down. A highlight goes in as a quote, with a link to its place in the book.
- `/`, at the start of a line or after a space, opens a menu of what you can put in: a heading, a quote, a divider, lists, callouts, a table, a diagram, an equation or a new note. Type to narrow it down. The first ones change the line you're on, and the menu shows what you can type instead.
- `[] ` also starts a checkbox.
- With two headings or more, small lines at the right edge show how the notes are laid out. Point at them for the list of headings, and click one to go to it. The arrows fold what's under a heading. This is in chapter notes and on the Notes page.
- A **callout** sets a few lines apart, as a note, something important or a question. It's saved the way Obsidian and GitHub write one, as a quote that begins with `[!note]`, `[!important]` or `[!question]`. Words after that become its title.
- **New note** makes a note in the same folder, links to it from where you are and opens it. When you rename a note, links that have its name for their words change too.
- In a table, `Tab` goes to the next cell and adds a row after the last one, `Enter` goes down, and `Shift+Enter` starts a new line in the cell. Point at a table to add a row or column with **+**, or to move, copy, clear or delete one with its handle. It's saved as an ordinary Markdown table.
- **Diagram** in the same menu puts in a small flowchart, written as [Mermaid](https://mermaid.js.org). It's drawn under its text as you write, and in place of it once you leave (`Esc` goes to the line below). Click it to change it. Flowcharts, sequences, timelines, mind maps, charts and Mermaid's other kinds all work, and it's saved as an ordinary `mermaid` code block. [Pele](https://pele.run) draws it, and pictures from the web are left out.
- **Math** is written the way [Typst](https://typst.app/docs/reference/math/) writes it. In a sentence or a table's cell, `$x^2$` turns into math once you move out of it; click it to change it. **Equation** in the `/` menu puts one on lines of its own, between `$$` marks, drawn under its text as you write. Equations are selected whole, along with the words around them, and copy as the Typst you wrote; one on its own line also has a **Copy** button. Amounts such as $5 and $10 stay as they are, and `\$` is always a dollar sign. This needs Typst on your computer (`brew install typst`); without it, math stays as you typed it. Typst's packages are off, so opening a note never fetches anything. Other Markdown apps expect LaTeX between these marks.
- `[[` opens a list of your notes, books, chapters and passages. Keep typing to narrow it down, then press `Enter` to put in the link. It's saved as an ordinary Markdown link.
- **Linked from**, under a chapter's notes, lists the notes elsewhere that link to that chapter. **All notes** on a book begins with every note elsewhere that mentions it.
- Pictures stay as plain Markdown.

## The Notes page

**Notes**, in the bar at the top, is for notes that aren't about one book. It looks like a book: folders are where the chapters would be, and notes where the sections would be.

- **New note** makes one in the folder you're in. Type its name, press `Enter`, and write. Click the title to change it later.
- Right-click a note or folder, or use its **⋯** button, to rename it, move it, pin it to the top or delete it.
- Links to a note follow when you rename or move it. **Linked from**, under a note, lists the notes that link to it.
- A code block that names its language, such as ` ```go `, is colored.
- Go back to a note by its tab, or with **Notes** in the bar, and it's where you left it, with the cursor in its place.
- A note opens in the tab of the one before it. `⌘`-click opens it in a tab of its own.
- **From your books** leads to the books you've written notes in. Those notes stay with their book.

Each note is a Markdown file in `~/.superbooks/notes`, so other editors can open them too. If a note changes in another app while you're also writing in it here, both versions are kept. What you delete goes to `~/.superbooks/notes/.trash`, and is never removed from there by itself.

## Searching every book

The search box in the library finds titles and authors, and under them passages from the text of every book and article, and from your notes. The books with the most matches come first.

- Papers, documents and notes with the words in their names are listed at the top. `Enter` opens what's called exactly what you typed, or else the first book.
- A passage has to have all the words, in any order. Put them in quotes to find them exactly as written: `"negative liberty"`.
- Amharic letters that sound alike count as the same: `ስዩም` finds ሥዩም.
- From four letters on, a word also finds longer ones: `libert` finds liberty and liberties.
- Back from a passage, your results are where you left them.

## Where things are kept

On a Mac, `superbooks autostart on` keeps the reader running in the background, so http://localhost:4321 works without a terminal, also after a restart. `superbooks autostart off` undoes it. After an update to the app itself, run `superbooks autostart on` again to restart it. New books only need a page reload.

Books and notes live in `~/.superbooks`, outside this repository. `superbooks.db` holds what you write in books, `notes` holds the notes outside them, `articles` holds your articles `papers` holds your PDFs, `books` holds the books and `translations` the work behind the translated ones. `calendar.json` holds your Brightspace link, if you gave one, so mind where a copy goes. `voice` holds the voice, `voice.json` your choices for it and `audio` what's been read aloud; the first and last can be made again. Copy the whole folder to back it all up, when nothing is being saved. `search.db` is only an index of the text, and is made again if you delete it. To get your notes as Markdown, open **All notes**, or one chapter's notes, and choose **Export as Markdown**.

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

## Modern Principles of Economics

*Modern Principles of Economics* answers its Check Yourself questions, and you mark those right or missed. It has no answers to the problems at the end of each chapter. Write yours, then choose **Confident** or **Come back to this**; **Come back to** in the sidebar collects what you've set aside.

- **Draw a graph** under any question opens a pad with labeled axes. Add lines, curves and points, then drag them or move them with the arrow keys. Graphs are saved with your answers. The Markdown export describes them in words.
- Click an underlined term to see its definition.
- Each chapter's Key Concepts page has its terms as flashcards.

## The Economics folder

- Tables that the EPUBs print as pictures are real tables here, in Heath's, Chang's and Hazlitt's books.
- Chang's EPUB repeats one half of its second table of schools, so the Institutionalist and Behaviouralist columns are missing. A line under the table says so.
- Heilbroner's notes have no numbers. Most link to the passage they quote, or to its page. A few that name neither have no link.
- Lindblom's index links to the passages by page.

## George Orwell

- The EPUB comes from plain-text editions that typed italics in capitals. The importer sets them in italics again ("the *Gem* and *Magnet*"), and leaves signs and slogans as they are. `importer/orwell_capitals.py` lists the titles and the real capitals.
- *Charles Dickens*, *Inside the Whale* and *Looking Back on the Spanish War* lost their headings in the EPUB and ran on from other essays. Here each is its own chapter.
- Click a note's number to read it. The notes are also at the end of each section.
- The EPUB shows some first editions only at an angle, so those covers are drawn again. The covers of *Poems* and *Essays* are new.

## Ernest Hemingway

- *In Our Time*, *Men Without Women* and *Winner Take Nothing* are books of their own. *Other Stories* has the rest. "Out of Season" and "My Old Man" first came out in *Three Stories and Ten Poems*, but they're in *In Our Time* here, since the text is the same.
- The importer corrects about a hundred misprints from the scans. They're listed at the top of `importer/import_hemingway.py`.
- Most covers are the first editions pictured in the EPUB. Three stood at an angle and are straightened. The covers of *Other Stories*, *Poems* and *Journalism* are new.

## Albert Camus

- The four plays of 1948–58 share a book, since Camus's preface is about all of them. *The Myth of Sisyphus* has the essays that were first translated with it.
- *The Plague* has thirty chapters. The EPUB counts one more, but its "Chapter 26" has no text.
- The misprints that the importer corrects are listed at the top of `importer/import_camus.py`.
- Six covers are the ones pictured in the EPUB. The other five are drawn to match the plain French ones.

## Franz Kafka

- Every story is a chapter. In *The Trial*, an asterisk opens the editor's explanatory note.
- The EPUB has no cover for *The Castle*, and another book's for *The Complete Stories*. Those two are drawn.

## Imagined Communities

- The EPUB leaves out the acknowledgements, bibliography and index, so the book doesn't have them either.

## Friedrich Nietzsche

- The PDF of *On the Genealogy of Morality* stores its Greek in a private code. The Greek is written out at the top of `importer/import_genealogy.py`, with a few letters that the page has wrong put right.
- In both books, the index links to the passages by page.

## The Wages of Destruction

- The EPUB has no page numbers, and its index gives none either, so the index is left out. It has the list of photographs but not the photographs, so that's left out too.

## Politics as a Vocation

- The Internet Archive's EPUB is an uncorrected scan: "the" is often "die", and words run together at the end of each line. `importer/weber_words.txt` lists the misread words, and the top of `importer/import_weber.py` the places that depend on the sentence.
- The lecture has no headings, so it's one long section. The scan lost the italics.
- The cover is drawn, since the EPUB's is a bare title page.

## Seeing Like a State

Click a note's number to read the note where you are. The notes are also a chapter at the back, where each number leads to its place in the text. The index's page numbers lead to their pages, and an entry such as `380n45` leads to that note. About twenty-five plain misprints in the EPUB are corrected; the list is in `importer/import_scott.py`.

## A Rulebook for Arguments

Each of the fifty rules is a section. Where the text names another rule, chapter or appendix, click the name to go there. The publisher's list of its other books is left out.

## The Uses of Argument

The EPUB came from a PDF, and the conversion damaged it. `importer/import_toulmin.py` repairs it:

- Paragraphs that were cut in two are joined, and footnotes that had run into the text open from their numbers.
- The diagrams had dissolved into loose words. `importer/toulmin_figures.py` draws them again from those words.
- The index's two columns had been shuffled together. They are sorted back, and the page numbers lead to their pages.
- The Greek epigraph has its accents again, and about thirty misprints are corrected. `SLIPS` and `FIXES` in the importer list every change.

There were no page images to compare with, so the diagrams follow the words and may be laid out differently from the printed book. The raised and lowered figures in the regatta theorem in Essay IV, on page 184, are restored by their sense.

## Thinking in Systems

A word in the glossary shows its definition when you click it. The traps in Chapter 5, each with its way out, stand in boxes, and so do the exercises and asides.

## The Logic of Failure

The EPUB is a scan that nobody had corrected. `importer/import_dorner.py` repairs it from tables you can read there:

- The numbers of the notes were nearly all lost. They are put back where the notes fit the text, so a few may be a sentence away from their printed place.
- Misread words, lost umlauts, dashes and hyphens, and the formulas are restored by their sense.
- The index was only pictures. `importer/read_picture.swift` reads them with macOS's text recognition, which needs Xcode's command line tools. The scan has no page numbers, so the index's numbers are not links.

## Skin in the Game

Footnotes, endnotes and the glossary open where you are. The formulas in the technical appendix are the publisher's pictures, set at the size of the text; on a phone the long ones shrink to fit.

## Abstract algebra

- Proofs start covered. Write your own in the box, choose **Show the book's proof**, then mark yours right or missed. **Missed items** in the sidebar collects the ones to redo. The few proofs that the text itself works through stay open.
- Each chapter ends with **Definitions to know**, its definitions as flashcards.
- Section and chapter numbers in the text are links, and so are the page numbers in the index.

## Oromo

- Click a word in a reading to see what it means. The meaning comes from that reading's vocabulary, or from the lexicon if the word isn't listed there. A few words, mostly names and misprints, have no entry.
- Write your translation under the reading, then choose **Show the book's translation** and mark yours right or missed. **Missed items** in the sidebar collects the ones to redo. Selections 29 to 32 go paragraph by paragraph.
- Each reading's vocabulary is also a deck of flashcards.
- Codes like `G§12.4` and `R05` are links to the grammar and the readings. Letters in «guillemets» are the editors' corrections to the newspaper's spelling.

## Fiction

Dostoyevsky's books are in the library under Fiction, then Russian Literature. Click a note's number to read the note where you are. In the Penguin books the notes are also a chapter at the back, where each number leads to its place in the text. In *The Brothers Karamazov* they're listed at the end of each chapter. Only the fiction counts towards finishing a book, not the introduction or the notes.

## Albert O. Hirschman

His books share a folder in the library. Click a note's number to read the note where you are. Footnotes are also listed at the end of their section; the numbered notes of *The Rhetoric of Reaction* are also a chapter at the back, as in the book. Page numbers in an index are links, and so are chapters, figures and appendixes in the text.

## Strangers in the Land

Click a note's number to read the note where you are. The notes are also a chapter at the back, where each number leads to its place in the text, and the index's page numbers lead to their pages. The eight pages of pictures are together under Illustrations.

The text was read from a scan. It has been checked against the scan's older text and, where the two disagreed, many places were checked by eye, but a few misread letters or numbers may remain. Check a date or a page number against the PDF before you quote it.

## Blood and Ruins

Click a note's number to read the note where you are. The notes are also a chapter at the back, where each number leads to its place in the text. The index's page numbers lead to their pages. Each chapter opens with its photograph, and the maps have a chapter of their own before the Prologue.

## A Critical Introduction to Knowledge-How

Click a note's number to read the note where you are. The notes are also a chapter at the back. Chapter, section, table and figure numbers in the text are links, and so are the index's page numbers. Each chapter's study questions have room for your answers; the book gives none of its own.

## Isaiah Berlin

His books share a folder in the library. Each essay is a chapter, with its footnotes under the paragraphs that cite them. Page numbers in an index are links, and so are references such as `99/4` (note 4 on page 99) and "see 47 above".

It needs the PDFs of *Against the Current*, *Concepts and Categories*, *Freedom and Its Betrayal*, *The Hedgehog and the Fox*, *Karl Marx*, *Personal Impressions*, *The Power of Ideas*, *The Roots of Romanticism* and *The Soviet Mind*, and the EPUB of *The Crooked Timber of Humanity*. A `.jpg` beside a PDF, with the same name, becomes its cover.

## Reference books

The handbook and *Working with Concepts* have no exercises and don't track what you've completed. Section, table, figure and map numbers in the text are links, and so are the page numbers in its two indexes. In *Working with Concepts*, the year in a citation is a link to the full reference. Tables and glossed examples keep the book's layout, but they are real text: you can search and highlight them.

## Keys

| Key | Does |
| --- | --- |
| `/` or `⌘K` | Search the book, your notes and your answers. In the library, find books by title or author, and passages in all of them |
| `←` `→` | Previous or next section |
| `M` | Hide the table of contents, or show it again |
| `L` | Listen, pause, go on |
| `,` `.` | While listening: the sentence again or the one before, and the next one |
| `<` `>` | While listening: slower, faster |
| `⌥1` to `⌥9` | Go to a tab |
| `⌥`-click a link | Open it beside what you're reading |
| `Esc` | Close a note or search |

## Work on it

```bash
bun run dev      # interface at localhost:5173, server on 4400
bun test
bun run check
```

`importer/` turns the PDF or OCR text into `book.json`, `server/` serves it and stores notes, `web/` is the Svelte interface.
