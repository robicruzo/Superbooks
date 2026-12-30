<script lang="ts">
  import { cite, plainCite, STYLES, type Style } from "../../../server/papers";
  import { copyCitations, known } from "./cites";
  import { tr } from "./lang";
  import { app } from "./state.svelte";

  /** The papers a note cites, as a reference list. "name" is what their file is called. */
  let { keys, name }: { keys: string[]; name: string } = $props();
  const kept = localStorage.getItem("cite") ?? "";
  let style = $state<Style>(kept in STYLES ? kept as Style : "apa"), copied = $state(false);
  const papers = $derived(keys.flatMap((k) => $known?.get(k) ?? []).sort((a, b) => plainCite(a, style).replace(/^\W+/, "").localeCompare(plainCite(b, style).replace(/^\W+/, ""))));
  const missing = $derived($known ? keys.filter((k) => !$known.has(k)) : []);
  const file = $derived(`/api/papers/export?${new URLSearchParams([["name", name], ...papers.map((p) => ["key", p.id])])}`);
  async function copy() { await copyCitations(papers, style); copied = true; setTimeout(() => (copied = false), 1500); }
  async function download(e: MouseEvent) { e.preventDefault(); if (await app.settle()) location.href = file; }
</script>

{#if papers.length || missing.length}
  <section class="refs">
    <div class="bar">
      <h2>{tr`References`}</h2>
      {#if papers.length}
        <select aria-label={tr`Citation style`} bind:value={style} onchange={() => localStorage.setItem("cite", style)}>{#each Object.entries(STYLES) as [id, title]}<option value={id}>{title}</option>{/each}</select>
        <button class="quiet" onclick={copy}>{copied ? tr`Copied` : tr`Copy`}</button>
        <a class="quiet" href={file} download onclick={download}>{tr`Export BibTeX`}</a>
      {/if}
    </div>
    {#each papers as p (p.id)}<p><a href="#/papers/{p.id}">{#each cite(p, style) as [text, italic]}{#if italic}<i>{text}</i>{:else}{text}{/if}{/each}</a></p>{/each}
    {#if missing.length}<p class="lost">{tr`Not in your papers: ${missing.join(", ")}`}</p>{/if}
  </section>
{/if}
