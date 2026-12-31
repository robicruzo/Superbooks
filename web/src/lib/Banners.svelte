<script lang="ts">
  import { address, nameOf } from "../../../server/address";
  import { tr } from "./lang";
  import { app } from "./state.svelte";
</script>

{#if app.unsaved}
  <p class="banner" role="alert">{tr`Your latest changes aren’t saved yet. Check that Superbooks is still running in your terminal. It will keep trying while this page is open.`}</p>
{:else if app.stuck}
  <p class="banner" role="alert">{tr`Superbooks couldn’t save something you wrote, and trying again won’t help. It may be too long, or what it was about may have been deleted. Copy it somewhere else before you leave.`}</p>
{:else if app.refused}
  <p class="banner" role="alert">{tr`Your last change couldn’t be saved. Reload the page to see what was kept.`}</p>
{:else if app.recovered.length}
  <p class="banner found" role="alert">{tr`Superbooks was closed before it saved something you wrote. It’s been kept as a note:`}
    {#each app.recovered as path (path)}<a href={address(path)} onclick={() => (app.recovered = app.recovered.filter((p) => p !== path))}>{nameOf(path)}</a>{" "}{/each}
    <button onclick={() => (app.recovered = [])}>{tr`Close`}</button></p>
{/if}
