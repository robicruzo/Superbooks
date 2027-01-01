<script lang="ts">
  import { documents, papers as many, tr } from "./lang";
  import PaperForm, { draft } from "./PaperForm.svelte";
  import PaperPage from "./PaperPage.svelte";
  import { paged } from "./paged.svelte";
  import Pages from "./Pages.svelte";
  import { onPage } from "./sort";
  import Tags from "./Tags.svelte";
  import { untrack } from "svelte";
  import { app, go } from "./state.svelte";
  import { tabs } from "./tabs.svelte";
  import { blankPaper, byline, doiIn, doisIn, everyone, type Found, type Paper } from "../../../server/papers";
  import { isbnGoneWrong, isbnIn, type ByIsbn } from "../../../server/isbn";

  let { page, spot = [] }: { page?: string; spot?: string[] } = $props();
  const papers = $derived((app.papers ?? []).filter((p) => !!p.doc === docs));
  const open = $derived(page && page !== "add" && page !== "documents" ? app.papers?.find((p) => p.id === page) : undefined);
  // Papers are catalogued and cited. Documents are only read.
  const docs = $derived(page === "documents" || !!app.papers?.find((p) => p.id === page)?.doc);
  const home = $derived(docs ? "papers/documents" : "papers");
  const total = (doc: boolean) => (app.papers ?? []).filter((p) => !!p.doc === doc).length;
  $effect(() => { void docs; untrack(() => { query = said = ""; had = offer = null; picked = []; grouping = false; added = 0; odd = []; }); });

  let busy = $state(false), said = $state(""), had = $state.raw<Paper | null>(null), field = $state<HTMLInputElement>();
  let query = $state(""), gone = $state.raw<{ paper: Paper; trash: string }[]>([]);      // those just deleted, the last one first
  let sorts = $state({ papers: localStorage.getItem("papers") ?? "added", documents: localStorage.getItem("documents") ?? "added" });
  const by = $derived(sorts[docs ? "documents" : "papers"]), undoable = $derived(gone.find(({ paper: p }) => !!p.doc === docs && !app.papers?.some((x) => x.id === p.id)));

  async function add(what: { doi: string } | Found): Promise<Paper | null> {
    if (busy) return null;
    busy = true; said = ""; had = null;
    const now = await app.addPaper(what);
    busy = false;
    if (typeof now === "string") { said = now; return null; }
    if ("had" in now) { had = now.had; return null; }
    return now.paper;
  }
  /** The box looks through your papers, unless what's in it is a DOI, a link or an ISBN. A DOI is added. A book is shown first, since an ISBN can be on record as another. */
  const book = $derived(!docs && (!!isbnIn(query) || isbnGoneWrong(query)));
  let offer = $state.raw<ByIsbn | null>(null);
  async function find(isbn: string) {
    if (busy) return;
    said = ""; offer = null;
    had = isbnIn(isbn) ? app.papers?.find((p) => p.isbn === isbnIn(isbn) && p.kind !== "chapter") ?? null : null;
    if (had) return;
    if (!isbnIn(isbn)) { said = tr`That ISBN has a mistake in it. Check its numbers.`; return; }
    busy = true;
    const got = await app.findIsbn(isbn);
    busy = false;
    if (query !== isbn || docs) return;
    if (typeof got === "string") said = got; else offer = got;
  }
  async function keep() { const now = offer && await add(offer.found); if (now) { offer = null; query = ""; picked = []; } field?.focus(); }
  const adding = $derived(!docs && (!!doiIn(query) || /^https?:\/\//i.test(query.trim()) || book));
  async function enter(e: Event) {
    e.preventDefault();
    if (!adding) { if (query.trim() && shown[0]) go(`papers/${shown[0].id}`); return; }
    const was = query;
    if (book) { void find(was); return; }
    if (await add({ doi: was }) && query === was) { query = ""; picked = []; }
    field?.focus();
  }
  function keys(e: KeyboardEvent) {
    if (!field || !(e.key === "k" && (e.metaKey || e.ctrlKey) || (e.key === "/" && !(e.target as HTMLElement).closest("input, textarea, select, [contenteditable]")))) return;
    e.preventDefault();
    field.focus(); field.select();
  }
  async function byHand(p: Found) { const now = await add(p); if (now) { draft.of = null; go(`papers/${now.id}`); } }

  // A paper's tab follows its title.
  $effect(() => { if (open && tabs.get(`papers/${open.id}`)) { const { id, title } = open; untrack(() => tabs.visitPaper(id, title)); } });

  // PDFs dropped on the page or chosen. Each is read here first, to find out which paper it is.
  let reading = $state(""), over = $state(false), added = $state(0), odd = $state.raw<{ name: string; why: string; id?: string }[]>([]);
  async function take(files: File[], onto?: Paper) {
    files = files.filter((f) => f.type === "application/pdf" || /\.pdf$/i.test(f.name));
    if (reading || !files.length) return;
    said = ""; had = null; added = 0; odd = [];
    const trouble: typeof odd = [], doc = docs;
    let last = "";
    const { readPdf } = await import("./pdf");
    for (const [i, file] of files.entries()) {
      reading = files.length > 1 ? tr`Adding ${i + 1} of ${files.length}: ${file.name}` : tr`Adding ${file.name}`;
      const got = await readPdf(file).catch((e) => (e?.name === "PasswordException" ? "locked" : null));
      if (!got || got === "locked") { trouble.push({ name: file.name, why: got ? tr`It’s locked with a password.` : tr`It couldn’t be read as a PDF.` }); continue; }
      let paper = onto, known = true;
      if (!paper && doc) {
        // Nothing is looked up for a document.
        const now = await app.addPaper({ ...blankPaper(), kind: "other", title: got.title, doc });
        if (typeof now === "string") { trouble.push({ name: file.name, why: now }); continue; }
        paper = "had" in now ? now.had : now.paper;
      } else if (!paper) {
        const dois = doisIn(got.start).slice(0, 4), found = dois.length ? await app.addPaper({ dois, page: got.start.slice(0, 200_000) }) : "";
        if (typeof found === "string") {
          const now = await app.addPaper({ ...blankPaper(), title: got.title });
          if (typeof now === "string") { trouble.push({ name: file.name, why: now }); continue; }
          paper = "had" in now ? now.had : now.paper; known = false;
        } else if ("had" in found) {
          paper = found.had;
          if (paper.pdf) { trouble.push({ name: file.name, why: paper.doc ? tr`Already in your documents` : tr`Already in your papers`, id: paper.id }); continue; }
        } else paper = found.paper;
      }
      if (!(await app.attachPdf(paper.id, file, got.pages))) { trouble.push({ name: file.name, why: tr`This couldn’t be saved. Check that Superbooks is running, then try again.` }); continue; }
      added++;
      if (!known) trouble.push({ name: paper.title, why: tr`Its details weren’t found, so they need filling in`, id: paper.id });
      last = known ? paper.id : `${paper.id}/details`;
    }
    reading = ""; query = ""; picked = []; odd = trouble;
    if (files.length === 1 && last) { if (last.endsWith("/details")) odd = []; go(`papers/${last}`); }
  }
  const files = (e: DragEvent) => !!e.dataTransfer?.types.includes("Files");
  function dropped(e: DragEvent) {
    if (!files(e)) return;
    e.preventDefault(); over = false;
    void take([...e.dataTransfer!.files], open && !open.pdf ? open : undefined);
  }

  async function drop(p: Paper) {
    const to = home, now = await app.dropPaper(p.id);
    said = typeof now === "string" ? now : "";
    if (typeof now === "string") return;
    tabs.close(`papers/${p.id}`);
    if (now.trash) gone = [{ paper: p, trash: now.trash }, ...gone];
    go(to);
  }
  async function undo({ paper, trash }: { paper: Paper; trash: string }) {
    said = await app.undropPaper(paper.title, trash);
    if (!said) gone = gone.filter((x) => x.trash !== trash);
  }

  const surname = (p: Paper) => p.authors[0]?.family || p.authors[0]?.given || "";
  const plain = (s: string) => s.replace(/^(The|A|An) /, "");
  // What isn't there to compare goes last.
  const order: Record<string, (a: Paper, b: Paper) => number> = {
    added: (a, b) => b.added - a.added,
    title: (a, b) => plain(a.title).localeCompare(plain(b.title), undefined, { numeric: true }),
    author: (a, b) => Number(!surname(a)) - Number(!surname(b)) || surname(a).localeCompare(surname(b)) || b.year.localeCompare(a.year),
    year: (a, b) => b.year.localeCompare(a.year) || surname(a).localeCompare(surname(b)),
    within: (a, b) => Number(!a.within) - Number(!b.within) || plain(a.within).localeCompare(plain(b.within)) || b.year.localeCompare(a.year),
  };
  const fold = (s: string) => s.normalize("NFD").replace(/\p{M}/gu, "").replace(/[’‘]/g, "'").toLowerCase();
  // Picking some groups shows the papers that are in them all.
  let picked = $state<string[]>([]), grouping = $state(false);
  const inAll = $derived(papers.filter((p) => picked.every((g) => p.groups?.includes(g))));
  const picks = $derived([...new Set([...papers.flatMap((p) => p.groups ?? []), ...picked])].sort((a, b) => a.localeCompare(b))
    .map((group) => ({ group, n: inAll.filter((p) => p.groups?.includes(group)).length })).filter((g) => g.n || picked.includes(g.group)));
  const pick = (g: string) => { picked = picked.includes(g) ? picked.filter((x) => x !== g) : [...picked, g]; };
  /** The file is made from what's saved, so the last change is saved first. */
  async function download(e: MouseEvent) {
    e.preventDefault();
    const to = (e.currentTarget as HTMLAnchorElement).href;
    if (await app.settle()) location.href = to;
  }
  const shown = $derived.by(() => {
    const words = fold(adding ? "" : query).split(/\s+/).filter(Boolean);
    return inAll.filter((p) => { const t = fold([p.title, everyone(p.authors), p.within, p.year, p.doi, p.abstract, p.note, ...p.groups ?? []].join("\n")); return words.every((w) => t.includes(w)); }).sort(order[by] ?? order.added);
  });
  const at = paged(() => [page, by, adding ? "" : query.trim(), ...picked].join("\n"));
  const sheet = $derived(onPage([], shown, at.page));
</script>

{#snippet trouble()}
  {#if said}<p class="none" role="alert">{said}</p>{/if}
  {#if had}<p class="none" role="status">{had.doc ? tr`Already in your documents:` : tr`Already in your papers:`} <a href="#/papers/{had.id}">{had.title}</a></p>{/if}
{/snippet}

{#snippet news()}
  {#if reading}<p class="none" role="status">{reading}</p>{/if}
  {#if added > 1}<p class="none" role="status">{tr`Added ${added} PDFs.`}</p>{/if}
  {#each odd as o}<p class="none" role="alert">{o.name}: {#if o.id}<a href="#/papers/{o.id}/details">{o.why}</a>{:else}{o.why}{/if}</p>{/each}
{/snippet}

<svelte:window onkeydown={keys} ondragover={(e) => { if (files(e)) { e.preventDefault(); over = true; } }} ondragleave={(e) => { if (!e.relatedTarget) over = false; }} ondrop={dropped} />
{#if over}<div class="landing"><p>{open && !open.pdf ? tr`Drop the PDF of this paper` : tr`Drop PDFs to add them`}</p></div>{/if}

{#if open?.pdf && spot[0] !== "details"}
  {#if reading || odd.length}<div class="vocab papers news">{@render news()}</div>{/if}
  {#await import("./PdfReader.svelte") then { default: PdfReader }}{#key `${open.id} ${open.added} ${open.pdf}`}<PdfReader paper={open} {spot} />{/key}{/await}
{:else if open}
  {#key `${open.id} ${open.added}`}<PaperPage paper={open} ondrop={() => drop(open)} onfile={(f) => void take([f], open)} note={news} />{/key}
{:else}
  <main class="vocab papers">
    {#if page === "add"}
      <a class="up" href="#/papers">{tr`Papers`}</a>
      <h1>{tr`Add a paper by hand`}</h1>
      <PaperForm paper={blankPaper()} adding onsave={byHand} oncancel={() => { draft.of = null; go("papers"); }} />
      {@render trouble()}
    {:else}
      <a class="up" href="#/">{tr`Library`}</a>
      <h1>{docs ? tr`Documents` : tr`Papers`}</h1>
      {#if app.papers}
        <nav class="tabs" aria-label={tr`Lists`}>
          <a href="#/papers" aria-current={docs ? undefined : "page"}>{tr`Papers`} <span>{total(false)}</span></a>
          <a href="#/papers/documents" aria-current={docs ? "page" : undefined}>{tr`Documents`} <span>{total(true)}</span></a>
        </nav>
      {/if}
      {#if app.papers}
        {#if page && page !== "documents"}<p class="none">{tr`That paper isn’t here. It may have been deleted.`}</p>{/if}
        <form class="tools" onsubmit={enter}>
          <input type="search" aria-label={docs ? tr`Search your documents` : tr`Search your papers, or paste a DOI or ISBN to add one`} placeholder={docs ? tr`Search your documents` : tr`Search, or paste a DOI or ISBN`} bind:value={query} bind:this={field} autocomplete="off" spellcheck="false"
            oninput={() => { grouping = false; said = ""; had = offer = null; }} onkeydown={(e) => { if (e.key === "Escape") { e.preventDefault(); query = said = ""; had = offer = null; } }} />
          {#if adding || busy}<button class="button" disabled={busy}>{busy ? tr`Fetching…` : book ? tr`Find book` : tr`Add paper`}</button>{/if}
          <label class="button second pdf">{tr`Add PDFs`}<input type="file" accept="application/pdf,.pdf" multiple onchange={(e) => { const all = [...e.currentTarget.files ?? []]; e.currentTarget.value = ""; void take(all); }} /></label>
        </form>
        {@render news()}
        {@render trouble()}
        {#if offer}
          <section class="offer" aria-label={tr`Found on Open Library`}>
            <h2>{offer.found.title}</h2>
            {#if offer.found.authors.length}<p>{everyone(offer.found.authors)}</p>{/if}
            <p class="none">{[offer.found.publisher, offer.found.year].filter(Boolean).join(", ")}</p>
            {#if offer.by}<p class="none">{tr`On the title page: ${offer.by}`}</p>{/if}
            <div class="bar"><button class="button" disabled={busy} onclick={keep}>{tr`Add this book`}</button><button class="quiet" onclick={() => { offer = null; field?.focus(); }}>{tr`Cancel`}</button></div>
          </section>
        {/if}
        {#if undoable}<p class="none" role="status">{tr`Deleted “${undoable.paper.title}”.`} <button class="quiet" onclick={() => void undo(undoable!)}>{tr`Undo`}</button></p>{/if}
        {#if grouping}
          <Tags papers onrename={(was, now) => { picked = picked.flatMap((g) => (g === was ? now ?? [] : g)); }} onclose={() => (grouping = false)} />
        {:else}
        {#if picks.length}
          <div class="picks" role="group" aria-label={tr`Show only`}>
            {#each picks as { group, n } (group)}<button aria-pressed={picked.includes(group)} onclick={() => pick(group)}>{group} <span>{n}</span></button>{/each}
            {#if picked.length}<button class="quiet" onclick={() => (picked = [])}>{tr`Clear`}</button>{/if}
          </div>
        {/if}
        <div class="tools">
          {#if papers.length > 1}
            <select aria-label={tr`Sort by`} value={by} onchange={(e) => { const to = e.currentTarget.value; sorts[docs ? "documents" : "papers"] = to; localStorage.setItem(docs ? "documents" : "papers", to); }}>
              <option value="added">{tr`Date added`}</option><option value="title">{tr`Title`}</option><option value="author">{tr`Author`}</option><option value="year">{tr`Year`}</option>{#if !docs}<option value="within">{tr`Journal`}</option>{/if}
            </select>
          {/if}
          {#if !docs}<a class="quiet" href="#/papers/add">{tr`Add by hand`}</a>{/if}
          {#if docs}<a class="quiet" href="#/papers/calibre">{tr`From Calibre`}</a>{/if}
          {#if app.papers.length}<button class="quiet" onclick={() => (grouping = true)}>{tr`Groups`}</button>{/if}
          {#if inAll.length && !docs}<a class="quiet" href="/api/papers/export?{new URLSearchParams(picked.map((g) => ["group", g]))}" download onclick={download}>{picked.length ? tr`Export BibTeX (${inAll.length})` : tr`Export BibTeX`}</a>{/if}
          {#if shown.length}<span class="count" role="status">{(docs ? documents : many)(shown.length)}</span>{/if}
        </div>
        <Pages pages={sheet.pages} page={sheet.page} onturn={(to) => (at.page = to)}>
        <ul class="articles">
          {#each sheet.books as p (p.id)}
            <li>
              <a class="what" href="#/papers/{p.id}">{p.title}</a>
              <span class="none">{#if docs}{[byline(p.authors), p.year].filter(Boolean).join(", ")}{:else}{#if p.pdf}<span class="has">PDF</span>{/if}{#if p.authors.length}{byline(p.authors)}{p.within || p.publisher || p.year ? ", " : ""}{/if}{#if p.within}<i>{p.within}</i>{:else}{p.publisher}{/if}{(p.within || p.publisher) && p.year ? ", " : ""}{p.year}{/if}</span>
              <button class="quiet" aria-label={tr`Delete ${p.title}`} onclick={() => drop(p)}>{tr`Delete`}</button>
            </li>
          {/each}
        </ul>
        {#if !papers.length}<p class="none">{docs ? tr`No documents yet. Drop a PDF here to read it, highlight it and take notes. It’s for what you read but don’t cite, such as reports and manuals.` : tr`No papers yet. Drop a PDF here or paste a DOI above, and the title, authors and journal are filled in for you.`}</p>{:else if !shown.length}<p class="none">{query.trim() && !adding || inAll.length ? docs ? tr`No documents match.` : tr`No papers match.` : tr`Nothing is in all of these.`}</p>{/if}
        </Pages>
        {/if}
      {/if}
    {/if}
  </main>
{/if}
