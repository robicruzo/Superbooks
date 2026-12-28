<script lang="ts">
  import { tr } from "./lang";
  import { untrack } from "svelte";
  import type { BoxBlock } from "../../../server/types";
  import Blocks from "./Blocks.svelte";
  import { app } from "./state.svelte";

  let { box }: { box: BoxBlock } = $props();
  const item = $derived(`${box.ex}:`);
  const solved = $derived(box.kind === "solution");
  const mark = $derived(app.saved.marks[item]);
  const mine = (id: string | undefined) => !!id?.startsWith(`${box.id}.`);

  // Open from the start if you've highlighted something in it.
  let shown = $state(untrack(() => app.saved.highlights.some((h) => h.spans.some((s) => mine(s.b)))));
  // A link or a search result inside the proof uncovers it.
  $effect.pre(() => { if (mine(app.route[2])) shown = true; });
</script>

<section class={["proof", { solution: solved }]} data-id={box.id} aria-label={box.title}>
  {#if !solved || !["Solution", "Answer", "Answers"].includes(box.title) || mark && !shown}<h3>{box.title}{#if mark && !shown}<span class="mark {mark}">{mark === "right" ? tr`Right` : tr`Missed`}</span>{/if}</h3>{/if}
  <textarea class="grow" rows="1" aria-label={solved ? tr`Your own answer` : tr`Your own proof`} placeholder={solved ? tr`Try it yourself first` : tr`Try the proof yourself`} value={app.saved.answers[item] ?? ""} oninput={(e) => app.setAnswer(item, e.currentTarget.value)}></textarea>
  {#if shown}
    <div class="shown"><Blocks blocks={box.blocks} /></div>
    <div class="judge" role="group" aria-label={tr`How did you do?`}>
      {#each [["right", tr`I got it right`], ["missed", tr`I missed it`]] as const as [m, words]}<button class={m} aria-pressed={mark === m} onclick={() => app.setMark(item, mark === m ? null : m)}>{words}</button>{/each}
    </div>
  {/if}
  <button class="quiet" aria-expanded={shown} onclick={() => (shown = !shown)}>{!solved ? (shown ? tr`Hide the book’s proof` : tr`Show the book’s proof`) : !/^answer/i.test(box.title) ? (shown ? tr`Hide the solution` : tr`Show the solution`) : /^answers/i.test(box.title) ? (shown ? tr`Hide the answers` : tr`Show the answers`) : shown ? tr`Hide the answer` : tr`Show the answer`}</button>
</section>
