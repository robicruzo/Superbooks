<script lang="ts">
  import { tr } from "./lang";
  import Shelf from "./Shelf.svelte";
  import { app } from "./state.svelte";

  const books = $derived((app.shelf ?? []).filter((b) => b.programming).sort((a, b) => a.programming!.about.localeCompare(b.programming!.about)));
</script>

<main class="vocab courses">
  <a class="up" href="#/">{tr`Library`}</a>
  <h1>{tr`Programming`}</h1>
  {#if books.length}<Shelf {books} />
  {:else if app.shelf}<p class="none">{tr`No tutorials yet. Import one from the terminal:`}</p><pre>superbooks import path/to/tutorial</pre>{/if}
</main>
