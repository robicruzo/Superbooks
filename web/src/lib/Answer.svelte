<script lang="ts">
  import type { Block } from "../../../server/types";
  import Blocks from "./Blocks.svelte";
  import { app } from "./state.svelte";

  let { item, name, suggested, tall = false }: { item: string; name: string; suggested: Block[]; tall?: boolean } = $props();
  let shown = $state(false);
</script>

<div class="answer">
  <textarea class="grow" rows={tall ? 4 : 1} aria-label="Your answer to {name}" placeholder="Write your answer"
    value={app.saved.answers[item] ?? ""} oninput={(e) => app.setAnswer(item, e.currentTarget.value)}></textarea>
  {#if suggested.length}
    <button class="quiet" aria-expanded={shown} onclick={() => (shown = !shown)}>{shown ? "Hide" : "Show"} suggested answer</button>
    {#if shown}<div class="suggested"><Blocks blocks={suggested} fixed /></div>{/if}
  {/if}
</div>
