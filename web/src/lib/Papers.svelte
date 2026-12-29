<script lang="ts">
  import { byline, blankPaper, everyone, type Found, type Paper } from "../../../server/papers";
  import { tr } from "./lang";
  import PaperForm from "./PaperForm.svelte";
  import PaperPage from "./PaperPage.svelte";
  import { app, go } from "./state.svelte";

  let { page }: { page?: string } = $props();
  const papers = $derived(app.papers ?? []);
  const open = $derived(page && page !== "add" ? papers.find((p) => p.id === page) : undefined);

  let link = $state(""), busy = $state(false), said = $state(""), had = $state.raw<Paper | null>(null), field = $state<HTMLInputElement>();
  let query = $state(""), room = $state(50), gone = $state.raw<Paper | null>(null);
  let by = $state(localStorage.getItem("papers") ?? "added");

  async function add(what: { doi: string } | Found): Promise<Paper | null> {
    if (busy) return null;
    busy = true; said = ""; had = null;
    const now = await app.addPaper(what);
    busy = false;
    if (typeof now === "string") { said = now; return null; }
    if ("had" in now) { had = now.had; return null; }
    return now.paper;
  }
  async function fetchIt(e: Event) {
    e.preventDefault();
    if (!link.trim()) return;
    gone = null;
    if (await add({ doi: link })) { link = ""; query = ""; }
    field?.focus();
  }
  async function byHand(p: Found) { const now = await add(p); if (now) go(`papers/${now.id}`); }
  function drop(p: Paper) { app.dropPaper(p.id); gone = p; go("papers"); }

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
  const shown = $derived.by(() => {
    const words = fold(query).split(/\s+/).filter(Boolean);
    return papers.filter((p) => { const t = fold([p.title, everyone(p.authors), p.within, p.year, p.doi, p.abstract, p.note].join("\n")); return words.every((w) => t.includes(w)); }).sort(order[by] ?? order.added);
  });
</script>

{#snippet trouble()}
  {#if said}<p class="none" role="alert">{said}</p>{/if}
  {#if had}<p class="none" role="status">{tr`Already in your papers:`} <a href="#/papers/{had.id}">{had.title}</a></p>{/if}
{/snippet}

{#if open}
  {#key open.id}<PaperPage paper={open} ondrop={() => drop(open)} />{/key}
{:else}
  <main class="vocab papers">
    {#if page === "add"}
      <a class="up" href="#/papers">{tr`Papers`}</a>
      <h1>{tr`Add a paper by hand`}</h1>
      <PaperForm paper={blankPaper()} onsave={byHand} oncancel={() => go("papers")} />
      {@render trouble()}
    {:else}
      <a class="up" href="#/">{tr`Library`}</a>
      <h1>{tr`Papers`}</h1>
      {#if app.papers}
        {#if page}<p class="none">{tr`That paper isn’t here. It may have been deleted.`}</p>{/if}
        <form class="tools" onsubmit={fetchIt}>
          <input aria-label={tr`DOI or link`} placeholder={tr`Paste a DOI or a link with one in it`} bind:value={link} bind:this={field} autocomplete="off" spellcheck="false" />
          <button class="button" disabled={busy || !link.trim()}>{busy ? tr`Fetching…` : tr`Add paper`}</button>
        </form>
        {@render trouble()}
        {#if gone}<p class="none" role="status">{tr`Deleted “${gone.title}”.`} <button class="quiet" onclick={() => { app.putPaper(gone!); gone = null; }}>{tr`Undo`}</button></p>{/if}
        <div class="tools">
          {#if papers.length > 1}
            <input type="search" aria-label={tr`Search your papers`} placeholder={tr`Search your papers`} bind:value={query} />
            <select aria-label={tr`Sort by`} bind:value={by} onchange={() => localStorage.setItem("papers", by)}>
              <option value="added">{tr`Date added`}</option><option value="title">{tr`Title`}</option><option value="author">{tr`Author`}</option><option value="year">{tr`Year`}</option><option value="within">{tr`Journal`}</option>
            </select>
          {/if}
          <a class="quiet" href="#/papers/add">{tr`Add by hand`}</a>
          {#if papers.length}<a class="quiet" href="/api/papers/export" download="papers.bib">{tr`Export BibTeX`}</a>{/if}
        </div>
        <ul class="articles">
          {#each shown.slice(0, room) as p (p.id)}
            <li>
              <a class="what" href="#/papers/{p.id}">{p.title}</a>
              <span class="none">{#if p.authors.length}{byline(p.authors)}{p.within || p.publisher || p.year ? ", " : ""}{/if}{#if p.within}<i>{p.within}</i>{:else}{p.publisher}{/if}{(p.within || p.publisher) && p.year ? ", " : ""}{p.year}</span>
            </li>
          {/each}
        </ul>
        {#if !papers.length}<p class="none">{tr`No papers yet. Paste a DOI above, and the title, authors and journal are filled in for you.`}</p>{:else if !shown.length}<p class="none">{tr`No papers match.`}</p>{/if}
        {#if shown.length > room}<button class="quiet" onclick={() => (room += 200)}>{tr`Show more (${shown.length - room})`}</button>{/if}
      {/if}
    {/if}
  </main>
{/if}
