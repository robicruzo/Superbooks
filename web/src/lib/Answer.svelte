<script lang="ts">
  import type { Block, Mark } from "../../../server/types";
  import Blocks from "./Blocks.svelte";
  import GraphPad from "./GraphPad.svelte";
  import { app } from "./state.svelte";

  let { item, name, suggested, symbols = false, tall = false }: {
    item: string; name: string; suggested: Block[]; symbols?: boolean; tall?: boolean;
  } = $props();
  let shown = $state(false);
  let box: HTMLTextAreaElement;
  const mark = $derived(app.saved.marks[item]);

  const SYMBOLS = [["∼", "not", "~"], ["•", "and", "&"], ["∨", "or", "\\/"], ["→", "if-then", "->"], ["↔", "if and only if", "<->"], ["∴", "therefore", ":."], ["∃", "there exists", "\\E"]] as const;
  // Longest first, so "<->" isn't taken for "->".
  const TYPED = SYMBOLS.map(([s, , keys]) => [keys, s] as const).toSorted((a, b) => b[0].length - a[0].length);

  // Typed through the browser's own editing, so undo still works.
  const insert = (text: string) => { box.focus(); document.execCommand("insertText", false, text); };

  function input(e: Event) {
    if (symbols && (e as InputEvent).inputType === "insertText" && box.selectionStart === box.selectionEnd) {
      const at = box.selectionStart;
      const hit = TYPED.find(([keys]) => box.value.slice(0, at).endsWith(keys));
      if (hit) { box.setSelectionRange(at - hit[0].length, at); insert(hit[1]); return; }
    }
    app.setAnswer(item, box.value);
  }
  // Where the book gives no answer, you can still say how sure you are, once there's something to be sure of.
  const unsure = $derived(!!app.book!.graphs && !suggested.length && !!(app.saved.answers[item]?.trim() || app.saved.graphs[item]?.items.length || mark));
  const judge = (m: Mark) => app.setMark(item, mark === m ? null : m);
</script>

<div class={["answer", { symbols }]}>
  <textarea bind:this={box} class={["grow", { mono: app.book!.programming }]} rows={tall ? 4 : 1} aria-label="Your answer to {name}" placeholder={app.book!.translations ? "Write your translation" : "Write your answer"}
    spellcheck={!symbols && !app.book!.programming} value={app.saved.answers[item] ?? ""} oninput={input}></textarea>
  {#if symbols}
    <div class="keys" role="toolbar" aria-label="Logic symbols">
      {#each SYMBOLS as [s, word, keys]}<button aria-label="Insert {word}" title="{word}, or type {keys}" onpointerdown={(e) => e.preventDefault()} onclick={() => insert(s)}>{s}</button>{/each}
    </div>
  {/if}
  {#if app.book!.graphs}<GraphPad {item} {name} />{/if}
  {#if unsure}
    <div class="judge" role="group" aria-label="How sure are you?">
      <button class="right" aria-pressed={mark === "right"} onclick={() => judge("right")}>Confident</button>
      <button class="missed" aria-pressed={mark === "missed"} onclick={() => judge("missed")}>Come back to this</button>
    </div>
  {/if}
  {#if suggested.length}
    <button class="quiet" aria-expanded={shown} onclick={() => (shown = !shown)}>{shown ? "Hide" : "Show"} {app.book!.translations ? "the book’s translation" : "suggested answer"}</button>
    {#if mark && !shown}<span class="mark {mark}">{mark === "right" ? "Right" : "Missed"}</span>{/if}
    {#if shown}
      <div class="suggested"><Blocks blocks={suggested} fixed /></div>
      {#if app.book!.marking}
        <div class="judge" role="group" aria-label="How did you do?">
          <button class="right" aria-pressed={mark === "right"} onclick={() => judge("right")}>I got it right</button>
          <button class="missed" aria-pressed={mark === "missed"} onclick={() => judge("missed")}>I missed it</button>
        </div>
      {/if}
    {/if}
  {/if}
</div>
