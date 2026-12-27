<script lang="ts">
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
  {#if !solved || !["Solution", "Answer", "Answers"].includes(box.title) || mark && !shown}<h3>{box.title}{#if mark && !shown}<span class="mark {mark}">{mark === "right" ? "Right" : "Missed"}</span>{/if}</h3>{/if}
  <textarea class="grow" rows="1" aria-label={solved ? "Your own answer" : "Your own proof"} placeholder={solved ? "Try it yourself first" : "Try the proof yourself"} value={app.saved.answers[item] ?? ""} oninput={(e) => app.setAnswer(item, e.currentTarget.value)}></textarea>
  {#if shown}
    <div class="shown"><Blocks blocks={box.blocks} /></div>
    <div class="judge" role="group" aria-label="How did you do?">
      {#each [["right", "I got it right"], ["missed", "I missed it"]] as const as [m, words]}<button class={m} aria-pressed={mark === m} onclick={() => app.setMark(item, mark === m ? null : m)}>{words}</button>{/each}
    </div>
  {/if}
  <button class="quiet" aria-expanded={shown} onclick={() => (shown = !shown)}>{shown ? "Hide" : "Show"} {solved ? `the ${/^answer/i.test(box.title) ? box.title.toLowerCase().replace(/ and hints$/, "") : "solution"}` : "the book’s proof"}</button>
</section>
