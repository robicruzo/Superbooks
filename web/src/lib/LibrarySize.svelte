<script lang="ts">
  import type { LibrarySize } from "../../../server/types";
  import { tr } from "./lang";
  import { megabytes } from "./text";

  let size = $state.raw<LibrarySize | null>(null), failed = $state(false);
  fetch("/api/size").then((r) => (r.ok ? r.json() : Promise.reject())).then((r) => (size = r), () => (failed = true));
  const sum = (rows: [string, number][]) => rows.reduce((n, [, b]) => n + b, 0);
  const yours = $derived<[string, number][]>(size ? [[tr`Books and courses`, size.books], [tr`Papers and documents`, size.papers], [tr`Articles`, size.articles], [tr`Notes, highlights and progress`, size.notes]] : []);
  const beside = $derived<[string, number][]>(size ? [[tr`Search index`, size.search], [tr`Audio of what you’ve listened to`, size.audio], [tr`Deleted books`, size.deleted]] : []);
</script>

{#snippet table(name: string, rows: [string, number][])}
  <table>
    <thead><tr><th scope="col">{name}</th><td>{megabytes(sum(rows))}</td></tr></thead>
    <tbody>{#each rows.filter(([, b]) => b) as [what, b] (what)}<tr><th scope="row">{what}</th><td>{megabytes(b)}</td></tr>{/each}</tbody>
  </table>
{/snippet}

{#if failed}<p role="alert">{tr`Superbooks isn’t answering. Check that it’s running, then try again.`}</p>
{:else if size}
  <p>{tr`The room your library takes on this Mac. Superbooks itself and its voice aren’t counted.`}</p>
  {@render table(tr`Your library`, yours)}
  {#if sum(beside)}{@render table(tr`Kept beside it`, beside)}{/if}
{/if}
