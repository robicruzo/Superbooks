<script lang="ts">
  import { tick, untrack } from "svelte";
  import { address, goodName } from "../../../server/address";
  import { flat, hasAll, wordsOf } from "../../../server/texts";
  import type { Backlink, Passage } from "../../../server/types";
  import { tr } from "./lang";
  import Guard from "./Guard.svelte";
  import Markdown from "./Markdown.svelte";
  import { vaultAt as at } from "../../../server/routes";
  import { folderOf, mine, nameOf, type What } from "./mine.svelte";
  import Status from "./Status.svelte";
  import { app } from "./state.svelte";
  import { tabs } from "./tabs.svelte";

  let { path }: { path: string } = $props();
  let menu = $state(false);      // the sidebar, in a narrow window
  let problem = $state("");
  let gone = $state<{ what: What; path: string; trash: string; open: boolean } | null>(null);
  let renaming = $state("");
  let nav: HTMLElement, title = $state<HTMLElement>();

  // What's open among the folders.
  const kept = (): string[] => { try { return JSON.parse(localStorage.getItem("folders") ?? "[]"); } catch { return []; } };
  let opened = $state.raw(new Set(kept()));
  function unfold(paths: string[], on = true) {
    opened = new Set(on ? [...opened, ...paths] : [...opened].filter((p) => !paths.includes(p)));
    localStorage.setItem("folders", JSON.stringify([...opened]));
  }
  const above = (p: string) => p.split("/").slice(0, -1).map((_, i, parts) => parts.slice(0, i + 1).join("/"));

  const key = (what: What, p: string) => (what === "folder" ? `${p}/` : p);
  const pinned = $derived(new Set(mine.all?.pins));
  const inside = $derived.by(() => {
    const at = new Map<string, { what: What; path: string }[]>();
    const add = (what: What) => (p: string) => { const up = folderOf(p); at.set(up, [...at.get(up) ?? [], { what, path: p }]); };
    mine.all?.folders.forEach(add("folder")); mine.all?.notes.forEach(add("note"));
    const rank = (x: { what: What; path: string }) => (pinned.has(key(x.what, x.path)) ? 0 : 2) + (x.what === "folder" ? 0 : 1);
    for (const list of at.values()) list.sort((a, b) => rank(a) - rank(b) || nameOf(a.path).localeCompare(nameOf(b.path), undefined, { numeric: true }));
    return at;
  });
  const count = (folder: string) => mine.all!.notes.filter((n) => n.startsWith(`${folder}/`)).length;

  $effect(() => () => mine.leave());
  $effect(() => { mine.load().catch((e) => { app.error = e instanceof TypeError ? tr`Superbooks isn’t running. Start it from your terminal, then reload.` : e.message; }); });
  $effect(() => {
    if (path) { untrack(() => mine.open(path)).catch(() => { problem = tr`Superbooks couldn’t load this page.`; }); return; }
    const last = localStorage.getItem("note");
    if (last && mine.all?.notes.includes(last)) { tabs.resume(`notes/${last}`); location.replace(address(last)); }
  });
  const note = $derived(mine.note?.path === path ? mine.note : null);
  $effect(() => {
    if (!note) return;
    const at = note.path;
    untrack(() => {
      localStorage.setItem("note", at);
      tabs.visitNote(at);
      unfold(above(at));
      menu = false;
      void tick().then(() => {
        nav.querySelector("[aria-current]")?.scrollIntoView({ block: "nearest" });
        if (mine.fresh === at && title) { title.focus(); getSelection()?.selectAllChildren(title); }
        mine.fresh = "";
      });
    });
  });

  // Notes elsewhere that link here.
  let links = $state.raw<Backlink[]>([]);
  $effect(() => {
    if (!note) return;
    let late = false;
    fetch(`/api/linked/notes/${encodeURIComponent(note.path)}`).then((r) => (r.ok ? r.json() : [])).then((l) => { if (!late) links = l; }).catch(() => { /* they're extra */ });
    return () => { late = true; links = []; };
  });

  // Names are looked through at once, and the text once the typing rests.
  let query = $state(""), within = $state.raw<Passage[]>([]);
  const q = $derived(query.trim().toLowerCase());
  $effect(() => {
    if (!q) { within = []; return; }
    const stop = new AbortController(), wait = setTimeout(() => {
      fetch(`/api/vault?${new URLSearchParams({ q })}`, { signal: stop.signal }).then((r) => (r.ok ? r.json() : [])).then((w) => (within = w)).catch(() => { /* typed on, or offline */ });
    }, 150);
    return () => { clearTimeout(wait); stop.abort(); };
  });
  const found = $derived.by(() => {
    const words = wordsOf(q);
    if (!words.length) return [];
    const names = (mine.all?.notes ?? []).filter((n) => hasAll(flat(n), words)), text = new Map(within.map((w) => [w.to, w]));
    return [...names.map((n) => ({ to: address(n), name: nameOf(n), up: folderOf(n), text: text.get(address(n))?.text })),
      ...within.filter((w) => !names.some((n) => address(n) === w.to)).map((w) => { const p = decodeURIComponent(w.to.slice(8)); return { to: w.to, name: nameOf(p), up: folderOf(p), text: w.text }; })];
  });

  async function tend(change: Parameters<typeof mine.tend>[0]) {
    problem = ""; gone = null;
    const now = await mine.tend(change);
    if (typeof now === "string") { problem = now; return null; }
    return now;
  }
  async function make(what: What, folder: string) {
    query = "";
    const now = await tend({ do: "make", what, path: folder, name: what === "note" ? tr`Untitled` : tr`New folder` });
    if (!now) return;
    if (folder) unfold([...above(folder), folder]);
    if (what === "note") { mine.fresh = now.path; location.hash = address(now.path); } else renaming = key("folder", now.path);
  }
  /** Gives it another name or folder. */
  async function move(what: What, from: string, to: string): Promise<boolean> {
    if (from === to) return true;
    if (!await tend({ do: "move", what, path: from, to })) return false;
    if (what === "folder") { opened = new Set([...opened].map((p) => (p === from || p.startsWith(`${from}/`) ? to + p.slice(from.length) : p))); unfold([]); }
    unfold(above(to));
    return true;
  }
  async function rename(what: What, from: string, typed: string): Promise<boolean> {
    const name = typed.replace(/\s+/g, " ").trim(), up = folderOf(from);
    if (!name) return false;
    if (!goodName(name)) { problem = tr`A name can’t begin with a dot, have a slash or colon in it, or be very long.`; return false; }
    return move(what, from, up ? `${up}/${name}` : name);
  }
  async function drop(what: What, at: string) {
    const open = what === "note" ? path === at : path.startsWith(`${at}/`), now = await tend({ do: "delete", what, path: at });
    if (!now) return;
    gone = { what, path: at, trash: now.trash, open };
    if (open) { localStorage.removeItem("note"); location.replace("#/notes"); }
  }
  async function undo() {
    const { what, path: at, trash, open } = gone!;
    const now = await tend({ do: "restore", what, path: at, trash });
    if (now && open && what === "note") location.hash = address(now.path);
  }

  // The menu on a note or folder, or on the space around them.
  let on = $state.raw<{ what: What; path: string; x: number; y: number; from: HTMLElement | null } | null>(null), moving = $state(false);
  function ask(e: MouseEvent, what: What, at: string) {
    e.preventDefault(); e.stopPropagation();
    const by = e.currentTarget as HTMLElement, r = by.getBoundingClientRect(), keyed = !e.clientX && !e.clientY;
    moving = false;
    on = { what, path: at, x: keyed ? r.left + 20 : e.clientX, y: keyed ? r.bottom : e.clientY, from: document.activeElement as HTMLElement };
  }
  const close = () => { on?.from?.focus(); on = null; };
  /** Kept inside the window, with the first choice ready for the keyboard. */
  function place(el: HTMLElement) {
    void moving;
    const { x, y } = untrack(() => on!);
    el.style.left = `${Math.max(8, Math.min(x, innerWidth - el.offsetWidth - 8))}px`;
    el.style.top = `${Math.max(8, Math.min(y, innerHeight - el.offsetHeight - 8))}px`;
    el.querySelector("button")?.focus({ preventScroll: true });
  }
  function step(e: KeyboardEvent) {
    if (e.key === "Escape" || e.key === "Tab") { e.preventDefault(); e.stopPropagation(); close(); return; }
    const all = [...(e.currentTarget as HTMLElement).querySelectorAll("button")], i = all.indexOf(document.activeElement as HTMLButtonElement);
    const to = e.key === "ArrowDown" ? i + 1 : e.key === "ArrowUp" ? i - 1 + all.length : -1;
    if (to >= 0) { e.preventDefault(); all[to % all.length]!.focus(); }
  }
  const places = $derived(on ? ["", ...mine.all!.folders.toSorted((a, b) => a.localeCompare(b, undefined, { numeric: true }))].filter((f) => f !== folderOf(on!.path) && !(on!.what === "folder" && (f === on!.path || f.startsWith(`${on!.path}/`)))) : []);
  const pick = (act: () => void) => () => { act(); on = null; };
  const ready = (el: HTMLInputElement) => { el.focus(); el.select(); };
  function named(e: Event, what: What, at: string) {
    if (!renaming) return;
    renaming = "";
    void rename(what, at, (e.currentTarget as HTMLInputElement).value);
  }
  /** Whose title is being changed. Its page may have been left by the time it's done. */
  let titled = "";
  async function entitle(e: FocusEvent) {
    const el = e.currentTarget as HTMLElement, at = titled;
    if (mine.all?.notes.includes(at) && el.textContent !== nameOf(at) && !await rename("note", at, el.textContent ?? "")) el.textContent = nameOf(at);
  }
</script>

<svelte:window onfocus={() => void mine.look()} {@attach (w) => { const f = () => void mine.look(); w.addEventListener("stale", f); return () => w.removeEventListener("stale", f); }} onpointerdown={(e) => { if (on && !(e.target as HTMLElement).closest(".menu-pop")) on = null; }} onresize={() => (on = null)} />

{#snippet level(up: string)}
  {#each inside.get(up) ?? [] as x (key(x.what, x.path))}
    {const name = $derived(nameOf(x.path))}
    <li>
      {#if renaming === key(x.what, x.path)}
        <input class="rename" aria-label={tr`Name`} value={name} onblur={(e) => named(e, x.what, x.path)} onkeydown={(e) => { if (e.key === "Enter") named(e, x.what, x.path); else if (e.key === "Escape") renaming = ""; }} {@attach ready} />
      {:else}
        <!-- svelte-ignore a11y_no_static_element_interactions -->
        <div class="row" oncontextmenu={(e) => ask(e, x.what, x.path)}>
          {#if x.what === "folder"}
            <button class="fold" aria-expanded={opened.has(x.path)} onclick={() => unfold([x.path], !opened.has(x.path))}><svg viewBox="0 0 10 10" aria-hidden="true"><path d="M3.5 1.5 7 5 3.5 8.5" /></svg><span>{name}</span>{#if pinned.has(`${x.path}/`)}{@render pin()}{/if}<span class="n">{count(x.path) || ""}</span></button>
          {:else}
            <a href={address(x.path)} aria-current={x.path === path ? "page" : undefined}><span>{name}</span>{#if pinned.has(x.path)}{@render pin()}{/if}</a>
          {/if}
          <button class="more" aria-label={tr`Options for ${name}`} aria-haspopup="menu" onclick={(e) => ask(e, x.what, x.path)}><svg viewBox="0 0 16 4" width="14" fill="currentColor" aria-hidden="true"><circle cx="2" cy="2" r="1.4" /><circle cx="8" cy="2" r="1.4" /><circle cx="14" cy="2" r="1.4" /></svg></button>
        </div>
        {#if x.what === "folder" && opened.has(x.path)}<ul>{@render level(x.path)}</ul>{/if}
      {/if}
    </li>
  {/each}
{/snippet}
{#snippet pin()}<svg class="pin" viewBox="0 0 12 12" role="img" aria-label={tr`Pinned`}><path d="M4 1.5h4M4.7 1.5v3.2L3 7h6L7.3 4.7V1.5M6 7v3.8" /></svg>{/snippet}

<div class={["shell vault", { menu }]}>
  <button class="toc" aria-label={menu ? tr`Hide contents` : tr`Show contents`} title={menu ? tr`Hide contents` : tr`Show contents`} aria-expanded={menu} onclick={() => (menu = !menu)}><svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><path d="M2 3.5h12M2 8h12M2 12.5h12" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" /></svg></button>
  <aside>
    <header>
      <p class="book">{tr`Notes`}</p>
      <input class="find" type="search" placeholder={tr`Search your notes`} aria-label={tr`Search your notes`} bind:value={query} />
      <p class="new"><button class="quiet" onclick={() => make("note", folderOf(path))}>{tr`New note`}</button><button class="quiet" onclick={() => make("folder", "")}>{tr`New folder`}</button></p>
    </header>
    <!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
    <nav bind:this={nav} aria-label={tr`Notes`} oncontextmenu={(e) => { if (!(e.target as HTMLElement).closest("a, input")) ask(e, "folder", ""); }}>
      {#if q}
        <ul class="hits">
          {#each found as f (f.to)}<li><a href={f.to} aria-current={f.to === address(path) ? "page" : undefined}><span>{f.name}</span>{#if f.up}<small>{f.up.replaceAll("/", ", ")}</small>{/if}{#if f.text}<small>{#each f.text as [t, hit]}{#if hit}<b>{t}</b>{:else}{t}{/if}{/each}</small>{/if}</a></li>
          {:else}<li class="part">{tr`No note has these words.`}</li>{/each}
        </ul>
      {:else}
        <ul class="tree">{@render level("")}</ul>
        {#if mine.all?.books?.length}
          <p class="part">{tr`From your books`}</p>
          <ul class="tree">{#each mine.all.books as b (b.id)}<li><a href="#/{b.id}/notes"><span>{b.title}</span></a></li>{/each}</ul>
        {/if}
      {/if}
    </nav>
  </aside>
  <button class="scrim" aria-label={tr`Close contents`} onclick={() => (menu = false)}></button>
  <main>
    {#if problem}<p class="told" role="alert">{problem}</p>{/if}
    {#if gone}<p class="told" role="status">{tr`“${nameOf(gone.path)}” is in the trash.`} <button class="quiet" onclick={undo}>{tr`Undo`}</button></p>{/if}
    <Guard onfail={() => (links = [])}>
    {#if note}
      <article class="notes own">
        <header>
          <p>{folderOf(note.path).replaceAll("/", ", ")} <Status url={at(note.path)} /></p>
          {#key note.path}<h1 contenteditable="plaintext-only" spellcheck="false" bind:this={title} onfocus={() => (titled = note.path)} onblur={entitle}
            onkeydown={(e) => { if (e.key === "Enter") { e.preventDefault(); document.querySelector<HTMLElement>(".own .cm-content")?.focus(); } else if (e.key === "Escape") { title!.textContent = nameOf(note.path); title!.blur(); } }}>{nameOf(note.path)}</h1>{/key}
          {#if mine.kept}<p class="told" role="alert">{tr`This note was changed in two places. The other version is now “${nameOf(mine.kept)}”.`} <a href={address(mine.kept)}>{tr`Open it`}</a></p>{/if}
        </header>
        {#key mine.turn}<Markdown text={mine.text} label={nameOf(note.path)} hint={tr`Write here. Type @ to refer to a book or paper, [@ to cite a paper, [[ to link to another note, or / to add a heading, a list, a table and more.`} from="notes/{note.path}" outline onchange={(t) => mine.write(t)} />{/key}
        {#if links.length}
          <section class="linked">
            <h2>{tr`Linked from`}</h2>
            {#each links as l (l.to)}<a href={l.to}><small>{l.name}{l.book && `, ${l.book}`}</small><span>{l.line}</span></a>{/each}
          </section>
        {/if}
      </article>
    {:else if mine.all && (!path || mine.missing)}
      <article class="notes own">
        <p class="empty">{path ? tr`This note isn’t here. It may have been renamed, moved or deleted in another app.` : mine.all.notes.length ? tr`Choose a note, or start a new one.` : tr`Notes that aren’t about one book go here. They can link to any book, passage or note.`}</p>
        <button class="button" onclick={() => make("note", "")}>{tr`New note`}</button>
      </article>
    {/if}
    </Guard>
  </main>
</div>

{#if on}
  {const { what, path: at } = $derived(on)}
  <div class="menu-pop" role="menu" tabindex="-1" onkeydown={step} {@attach place}>
    {#if moving}
      <p>{tr`Move to`}</p>
      {#each places as f (f)}<button role="menuitem" onclick={pick(() => void move(what, at, f ? `${f}/${nameOf(at)}` : nameOf(at)))} style:padding-left="{12 + (f ? f.split("/").length : 0) * 14}px">{f ? nameOf(f) : tr`Notes`}</button>{/each}
    {:else}
      {#if what === "folder"}
        <button role="menuitem" onclick={pick(() => void make("note", at))}>{tr`New note`}</button>
        <button role="menuitem" onclick={pick(() => void make("folder", at))}>{tr`New folder`}</button>
      {/if}
      {#if at}
        {#if what === "folder"}<hr />{/if}
        <button role="menuitem" onclick={pick(() => (renaming = key(what, at)))}>{tr`Rename`}</button>
        {#if places.length}<button role="menuitem" onclick={() => (moving = true)}>{tr`Move to…`}</button>{/if}
        <button role="menuitem" onclick={pick(() => void tend({ do: "pin", what, path: at, on: !pinned.has(key(what, at)) }))}>{pinned.has(key(what, at)) ? tr`Unpin` : tr`Pin to the top`}</button>
        <hr />
        <button role="menuitem" onclick={pick(() => void drop(what, at))}>{tr`Delete`}</button>
      {/if}
    {/if}
  </div>
{/if}
