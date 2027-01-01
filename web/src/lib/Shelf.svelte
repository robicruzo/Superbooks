<script lang="ts">
  import type { BookSummary } from "../../../server/types";
  import Line from "./Line.svelte";

  let { books }: { books: BookSummary[] } = $props();
</script>

<ul>{#each books as b (b.id)}<li><Line {b} /></li>{/each}</ul>
