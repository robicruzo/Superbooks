<script lang="ts">
  import { app } from "./state.svelte";
</script>

<main class="library">
  <h1>Your library</h1>
  {#if app.shelf?.length === 0}
    <p>No books yet. Import one from your terminal:</p>
    <pre>superbooks import path/to/book.pdf</pre>
  {/if}
  <ul>
    {#each app.shelf ?? [] as b (b.id)}
      <li>
        <a href="#/{b.id}">
          <img src="/api/fig/{b.id}/cover.png" alt="" width="150" />
          <span class="about">
            <strong>{b.title}</strong>
            <span>{b.author}</span>
            <span>{b.edition}</span>
            <span class="where">
              {#if b.reference}Reference{:else if b.done === b.sections}Finished{:else if b.last}{b.done} of {b.sections} sections complete{:else}{b.sections} sections{/if}
            </span>
            <span class="button">{b.reference ? "Open" : b.last ? "Continue reading" : "Start reading"}</span>
          </span>
        </a>
      </li>
    {/each}
  </ul>
</main>
