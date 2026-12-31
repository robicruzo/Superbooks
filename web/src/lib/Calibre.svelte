<script lang="ts">
  import { onMount, tick, untrack } from "svelte";
  import type { CalibreBook } from "../../../server/types";
  import { alike } from "../../../server/texts";
  import ImportBook from "./ImportBook.svelte";
  import { books as many, tr } from "./lang";
  import { onPage } from "./sort";
  import { app, folderPath, go } from "./state.svelte";

  /** Calibre's EPUBs, or its PDFs for your documents. A click opens an EPUB as a preview, and adds a PDF. */
  let { pdfs = false }: { pdfs?: boolean } = $props();
  const kind = untrack(() => (pdfs ? "pdf" : "epub"));
  let books = $state.raw<CalibreBook[] | null>(null), problem = $state("");
  let adder = $state<ImportBook>(), field = $state<HTMLInputElement>(), numbers = $state<HTMLElement>();
  const at = app.catalogue[kind];      // kept while a book is looked at, and on the way back
  const into = app.into;

  async function load() {
    problem = "";
    try {
      const now = await fetch("/api/calibre").then((r) => r.json()) as { books?: CalibreBook[]; problem?: string };
      books = now.books ?? null;
      if (!books) problem = now.problem === "none" ? tr`There’s no Calibre library on this computer.` : tr`Calibre’s library couldn’t be read. It may be busy, so try again in a moment.`;
    } catch { problem = tr`Superbooks isn’t running. Start it from your terminal, then reload.`; }
  }
  onMount(async () => {
    await load();
    if (!at.y) return;
    await tick();
    scrollTo(0, at.y);      // back from a book that was looked at
    at.y = 0;
  });
  /** Back from Calibre, perhaps with a new book there. If it can't be read just now, what's here stays. */
  let looking = false;
  async function again() {
    if (looking) return;
    if (!books) { if (problem) void load(); return; }
    looking = true;
    try {
      const now = await fetch("/api/calibre").then((r) => r.json()) as { books?: CalibreBook[] };
      if (now.books && JSON.stringify(now.books) !== JSON.stringify(books)) books = now.books;
    } catch { /* the next time, then */ }
    looking = false;
  }

  /** A PDF is read here first, for its text. Leaving the page doesn't stop it, but then it isn't opened. */
  let adding = $state(""), failed = $state(""), here = true;
  onMount(() => () => { here = false; });
  async function bringPdf(b: CalibreBook) {
    if (adding) return;
    if (b.here?.startsWith("papers/")) { go(b.here); return; }
    adding = b.title; failed = "";
    const { readPdf } = await import("./pdf");
    const file = await fetch(`/api/calibre/${b.id}/pdf`).then(async (r) => (r.ok ? { version: r.headers.get("etag") ?? "", all: new File([await r.blob()], b.title) } : null)).catch(() => null);
    const got = file && await readPdf(file.all).catch((e) => (e?.name === "PasswordException" ? "locked" : null));
    const now = file && got && got !== "locked" ? await app.bringPdf(b.id, got.pages, file.version) : null, id = now && now !== "changed" ? now.id : null;
    adding = "";
    if (id && here) go(`papers/${id}`);
    else if (!id) failed = now === "changed" ? tr`“${b.title}” changed in Calibre while it was being read, so nothing was added. Try again.` : got === "locked" ? tr`“${b.title}” is locked with a password, so it can’t be added.` : tr`“${b.title}” couldn’t be read, so nothing was added.`;
  }

  const fold = (s: string) => alike(s).normalize("NFD").replace(/\p{M}/gu, "").replace(/[’‘]/g, "'").toLowerCase();
  const plain = (s: string) => s.replace(/^(The|A|An) /, "");
  const surname = (b: CalibreBook) => { const first = b.author.split(/,| and /)[0]!.trim(); return /[ሀ-፿]/.test(first) ? first : first.split(" ").at(-1)!; };
  const name = (a: CalibreBook, b: CalibreBook) => plain(a.title).localeCompare(plain(b.title), undefined, { numeric: true });
  const order: Record<string, (a: CalibreBook, b: CalibreBook) => number> = { added: (a, b) => b.added - a.added || name(a, b), title: name, author: (a, b) => Number(!a.author) - Number(!b.author) || surname(a).localeCompare(surname(b)) || name(a, b) };
  const texts = $derived(new Map((books ?? []).map((b) => [b.id, fold([b.title, b.author, b.series, ...b.tags].join("\n"))])));
  const matching = $derived.by(() => {
    const words = fold(at.query).split(/\s+/).filter(Boolean);
    return (books ?? []).filter((b) => b[kind] && words.every((w) => texts.get(b.id)!.includes(w))).sort(order[at.by]);
  });
  const found = $derived(at.fresh ? matching.filter((b) => !b.here) : matching);
  const shelf = $derived(onPage([], found, at.page));
  async function turn(to: number, below: boolean) {
    at.page = to;
    if (!below) return;
    await tick();
    numbers?.scrollIntoView();
    numbers?.querySelector<HTMLElement>("[aria-current]")?.focus({ preventScroll: true });
  }
  function keys(e: KeyboardEvent) {
    if (!field || !(e.key === "k" && (e.metaKey || e.ctrlKey) || (e.key === "/" && !(e.target as HTMLElement).closest("input, select")))) return;
    e.preventDefault();
    field.focus(); field.select();
  }
</script>

<svelte:window onkeydown={keys} onfocus={again} />

{#snippet pages(below: boolean)}
  {#if shelf.pages > 1}
    {#snippet buttons()}{#each { length: shelf.pages }, i}<button aria-label={tr`Page ${i + 1}`} aria-current={shelf.page === i + 1 ? "page" : undefined} onclick={() => turn(i + 1, below)}>{i + 1}</button>{/each}{/snippet}
    {#if below}<nav class="pages" aria-label={tr`Pages, below the shelf`}>{@render buttons()}</nav>
    {:else}<nav class="pages" aria-label={tr`Pages`} bind:this={numbers}>{@render buttons()}</nav>{/if}
  {/if}
{/snippet}

{#snippet face(b: CalibreBook)}
  <span class="cover">{#if b.cover !== null}<img src="/api/calibre/{b.id}/cover?{b.cover}" alt="" loading="lazy" />{:else}<span class="empty"></span>{/if}</span>
  <strong>{b.title.split(":")[0]}</strong>
  {#if b.author}<span>{b.author}</span>{/if}
  {#if b.series}<span>{b.series}</span>{/if}
{/snippet}

<main class="library catalogue">
  {#if pdfs}<a class="back" href="#/papers/documents">{tr`Documents`}</a>{:else}<a class="back" href="#/">{tr`Library`}</a>{/if}{#if into && !pdfs}<a class="back" href={folderPath(into)}>{into.split("/").at(-1)}</a>{/if}
  <header>
    <h1>{tr`From Calibre`}</h1>
    {#if books}<div class="seek"><input type="search" placeholder={tr`Search Calibre`} aria-label={tr`Search Calibre by title, author, series or tag`} bind:value={at.query} bind:this={field} oninput={() => (at.page = 1)} onkeydown={(e) => { if (e.key === "Escape") { at.query = ""; at.page = 1; } }} /></div>{/if}
  </header>
  {#if !pdfs}<ImportBook bind:this={adder} folder={into} />{/if}
  {#if adding}<p class="importing" role="status">{tr`Adding ${adding}`}</p>{:else if failed}<p class="importing" role="alert">{failed} <button class="quiet" onclick={() => (failed = "")}>{tr`Close`}</button></p>{/if}
  {#if problem}
    <p role="alert">{problem} <button class="quiet" onclick={load}>{tr`Try again`}</button></p>
  {:else if books}
    <div class="arrange">
      <span role="status">{many(found.length)}</span>
      <label class="every"><input type="checkbox" bind:checked={at.fresh} onchange={() => (at.page = 1)} /> {tr`Hide books you have`}</label>
      <span class="sort"><label>{tr`Sort by`} <select bind:value={at.by} onchange={() => (at.page = 1)}><option value="added">{tr`Date added`}</option><option value="title">{tr`Title`}</option><option value="author">{tr`Author`}</option></select></label></span>
    </div>
    {#if found.length}
      {@render pages(false)}
      <ul>
        {#each shelf.books as b (b.id)}
          <li title={[b.title, b.tags.join(", ")].filter(Boolean).join("\n")}>
            <button class="card" onclick={() => { at.y = scrollY; void (pdfs ? bringPdf(b) : adder?.bring(b)); }}>{@render face(b)}</button>
            {#if b.here}<a class="here" href="#/{b.here}">{!b.here.startsWith("papers/") ? tr`In your library` : app.papers?.find((p) => `papers/${p.id}` === b.here)?.doc ? tr`In your documents` : tr`In your papers`}</a>{/if}
          </li>
        {/each}
      </ul>
      {@render pages(true)}
    {:else}<p>{matching.length ? tr`You already have every book that would be here.` : at.query.trim() ? tr`No books match.` : pdfs ? tr`No book in Calibre has only a PDF.` : tr`No book in Calibre has an EPUB.`}</p>{/if}
  {/if}
</main>
