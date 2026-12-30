<script lang="ts">
  import { tr } from "./lang";
  import { app } from "./state.svelte";

  /** Where the note is saved. */
  let { url }: { url: string } = $props();
  const step = $derived(app.told?.url === url ? app.told.step : "");
</script>

<!-- Empty while you type and once it's saved, but always there, so that screen readers hear it change. -->
<span class="status" role="status">{app.unsaved || app.stuck ? tr`Not saved yet` : step === "saving" ? tr`Saving…` : step === "saved" ? tr`Saved` : ""}</span>
