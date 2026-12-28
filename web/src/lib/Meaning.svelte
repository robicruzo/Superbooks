<script lang="ts">
  import { tr } from "./lang";
  import type { Definition } from "../../../server/entries";

  let { word, found = $bindable(), def = $bindable(), pos = $bindable(), say = $bindable(), first = false }:
    { word: string; found?: Definition | null; def: string; pos: string; say: string; /** Start with the first meaning. */ first?: boolean } = $props();

  let asked = "";
  $effect(() => {
    const w = word.trim();
    if (w === asked) return;
    const typing = asked ? 350 : 0;
    const timer = setTimeout(async () => {
      asked = w;
      const got: Definition | null = w ? await fetch(`/api/define/${encodeURIComponent(w)}`).then((r) => r.json()).catch(() => null) : null;
      if (asked !== w) return;
      found = got;
      if (got) say = got.say;
      if (got && first && (!def.trim() || chosen)) choose(0);
    }, typing);
    return () => clearTimeout(timer);
  });

  let chosen = false;      // whether the text is a meaning picked here, not the reader's own
  function choose(i: number) { const s = found!.senses[i]!; def = s.def; pos = s.pos; chosen = true; }
</script>

{#if found}
  <ul class="senses" aria-label={tr`Meanings`}>
    {#each found.senses as s, i}
      <li><button type="button" aria-pressed={def === s.def} onclick={() => choose(i)}><em>{s.pos}</em> {s.def}{#if s.eg}<small>{s.eg}</small>{/if}</button></li>
    {/each}
  </ul>
{:else if found === null && word.trim()}
  <p class="none">{tr`Your Mac’s dictionary doesn’t have this. Write what it means.`}</p>
{/if}
<textarea class="grow" rows="2" aria-label={tr`Meaning`} placeholder={tr`Meaning`} bind:value={def} oninput={() => (chosen = false)}></textarea>
