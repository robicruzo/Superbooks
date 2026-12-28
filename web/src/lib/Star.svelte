<script lang="ts">
  import { tr } from "./lang";
  import { app } from "./state.svelte";
  let { id, title, on }: { id: string; title: string; on: boolean } = $props();
</script>

<button class="star" aria-pressed={on} aria-label={tr`Favorite: ${title}`} title={on ? tr`Remove from favorites` : tr`Add to favorites`} onclick={() => app.setStar(id, !on)}>
  <svg viewBox="0 0 20 20" width="18" height="18" aria-hidden="true"><path d="M10 2.6l2.3 4.7 5.2.75-3.75 3.65.9 5.15L10 14.4l-4.65 2.45.9-5.15L2.5 8.05l5.2-.75z" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round" /></svg>
</button>
