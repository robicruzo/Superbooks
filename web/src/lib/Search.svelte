<script lang="ts">
  import { tr } from "./lang";
  import { app, go } from "./state.svelte";
  import { search, searchable } from "./text";

  let { onclose }: { onclose: () => void } = $props();
  let query = $state("");
  let at = $state(0);
  let list = $state<HTMLElement>();
  const found = $derived(search(app.book!, app.saved, query));
  $effect(() => { void query; at = 0; });
  $effect(() => { list?.children[at]?.scrollIntoView({ block: "nearest" }); });

  const open = (dialog: HTMLDialogElement) => { dialog.showModal(); };
  function choose(i: number) {
    const h = found.hits[i];
    if (!h) return;
    go(`${app.book!.id}/${h.section}${h.block ? `/${h.block}` : ""}`);
    onclose();
  }
  function keys(e: KeyboardEvent) {
    if (e.key === "ArrowDown") at = Math.min(at + 1, found.hits.length - 1);
    else if (e.key === "ArrowUp") at = Math.max(at - 1, 0);
    else if (e.key === "Enter") choose(at);
    else return;
    e.preventDefault();
  }
</script>

<!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_noninteractive_element_interactions -->
<dialog class="search" {@attach open} onclose={onclose} onclick={(e) => { if (e.target === e.currentTarget) onclose(); }}>
  <!-- svelte-ignore a11y_autofocus -->
  <input type="search" autofocus placeholder={app.book!.article ? tr`Search the article and your notes` : app.book!.slides ? tr`Search the deck and your notes` : app.book!.reference ? tr`Search the book and your notes` : tr`Search the book, your notes and answers`} aria-label={tr`Search`} bind:value={query} onkeydown={keys} />
  {#if searchable(query)}
    <p class="count" role="status">{found.total === 0 ? tr`Nothing matches “${query.trim()}”.` : found.total > found.hits.length ? tr`${found.total} matches, showing the first ${found.hits.length}` : found.total === 1 ? tr`1 match` : tr`${found.total} matches`}</p>
    <ol bind:this={list}>
      {#each found.hits as h, i}
        <li><button class={{ on: i === at }} onclick={() => choose(i)}><small class={{ yours: h.kind !== "book" }}>{h.where}</small><span>{h.before}<b>{h.match}</b>{h.after}</span></button></li>
      {/each}
    </ol>
  {/if}
</dialog>
