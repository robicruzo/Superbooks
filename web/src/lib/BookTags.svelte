<script lang="ts">
  import { tr } from "./lang";
  import { TAGS } from "../../../server/address";
  import { app, tagName } from "./state.svelte";
  import type { Paper } from "../../../server/papers";

  // The open book's tags, in the sidebar, or the groups a paper is in.
  let { paper }: { paper?: Paper } = $props();
  let editing = $state(false), typed = $state(""), full = $state(false), known = $state.raw<string[]>([]);
  const tags = $derived(paper ? paper.groups ?? [] : app.saved.tags);
  const put = (all: string[]) => (paper ? app.groupPaper(paper.id, all) : app.setTags(all));
  async function edit() { editing = true; known = paper ? [...new Set(app.papers!.flatMap((p) => p.groups ?? []))].sort((a, b) => a.localeCompare(b)) : await app.tagNames().catch(() => []); }
  function add() {
    const all = new Set(tags);
    for (const one of typed.split(",")) { const t = tagName(one, [...all, ...known]); if (t) all.add(t); }
    full = all.size > TAGS;
    if (full) return;
    typed = "";
    if (all.size > tags.length) put([...all].sort((a, b) => a.localeCompare(b)));
  }
  function close() { add(); if (!full) editing = false; }
  const focus = (el: HTMLElement) => el.focus();
</script>

<div class="booktags">
  {#if editing}
    {#if tags.length}<ul>{#each tags as t (t)}<li>{t}<button aria-label={tr`Remove ${t}`} onclick={() => put(tags.filter((x) => x !== t))}>×</button></li>{/each}</ul>{/if}
    <form onsubmit={(e) => { e.preventDefault(); if (typed.trim()) add(); else editing = false; }}>
      <input list="tag-names" aria-label={paper ? tr`Add to a group` : tr`Add a tag`} placeholder={paper ? tr`Add to a group` : tr`Add a tag`} maxlength="40" bind:value={typed} {@attach focus}
        onkeydown={(e) => { if (e.key === ",") { e.preventDefault(); add(); } else if (e.key === "Escape") { typed = ""; full = editing = false; } }} />
      <datalist id="tag-names">{#each known.filter((k) => !tags.includes(k)) as k (k)}<option value={k}></option>{/each}</datalist>
      <button type="button" class="quiet" onclick={close}>{tr`Done`}</button>
    </form>
    {#if full}<p role="alert">{paper ? tr`A paper can be in up to ${TAGS} groups.` : tr`A book can have up to ${TAGS} tags.`}</p>{/if}
  {:else}{#if tags.length}{tags.join(", ")}{" · "}{/if}<button class="quiet" onclick={edit}>{paper ? (tags.length ? tr`Edit groups` : tr`Add to a group`) : tags.length ? tr`Edit tags` : tr`Add tags`}</button>{/if}
</div>
