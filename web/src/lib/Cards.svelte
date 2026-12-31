<script lang="ts">
  import { tr } from "./lang";
  import Inline from "./Inline.svelte";
  import { app } from "./state.svelte";

  let { cards }: { cards: string[] } = $props();
  const key = (slug: string) => `card:${slug}`;
  const known = $derived(cards.filter((c) => app.saved.marks[key(c)] === "right"));

  // Cards still to see, first one on top. A card you don't know yet goes to the back.
  let queue = $state<string[] | null>(null);
  let shown = $state(false);
  let turned = $state<HTMLElement>(), starter = $state<HTMLElement>(), box: HTMLElement;
  const card = $derived(queue?.[0] ? app.book!.terms![queue[0]] : undefined);

  const shuffle = (list: string[]) => list.map((c) => [Math.random(), c] as const).sort((a, b) => a[0] - b[0]).map(([, c]) => c);
  const focus = (el: () => HTMLElement | undefined) => setTimeout(() => el()?.focus({ preventScroll: true }));
  function begin() {
    const left = cards.filter((c) => !known.includes(c));
    queue = shuffle(left.length ? left : cards);
    shown = false;
    focus(() => turned);
  }
  function stop() { queue = null; focus(() => starter); }
  function judge(right: boolean) {
    const [top, ...rest] = queue!;
    app.setMark(key(top!), right ? "right" : "missed");
    queue = right ? rest : [...rest, top!];
    shown = false;
    focus(() => turned);
  }
  /** The keys are Vocab's, while the cards are on the screen. Further on, they do what they do on any page. */
  function keys(e: KeyboardEvent) {
    if (!card || e.metaKey || e.ctrlKey || e.altKey || app.focusing || app.slides || app.full) return;
    const at = e.target as HTMLElement, press = e.key === " " || e.key === "Enter", { top, bottom } = box.getBoundingClientRect();
    if (bottom < 90 || top > innerHeight - 60 || at.closest("textarea, input, select, dialog, a, [contenteditable=true]")) return;
    if (press && at.closest("button:enabled") && !(e.key === " " && e.repeat)) return;      // it does what the button says
    if (e.key === " " && e.repeat) { e.preventDefault(); return; }      // held down, it would show a definition and judge it at once
    const act = !shown ? (press ? () => { shown = true; } : undefined) : e.key === "ArrowRight" || e.key === " " && !e.shiftKey ? () => judge(true) : e.key === "ArrowLeft" || e.key === " " ? () => judge(false) : undefined;
    // An arrow pressed before the definition shows would leave the page in the middle of a card.
    if (!act && !(e.key === "ArrowLeft" || e.key === "ArrowRight")) return;
    e.preventDefault();
    act?.();
  }
</script>

<svelte:window onkeydowncapture={keys} />

<section class="cards" bind:this={box} aria-label={tr`Flashcards`}>
  {#if card}
    <p class="left">{queue!.length === 1 ? tr`1 card left` : tr`${queue!.length} cards left`}</p>
    <p class="face">{card.term}</p>
    {#if shown}
      <p class="back-face"><Inline id="card" runs={card.def} fixed /></p>
      <div class="judge" role="group" aria-label={tr`Did you know it?`}>
        <button class="missed" onclick={() => judge(false)}><kbd>←</kbd> {tr`Not yet`}</button>
        <button class="right" onclick={() => judge(true)}>{tr`I knew it`} <kbd>→</kbd></button>
      </div>
    {:else}
      <div class="show"><button class="button" bind:this={turned} onclick={() => (shown = true)}>{tr`Show definition`}</button> <kbd>Space</kbd></div>
    {/if}
    <button class="quiet stop" onclick={stop}>{tr`Stop`}</button>
  {:else}
    <p class="face">{queue || known.length === cards.length ? tr`You know all of these terms.` : tr`Flashcards`}</p>
    <p class="left">{tr`${known.length} of ${cards.length} terms known`}</p>
    <button class="button" bind:this={starter} onclick={begin}>{known.length === cards.length ? tr`Go through them again` : known.length ? tr`Continue` : tr`Start`}</button>
  {/if}
</section>
