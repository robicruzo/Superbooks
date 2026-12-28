<script lang="ts">
  import { tr } from "./lang";
  import { tick, untrack } from "svelte";
  import type { Definition } from "../../../server/entries";
  import { blank, same, today } from "../../../server/words";
  import Meaning from "./Meaning.svelte";
  import { app, short } from "./state.svelte";

  let { form, sentence, at, x, y, onclose }: { form: string; sentence: string; at: string; x: number; y: number; onclose: () => void } = $props();

  let w = $state(untrack(() => ({ ...blank(form, today()), form, sentence, at, from: short(app.book!) })));
  let found = $state<Definition | null>();
  let box = $state<HTMLElement>(), button = $state<HTMLButtonElement>();
  let failed = $state(false);
  // A single word goes in as the dictionary lists it: "fallacy", not "fallacies".
  const word = $derived(found && !/\s/.test(form.trim() + found.word) ? found.word : form);
  const had = $derived(app.words?.find((o) => same(o.word, word) || same(o.word, form)));

  $effect(() => { app.loadWords().catch(() => { failed = true; }); });
  $effect(() => {
    void [found, had];
    void tick().then(() => { box?.scrollIntoView({ block: "nearest" }); if (!box?.contains(document.activeElement)) button?.focus({ preventScroll: true }); });
  });
  function save() {
    app.putWord({ ...$state.snapshot(w), word });
    onclose();
  }
</script>

<div class="pop word-pop" role="dialog" aria-label={tr`Add to vocab`} style:left="{x}px" style:top="{y}px" bind:this={box}>
  <p class="head"><strong>{word}</strong> {#if w.say}<span>{w.say}</span>{/if}</p>
  {#if had}
    <p>{had.def || tr`No meaning yet.`}</p>
    <p class="none">{tr`Already in your vocab.`}</p>
    <div class="bar"><button class="quiet" bind:this={button} onclick={onclose}>{tr`Done`}</button></div>
  {:else}
    <Meaning word={form} first bind:found bind:def={w.def} bind:pos={w.pos} bind:say={w.say} />
    {#if failed}<p class="none">{tr`Superbooks isn’t answering, so this can’t be saved.`}</p>{/if}
    <div class="bar">
      <button class="quiet" onclick={onclose}>{tr`Cancel`}</button>
      <button class="button" bind:this={button} disabled={!app.words} onclick={save}>{tr`Add to vocab`}</button>
    </div>
  {/if}
</div>
