<script lang="ts">
  import type { Snippet } from "svelte";
  import { cite, doiLink, everyone, STYLES, type Found, type Paper, type Style } from "../../../server/papers";
  import { tr } from "./lang";
  import { copyCitations } from "./cites";
  import BookTags from "./BookTags.svelte";
  import PaperForm from "./PaperForm.svelte";
  import PaperNotes from "./PaperNotes.svelte";
  import { app } from "./state.svelte";

  let { paper, ondrop, onfile, note }: { paper: Paper; ondrop: () => void; onfile: (f: File) => void; note: Snippet } = $props();
  let editing = $state(false), copied = $state(false);
  const kept = localStorage.getItem("cite") ?? "";
  let style = $state<Style>(kept in STYLES ? kept as Style : "apa");
  const place = $derived([paper.volume && tr`volume ${paper.volume}`, paper.issue && tr`issue ${paper.issue}`, paper.pages && (/[-–,]/.test(paper.pages) ? tr`pages ${paper.pages.replace(/-+/g, "–")}` : tr`page ${paper.pages}`)].filter(Boolean).join(", "));
  const twin = (p: Found) => p.doi && app.papers!.find((x) => x.doi === p.doi && x.id !== paper.id);
  let other = $state.raw<Paper | null>(null);

  function save(p: Found) {
    other = twin(p) || null;
    if (other) return;
    app.putPaper({ ...paper, ...p });
    editing = false;
  }
  async function copy() {
    await copyCitations([paper], style);
    copied = true;
    setTimeout(() => (copied = false), 1500);
  }
  // A PDF that nothing was found for can still be looked up.
  let doi = $state(""), busy = $state(false), said = $state("");
  async function fill(e: Event) {
    e.preventDefault();
    if (busy || !doi.trim()) return;
    busy = true; said = ""; other = null;
    const now = await app.findPaper(doi);
    busy = false;
    if (typeof now === "string") said = now; else save(now);
  }
</script>

<main class="vocab papers">
  {#if paper.doc}<a class="up" href="#/papers/documents">{tr`Documents`}</a>{:else}<a class="up" href="#/papers">{tr`Papers`}</a>{/if}
  <h1>{paper.title}</h1>
  {#if editing}
    <PaperForm {paper} onsave={save} oncancel={() => { editing = false; other = null; }} />
    {#if other}<p class="none" role="alert">{tr`Already in your papers:`} <a href="#/papers/{other.id}">{other.title}</a></p>{/if}
  {:else}
    {#if paper.authors.length}<p class="by">{everyone(paper.authors)}</p>{/if}
    {#if paper.doc}{#if paper.year}<p class="none">{paper.year}</p>{/if}{:else}<p class="none">{#if paper.within}<i>{paper.within}</i>{:else}{paper.publisher}{/if}{#if paper.year}{paper.within || paper.publisher ? ", " : ""}{paper.year}{/if}{#if place}{paper.within || paper.publisher || paper.year ? ", " : ""}{place}{/if}</p>{/if}
    <BookTags {paper} />
    <div class="bar">
      {#if paper.pdf}<a class="button" href="#/papers/{paper.id}">{tr`Read`}</a>{/if}
      <label class={paper.pdf ? "quiet pdf" : "button pdf"}>{paper.pdf ? tr`Replace PDF` : tr`Attach PDF`}<input type="file" accept="application/pdf,.pdf" onchange={(e) => { const f = e.currentTarget.files?.[0]; e.currentTarget.value = ""; if (f) onfile(f); }} /></label>
      {#if !paper.doc && (paper.doi || paper.url)}<a class="button second" href={paper.doi ? doiLink(paper.doi) : paper.url} target="_blank" rel="noreferrer">{tr`Open the paper’s page`}</a>{/if}
      <button class="quiet" onclick={() => (editing = true)}>{tr`Edit details`}</button>
      {#if paper.pdf || paper.doc}<button class="quiet" onclick={() => app.putPaper({ ...paper, doc: !paper.doc })}>{paper.doc ? tr`Move to Papers` : tr`Move to Documents`}</button>{/if}
      <button class="quiet rid" onclick={ondrop}>{tr`Delete`}</button>
    </div>
    {@render note()}
    {#if !paper.doc}
    {#if !paper.doi && !paper.authors.length}
      <form class="tools" onsubmit={fill}>
        <input aria-label={tr`DOI or link`} placeholder={tr`Paste its DOI to fill in the details`} bind:value={doi} autocomplete="off" spellcheck="false" />
        <button class="button" disabled={busy || !doi.trim()}>{busy ? tr`Fetching…` : tr`Fetch details`}</button>
      </form>
      {#if said}<p class="none" role="alert">{said}</p>{/if}
      {#if other}<p class="none" role="alert">{tr`Already in your papers:`} <a href="#/papers/{other.id}">{other.title}</a></p>{/if}
    {/if}
    {#if paper.abstract}<details open><summary>{tr`Abstract`}</summary>{#each paper.abstract.split(/\n+/) as text}<p>{text}</p>{/each}</details>{/if}
    <section class="cited">
      <div class="bar">
        <h2>{tr`Citation`}</h2>
        <select aria-label={tr`Citation style`} bind:value={style} onchange={() => localStorage.setItem("cite", style)}>{#each Object.entries(STYLES) as [id, name]}<option value={id}>{name}</option>{/each}</select>
        <button class="quiet" onclick={copy}>{copied ? tr`Copied` : tr`Copy`}</button>
      </div>
      <p>{#each cite(paper, style) as [text, italic]}{#if italic}<i>{text}</i>{:else}{text}{/if}{/each}</p>
    </section>
    {/if}
  {/if}
  <PaperNotes {paper} />
</main>
