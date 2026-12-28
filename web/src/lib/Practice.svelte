<script lang="ts">
  import { tr, words as count } from "./lang";
  import { untrack } from "svelte";
  import { around, FRESH, judged, ready, sitting, today, type Word } from "../../../server/words";
  import { app } from "./state.svelte";

  let { quiz }: { quiz: boolean } = $props();
  const day = today();
  const shuffle = <T,>(list: T[]) => list.map((c) => [Math.random(), c] as const).sort((a, b) => a[0] - b[0]).map(([, c]) => c);

  /** The first of a card's meanings: enough to recognize, and no more. */
  function short(def: string): string {
    let out = "";
    for (const part of def.split("; ")) { out = out ? `${out}; ${part}` : part; if (out.length > 24) break; }
    return out.length > 170 ? `${out.slice(0, 170).replace(/\s+\S*$/, "")}…` : out;
  }

  let queue = $state.raw<Word[]>(untrack(() => shuffle(sitting(app.words!, day))));
  let size = $state(untrack(() => queue.length));
  let ids = $state.raw<string[]>(untrack(() => queue.map((w) => w.id)));
  const back = $derived(app.words!.filter((w) => ids.includes(w.id) && !w.known && w.due === day + 1).length);
  let done = $state(0), missed = $state<string[]>([]);
  let shown = $state(false);
  let choice = $state<number | null>(null);
  const card = $derived(queue[0]);
  const parts = $derived(card?.sentence ? around(card.sentence, card.form, card.word) : null);
  const enough = $derived(app.words!.filter((w) => w.def.trim()).length >= 4);
  const waiting = $derived(sitting(app.words!, day).length);
  const fresh = $derived(app.words!.filter((w) => ready(w) && !w.step).length);

  // Taken when the card comes up, so the choices hold still.
  let options = $state.raw<{ text: string; right: boolean }[]>([]);
  $effect(() => {
    if (!quiz || !card) return;
    options = untrack(() => {
      const right = short(card.def);
      const others = new Map(shuffle(app.words!).filter((w) => w.def.trim() && w.id !== card.id && w.word.toLowerCase() !== card.word.toLowerCase()).map((w) => [short(w.def), w]));
      others.delete(right);
      const like = [...others].sort(([, a], [, b]) => Number(b.pos === card.pos) - Number(a.pos === card.pos)).slice(0, 3);
      return shuffle([{ text: right, right: true }, ...like.map(([text]) => ({ text, right: false }))]);
    });
  });

  /** Only the first answer counts. A missed word comes round again before the end. */
  function judge(right: boolean) {
    const w = card!;
    if (!missed.includes(w.id)) app.putWord(judged(app.words!.find((x) => x.id === w.id) ?? w, right, day));
    if (!right && !missed.includes(w.id)) missed = [...missed, w.id];
    if (right) done++;
    queue = right ? queue.slice(1) : [...queue.slice(1), w];
    shown = false; choice = null;
  }
  function known() {
    (document.activeElement as HTMLElement | null)?.blur();      // the button stays for the next word, and Space would press it again
    app.putWord({ ...(app.words!.find((x) => x.id === card!.id) ?? card!), known: true });
    done++;
    queue = queue.slice(1);
    shown = false; choice = null;
  }
  function again(more = false) {
    queue = shuffle(sitting(app.words!, day, more));
    size = queue.length; ids = queue.map((w) => w.id); done = 0; missed = []; shown = false; choice = null;
  }

  function keys(e: KeyboardEvent) {
    if (e.metaKey || e.ctrlKey || e.altKey || !card || quiz && !enough) return;
    const press = e.key === " " || e.key === "Enter";
    if (press && (e.target as HTMLElement).closest("button:enabled")) return;      // it does what the button says
    if (e.key === " " && e.repeat) { e.preventDefault(); return; }      // held down, it would show a meaning and judge it at once
    const act = quiz
      ? choice === null ? (options[Number(e.key) - 1] ? () => { choice = Number(e.key) - 1; } : undefined) : press ? () => judge(options[choice!]!.right) : undefined
      : !shown ? (press ? () => { shown = true; } : undefined) : e.key === "ArrowRight" || e.key === " " && !e.shiftKey ? () => judge(true) : e.key === "ArrowLeft" || e.key === " " ? () => judge(false) : undefined;
    if (!act || (e.target as HTMLElement).closest("a")) return;
    e.preventDefault();
    act();
  }
</script>

<svelte:window onkeydown={keys} />

{#if quiz && !enough}
  <h1>{tr`Multiple choice`}</h1>
  <p>{tr`This needs at least four words with meanings, to have something to choose from.`} <a href="#/vocab/cards">{tr`Use flashcards`}</a> {tr`until then.`}</p>
{:else if card}
  <section class="practice" aria-label={quiz ? tr`Multiple choice` : tr`Flashcards`}>
    <p class="none">{tr`${done + 1 > size ? size : done + 1} of ${size}`}{missed.includes(card.id) ? tr`, once more` : !card.step ? tr`, new` : ""}</p>
    <h1>{card.word}</h1>
    {#if card.say}<p class="none">{card.say}</p>{/if}
    {#if card.sentence}<blockquote>{#if parts}{parts[0]}<mark>{parts[1]}</mark>{parts[2]}{:else}{card.sentence}{/if}{#if card.from && (shown || choice !== null)}<cite>{#if card.at}<a href="#/{card.at}">{card.from}</a>{:else}{card.from}{/if}</cite>{/if}</blockquote>{/if}
    {#if quiz}
      <ol class="options">
        {#each options as o, i}
          <li><button disabled={choice !== null} class={{ right: choice !== null && o.right, wrong: choice === i && !o.right }} onclick={() => (choice = i)}><kbd>{i + 1}</kbd><span>{o.text}{#if choice !== null && o.right}<small>{tr`Correct`}</small>{:else if choice === i}<small>{tr`Your answer`}</small>{/if}</span></button></li>
        {/each}
      </ol>
      {#if choice !== null}<div class="bar"><button class="button" onclick={() => judge(options[choice!]!.right)}>{tr`Next`}</button><span class="none"><kbd>Space</kbd></span></div>{/if}
    {:else if shown}
      <p class="meaning">{#if card.pos}<em>{card.pos}</em>{" "}{/if}{card.def}</p>
      <div class="judge" role="group" aria-label={tr`Did you know it?`}>
        <button onclick={() => judge(false)}><kbd>←</kbd> {tr`Not yet`}</button>
        <button onclick={() => judge(true)}>{tr`I knew it`} <kbd>→</kbd></button>
      </div>
    {:else}
      <div class="bar"><button class="button" onclick={() => (shown = true)}>{tr`Show meaning`}</button><span class="none"><kbd>Space</kbd></span></div>
    {/if}
    {#if !missed.includes(card.id)}<button class="quiet knows" onclick={known}>{tr`Already know it, don’t show it again`}</button>{/if}
  </section>
{:else}
  <h1>{size ? tr`Done` : tr`Nothing to study for now`}</h1>
  {#if size}<p>{tr`${count(size)}.`} {!back ? tr`You knew them all.` : back === size ? (size === 1 ? tr`It comes back tomorrow.` : tr`They come back tomorrow.`) : back === 1 ? tr`1 comes back tomorrow.` : tr`${back} come back tomorrow.`}</p>{/if}
  <div class="bar">
    {#if waiting}<button class="button" onclick={() => again()}>{tr`${waiting} more`}</button>
    {:else if fresh}<button class="button second" onclick={() => again(true)}>{Math.min(FRESH, fresh) === 1 ? tr`1 new word` : tr`${Math.min(FRESH, fresh)} new words`}</button>{/if}
    <a class="quiet" href="#/vocab">{tr`Back to your words`}</a>
  </div>
{/if}
