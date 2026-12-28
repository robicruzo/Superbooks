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
  let turned = $state<HTMLElement>();
  const card = $derived(queue?.[0] ? app.book!.terms![queue[0]] : undefined);

  const shuffle = (list: string[]) => list.map((c) => [Math.random(), c] as const).sort((a, b) => a[0] - b[0]).map(([, c]) => c);
  function begin() {
    const left = cards.filter((c) => !known.includes(c));
    queue = shuffle(left.length ? left : cards);
    shown = false;
  }
  function judge(right: boolean) {
    const [top, ...rest] = queue!;
    app.setMark(key(top!), right ? "right" : "missed");
    queue = right ? rest : [...rest, top!];
    shown = false;
    setTimeout(() => turned?.focus());
  }
</script>

<section class="cards" aria-label={tr`Flashcards`}>
  {#if card}
    <p class="left">{queue!.length === 1 ? tr`1 card left` : tr`${queue!.length} cards left`}</p>
    <p class="face">{card.term}</p>
    {#if shown}
      <p class="back-face"><Inline id="card" runs={card.def} fixed /></p>
      <div class="judge" role="group" aria-label={tr`Did you know it?`}>
        <button class="right" onclick={() => judge(true)}>{tr`I knew it`}</button>
        <button class="missed" onclick={() => judge(false)}>{tr`Not yet`}</button>
      </div>
    {:else}
      <button class="button" bind:this={turned} onclick={() => (shown = true)}>{tr`Show definition`}</button>
    {/if}
    <button class="quiet stop" onclick={() => (queue = null)}>{tr`Stop`}</button>
  {:else}
    <p class="face">{queue || known.length === cards.length ? tr`You know all of these terms.` : tr`Flashcards`}</p>
    <p class="left">{tr`${known.length} of ${cards.length} terms known`}</p>
    <button class="button" onclick={begin}>{known.length === cards.length ? tr`Go through them again` : known.length ? tr`Continue` : tr`Start`}</button>
  {/if}
</section>
