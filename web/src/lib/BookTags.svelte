<script lang="ts">
  import { tr } from "./lang";
  import { app, tagName } from "./state.svelte";
  // The open book's tags, in the sidebar.
  let editing = $state(false), typed = $state(""), known = $state.raw<string[]>([]);
  const tags = $derived(app.saved.tags);
  async function edit() { editing = true; known = await app.tagNames().catch(() => []); }
  function add() {
    const t = tagName(typed, [...tags, ...known]);
    typed = "";
    if (t && !tags.includes(t)) app.setTags([...tags, t].sort((a, b) => a.localeCompare(b)));
  }
  function close() { add(); editing = false; }
  const focus = (el: HTMLElement) => el.focus();
</script>

<div class="booktags">
  {#if editing}
    {#if tags.length}<ul>{#each tags as t (t)}<li>{t}<button aria-label={tr`Remove ${t}`} onclick={() => app.setTags(tags.filter((x) => x !== t))}>×</button></li>{/each}</ul>{/if}
    <form onsubmit={(e) => { e.preventDefault(); if (typed.trim()) add(); else editing = false; }}>
      <input list="tag-names" aria-label={tr`Add a tag`} placeholder={tr`Add a tag`} maxlength="40" bind:value={typed} {@attach focus}
        onkeydown={(e) => { if (e.key === ",") { e.preventDefault(); add(); } else if (e.key === "Escape") { typed = ""; editing = false; } }} />
      <datalist id="tag-names">{#each known.filter((k) => !tags.includes(k)) as k (k)}<option value={k}></option>{/each}</datalist>
      <button type="button" class="quiet" onclick={close}>{tr`Done`}</button>
    </form>
  {:else}{#if tags.length}{tags.join(", ")}{" · "}{/if}<button class="quiet" onclick={edit}>{tags.length ? tr`Edit tags` : tr`Add tags`}</button>{/if}
</div>
