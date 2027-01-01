<script lang="ts">
  import { tr } from "./lang";
  import { countWords, lineText } from "../../../server/draft";
  import { address, dated, fromPage, fromPaste, paywalled, siteName, type Clip } from "./clip";
  import { app, go } from "./state.svelte";

  let link = $state(""), url = $state("");      // what is in the box at the top, and the link kept with the article
  let busy = $state(false), pasting = $state(false), problem = $state("");
  let body = $state(""), doubted = $state(false);      // the link may be to something else
  let clip = $state.raw<Clip | null>(null);
  let head = $state({ title: "", author: "", site: "", date: "" });
  let without = $state<number[]>([]);      // lines left out of the preview
  const had = $derived(app.articles!.find((a) => a.url && a.url === address(clip ? url : link)));
  const unclear = $derived(!!url.trim() && !address(url));
  const blocks = $derived(clip?.blocks.filter((_, i) => !without.includes(i)) ?? []);
  const words = $derived(countWords(blocks));

  const WHY = {
    address: tr`That doesn’t look like the link to a web page.`,
    refused: tr`This site doesn’t let Superbooks fetch the article. Paste its text instead.`,
    missing: tr`There’s no page at this link. Check it, or paste the text.`,
    unreachable: tr`The site didn’t answer. Try again later, or paste the text.`,
    kind: tr`This link isn’t to a page of text. You can paste the text instead.`,
  };

  function preview(c: Clip) {
    clip = c; without = [];
    head = { title: c.title, author: c.author, site: c.site, date: c.date };
  }
  function start() { clip = null; doubted = false; problem = ""; body = ""; url = ""; pasting = false; }
  function byHand() { start(); pasting = true; url = address(link) ?? ""; }
  /** Keeps the link with an article whose text is pasted. It says something about the site and date too. */
  function keep() {
    const to = address(link);
    if (!to) { problem = WHY.address; return; }
    url = to; problem = ""; doubted = false;
    if (clip) { head.site ||= siteName(to); head.date ||= dated(to); }
  }

  async function get() {
    start();
    const to = address(link);
    if (!to) { problem = WHY.address; return; }
    url = to;
    if (paywalled(to)) { pasting = true; return; }
    busy = true;
    try {
      const page = await fetch("/api/page", { method: "PUT", body: JSON.stringify({ url: to }) }).then((r) => r.json());
      if (page.problem) { problem = WHY[page.problem as keyof typeof WHY]; pasting = page.problem !== "address"; return; }
      const found = await fromPage(page.html, address(page.url) ?? to);
      if (found && !found.cut) { url = found.url; preview(found); return; }
      problem = found?.words ? tr`Only the start of this article came through, so it may be behind a paywall. Paste its text instead.` : tr`No article turned up on this page. You can paste its text instead.`;
      pasting = true;
    } catch { problem = tr`Superbooks isn’t answering. Check that it’s running, then try again.`; }
    finally { busy = false; }
  }

  async function take(html: string, plain: string) {
    if (!html.trim() && !plain.trim()) return;
    url = address(link) ?? url;
    const c = await fromPaste(html, plain, url);
    if (!c.blocks.length) { problem = tr`There’s no text in what you pasted.`; return; }
    problem = ""; url = c.url; doubted = !!c.doubt;
    preview(c);
    if (c.doubt) { link ||= c.doubt; problem = tr`This text is from ${c.site}, but the link is to ${siteName(c.doubt)}, so the link was left out. If it’s right, save it above.`; }
  }
  function paste(e: ClipboardEvent) {
    const html = e.clipboardData?.getData("text/html") ?? "", plain = e.clipboardData?.getData("text/plain") ?? "";
    // A piece added to text already there is just typing.
    if (body.trim()) return;
    e.preventDefault();
    void take(html, plain);
  }

  async function save() {
    if (pasting && !doubted && !url.trim() && address(link)) keep();
    busy = true;
    try {
      const r = await fetch("/api/articles", { method: "PUT", body: JSON.stringify({ url: address(url) ?? "", ...head, blocks }) });
      if (!r.ok) throw new Error();
      await app.loadArticles();
      go("articles");
    } catch { problem = tr`This couldn’t be saved. Check that Superbooks is running, then try again.`; busy = false; }
  }
  const focus = (el: HTMLElement) => el.focus();
</script>

<div class="add">
  <form class="bar" onsubmit={(e) => { e.preventDefault(); if (pasting) keep(); else void get(); }}>
    <input type="text" inputmode="url" aria-label={tr`Link`} placeholder={tr`Paste the link`} bind:value={link} {@attach focus} />
    {#if pasting}<button class="button" disabled={!link.trim() || address(link) === url}>{url && address(link) === url ? tr`Link saved` : tr`Save link`}</button>
    {:else}<button class="button" disabled={busy || !link.trim()}>{busy && !clip ? tr`Fetching…` : tr`Get article`}</button>{/if}
  </form>
  {#if !pasting && !clip}<p><button class="quiet" onclick={byHand}>{tr`Paste the text instead`}</button></p>{/if}
  {#if had}<p class="none">{tr`You already have this one:`} <a href="#/{had.id}">{had.title}</a>{had.done ? tr`, in the archive` : ""}.</p>{/if}
  {#if problem}<p role="alert">{problem}</p>{/if}

  {#if pasting && !clip}
    <p class="none">{tr`Open the article in Firefox and turn on Reader View`} (<kbd>⌥</kbd> <kbd>⌘</kbd> <kbd>R</kbd>). {tr`Select all and copy`} (<kbd>⌘</kbd> <kbd>A</kbd>, <kbd>⌘</kbd> <kbd>C</kbd>){tr`, then paste here.`}</p>
    <textarea rows="7" aria-label={tr`The article’s text`} placeholder={tr`Paste the article`} bind:value={body} onpaste={paste} {@attach focus}></textarea>
    {#if body.trim()}<div><button class="button" onclick={() => take("", body)}>{tr`Preview`}</button></div>{/if}
    {#if address(link) && !paywalled(address(link)!)}<p><button class="quiet" onclick={get}>{tr`Get it from the link instead`}</button></p>{/if}
  {/if}

  {#if clip}
    <div class="fields">
      <label>{tr`Title`} <input bind:value={head.title} /></label>
      <label>{tr`Author`} <input bind:value={head.author} /></label>
      <label>{tr`Site`} <input bind:value={head.site} /></label>
      <label>{tr`Date`} <input type="date" bind:value={head.date} /></label>
      <label class="wide">{tr`Original link`} <input type="text" inputmode="url" aria-invalid={unclear} bind:value={url} /></label>
    </div>
    {#if unclear}<p role="alert">{WHY.address}</p>{/if}
    <p class="none">{words < 200 ? tr`${words} words. That’s short: check that the whole article is here. Click a line to leave it out.` : tr`${words.toLocaleString("en-US")} words. Click a line to leave it out.`}</p>
    <div class="preview">
      {#each clip.blocks as b, i}
        <button class={{ head: b.t === "h2" || b.t === "h3" }} aria-pressed={!without.includes(i)} onclick={() => (without = without.includes(i) ? without.filter((x) => x !== i) : [...without, i])}>{b.t !== "table" && b.mk ? `${b.mk} ` : ""}{lineText(b)}</button>
      {/each}
    </div>
    <div class="bar">
      <button class="button" disabled={busy || !head.title.trim() || unclear || !blocks.length} onclick={save}>{tr`Save`}</button>
      <button class="quiet" onclick={byHand}>{tr`Paste the text instead`}</button>
    </div>
  {/if}
</div>
