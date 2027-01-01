<script lang="ts">
  import { books as many, brief, lasting, tr } from "./lang";
  import { AVERAGE, pace } from "../../../server/pace";
  import { short, app } from "./state.svelte";
  import { paged } from "./paged.svelte";
  import Pages from "./Pages.svelte";
  import { minutesLeft, onPage } from "./sort";

  const all = $derived(app.all);
  const books = $derived((app.shelf ?? []).filter((b) => b.time.seconds >= 15).sort((a, b) => (b.read ?? 0) - (a.read ?? 0)));
  const at = paged(() => "");
  const sheet = $derived(onPage([], books, at.page));
  /** How much of a book is behind you, by words, in percent. */
  const share = (b: { words: number; left: number }) => b.words ? Math.round((1 - b.left / b.words) * 100) : 0;
  const known = $derived(all.words >= 300);      // before that, it says more about the average than about you
  const spent = $derived(books.reduce((n, b) => n + b.time.seconds, 0) / 60);
</script>

<main class="vocab time">
  <a class="up" href="#/">{tr`Library`}</a>
  <h1>{tr`Reading time`}</h1>
  {#if app.shelf}
    <div class="figures">
      <p class="lead"><strong>{Math.round(pace(all))}</strong> <span>{known ? tr`words a minute. The average adult reads ${AVERAGE}` : tr`words a minute, for now. The average adult reads ${AVERAGE}`}</span></p>
      {#if books.length}
        <p><strong>{lasting(spent)}</strong> <span>{tr`on ${many(books.length)}`}</span></p>
        <p><strong>{lasting(spent / books.length)}</strong> <span>{tr`a book`}</span></p>
        <p><strong>{lasting(all.seconds / 60 / all.days)}</strong> <span>{all.seconds / 60 > spent + 1 ? tr`a day you read, with articles` : tr`a day you read`}</span></p>
      {/if}
    </div>
    <p class="none">{tr`Your pace starts from the average and moves to your own as you read. Time left and paragraph times use it too.`}</p>
    {#if books.length}
      <Pages pages={sheet.pages} page={sheet.page} onturn={(to) => (at.page = to)}>
      <div class="table"><table>
        <thead><tr><th>{tr`Book`}</th><th>{tr`Spent`}</th><th class="daily">{tr`A day`}</th><th>{tr`A paragraph`}</th><th>{tr`Left`}</th></tr></thead>
        <tbody>
          {#each sheet.books as b (b.id)}
            <tr>
              <td><a href="#/{b.id}">{short(b)}</a>{#if b.slides}<small>{b.edition}</small>{/if}{#if !b.reference}<progress max="100" value={share(b)} aria-label={tr`${share(b)}% read`} title={tr`${share(b)}% read`}></progress>{/if}</td>
              <td>{lasting(b.time.seconds / 60)}</td>
              <td class="daily">{lasting(b.time.seconds / 60 / b.time.days)}</td>
              <td>{b.paragraph ? brief(b.paragraph / pace(all, b.time) * 60) : ""}</td>
              <td>{b.reference ? "" : b.done === b.sections ? tr`Finished` : lasting(minutesLeft(b, all), true)}</td>
            </tr>
          {/each}
        </tbody>
      </table></div>
      </Pages>
      <p class="none">{tr`A paragraph is one of that book’s usual length.`}</p>
    {:else}
      <p class="none">{tr`The books you read will be listed here. The clock runs while a section is open, and stops when you’ve been away for three minutes.`}</p>
    {/if}
  {/if}
</main>
