<script lang="ts">
  import { tr } from "./lib/lang";
  import { untrack } from "svelte";
  import { script } from "../../server/listen";
  import { app, go, short } from "./lib/state.svelte";
  import type { Block } from "../../server/types";
  import Articles from "./lib/Articles.svelte";
  import Banners from "./lib/Banners.svelte";
  import Calibre from "./lib/Calibre.svelte";
  import Courses from "./lib/Courses.svelte";
  import Guard from "./lib/Guard.svelte";
  import { half } from "./lib/half";
  import Highlights from "./lib/Highlights.svelte";
  import Library from "./lib/Library.svelte";
  import { listener } from "./lib/listen.svelte";
  import Player from "./lib/Player.svelte";
  import Missed from "./lib/Missed.svelte";
  import Notes from "./lib/Notes.svelte";
  import NotesPage from "./lib/NotesPage.svelte";
  import Search from "./lib/Search.svelte";
  import Term from "./lib/Term.svelte";
  import Time from "./lib/Time.svelte";
  import Vocab from "./lib/Vocab.svelte";
  import Settings from "./lib/Settings.svelte";
  import Sidebar from "./lib/Sidebar.svelte";
  import Preview from "./lib/Preview.svelte";
  import Papers from "./lib/Papers.svelte";
  import Rehearse from "./lib/Rehearse.svelte";
  import Programming from "./lib/Programming.svelte";
  import SectionPage from "./lib/SectionPage.svelte";
  import Strip from "./lib/Strip.svelte";
  import { tabs } from "./lib/tabs.svelte";

  let menu = $state(false);      // the contents, over the page in a narrow window
  let narrow = $state(false);
  const listed = $derived(narrow ? menu : app.contents);
  const turnContents = () => { if (narrow) menu = !menu; else app.set("contents", !app.contents); };
  let searching = $state(false);
  let over = $state(0);      // how tall what's over a preview is
  const stripped = !half;      // the halves of a window have one between them
  const folder = $derived(app.route[0] === "folder" ? app.route.slice(1).join("/") : undefined);
  const vocab = $derived(app.route[0] === "vocab");
  const time = $derived(app.route[0] === "time");
  const articles = $derived(app.route[0] === "articles");
  const papers = $derived(app.route[0] === "papers");
  const courses = $derived(app.route[0] === "courses");
  const programming = $derived(app.route[0] === "programming");
  const settings = $derived(app.route[0] === "settings");
  const calibre = $derived(app.route[0] === "calibre");
  const notes = $derived(app.route[0] === "notes");
  const marks = $derived(app.route[0] === "highlights");
  const [bookId, page, block] = $derived(folder !== undefined || vocab || articles || papers || time || courses || programming || settings || notes || marks || calibre ? [] : [app.route[0], app.route[1], app.route[2]]);

  $effect(() => {
    app.error = "";
    let late = false;
    (notes || marks ? app.leave() : articles ? app.loadArticles() : papers ? app.loadPapers() : vocab ? app.loadWords() : bookId ? app.open(bookId) : app.loadShelf()).catch((e) => { if (!late) app.error = e instanceof TypeError ? tr`Superbooks isn’t running. Start it from your terminal, then reload.` : e.message; });
    return () => { late = true; };
  });

  const within = (blocks: Block[], id: string): boolean => blocks.some((b) => id === b.id || id.startsWith(`${b.id}.`) || b.t === "box" && within(b.blocks, id));
  const ready = $derived(app.book && app.book.id === bookId);
  const apart = $derived(page === "notes" || page === "missed" || page === "rehearse");      // pages about the book, and not in it
  const section = $derived(ready && page ? app.section(page) : undefined);
  const chapter = $derived(ready && page?.endsWith(".notes") ? app.book!.chapters.find((c) => `${c.id}.notes` === page) : undefined);

  $effect(() => {
    if (!ready || !app.preview && (apart || chapter) || section) return;
    const last = (!page && tabs.last(bookId!)) || app.saved.last;
    location.replace(`#/${bookId}/${last && app.section(last) ? last : app.book!.start ?? app.sections[0]!.id}`);
  });
  // A new version of a deck can put a paragraph in another section. Links to it still lead there.
  $effect(() => {
    if (!ready || !app.book!.slides || !block || section && within(section.blocks, block)) return;
    const now = app.sections.find((s) => within(s.blocks, block));
    if (now) location.replace(`#/${bookId}/${now.id}/${block}`);
  });
  $effect(() => { if (ready && !app.preview && page && (section || chapter || apart)) { const at = page === "rehearse" && block ? `${page}/${block}` : page; untrack(() => tabs.visit(at)); } });
  $effect(() => { void app.route; menu = false; });
  $effect(() => { if (!notes) untrack(() => { tabs.note = ""; }); });
  $effect(() => { if ((app.slides || app.full) && (!bookId || ready && page && !section)) app.present(false); });
  $effect(() => {
    const name = section?.title ?? (chapter ? tr`Notes on ${chapter.title}` : page === "notes" ? tr`All notes` : page === "missed" ? (app.book?.graphs ? tr`Come back to these` : tr`Missed items`) : page === "rehearse" ? tr`Rehearse for an exam` : "");
    document.title = notes ? (app.route[1] ? `${app.route.at(-1)} · Superbooks` : tr`Notes · Superbooks`) : marks ? tr`Highlights · Superbooks` : articles ? tr`Articles · Superbooks` : papers ? app.papers?.find((p) => p.id === app.route[1])?.title ?? (app.route[1] === "calibre" ? tr`From Calibre · Superbooks` : app.route[1] === "documents" ? tr`Documents · Superbooks` : tr`Papers · Superbooks`) : vocab ? tr`Vocab · Superbooks` : time ? tr`Reading time · Superbooks` : courses ? tr`Courses · Superbooks` : programming ? tr`Programming · Superbooks` : settings ? tr`Settings · Superbooks` : calibre ? tr`From Calibre · Superbooks` : app.book && name ? app.book.article && section ? name : `${name} · ${short(app.book)}` : folder ? `${folder.split("/").at(-1)} · Superbooks` : "Superbooks";
    if (half === "left") parent.document.title = document.title;
  });

  $effect(() => {
    const fits = matchMedia("(max-width: 900px)"), look = () => { narrow = fits.matches; menu = false; };
    look();
    fits.addEventListener("change", look);
    return () => fits.removeEventListener("change", look);
  });

  void listener.look().then(() => { if (half !== "right") void listener.again(); });
  const hears = $derived(!!section && listener.can(section.id));
  /** Reads aloud from the paragraph you're on, or goes on or pauses if it's this section that's being read. */
  function listen() {
    if (!section) return;
    menu = false;
    if (listener.at(section.id) && (listener.playing || !listener.away)) { listener.toggle(); return; }
    const all = [...document.querySelectorAll<HTMLElement>("main article .text[data-b]")].filter((el) => !el.closest(".pop")), lines = script(app.book!, section.id);
    const seen = (el: HTMLElement | undefined) => { const r = el?.getBoundingClientRect(); return !!r && r.bottom > 90 && r.top < innerHeight - 60; };
    const from = [block, app.saved.at].map((id) => all.find((el) => id && el.dataset.b === id)).find(seen) ?? (scrollY > 200 ? all.find((el) => el.getBoundingClientRect().bottom > 90) : undefined);
    const n = from ? all.slice(all.indexOf(from)).map((el) => lines.findIndex((l) => l.b === el.dataset.b)).find((n) => n >= 0) : 0;
    listener.start(section.id, n ?? 0);
  }

  function keys(e: KeyboardEvent) {
    tabs.key(e);
    if (e.defaultPrevented) return;
    const typing = (e.target as HTMLElement).closest("textarea, input, dialog, [contenteditable=true]");
    if (listener.book && !typing && !listener.held && !app.recalling && !e.metaKey && !e.ctrlKey && !e.altKey) {
      const act = { ",": () => listener.back(), ".": () => listener.forward(), "<": () => listener.faster(-1), ">": () => listener.faster(1) }[e.key];
      if (act) { e.preventDefault(); act(); return; }
    }
    if (ready && (e.key === "k" && (e.metaKey || e.ctrlKey) || (e.key === "/" && !typing))) { e.preventDefault(); searching = true; return; }
    if (typing || e.metaKey || e.ctrlKey || e.altKey || e.shiftKey) return;
    if (e.key === "m" && ready && !app.focusing) { e.preventDefault(); turnContents(); return; }
    if (!section) return;
    if (app.preview && !e.key.startsWith("Arrow")) return;
    if (app.focusing) return;      // the arrows move by sentence there
    if (e.key === "f") { e.preventDefault(); app.focusing = true; return; }
    if (e.key === "d") { e.preventDefault(); app.present(true, true); return; }
    if (e.key === "s") { e.preventDefault(); app.present(true); return; }
    if (e.key === "l" && hears) { e.preventDefault(); listen(); return; }
    const i = app.sections.indexOf(section);
    const to = e.key === "ArrowRight" ? app.sections[i + 1] : e.key === "ArrowLeft" ? app.sections[i - 1] : undefined;
    if (to) go(`${bookId}/${to.id}`);
  }
</script>

<svelte:window onkeydowncapture={() => app.caughtUp()} onkeydown={keys} />
<svelte:document onclickcapture={tabs.click} onauxclickcapture={tabs.click} onfullscreenchange={() => app.filled()} />

{#if stripped && !(app.focusing && section)}<Strip />{/if}

<Banners />

<Guard onfail={() => app.present(false)}>
{#if app.error}
  <main class="message"><p>{app.error}</p><a href="#/">{tr`Go to your library`}</a></main>
{:else if articles}
  {#key app.route[1]}<Articles page={app.route[1]} />{/key}
{:else if papers && app.route[1] === "calibre"}
  <Calibre pdfs />
{:else if papers}
  <Papers page={app.route[1]} spot={app.route.slice(2)} />
{:else if vocab}
  {#key app.route[1]}<Vocab page={app.route[1]} />{/key}
{:else if time}
  <Time />
{:else if courses}
  <Courses page={app.route[1]} />
{:else if programming}
  <Programming />
{:else if notes}
  <NotesPage path={app.route.slice(1).join("/")} />
{:else if marks}
  <Highlights />
{:else if calibre}
  <Calibre />
{:else if settings}
  <Settings />
{:else if !bookId}
  {#key folder}<Library {folder} />{/key}
{:else if ready}
  {#if app.preview}{#key bookId}<Guard bar bind:height={over}><Preview bind:height={over} /></Guard>{/key}{/if}
  <div style:--strip={app.preview ? `${(stripped ? 41 : 0) + over}px` : undefined} class={["shell", { menu, folded: !app.contents, unshelved: app.preview, focusing: app.focusing && section, dim: app.focusing && section && !app.clear, big: app.big, slides: app.slides && section, whole: app.full && section, redacted: (app.slides || app.full) && app.redacted, bare: app.cover !== "bars", ends: app.endMark === "last" || app.endMark === "always", ahead: app.endMark === "always", counted: app.endMark === "count", framed: app.framed, recalling: app.recalling, trail: app.trail, wording: listener.held }]}>
    <button class="toc" aria-label={listed ? tr`Hide contents` : tr`Show contents`} title={`${listed ? tr`Hide contents` : tr`Show contents`} (M)`} onclick={turnContents}><svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><path d="M2 3.5h12M2 8h12M2 12.5h12" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" /></svg></button>
    <Sidebar current={page ?? ""} onsearch={() => (searching = true)} onfocus={section && !app.preview ? () => { menu = false; app.focusing = true; } : undefined} onpresent={section && !app.preview ? (full) => { menu = false; app.present(true, full); } : undefined} onlisten={hears ? listen : undefined} />
    <button class="scrim" aria-label={tr`Close contents`} onclick={() => (menu = false)}></button>
    <main>
      <Guard onfail={() => app.present(false)}>
      {#if section}
        {#key section.id}<SectionPage {section} {block} />{/key}
      {:else if page === "missed"}
        <Missed />
      {:else if page === "rehearse"}
        {#key block}<Rehearse due={block} />{/key}
      {:else if page === "notes" || chapter}
        {#key page}<Notes {chapter} />{/key}
      {/if}
      </Guard>
    </main>
  </div>
  {#if app.book!.terms}<Term />{/if}
  {#if searching}<Search onclose={() => (searching = false)} />{/if}
{/if}
</Guard>
{#if listener.book}<Guard onfail={() => listener.close()}><Player /></Guard>{/if}
