<script module lang="ts">
  import type { Found as Details } from "../../../server/papers";
  import { shared } from "./half";
  /** A paper that's being added by hand, kept if its page is left before it's saved, or the window is divided. */
  export const draft = {
    get of(): { p: Details; people: string; isbn: string } | null { return shared.paper ? JSON.parse(shared.paper) : null; },
    set of(d) { shared.paper = d ? JSON.stringify(d) : undefined; },
  };
</script>

<script lang="ts">
  import { untrack } from "svelte";
  import { authorLines, doiIn, everyone, readAuthors, type Found } from "../../../server/papers";
  import { isbnIn, type ByIsbn } from "../../../server/isbn";
  import { tr } from "./lang";
  import { app } from "./state.svelte";

  /** The details of a paper, to fill in or correct. A document has only a few. A new one, with "adding", goes on from the draft. */
  let { paper, adding = false, onsave, oncancel }: { paper: Found; adding?: boolean; onsave: (p: Found) => void; oncancel: () => void } = $props();
  const begun = untrack(() => (adding ? draft.of : null));
  let p = $state(untrack(() => ({ ...begun?.p ?? paper }))), people = $state(untrack(() => begun?.people ?? authorLines(paper.authors)));
  const odd = $derived(!!p.doi.trim() && !doiIn(p.doi)), bare = $derived(!!p.url.trim() && !/^https?:\/\/\S+$/i.test(p.url.trim()));
  // A book's details can be fetched by its ISBN. They're shown beside what's here, and only the ticked ones are taken.
  let isbn = $state(untrack(() => begun?.isbn ?? paper.isbn ?? "")), busy = $state(false), said = $state(""), offer = $state<{ by: string; rows: { name: string; was: string; now: string; take: boolean; put: () => void }[] } | null>(null);
  const wrong = $derived(!!isbn.trim() && !isbnIn(isbn));
  const KIND = { article: tr`Journal article`, chapter: tr`Chapter or conference paper`, book: tr`Book`, other: tr`Something else` };
  async function fetchIsbn() {
    if (busy || !isbnIn(isbn)) return;
    busy = true; said = ""; offer = null;
    const asked = isbn, got = await app.findIsbn(asked);
    busy = false;
    if (isbn !== asked) return;
    if (typeof got === "string") { said = got; return; }
    offer = compare(got);
    if (!offer.rows.length) { offer = null; said = tr`That’s what is here already.`; }
  }
  function compare({ found, by }: ByIsbn): NonNullable<typeof offer> {
    const rows: NonNullable<typeof offer>["rows"] = [], add = (name: string, was: string, now: string, put: () => void) => { if (now && was.trim() !== now) rows.push({ name, was: was.trim(), now, take: true, put }); };
    // For a chapter, the ISBN is that of the book it's in.
    if (p.kind === "chapter" && !p.doc) add(tr`The book it’s in`, p.within, found.title, () => { p.within = found.title; });
    else {
      if (!p.doc) add(tr`Kind`, KIND[p.kind], KIND.book, () => { p.kind = "book"; });
      add(tr`Title`, p.title, found.title, () => { p.title = found.title; });
      add(tr`Authors`, everyone(readAuthors(people)), everyone(found.authors), () => { people = authorLines(found.authors); });
    }
    add(tr`Year`, p.year, found.year, () => { p.year = found.year; });
    if (!p.doc) add(tr`Publisher`, p.publisher, found.publisher, () => { p.publisher = found.publisher; });
    return { by, rows };
  }
  $effect(() => { if (adding) draft.of = { p: $state.snapshot(p), people, isbn }; });
  const ready = (el: HTMLElement) => { if (untrack(() => adding)) el.focus(); };
  function save(e: Event) {
    e.preventDefault();
    if (p.title.trim() && !odd && !bare && !wrong) onsave({ ...$state.snapshot(p), title: p.title.trim(), url: p.url.trim(), isbn: isbnIn(isbn) ?? undefined, doi: doiIn(p.doi) ?? "", authors: readAuthors(people) });
  }
</script>

<form class="edit details" onsubmit={save}>
  <label class="all">{tr`Title`}<textarea class="grow" rows="1" bind:value={p.title} {@attach ready}></textarea></label>
  <label class="all">{tr`Authors, one to a line`}<textarea class="grow" rows="2" placeholder={tr`Last name, First name`} bind:value={people}></textarea></label>
  {#if p.doc}<label>{tr`Year`}<input bind:value={p.year} /></label>{:else}
  <label>{tr`Kind`}<select bind:value={p.kind}><option value="article">{tr`Journal article`}</option><option value="chapter">{tr`Chapter or conference paper`}</option><option value="book">{tr`Book`}</option><option value="other">{tr`Something else`}</option></select></label>
  <label>{tr`Year`}<input bind:value={p.year} /></label>
  {#if p.kind === "article" || p.kind === "chapter"}<label class="all">{p.kind === "article" ? tr`Journal` : tr`The book it’s in`}<input bind:value={p.within} /></label>{/if}
  {#if p.kind === "article"}<label>{tr`Volume`}<input bind:value={p.volume} /></label><label>{tr`Issue`}<input bind:value={p.issue} /></label>{/if}
  <label>{tr`Pages`}<input bind:value={p.pages} /></label>
  <label>{tr`Publisher`}<input bind:value={p.publisher} /></label>
  <label>DOI<input bind:value={p.doi} spellcheck="false" aria-invalid={odd} /></label>
  <label>{tr`Link`}<input bind:value={p.url} spellcheck="false" aria-invalid={bare} /></label>
  {#if odd}<p class="none all">{tr`That isn’t a DOI. They begin with “10.”`}</p>{/if}
  {#if bare}<p class="none all">{tr`A link begins with https://`}</p>{/if}
  <label class="all">{tr`Abstract`}<textarea class="grow" rows="3" bind:value={p.abstract}></textarea></label>
  {/if}
  {#if p.doc || p.kind !== "article" || isbn}
    <label>ISBN<input bind:value={isbn} spellcheck="false" autocomplete="off" aria-invalid={wrong} oninput={() => { said = ""; offer = null; }} onkeydown={(e) => { if (e.key === "Enter" && isbnIn(isbn) && isbn !== paper.isbn) { e.preventDefault(); void fetchIsbn(); } }} /></label>
    <div class="fetch"><button type="button" class="button second" disabled={busy || !isbnIn(isbn)} onclick={fetchIsbn}>{busy ? tr`Fetching…` : tr`Fetch by ISBN`}</button></div>
    {#if wrong}<p class="none all">{tr`That ISBN has a mistake in it. Check its numbers.`}</p>{/if}
    {#if said}<p class="none all" role="status">{said}</p>{/if}
    {#if offer}
      <fieldset class="offer all">
        <legend>{tr`Found on Open Library`}</legend>
        {#each offer.rows as r (r.name)}
          <label><input type="checkbox" bind:checked={r.take} /><span><strong>{r.name}</strong>{#if r.was}<s>{r.was}</s>{/if}<span>{r.now}</span></span></label>
        {/each}
        {#if offer.by}<p class="none">{tr`On the title page: ${offer.by}`}</p>{/if}
        <div class="bar"><button type="button" class="button" disabled={!offer.rows.some((r) => r.take)} onclick={() => { for (const r of offer!.rows) if (r.take) r.put(); offer = null; }}>{tr`Use what’s ticked`}</button><button type="button" class="quiet" onclick={() => (offer = null)}>{tr`Leave it as it is`}</button></div>
      </fieldset>
    {/if}
  {/if}
  <div class="bar all"><button class="button" disabled={!p.title.trim() || odd || bare || wrong}>{tr`Save`}</button><button type="button" class="quiet" onclick={oncancel}>{tr`Cancel`}</button></div>
</form>
