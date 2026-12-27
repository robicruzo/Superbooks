<script lang="ts">
  import Shelf from "./Shelf.svelte";
  import { app } from "./state.svelte";

  const books = $derived((app.shelf ?? []).filter((b) => b.programming).sort((a, b) => a.programming!.about.localeCompare(b.programming!.about)));
</script>

<main class="vocab courses">
  <a class="up" href="#/">Library</a>
  <h1>Programming</h1>
  {#if books.length}<Shelf {books} />
  {:else if app.shelf}<p class="none">No tutorials yet. Import one from the terminal:</p><pre>superbooks import path/to/tutorial</pre>{/if}
</main>
