<script lang="ts">
  import { tr, words as many } from "./lang";
  import { around, blank, same, sitting, today, type Word } from "../../../server/words";
  import { flat, hasAll, wordsOf } from "../../../server/texts";
  import ImportWords from "./ImportWords.svelte";
  import Meaning from "./Meaning.svelte";
  import { paged } from "./paged.svelte";
  import Pages from "./Pages.svelte";
  import Practice from "./Practice.svelte";
  import { onPage } from "./sort";
  import { app } from "./state.svelte";

  let { page }: { page?: string } = $props();
  const day = today();
  const words = $derived(app.words ?? []);
  const now = $derived(sitting(words, day).length);
  const bare = $derived(words.filter((w) => !w.def.trim()).length);

  let query = $state(""), only = $state("all");
  const texts = $derived(new Map(words.map((w) => [w, flat([w.word, w.def, w.sentence, w.from].join("\n"))])));
  const shown = $derived.by(() => {
    const q = wordsOf(query);
    return words.filter((w) => (only === "all" || only === "new" && !w.known && !w.step || only === "learning" && !w.known && w.step > 0 || only === "known" && w.known || only === "bare" && !w.def.trim())
      && hasAll(texts.get(w)!, q));
  });

  const at = paged(() => [page, only, query.trim()].join("\n"));
  const sheet = $derived(onPage([], shown, at.page, 50));
  const rows = $derived(sheet.books.map((w) => ({ w, parts: w.sentence ? around(w.sentence, w.form, w.word) : null })));

  let edited = $state<Word | null>(null);      // a copy, saved when it's done
  let gone = $state.raw<Word | null>(null);
  const isNew = $derived(!!edited && !words.some((w) => w.id === edited!.id));
  const twin = $derived(isNew && edited!.word.trim() ? words.find((w) => same(w.word, edited!.word)) : undefined);
  function save() {
    if (!edited!.word.trim() || twin) return;
    app.putWord({ ...$state.snapshot(edited!), word: edited!.word.trim(), def: edited!.def.trim() });
    edited = null;
  }
  function drop(w: Word) { gone = w; edited = null; app.dropWord(w.id); }

  const when = (w: Word) => {
    if (w.known) return tr`You know it`;
    if (!w.def.trim()) return tr`No meaning yet`;
    if (!w.step) return tr`New`;
    const n = w.due - day;
    return n <= 0 ? tr`Due today` : n === 1 ? tr`Due tomorrow` : n < 14 ? tr`Due in ${n} days` : n < 60 ? tr`Due in ${Math.round(n / 7)} weeks` : tr`Due in ${Math.round(n / 30)} months`;
  };
  const focus = (el: HTMLElement) => el.focus();
</script>

{#snippet form()}
  <form class="edit" onsubmit={(e) => { e.preventDefault(); save(); }}>
    <input aria-label={tr`Word`} placeholder={tr`Word`} bind:value={edited!.word} {@attach isNew ? focus : undefined} />
    {#if twin}<p class="none">{tr`Already in your vocab.`}</p>{/if}
    <Meaning word={edited!.word} first={isNew} bind:def={edited!.def} bind:pos={edited!.pos} bind:say={edited!.say} />
    <textarea class="grow" rows="2" aria-label={tr`Sentence`} placeholder={tr`A sentence it’s used in (optional)`} bind:value={edited!.sentence}></textarea>
    <div class="bar">
      <button class="button" disabled={!edited!.word.trim() || !!twin}>{tr`Save`}</button>
      <button type="button" class="quiet" onclick={() => (edited = null)}>{tr`Cancel`}</button>
      {#if !isNew}
        <button type="button" class="quiet far" onclick={() => { edited!.known = !edited!.known; save(); }}>{edited!.known ? tr`Study it again` : tr`Already know it`}</button>
        <button type="button" class="quiet rid" onclick={() => drop(words.find((w) => w.id === edited!.id)!)}>{tr`Delete`}</button>
      {/if}
    </div>
  </form>
{/snippet}

<main class="vocab">
  {#if page === "import"}
    <a class="up" href="#/vocab">{tr`Vocab`}</a>
    <h1>{tr`Import words`}</h1>
    {#if app.words}<ImportWords />{/if}
  {:else if page === "cards" || page === "quiz"}
    <a class="up" href="#/vocab">{tr`Vocab`}</a>
    {#if app.words}<Practice quiz={page === "quiz"} />{/if}
  {:else}
    <h1>{tr`Vocab`}</h1>
    {#if app.words}
      {#if words.length}
        <div class="today">
          <p>{now ? tr`${many(now)} for now` : tr`Nothing to study for now`}</p>
          <a class="button" href="#/vocab/cards">{tr`Flashcards`}</a>
          <a class="button second" href="#/vocab/quiz">{tr`Multiple choice`}</a>
        </div>
      {:else}
        <p class="empty">{tr`No words yet. While reading, select a word and choose “Add to vocab”. You can also add one here, or import a list.`}</p>
      {/if}
      <div class="tools">
        {#if words.length}
          <input type="search" aria-label={tr`Search your words`} placeholder={tr`Search ${many(words.length)}`} bind:value={query} />
          <select aria-label={tr`Show`} bind:value={only}>
            <option value="all">{tr`All words`}</option><option value="new">{tr`New`}</option><option value="learning">{tr`Learning`}</option><option value="known">{tr`Known`}</option>
            {#if bare || only === "bare"}<option value="bare">{tr`No meaning yet (${bare})`}</option>{/if}
          </select>
        {/if}
        <button class={["button", { second: words.length }]} onclick={() => { edited = blank("", day); }}>{tr`Add a word`}</button>
        <a class="quiet" href="#/vocab/import">{tr`Import`}</a>
      </div>
      {#if gone}<p class="none" role="status">{tr`Deleted “${gone.word}”.`} <button class="quiet" onclick={() => { app.putWord(gone!); gone = null; }}>{tr`Undo`}</button></p>{/if}
      {#if isNew}{@render form()}{/if}
      <Pages pages={sheet.pages} page={sheet.page} onturn={(to) => (at.page = to)}>
      <ul class="words">
        {#each rows as { w, parts } (w.id)}
          <li>
            {#if edited?.id === w.id}{@render form()}{:else}
              <div class="head"><strong>{w.word}</strong> <span>{w.say}</span> <small>{when(w)}</small><button class="quiet" aria-label={tr`Edit ${w.word}`} onclick={() => { edited = { ...w }; }}>{tr`Edit`}</button></div>
              {#if w.def}<p>{#if w.pos}<em>{w.pos}</em>{" "}{/if}{w.def}</p>{/if}
              {#if w.sentence}<blockquote>{#if parts}{parts[0]}<mark>{parts[1]}</mark>{parts[2]}{:else}{w.sentence}{/if}{#if w.from}<cite>{#if w.at}<a href="#/{w.at}">{w.from}</a>{:else}{w.from}{/if}</cite>{/if}</blockquote>{/if}
            {/if}
          </li>
        {:else}
          {#if words.length}<li class="none">{tr`No words match.`}</li>{/if}
        {/each}
      </ul>
      </Pages>
    {/if}
  {/if}
</main>
