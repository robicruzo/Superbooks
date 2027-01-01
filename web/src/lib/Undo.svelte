<script lang="ts">
  import { tr } from "./lang";
  import { app } from "./state.svelte";

  /** Says which book was just deleted, and brings it back. */
  let stays = $state("");
  const undo = async () => { stays = await app.undrop(); };
</script>

{#if app.gone}<p class="told" role="status">{stays || tr`Deleted “${app.gone.title}”.`} <button class="quiet" onclick={undo}>{tr`Undo`}</button></p>{/if}
