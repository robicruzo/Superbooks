<script lang="ts">
  import type { Paper } from "../../../server/papers";
  import type { Backlink } from "../../../server/types";
  import { tr } from "./lang";
  import Markdown from "./Markdown.svelte";
  import Status from "./Status.svelte";
  import { address, nameOf } from "../../../server/address";
  import { app } from "./state.svelte";

  /** Your notes on a paper, and the notes elsewhere that link to it. "written" counts what the app added to them itself. */
  let { paper, written = 0 }: { paper: Paper; written?: number } = $props();
  let links = $state.raw<Backlink[]>([]);
  $effect(() => {
    let late = false;
    void app.settle().then(() => fetch(`/api/linked/papers/${paper.id}`)).then((r) => (r.ok ? r.json() : [])).then((l) => { if (!late) links = l; }).catch(() => { /* they're extra */ });
    return () => { late = true; };
  });
</script>

<section class="notes own">
  <div class="top"><h2>{tr`My notes`}</h2><Status url="/api/papers/{paper.id}/note" /></div>
  {#if app.kept?.url === `/api/papers/${paper.id}/note`}<p class="told" role="alert">{app.kept.left ? tr`What you wrote was for a paper that was here before this one. It’s now “${nameOf(app.kept.path)}”.` : tr`These notes were changed in two places. The other version is now “${nameOf(app.kept.path)}”.`} <a href={address(app.kept.path)}>{tr`Open it`}</a></p>{/if}
  {#key `${written} ${app.turns[`/api/papers/${paper.id}/note`]}`}<Markdown text={paper.note} label={tr`Notes on ${paper.title}`} hint={tr`Write here. Type @ to refer to a book or paper, [@ to cite a paper, [[ to link to another note, or / to add a heading, a list, a table and more.`} from="papers/{paper.id}" onchange={(t) => app.notePaper(paper.id, t)} />{/key}
</section>
{#if links.length}
  <section class="linked">
    <h2>{tr`Linked from`}</h2>
    {#each links as l (l.to)}<a href={l.to}><small>{l.name}{l.book && `, ${l.book}`}</small><span>{l.line}</span></a>{/each}
  </section>
{/if}
