<script lang="ts">
  import { lang, tr, type Lang } from "./lang";
  import { app, type Cover, type EndMark } from "./state.svelte";

  const FONTS = [["iowan", "Iowan Old Style"], ["charter", "Charter"], ["georgia", "Georgia"], ["libron", "Libron"], ["palatino", "Palatino"], ["seravek", "Seravek"], ["avenir", "Avenir Next"]] as const;
  const SIZES = [[0.9, tr`Smaller`], [1, tr`Regular`], [1.15, tr`Large`], [1.3, tr`Larger`], [1.5, tr`Largest`]] as const;
  /** The page's words are read once, so it loads again. What's still being saved goes first. */
  async function speak(to: Lang) {
    if (!await app.settle()) return;
    if (to === "en") localStorage.removeItem("lang"); else localStorage.setItem("lang", to);
    location.reload();
  }
  /** Libron doesn't come with the Mac, so it's offered only where it's installed. */
  let libron = $state(app.font === "libron");
  new FontFace("Libron there", 'local("Libron-Regular"), local("Libron Regular"), local("Libron")').load().then(() => (libron = true), () => {});

  const COVERS: { is: Cover; name: string; what: string }[] = [
    { is: "bars", name: tr`Bars`, what: tr`A bar over every line that’s hidden.` },
    { is: "nothing", name: tr`Nothing`, what: tr`Only the sentence you’re on, where it stands on the page.` },
  ];
  const MARKS: { is: EndMark; name: string; what: string }[] = [
    { is: "off", name: tr`Off`, what: "" },
    { is: "always", name: tr`Always`, what: tr`You see from the first sentence how far the paragraph goes.` },
    { is: "last", name: tr`At the last sentence`, what: tr`The ■ stays hidden until you reach the paragraph’s last sentence.` },
    { is: "count", name: tr`In place of 1/2`, what: tr`When a paragraph is split over several slides, the ■ shows on the slide where it ends, and the count in the corner goes away.` },
  ];
</script>

<main class="vocab settings">
  <a class="up" href="#/">{tr`Library`}</a>
  <h1>{tr`Settings`}</h1>
  <section>
    <h2 id="language">{tr`Language`}</h2>
    <p>{tr`Menus, buttons and messages. Your books stay in their own language.`}</p>
    <fieldset class="choice" aria-labelledby="language">
      {#each [["en", "English"], ["am", "አማርኛ"]] as const as [is, name] (is)}
        <label lang={is}><input type="radio" name="lang" value={is} checked={lang === is} onchange={() => speak(is)} />{name}</label>
      {/each}
    </fieldset>
  </section>
  <section>
    <h2>{tr`Text of your books`}</h2>
    <fieldset class="choice">
      <legend>{tr`Font`}</legend>
      {#each FONTS.filter(([is]) => is !== "libron" || libron) as [is, name] (is)}
        <label data-font={is}><input type="radio" name="font" value={is} checked={(app.font || "iowan") === is} onchange={() => app.setFont(is === "iowan" ? "" : is)} />{name}</label>
      {/each}
      <button class="quiet" aria-label={tr`Default font`} disabled={!app.font} onclick={() => app.setFont("")}>{tr`Default`}</button>
    </fieldset>
    <fieldset class="choice sizes">
      <legend>{tr`Size`}</legend>
      {#each SIZES as [is, name] (is)}
        <label><input type="radio" name="size" value={is} checked={app.size === is} onchange={() => app.setSize(is)} />{name}</label>
      {/each}
      <button class="quiet" aria-label={tr`Default size`} disabled={app.size === 1} onclick={() => app.setSize(1)}>{tr`Default`}</button>
    </fieldset>
    <div class="specimen"><div>
      <h3>{tr`How a page will look`}</h3>
      <p>Every book, article and primer is set this way. A sentence can hold <em>a title in italics</em>, <strong>a word in bold</strong> or a year such as 1936, and it should still read easily after an hour. Pick the font and size that you stop noticing.</p>
    </div></div>
  </section>
  <section>
    <h2>{tr`Hidden sentences on slides`}</h2>
    <p>{tr`What you see in place of the sentences you’re not on. On a slide,`} <kbd>R</kbd> {tr`hides them or shows them again.`}</p>
    <fieldset class="choice">
      <legend>{tr`In their place`}</legend>
      {#each COVERS as c (c.is)}<label><input type="radio" name="cover" value={c.is} checked={app.cover === c.is} onchange={() => app.setCover(c.is)} />{c.name}</label>{/each}
      <p>{COVERS.find((c) => c.is === app.cover)!.what}</p>
    </fieldset>
    <fieldset class="choice">
      <legend>{tr`Box around the paragraph`}</legend>
      {#each [[false, tr`Off`], [true, tr`On`]] as const as [is, name] (is)}<label><input type="radio" name="framed" value={is} checked={app.framed === is} onchange={() => app.setFramed(is)} />{name}</label>{/each}
      {#if app.framed}<p>{tr`A rectangle around the paragraph, so you can see how long it is.`}</p>{/if}
    </fieldset>
    <fieldset class="choice">
      <legend>{tr`■ where the paragraph ends`}</legend>
      {#each MARKS as m (m.is)}<label><input type="radio" name="endmark" value={m.is} checked={app.endMark === m.is} onchange={() => app.setEndMark(m.is)} />{m.name}</label>{/each}
      {#if app.endMark !== "off"}<p>{MARKS.find((m) => m.is === app.endMark)!.what}</p>{/if}
    </fieldset>
    {#if app.endMark !== "count"}
      <fieldset class="choice">
        <legend>{tr`Part count (1/2) on split paragraphs`}</legend>
        {#each [[false, tr`Always`], [true, tr`When the mouse moves`]] as const as [is, name] (is)}<label><input type="radio" name="count" value={is} checked={app.countRests === is} onchange={() => app.setCountRests(is)} />{name}</label>{/each}
        {#if app.countRests}<p>{tr`It comes and goes with the keys and the time left.`}</p>{/if}
      </fieldset>
    {/if}
    <!-- The last slide of a split paragraph, on its first sentence and on its last. -->
    <div class="samples">
      {#each [false, true] as end}
        <figure>
          <div class={["sample", app.cover, { framed: app.framed }]} aria-hidden="true">
            <p>{#if end}<i>{tr`One paragraph fills the screen.`} {tr`You read it a sentence at a time.`}</i> {tr`The last one ends it.`}{:else}{tr`One paragraph fills the screen.`} <i>{tr`You read it a sentence at a time.`} {tr`The last one ends it.`}</i>{/if}{#if app.endMark === "always" || app.endMark === "count" || end && app.endMark === "last"}<b>&nbsp;■</b>{/if}</p>
            {#if app.endMark !== "count" && !app.countRests}<small>2/2</small>{/if}
          </div>
          <figcaption>{end ? tr`On the last sentence` : tr`On the first sentence`}</figcaption>
        </figure>
      {/each}
    </div>
  </section>
</main>
