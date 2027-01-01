<script lang="ts">
  import { onMount, tick, untrack } from "svelte";
  import { alike, pronounced, spoken } from "../../../server/listen";
  import { tr } from "./lang";
  import { listener } from "./listen.svelte";

  /** "line": the sentence it's in, as it's said. */
  let { form, line, x, y, onclose }: { form: string; line: string; x: number; y: number; onclose: () => void } = $props();

  // "Argobba’s" is said right once "Argobba" is.
  const word = untrack(() => form.replace(/\s+/g, " ").replace(/[’']s$/i, ""));
  const had = untrack(() => listener.voice?.said.find(([name]) => alike(name) === alike(word))?.[1] ?? "");
  let sounds = $state(had), trouble = $state(""), busy = $state(false);
  let box = $state<HTMLElement>(), field = $state<HTMLInputElement>();

  // What's being read waits, and goes on when this closes.
  onMount(() => {
    const was = listener.playing;
    if (was) listener.pause();
    void tick().then(() => { box?.scrollIntoView({ block: "nearest" }); field?.focus({ preventScroll: true }); });
    return () => { listener.quiet(); if (was && listener.book && !listener.playing) listener.toggle(true); };
  });

  /** No more of the sentence than can be tried: what's around the word. */
  const around = untrack(() => {
    const at = Math.max(0, line.toLowerCase().indexOf(spoken(word).toLowerCase())), from = line.length > 200 && at > 90 ? line.indexOf(" ", at - 90) + 1 : 0;
    return line.length - from > 200 ? line.slice(from, from + 200).replace(/\s\S*$/, "") : line.slice(from);
  });
  async function within() {
    trouble = "";
    const said = (listener.voice?.said ?? []).filter(([name]) => alike(name) !== alike(word));
    if (!await listener.hear({ text: pronounced(around, sounds.trim() ? [...said, [word, sounds.trim()]] : said) })) trouble = tr`The voice couldn’t say this.`;
  }
  async function hear() { trouble = ""; if (!await listener.hear({ text: sounds.trim() || word })) trouble = tr`The voice couldn’t say this.`; }
  async function save(to: string) {
    busy = true; trouble = "";
    if (await listener.choose({ say: [[word, to]] })) onclose();
    else { busy = false; trouble = tr`This couldn’t be saved. Check that Superbooks is running, then try again.`; }
  }
</script>

<div class="pop word-pop" role="dialog" aria-label={tr`How it sounds`} style:left="{x}px" style:top="{y}px" bind:this={box}>
  <p class="head"><strong>{word}</strong></p>
  <p class="none">{tr`Write it the way it sounds, in plain letters. It counts in every book.`}</p>
  <input type="text" aria-label={tr`How it sounds`} placeholder={word} maxlength="120" autocomplete="off" spellcheck="false" bind:value={sounds} bind:this={field} onkeydown={(e) => { if (e.key === "Enter") { e.preventDefault(); void hear(); } }} />
  {#if trouble}<p class="none" role="alert">{trouble}</p>{/if}
  <div class="bar">
    <button class="quiet hear" onclick={hear}>{tr`Hear it`}</button>
    {#if line}<button class="quiet hear" onclick={within}>{tr`In its sentence`}</button>{/if}
    {#if had}<button class="quiet" disabled={busy} onclick={() => save("")}>{tr`Remove`}</button>{/if}
    <button class="quiet" onclick={onclose}>{tr`Cancel`}</button>
    <button class="button" disabled={busy || !sounds.trim() || sounds.trim() === had} onclick={() => save(sounds.trim())}>{tr`Save`}</button>
  </div>
</div>
