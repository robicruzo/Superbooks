<script lang="ts">
  import { untrack } from "svelte";
  import { authorLines, doiIn, readAuthors, type Found } from "../../../server/papers";
  import { tr } from "./lang";

  /** The details of a paper, to fill in or correct. A document has only a few. */
  let { paper, onsave, oncancel }: { paper: Found; onsave: (p: Found) => void; oncancel: () => void } = $props();
  let p = $state(untrack(() => ({ ...paper }))), people = $state(untrack(() => authorLines(paper.authors)));
  const odd = $derived(!!p.doi.trim() && !doiIn(p.doi)), bare = $derived(!!p.url.trim() && !/^https?:\/\/\S+$/i.test(p.url.trim()));
  function save(e: Event) {
    e.preventDefault();
    if (p.title.trim() && !odd && !bare) onsave({ ...$state.snapshot(p), title: p.title.trim(), url: p.url.trim(), doi: doiIn(p.doi) ?? "", authors: readAuthors(people) });
  }
</script>

<form class="edit details" onsubmit={save}>
  <label class="all">{tr`Title`}<textarea class="grow" rows="1" bind:value={p.title}></textarea></label>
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
  <div class="bar all"><button class="button" disabled={!p.title.trim() || odd || bare}>{tr`Save`}</button><button type="button" class="quiet" onclick={oncancel}>{tr`Cancel`}</button></div>
</form>
