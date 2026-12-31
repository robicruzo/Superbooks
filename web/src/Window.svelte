<script lang="ts">
  import App from "./App.svelte";
  import { split } from "./lib/halves.svelte";
  import Split from "./lib/Split.svelte";
</script>

{#if split.on}<Split />{:else}<App />{/if}
