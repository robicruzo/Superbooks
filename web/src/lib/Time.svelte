<script lang="ts">
  import { AVERAGE, brief, lasting, pace } from "../../../server/pace";
  import { app } from "./state.svelte";
  import { minutesLeft } from "./sort";

  const all = $derived(app.all);
  const books = $derived((app.shelf ?? []).filter((b) => b.time.seconds >= 15).sort((a, b) => (b.read ?? 0) - (a.read ?? 0)));
  /** How much of a book is behind you, by words, in percent. */
  const share = (b: { words: number; left: number }) => b.words ? Math.round((1 - b.left / b.words) * 100) : 0;
  const known = $derived(all.words >= 300);      // before that, it says more about the average than about you
  const spent = $derived(books.reduce((n, b) => n + b.time.seconds, 0) / 60);
</script>

<main class="vocab time">
  <a class="up" href="#/">Library</a>
  <h1>Reading time</h1>
  {#if app.shelf}
    <div class="figures">
      <p class="lead"><strong>{Math.round(pace(all))}</strong> <span>words a minute{known ? "" : ", for now"}. The average adult reads {AVERAGE}</span></p>
      {#if books.length}
        <p><strong>{lasting(spent)}</strong> <span>on {books.length === 1 ? "one book" : `${books.length} books`}</span></p>
        <p><strong>{lasting(spent / books.length)}</strong> <span>a book</span></p>
        <p><strong>{lasting(all.seconds / 60 / all.days)}</strong> <span>a day you read{all.seconds / 60 > spent + 1 ? ", with articles" : ""}</span></p>
      {/if}
    </div>
    <p class="none">Your pace starts from the average and moves to your own as you read. Time left and paragraph times use it too.</p>
    {#if books.length}
      <div class="table"><table>
        <thead><tr><th>Book</th><th>Spent</th><th class="daily">A day</th><th>A paragraph</th><th>Left</th></tr></thead>
        <tbody>
          {#each books as b (b.id)}
            <tr>
              <td><a href="#/{b.id}">{b.title.split(":")[0]}</a>{#if !b.reference}<progress max="100" value={share(b)} aria-label="{share(b)}% read" title="{share(b)}% read"></progress>{/if}</td>
              <td>{lasting(b.time.seconds / 60)}</td>
              <td class="daily">{lasting(b.time.seconds / 60 / b.time.days)}</td>
              <td>{b.paragraph ? brief(b.paragraph / pace(all, b.time) * 60) : ""}</td>
              <td>{b.reference ? "" : b.done === b.sections ? "Finished" : lasting(minutesLeft(b, all), true)}</td>
            </tr>
          {/each}
        </tbody>
      </table></div>
      <p class="none">A paragraph is one of that book’s usual length.</p>
    {:else}
      <p class="none">The books you read will be listed here. The clock runs while a section is open, and stops when you’ve been away for three minutes.</p>
    {/if}
  {/if}
</main>
