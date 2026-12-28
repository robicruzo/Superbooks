<script lang="ts">
  import { tr } from "./lang";
  import type { BoxBlock } from "../../../server/types";
  import { app } from "./state.svelte";

  /** How well you know each skill, from 0 to 5. The same skill shows the same level wherever the book asks. */
  let { box }: { box: BoxBlock } = $props();
  const LEVELS = [tr`never heard of it`, tr`heard of it`, tr`can follow along when reading`, tr`can do it with help or notes`, tr`can do it independently`, tr`can teach it and handle edge cases`];
  const level = (id: string) => Number(app.saved.answers[`skill.${id}`] || 0);
  const all = $derived(box.skills!.reduce((n, s) => n + level(s.id), 0));
</script>

<div class="skills" data-id={box.id}>
  {#if box.skills!.length > 1}<p>{tr`${all} of ${box.skills!.length * 5}`}</p>{/if}
  {#each box.skills! as s (s.id)}
    <div role="group" aria-label={tr`Your level in ${s.name}`}>
      <span>{s.name}{#if box.skills!.length > 1}<small>{s.ch.includes(",") ? tr`Chapters ${s.ch}` : tr`Chapter ${s.ch}`}</small>{/if}</span>
      {#each LEVELS as said, n}<button class={{ upto: n && n <= level(s.id) }} aria-pressed={level(s.id) === n} aria-label="{n}, {said}" title="{n}: {said}" onclick={() => app.setAnswer(`skill.${s.id}`, n ? String(n) : "")}>{n}</button>{/each}
    </div>
  {/each}
</div>
