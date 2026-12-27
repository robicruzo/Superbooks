<script lang="ts">
  import { AVERAGE, brief, lasting, pace } from "../../../server/pace";
  import { app } from "./state.svelte";
  import { minutesLeft } from "./sort";

  const all = $derived(app.all);
  const books = $derived((app.shelf ?? []).filter((b) => b.time.seconds >= 15).sort((a, b) => (b.read ?? 0) - (a.read ?? 0)));
  const known = $derived(all.words >= 300);      // before that, it says more about the average than about you
  const spent = $derived(books.reduce((n, b) => n + b.time.seconds, 0) / 60);
</script>

<main class="vocab time">
  <a class="up" href="#/">Library</a>
  <h1>Reading time</h1>
  {#if app.shelf}
    {#if known}
      <p>You read about <strong>{Math.round(all.words / (all.paced / 60))} words a minute</strong>. The average adult reads {AVERAGE}. A paragraph of 100 words takes you about {brief(100 / (all.words / all.paced))}.</p>
    {:else}
      <p>The average adult reads about {AVERAGE} words a minute. Time left starts from that, and moves to your own pace as you read.</p>
    {/if}
    {#if books.length}
      <p>You’ve spent {lasting(spent)} on {books.length === 1 ? "one book" : `${books.length} books, or ${lasting(spent / books.length)} a book`}. On the days you read, that’s {lasting(all.seconds / 60 / all.days)} a day{all.seconds / 60 > spent + 1 ? ", with articles" : ""}.</p>
      <div class="table"><table>
        <thead><tr><th>Book</th><th>Spent</th><th>A day</th><th>A paragraph</th><th>Left</th></tr></thead>
        <tbody>
          {#each books as b (b.id)}
            <tr>
              <td><a href="#/{b.id}">{b.title.split(":")[0]}</a></td>
              <td>{lasting(b.time.seconds / 60)}</td>
              <td>{lasting(b.time.seconds / 60 / b.time.days)}</td>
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
