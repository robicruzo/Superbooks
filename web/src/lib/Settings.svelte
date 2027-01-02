<script lang="ts">
  import { lang, tr, type Lang } from "./lang";
  import { listener } from "./listen.svelte";
  import { NOTE_SIZES, type Cover, type EndMark, type Reveal } from "./prefs";
  import { app } from "./state.svelte";
  import { half } from "./half";
  import LibrarySize from "./LibrarySize.svelte";
  import VoiceSettings from "./VoiceSettings.svelte";

  const FONTS = [["iowan", "Iowan Old Style"], ["charter", "Charter"], ["georgia", "Georgia"], ["libron", "Libron"], ["palatino", "Palatino"], ["seravek", "Seravek"], ["avenir", "Avenir Next"]] as const;
  const PAPERS = [["plain", tr`Plain`], ["cream", tr`Cream`], ["slate", tr`Slate`], ["stark", tr`Black and white`]] as const;
  const ACCENTS = [["plum", tr`Plum`], ["brick", tr`Brick`], ["ochre", tr`Ochre`], ["green", tr`Green`], ["teal", tr`Teal`], ["violet", tr`Violet`]] as const;
  const SIZES = [[0.9, tr`Smaller`], [1, tr`Regular`], [1.15, tr`Large`], [1.3, tr`Larger`], [1.5, tr`Largest`]] as const;
  const WINDOWS = [["small", tr`Small`], ["medium", tr`Medium`], ["large", tr`Large`]] as const;
  void listener.look();      // it may have been set up since this page was opened
  /** The page's words are read once, so it loads again. What's still being saved goes first. */
  async function speak(to: Lang) {
    if (!await app.settle()) return;
    if (to === "en") localStorage.removeItem("lang"); else localStorage.setItem("lang", to);
    (half ? parent : window).location.reload();
  }
  /** Libron doesn't come with the Mac, so it's offered only where it's installed. */
  let libron = $state(app.font === "libron");
  new FontFace("Libron there", 'local("Libron-Regular"), local("Libron Regular"), local("Libron")').load().then(() => (libron = true), () => {});

  /** Each has an address of its own. Without one in it, it's the first. */
  const parts = $derived([
    ["look", tr`Theme and color`], ["text", tr`Text of your books`], ...listener.voice?.on || listener.voice?.can ? [["listening", tr`Listening`]] : [],
    ["sentence", tr`Reading by sentence`], ["slides", tr`Text on slides`], ["size", tr`Library size`], ["language", tr`Language`],
  ] as [string, string][]);
  const part = $derived(parts.find(([is]) => is === app.route[1])?.[0] ?? "look");
  $effect(() => { void part; scrollTo(0, 0); });

  const REVEALS: { is: Reveal; name: string; what: string }[] = [
    { is: "sentence", name: tr`A sentence`, what: tr`Each press of Space shows the next whole sentence, however long it is.` },
    { is: "line", name: tr`A line`, what: tr`Each press of Space shows the next line, even in the middle of a sentence.` },
  ];
  const byLine = $derived(app.reveal === "line");
  const COVERS: { is: Cover; name: string; what: string }[] = $derived([
    { is: "bars", name: tr`Bars`, what: tr`A bar over every line that’s hidden.` },
    { is: "nothing", name: tr`Nothing`, what: byLine ? tr`Only the line you’re on, where it stands on the page.` : tr`Only the sentence you’re on, where it stands on the page.` },
  ]);
  const MARKS: { is: EndMark; name: string; what: string }[] = $derived([
    { is: "off", name: tr`Off`, what: "" },
    { is: "always", name: tr`Always`, what: byLine ? tr`You see from the first line how far the paragraph goes.` : tr`You see from the first sentence how far the paragraph goes.` },
    { is: "last", name: byLine ? tr`At the last line` : tr`At the last sentence`, what: byLine ? tr`The ■ stays hidden until you reach the paragraph’s last line.` : tr`The ■ stays hidden until you reach the paragraph’s last sentence.` },
    { is: "count", name: tr`In place of 1/2`, what: tr`When a paragraph is split over several slides, the ■ shows on the slide where it ends, and the count in the corner goes away.` },
  ]);
  /** The sample's text in four lines, so that they break as a slide's do: anywhere. */
  const sample = $derived.by(() => {
    const words = `${tr`One paragraph fills the screen.`} ${tr`You read it a line at a time.`} ${tr`The last one ends it.`}`.split(" "), fourth = words.join(" ").length / 4;
    const out = ["", "", "", ""];
    let n = 0;
    for (const w of words) { out[Math.min(3, Math.floor((n + w.length / 2) / fourth))] += `${w} `; n += w.length + 1; }
    return out.map((x) => x.trim());
  });
</script>

<main class="vocab settings">
  <h1>{tr`Settings`}</h1>
  <nav class="parts" aria-label={tr`Settings`}>
    {#each parts as [is, name] (is)}
      <a href="#/settings/{is}" aria-current={part === is ? "page" : undefined}>{name}{#if is === "language"}<small lang={lang === "en" ? "am" : "en"}>{lang === "en" ? "አማርኛ" : "English"}</small>{/if}</a>
    {/each}
  </nav>
  {#if part === "look"}
  <section>
    <h2>{tr`Theme and color`}</h2>
    <fieldset class="choice">
      <legend>{tr`Theme`}</legend>
      {#each [["auto", tr`Match Mac`], ["light", tr`Light`], ["dark", tr`Dark`]] as const as [is, name] (is)}
        <label><input type="radio" name="theme" value={is} checked={app.theme === is} onchange={() => app.set("theme", is)} />{name}</label>
      {/each}
    </fieldset>
    <fieldset class="choice shades">
      <legend>{tr`Background`}</legend>
      {#each PAPERS as [is, name] (is)}
        <label><input type="radio" name="paper" value={is} checked={app.paper === is} onchange={() => app.set("paper", is)} /><i data-paper={is}></i>{name}</label>
      {/each}
    </fieldset>
    <fieldset class="choice shades">
      <legend>{tr`Color`}</legend>
      {#each ACCENTS as [is, name] (is)}
        <label><input type="radio" name="accent" value={is} checked={app.accent === is} onchange={() => app.set("accent", is)} /><i data-accent={is}></i>{name}</label>
      {/each}
      <p>{tr`For section titles, buttons, your progress and your bookmarks.`}</p>
    </fieldset>
  </section>
  {:else if part === "text"}
  <section>
    <h2>{tr`Text of your books`}</h2>
    <fieldset class="choice">
      <legend>{tr`Font`}</legend>
      {#each FONTS.filter(([is]) => is !== "libron" || libron) as [is, name] (is)}
        <label data-font={is}><input type="radio" name="font" value={is} checked={(app.font || "iowan") === is} onchange={() => app.set("font", is === "iowan" ? "" : is)} />{name}</label>
      {/each}
      <button class="quiet" aria-label={tr`Default font`} disabled={!app.font} onclick={() => app.set("font", "")}>{tr`Default`}</button>
    </fieldset>
    <fieldset class="choice sizes">
      <legend>{tr`Size`}</legend>
      {#each SIZES as [is, name] (is)}
        <label><input type="radio" name="size" value={is} checked={app.size === is} onchange={() => app.set("size", is)} />{name}</label>
      {/each}
      <button class="quiet" aria-label={tr`Default size`} disabled={app.size === 1} onclick={() => app.set("size", 1)}>{tr`Default`}</button>
    </fieldset>
    <div class="specimen"><div>
      <h3>{tr`How a page will look`}</h3>
      <p>Every book, article and primer is set this way. A sentence can hold <em>a title in italics</em>, <strong>a word in bold</strong> or a year such as 1936, and it should still read easily after an hour. Pick the font and size that you stop noticing.</p>
    </div></div>
    <fieldset class="choice">
      <legend>{tr`Window for a book’s notes`}</legend>
      {#each WINDOWS as [is, name] (is)}<label><input type="radio" name="note-window" value={is} checked={app.noteWindow === is} onchange={() => app.set("noteWindow", is)} />{name}</label>{/each}
      <button class="quiet" aria-label={tr`Default window`} disabled={app.noteWindow === "small"} onclick={() => app.set("noteWindow", "small")}>{tr`Default`}</button>
    </fieldset>
    <fieldset class="choice sizes">
      <legend>{tr`Size of the text in it`}</legend>
      {#each NOTE_SIZES as is, i (is)}<label><input type="radio" name="note-size" value={is} checked={app.noteSize === is} onchange={() => app.set("noteSize", is)} />{SIZES[i + 1]![1]}</label>{/each}
      <button class="quiet" aria-label={tr`Default size of the text in notes`} disabled={app.noteSize === 1} onclick={() => app.set("noteSize", 1)}>{tr`Default`}</button>
      <p>{tr`It opens when you click a note’s number, or press ; while reading by sentence, on slides or full screen.`}</p>
    </fieldset>
    <div class="pop term-pop sample-note note-{app.noteWindow}" style:--note={app.noteSize}><b>12</b> The harbormaster’s own account runs to eleven pages and repeats itself, but its order is worth keeping. See the town’s inventory of 1784, where the clock is first described.</div>
  </section>
  {:else if part === "listening"}
  <section>
    <h2>{tr`Listening`}</h2>
    {#if listener.voice?.on}<VoiceSettings />
    {:else}<p>{tr`Superbooks can read your books aloud, in a voice that runs on this Mac. To set it up, run this in your terminal, then reload:`}</p><p><code>superbooks voice on</code></p><p>{tr`It downloads about 1 GB, once. After that it works offline.`}</p>{/if}
  </section>
  {:else if part === "sentence"}
  <section>
    <h2>{tr`Reading by sentence`}</h2>
    <p>{tr`These keys change the same choices while you read.`}</p>
    <fieldset class="choice">
      <legend>{tr`Stop after each paragraph`} <kbd>P</kbd></legend>
      {#each [[false, tr`Off`], [true, tr`On`]] as const as [is, name] (is)}<label><input type="radio" name="stops" value={is} checked={app.stops === is} onchange={() => app.set("stops", is)} />{name}</label>{/each}
      <p>{app.stops ? tr`After a paragraph of some length, you’re asked what its point was. Slides do this too.` : tr`Space goes straight on to the next paragraph, on slides too.`}</p>
    </fieldset>
    <fieldset class="choice">
      <legend>{tr`Text size while reading by sentence`} <kbd>B</kbd></legend>
      {#each [[false, tr`As on the page`], [true, tr`Bigger`]] as const as [is, name] (is)}<label><input type="radio" name="big" value={is} checked={app.big === is} onchange={() => app.set("big", is)} />{name}</label>{/each}
    </fieldset>
  </section>
  {:else if part === "slides"}
  <section>
    <h2>{tr`Text on slides`}</h2>
    <p>{tr`The same choices count when you read the page full screen, with D.`}</p>
    <fieldset class="choice">
      <legend>{tr`Show at a time`}</legend>
      {#each REVEALS as r (r.is)}<label><input type="radio" name="reveal" value={r.is} checked={app.reveal === r.is} onchange={() => app.set("reveal", r.is)} />{r.name}</label>{/each}
      <p>{REVEALS.find((r) => r.is === app.reveal)!.what}</p>
    </fieldset>
    <fieldset class="choice">
      <legend>{tr`Hide the text you’re not on`} <kbd>R</kbd></legend>
      {#each [[false, tr`Off`], [true, tr`On`]] as const as [is, name] (is)}<label><input type="radio" name="redacted" value={is} checked={app.redacted === is} onchange={() => app.set("redacted", is)} />{name}</label>{/each}
      <p>{app.redacted ? tr`Slides open with only the part you’re on showing.` : tr`Slides open with all their text showing. The choices below count once you hide it.`}</p>
    </fieldset>
    <fieldset class="choice">
      <legend>{tr`What you’ve already read`} <kbd>T</kbd></legend>
      {#each [[false, tr`Hidden too`], [true, tr`Faintly visible`]] as const as [is, name] (is)}<label><input type="radio" name="trail" value={is} checked={app.trail === is} onchange={() => app.set("trail", is)} />{name}</label>{/each}
    </fieldset>
    <fieldset class="choice">
      <legend>{tr`Over the rest`}</legend>
      {#each COVERS as c (c.is)}<label><input type="radio" name="cover" value={c.is} checked={app.cover === c.is} onchange={() => app.set("cover", c.is)} />{c.name}</label>{/each}
      <p>{COVERS.find((c) => c.is === app.cover)!.what}</p>
    </fieldset>
    <fieldset class="choice">
      <legend>{tr`Box around the paragraph`}</legend>
      {#each [[false, tr`Off`], [true, tr`On`]] as const as [is, name] (is)}<label><input type="radio" name="framed" value={is} checked={app.framed === is} onchange={() => app.set("framed", is)} />{name}</label>{/each}
      {#if app.framed}<p>{tr`A rectangle around the paragraph, so you can see how long it is.`}</p>{/if}
    </fieldset>
    <fieldset class="choice">
      <legend>{tr`■ where the paragraph ends`}</legend>
      {#each MARKS as m (m.is)}<label><input type="radio" name="endmark" value={m.is} checked={app.endMark === m.is} onchange={() => app.set("endMark", m.is)} />{m.name}</label>{/each}
      {#if app.endMark !== "off"}<p>{MARKS.find((m) => m.is === app.endMark)!.what}</p>{/if}
    </fieldset>
    {#if app.endMark !== "count"}
      <fieldset class="choice">
        <legend>{tr`Part count (1/2) on split paragraphs`}</legend>
        {#each [[false, tr`Always`], [true, tr`When the mouse moves`]] as const as [is, name] (is)}<label><input type="radio" name="count" value={is} checked={app.countRests === is} onchange={() => app.set("countRests", is)} />{name}</label>{/each}
        {#if app.countRests}<p>{tr`It comes and goes with the keys and the time left.`}</p>{/if}
      </fieldset>
    {/if}
    <!-- The last slide of a split paragraph, on its first sentence or line and on its last. -->
    <div class="samples">
      {#each [false, true] as end}
        <figure>
          <div class={["sample", app.cover, { framed: app.framed }]} aria-hidden="true">
            <p>{#if byLine}{#each sample as text, i}{#if i}<br />{/if}{#if i === (end ? 3 : 0)}{text}{:else}<i class={{ read: end && app.trail }}>{text}</i>{/if}{/each}{:else if end}<i class={{ read: app.trail }}>{tr`One paragraph fills the screen.`} {tr`You read it a sentence at a time.`}</i> {tr`The last one ends it.`}{:else}{tr`One paragraph fills the screen.`} <i>{tr`You read it a sentence at a time.`} {tr`The last one ends it.`}</i>{/if}{#if app.endMark === "always" || app.endMark === "count" || end && app.endMark === "last"}<b>&nbsp;■</b>{/if}</p>
            {#if app.endMark !== "count" && !app.countRests}<small>2/2</small>{/if}
          </div>
          <figcaption>{byLine ? end ? tr`On the last line` : tr`On the first line` : end ? tr`On the last sentence` : tr`On the first sentence`}</figcaption>
        </figure>
      {/each}
    </div>
  </section>
  {:else if part === "size"}
  <section>
    <h2>{tr`Library size`}</h2>
    <LibrarySize />
  </section>
  {:else if part === "language"}
  <section>
    <h2 id="language">{tr`Language`}</h2>
    <p>{tr`Menus, buttons and messages. Your books stay in their own language.`}</p>
    <fieldset class="choice" aria-labelledby="language">
      {#each [["en", "English"], ["am", "አማርኛ"]] as const as [is, name] (is)}
        <label lang={is}><input type="radio" name="lang" value={is} checked={lang === is} onchange={() => speak(is)} />{name}</label>
      {/each}
    </fieldset>
  </section>
  {/if}
</main>
