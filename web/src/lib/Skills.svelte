<script lang="ts">
  import type { BoxBlock } from "../../../server/types";
  import { app } from "./state.svelte";

  /** How well you know each skill, from 0 to 5. The same skill shows the same level wherever the book asks. */
  let { box }: { box: BoxBlock } = $props();
  const LEVELS = ["never heard of it", "heard of it", "can follow along when reading", "can do it with help or notes", "can do it independently", "can teach it and handle edge cases"];
  const level = (id: string) => Number(app.saved.answers[`skill.${id}`] || 0);
  const all = $derived(box.skills!.reduce((n, s) => n + level(s.id), 0));
</script>

<div class="skills" data-id={box.id}>
  {#if box.skills!.length > 1}<p>{all} of {box.skills!.length * 5}</p>{/if}
  {#each box.skills! as s (s.id)}
    <div role="group" aria-label="Your level in {s.name}">
      <span>{s.name}{#if box.skills!.length > 1}<small>Chapter{s.ch.includes(",") ? "s" : ""} {s.ch}</small>{/if}</span>
      {#each LEVELS as said, n}<button class={{ upto: n && n <= level(s.id) }} aria-pressed={level(s.id) === n} aria-label="{n}, {said}" title="{n}: {said}" onclick={() => app.setAnswer(`skill.${s.id}`, n ? String(n) : "")}>{n}</button>{/each}
    </div>
  {/each}
</div>
