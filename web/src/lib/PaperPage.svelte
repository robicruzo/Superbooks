<script lang="ts">
  import { cite, doiLink, everyone, plainCite, richCite, STYLES, type Found, type Paper, type Style } from "../../../server/papers";
  import type { Backlink } from "../../../server/types";
  import { tr } from "./lang";
  import Markdown from "./Markdown.svelte";
  import PaperForm from "./PaperForm.svelte";
  import Status from "./Status.svelte";
  import { app } from "./state.svelte";

  let { paper, ondrop }: { paper: Paper; ondrop: () => void } = $props();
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
    const text = plainCite(paper, style);
    try { await navigator.clipboard.write([new ClipboardItem({ "text/plain": new Blob([text], { type: "text/plain" }), "text/html": new Blob([richCite(paper, style)], { type: "text/html" }) })]); }
    catch { await navigator.clipboard.writeText(text); }
    copied = true;
    setTimeout(() => (copied = false), 1500);
  }
  // Notes elsewhere that link here.
  let links = $state.raw<Backlink[]>([]);
  $effect(() => {
    let late = false;
    void app.settle().then(() => fetch(`/api/linked/papers/${paper.id}`)).then((r) => (r.ok ? r.json() : [])).then((l) => { if (!late) links = l; }).catch(() => { /* they're extra */ });
    return () => { late = true; };
  });
</script>

<main class="vocab papers">
  <a class="up" href="#/papers">{tr`Papers`}</a>
  <h1>{paper.title}</h1>
  {#if editing}
    <PaperForm {paper} onsave={save} oncancel={() => { editing = false; other = null; }} />
    {#if other}<p class="none" role="alert">{tr`Already in your papers:`} <a href="#/papers/{other.id}">{other.title}</a></p>{/if}
  {:else}
    {#if paper.authors.length}<p class="by">{everyone(paper.authors)}</p>{/if}
    <p class="none">{#if paper.within}<i>{paper.within}</i>{:else}{paper.publisher}{/if}{#if paper.year}{paper.within || paper.publisher ? ", " : ""}{paper.year}{/if}{#if place}{paper.within || paper.publisher || paper.year ? ", " : ""}{place}{/if}</p>
    <div class="bar">
      {#if paper.doi || paper.url}<a class="button second" href={paper.doi ? doiLink(paper.doi) : paper.url} target="_blank" rel="noreferrer">{tr`Open the paper’s page`}</a>{/if}
      <button class="quiet" onclick={() => (editing = true)}>{tr`Edit details`}</button>
      <button class="quiet" onclick={ondrop}>{tr`Delete`}</button>
    </div>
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
  <section class="notes own">
    <div class="top"><h2>{tr`My notes`}</h2><Status url="/api/papers/{paper.id}/note" /></div>
    <Markdown text={paper.note} label={tr`Notes on ${paper.title}`} hint={tr`Write here. Type @ to refer to a book or paper, or [[ to link to another note.`} from="papers/{paper.id}" onchange={(t) => app.notePaper(paper.id, t)} />
  </section>
  {#if links.length}
    <section class="linked">
      <h2>{tr`Linked from`}</h2>
      {#each links as l (l.to)}<a href={l.to}><small>{l.name}{l.book && `, ${l.book}`}</small><span>{l.line}</span></a>{/each}
    </section>
  {/if}
</main>
