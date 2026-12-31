<script lang="ts">
  import { untrack } from "svelte";
  import type { Imported, Kind } from "../../../server/types";
  import Correct from "./Correct.svelte";
  import Covers from "./Covers.svelte";
  import { lang, tr } from "./lang";
  import { app, folderPath, go } from "./state.svelte";

  /** Over a book that isn't on the shelf yet: what it's called, where it goes, and what to look at first. */
  let { height = $bindable() }: { height: number } = $props();
  const id = untrack(() => app.book!.id);
  let info = $state.raw<Imported | null>(null);
  let title = $state(""), author = $state(""), folder = $state(untrack(() => app.into));
  let busy = $state(false), slow = $state(false), problem = $state(""), leaving = $state(false);
  let correct = $state<Correct>(), correcting = $state(false);
  let cover = $state("own"), choosing = $state(false);
  // Covers are drawn again once the typing stops.
  let words = $state.raw({ title: "", author: "" });
  $effect(() => {
    const now = { title: title.trim(), author: author.trim() }, timer = setTimeout(() => (words = now), untrack(() => (words.title ? 400 : 0)));
    return () => clearTimeout(timer);
  });

  /** Another tab changed it. Shows what it has become, and says so. */
  async function differs() {
    const now = await fetch(`/api/imports/${id}`).then((r) => r.json()) as Imported;
    await app.reopen(id);
    info = now;
    problem = tr`This preview was changed in another tab, and now shows that version. Look it over, then try again.`;
    if (!app.section(app.route[1] ?? "") && now.start) go(`${id}/${now.start}`);
  }

  $effect(() => {
    void fetch(`/api/imports/${id}`).then(async (r) => { if (r.ok) { info = await r.json(); title = info!.title ?? ""; author = info!.author ?? ""; cover = info!.cover ?? "own"; } });
    void fetch("/api/folders").then(async (r) => { if (r.ok) { app.folders = await r.json(); if (!app.folders.includes(folder)) folder = ""; } });
  });
  const LOOK: Record<string, string> = { note: tr`Note`, table: tr`Table`, picture: tr`Caption`, list: tr`List`, verse: tr`Verse`, quote: tr`Quote` };
  const home = () => location.replace(info?.calibre ? "#/calibre" : app.into ? folderPath(app.into) : "#/");

  async function add() {
    if (busy || !title.trim()) return;
    busy = true; problem = "";
    try {
      const r = await fetch(`/api/imports/${id}/add`, { method: "PUT", body: JSON.stringify({ title, author, folder, cover, seen: info?.seen }) });
      if (r.status === 409) { await differs(); busy = false; return; }
      if (!r.ok) throw new Error();
      app.into = "";
      location.replace(`#/${(await r.json()).id}`);
    } catch { problem = tr`This couldn’t be added. Check that Superbooks is running, then try again.`; busy = false; }
  }
  async function cancel() {
    if (info?.steps && !leaving) { leaving = true; return; }
    await fetch(`/api/imports/${id}`, { method: "DELETE" }).catch(() => { /* it can be discarded from the shelf */ });
    home();
  }
  /** Changes a paragraph, or takes back the last change. Returns where that paragraph is now. */
  async function change(body: { block: string; kind: Kind; all: boolean } | null): Promise<string | null> {
    if (busy) return null;
    const done = await send(body ? "fix" : "undo", body);
    if (!done?.sections) return done?.at ?? null;
    if (done.at) go(`${id}/${done.at}`);      // sections that are back are shown
    return null;
  }
  /** Removes or joins sections, one request after another. */
  let last: Promise<unknown> = Promise.resolve();
  const recast = (what: "cut" | "join", sections: string[]) => {
    const now = last.then(async () => {
      const done = await send(what, { sections });
      if (done?.at && (what === "join" || !app.section(app.route[1] ?? ""))) go(`${id}/${done.at}`);
    });
    last = now;
    return now;
  };
  app.recast = recast;
  async function send(what: "fix" | "undo" | "cut" | "join", body: unknown): Promise<{ at: string | null; sections?: boolean } | null> {
    busy = true; problem = "";
    const timer = setTimeout(() => (slow = true), 500);
    try {
      const r = await fetch(`/api/imports/${id}/${what}`, { method: "PUT", body: JSON.stringify({ ...body as object, seen: info?.seen }) });
      if (r.status === 409 && (await r.clone().json()).error === "Changed") { await differs(); return null; }
      if (!r.ok) throw new Error();
      const done = await r.json() as { at: string | null; sections?: boolean; now: Imported };
      await app.reopen(id);
      info = done.now;
      return done;
    } catch { problem = tr`This couldn’t be changed. Everything is as it was.`; return null; }
    finally { clearTimeout(timer); busy = slow = false; }
  }
  function keys(e: KeyboardEvent) {
    if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) { e.preventDefault(); void add(); }
    else if (e.key === "Escape" && leaving) { e.preventDefault(); leaving = false; }
    else if (e.key === "Escape" && choosing) { e.preventDefault(); choosing = false; }
  }
</script>

<svelte:window onkeydown={keys} />
<section class="adding" aria-label={tr`Add this book`} bind:offsetHeight={height}>
  <form onsubmit={(e) => { e.preventDefault(); void add(); }}>
    <button type="button" class="quiet jacket" aria-expanded={choosing} disabled={!info} onclick={() => (choosing = !choosing)}>{#if info}<img src={cover === "own" ? `/api/fig/${id}/cover.png` : `/api/imports/${id}/cover/${cover}?${new URLSearchParams(words)}`} alt="" />{/if}{tr`Cover`}</button>
    <input class="name" aria-label={tr`Title`} placeholder={tr`Title`} maxlength="300" bind:value={title} />
    <input aria-label={tr`Author`} placeholder={tr`Author`} maxlength="300" bind:value={author} />
    <select aria-label={tr`Folder`} bind:value={folder}><option value="">{tr`No folder`}</option>{#each app.folders as f (f)}<option value={f}>{f.split("/").join(" / ")}</option>{/each}</select>
    <button class="button" disabled={busy || !title.trim() || !info} title="⌘↵">{tr`Add to library`}</button>
    {#if leaving}<span>{tr`Your corrections will be lost.`}</span><button type="button" class="quiet" onclick={cancel}>{tr`Discard`}</button><button type="button" class="quiet" onclick={() => (leaving = false)}>{tr`Keep`}</button>
    {:else}<button type="button" class="quiet" onclick={cancel}>{tr`Cancel`}</button>{/if}
  </form>
  {#if choosing && info}<Covers {id} own={(info.cover ?? "own") === "own"} title={words.title} author={words.author} bind:look={cover} />{/if}
  {#if info?.twin}<p>{info.twin.same ? tr`This EPUB is already in your library:` : tr`You may already have this book:`} <a href="#/{info.twin.id}">{info.twin.title.split(":")[0]}</a>{lang === "am" ? "።" : "."} {tr`Adding it makes a second copy.`}</p>{/if}
  {#if info?.text && !info.text.same}<p>{info.text.missing ? tr`Some words didn’t come through: ${info.text.missing}.` : tr`The order of the text may differ from the EPUB’s.`}</p>{/if}
  {#if info?.unread}<p>{info.unread === 1 ? tr`1 file of this EPUB is missing or couldn’t be read, so some of the book may not be here.` : tr`${info.unread} files of this EPUB are missing or couldn’t be read, so some of the book may not be here.`}</p>{/if}
  {#if info?.moved}<p>{info.moved === 1 ? tr`1 picture stood before or among the words of its paragraph, and is now below it.` : tr`${info.moved} pictures stood before or among the words of their paragraphs, and are now below them.`}</p>{/if}
  {#if info?.lost}<p>{info.lost === 1 ? tr`1 picture couldn’t be read.` : tr`${info.lost} pictures couldn’t be read.`}</p>{/if}
  {#if problem}<p role="alert">{problem}</p>{/if}
  <div class="look">
    {#if correcting}<span><kbd>↑</kbd> <kbd>↓</kbd> {tr`choose a paragraph`}, <kbd>↵</kbd> {tr`change it`}, <kbd>Esc</kbd> {tr`stop`}</span>
    {:else if info?.look?.length}<span>{tr`Worth a look:`} {#each info.look as [name, at], i (name)}{i ? ", " : ""}<a href="#/{id}/{at}">{LOOK[name]}</a>{/each}</span>{/if}
    <span class="fix" role="status">{slow ? tr`Changing…` : ""}</span>
    {#if info?.steps}<button class="quiet" disabled={busy} onclick={() => correct?.undo()}>{tr`Undo`} <kbd>⌘Z</kbd></button>{/if}
    {#if !correcting}<button class="quiet" onclick={() => correct?.begin()}>{tr`Correct a paragraph`} <kbd>C</kbd></button>{/if}
  </div>
</section>
<Correct bind:this={correct} bind:on={correcting} {id} {busy} titles={info?.titles ?? []} undoable={!!info?.steps} {change} />
