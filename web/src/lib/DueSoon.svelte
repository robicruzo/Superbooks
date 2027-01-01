<script lang="ts">
  import { onMount } from "svelte";
  import type { Due } from "../../../server/types";
  import { soon } from "./agenda";
  import { agenda } from "./due.svelte";
  import { tr } from "./lang";

  /** One line in the library when something is due today or tomorrow. */
  onMount(() => void agenda.load());
  const near = $derived(agenda.all && soon(agenda.all, agenda.now));
  const said = (d: Due[]) => (d.length > 2 ? `${d[0]!.title} ${tr`and ${d.length - 1} more`}` : d.map((x) => x.title).join(", "));
</script>

<svelte:window onfocus={() => void agenda.load()} />

{#if near && near.today.length + near.tomorrow.length}
  <p class="soon"><a href="#/courses">{#if near.today.length}<span><b>{tr`Due today:`}</b> {said(near.today)}</span>{/if} {#if near.tomorrow.length}<span><b>{tr`Due tomorrow:`}</b> {said(near.tomorrow)}</span>{/if}</a></p>
{/if}
