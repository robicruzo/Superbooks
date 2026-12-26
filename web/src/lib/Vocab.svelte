<script lang="ts">
  import { around, blank, same, sitting, today, type Word } from "../../../server/words";
  import ImportWords from "./ImportWords.svelte";
  import Meaning from "./Meaning.svelte";
  import Practice from "./Practice.svelte";
  import { app } from "./state.svelte";

  let { page }: { page?: string } = $props();
  const day = today();
  const words = $derived(app.words ?? []);
  const now = $derived(sitting(words, day).length);
  const bare = $derived(words.filter((w) => !w.def.trim()).length);

  let query = $state(""), only = $state("all"), room = $state(60);
  const shown = $derived.by(() => {
    const q = query.trim().toLowerCase();
    return words.filter((w) => (only === "all" || only === "new" && !w.known && !w.step || only === "learning" && !w.known && w.step > 0 || only === "known" && w.known || only === "bare" && !w.def.trim())
      && (!q || [w.word, w.def, w.sentence, w.from].some((t) => t.toLowerCase().includes(q))));
  });

  const rows = $derived(shown.slice(0, room).map((w) => ({ w, parts: w.sentence ? around(w.sentence, w.form, w.word) : null })));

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
    if (w.known) return "You know it";
    if (!w.def.trim()) return "No meaning yet";
    if (!w.step) return "New";
    const n = w.due - day;
    return n <= 0 ? "Due today" : n === 1 ? "Due tomorrow" : n < 14 ? `Due in ${n} days` : n < 60 ? `Due in ${Math.round(n / 7)} weeks` : `Due in ${Math.round(n / 30)} months`;
  };
  const focus = (el: HTMLElement) => el.focus();
</script>

{#snippet form()}
  <form class="edit" onsubmit={(e) => { e.preventDefault(); save(); }}>
    <input aria-label="Word" placeholder="Word" bind:value={edited!.word} {@attach isNew ? focus : undefined} />
    {#if twin}<p class="none">Already in your vocab.</p>{/if}
    <Meaning word={edited!.word} first={isNew} bind:def={edited!.def} bind:pos={edited!.pos} bind:say={edited!.say} />
    <textarea class="grow" rows="2" aria-label="Sentence" placeholder="A sentence it’s used in (optional)" bind:value={edited!.sentence}></textarea>
    <div class="bar">
      <button class="button" disabled={!edited!.word.trim() || !!twin}>Save</button>
      <button type="button" class="quiet" onclick={() => (edited = null)}>Cancel</button>
      {#if !isNew}
        <button type="button" class="quiet far" onclick={() => { edited!.known = !edited!.known; save(); }}>{edited!.known ? "Study it again" : "Already know it"}</button>
        <button type="button" class="quiet" onclick={() => drop(words.find((w) => w.id === edited!.id)!)}>Delete</button>
      {/if}
    </div>
  </form>
{/snippet}

<main class="vocab">
  {#if page === "import"}
    <a class="up" href="#/vocab">Vocab</a>
    <h1>Import words</h1>
    {#if app.words}<ImportWords />{/if}
  {:else if page === "cards" || page === "quiz"}
    <a class="up" href="#/vocab">Vocab</a>
    {#if app.words}<Practice quiz={page === "quiz"} />{/if}
  {:else}
    <a class="up" href="#/">Library</a>
    <h1>Vocab</h1>
    {#if app.words}
      {#if words.length}
        <div class="today">
          <p>{now ? `${now} ${now === 1 ? "word" : "words"} for now` : "Nothing to study for now"}</p>
          <a class="button" href="#/vocab/cards">Flashcards</a>
          <a class="button second" href="#/vocab/quiz">Multiple choice</a>
        </div>
      {:else}
        <p class="empty">No words yet. While reading, select a word and choose <strong>Add to vocab</strong>. You can also add one here, or import a list.</p>
      {/if}
      <div class="tools">
        {#if words.length}
          <input type="search" aria-label="Search your words" placeholder="Search {words.length} {words.length === 1 ? 'word' : 'words'}" bind:value={query} />
          <select aria-label="Show" bind:value={only}>
            <option value="all">All words</option><option value="new">New</option><option value="learning">Learning</option><option value="known">Known</option>
            {#if bare || only === "bare"}<option value="bare">No meaning yet ({bare})</option>{/if}
          </select>
        {/if}
        <button class="quiet" onclick={() => { edited = blank("", day); }}>Add a word</button>
        <a class="quiet" href="#/vocab/import">Import</a>
      </div>
      {#if gone}<p class="none" role="status">Deleted “{gone.word}”. <button class="quiet" onclick={() => { app.putWord(gone!); gone = null; }}>Undo</button></p>{/if}
      {#if isNew}{@render form()}{/if}
      <ul class="words">
        {#each rows as { w, parts } (w.id)}
          <li>
            {#if edited?.id === w.id}{@render form()}{:else}
              <div class="head"><strong>{w.word}</strong> <span>{w.say}</span> <small>{when(w)}</small><button class="quiet" aria-label="Edit {w.word}" onclick={() => { edited = { ...w }; }}>Edit</button></div>
              {#if w.def}<p>{#if w.pos}<em>{w.pos}</em>{" "}{/if}{w.def}</p>{/if}
              {#if w.sentence}<blockquote>{#if parts}{parts[0]}<mark>{parts[1]}</mark>{parts[2]}{:else}{w.sentence}{/if}{#if w.from}<cite>{#if w.at}<a href="#/{w.at}">{w.from}</a>{:else}{w.from}{/if}</cite>{/if}</blockquote>{/if}
            {/if}
          </li>
        {:else}
          {#if words.length}<li class="none">No words match.</li>{/if}
        {/each}
      </ul>
      {#if shown.length > room}<button class="quiet" onclick={() => (room += 200)}>Show more ({shown.length - room})</button>{/if}
    {/if}
  {/if}
</main>
