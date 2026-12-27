<script lang="ts">
  import type { BookSummary } from "../../../server/types";
  import { lasting } from "../../../server/pace";
  import { minutesLeft } from "./sort";
  import { app } from "./state.svelte";

  const SEASONS = ["Spring", "Summer", "Fall"];
  const when = (term: string) => Number(term.split(" ")[1]) * 10 + SEASONS.indexOf(term.split(" ")[0]!);
  /** Courses by term, the latest first. */
  const terms = $derived.by(() => {
    const by = new Map<string, BookSummary[]>();
    for (const b of app.shelf ?? []) if (b.course) by.set(b.course.term, [...by.get(b.course.term) ?? [], b]);
    return [...by].sort((a, b) => when(b[0]) - when(a[0])).map(([term, books]) => ({ term, books: books.sort((a, b) => a.course!.code.localeCompare(b.course!.code)) }));
  });
  const status = (b: BookSummary) => (b.words < 300 ? "Nothing to read yet" : b.done === b.sections ? "Finished" : `${lasting(minutesLeft(b, app.all), true)} ${b.read || b.done ? "left" : "to read"}`);
</script>

<main class="vocab courses">
  <a class="up" href="#/">Library</a>
  <h1>Courses</h1>
  {#each terms as { term, books } (term)}
    <h2>{term}</h2>
    <ul>
      {#each books as b (b.id)}
        <li><a href="#/{b.id}">
          <span class="code">{b.course!.code}</span>
          <strong>{b.title}</strong>
          <span class="what">{b.words < 300 ? "" : b.last ? `Continue with ${b.course!.next}` : `Starts with ${b.course!.next}`}</span>
          <span class="time">{status(b)}</span>
          {#if b.done}<progress max={b.sections} value={b.done} aria-label="{b.done} of {b.sections} sections complete" title="{b.done} of {b.sections} sections complete"></progress>{/if}
        </a></li>
      {/each}
    </ul>
  {:else}{#if app.shelf}<p class="none">No courses yet. Import your primers from the terminal:</p><pre>superbooks import path/to/primers</pre>{/if}{/each}
</main>
