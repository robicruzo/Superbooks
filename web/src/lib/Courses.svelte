<script lang="ts">
  import { tr } from "./lang";
  import type { BookSummary } from "../../../server/types";
  import Shelf from "./Shelf.svelte";
  import { app } from "./state.svelte";

  const SEASONS = ["Spring", "Summer", "Fall"];
  const when = (term: string) => Number(term.split(" ")[1]) * 10 + SEASONS.indexOf(term.split(" ")[0]!);
  /** Courses by term, the latest first. */
  const terms = $derived.by(() => {
    const by = new Map<string, BookSummary[]>();
    for (const b of app.shelf ?? []) if (b.course) by.set(b.course.term, [...by.get(b.course.term) ?? [], b]);
    return [...by].sort((a, b) => when(b[0]) - when(a[0])).map(([term, books]) => ({ term, books: books.sort((a, b) => a.course!.code.localeCompare(b.course!.code)) }));
  });
</script>

<main class="vocab courses">
  <a class="up" href="#/">{tr`Library`}</a>
  <h1>{tr`Courses`}</h1>
  {#each terms as { term, books } (term)}
    <h2>{term}</h2>
    <Shelf {books} />
  {:else}{#if app.shelf}<p class="none">{tr`No courses yet. Import your primers from the terminal:`}</p><pre>superbooks import path/to/primers</pre>{/if}{/each}
</main>
