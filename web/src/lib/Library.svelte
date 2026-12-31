<script lang="ts">
  import Logo from "./Logo.svelte";
  import { books as many, lasting, locale, tr, word } from "./lang";
  import type { BookSummary, Reading } from "../../../server/types";
  import { tick, untrack } from "svelte";
  import ChooseBooks from "./ChooseBooks.svelte";
  import ImportBook from "./ImportBook.svelte";
  import Star from "./Star.svelte";
  import Tags from "./Tags.svelte";
  import { findBooks, same } from "./find";
  import Passages, { type Answer } from "./Passages.svelte";
  import { minutesLeft, onPage, plainTitle, sortBooks, sortFolders, SORTS, type Sort } from "./sort";
  import { apart, app, folderPath } from "./state.svelte";
  import { isVine } from "./vine";
  import Vine from "./Vine.svelte";

  let { folder }: { folder?: string } = $props();
  let adder = $state<ImportBook>();
  const inside = (f: string) => (app.shelf ?? []).filter((b) => b.folder === f || b.folder?.startsWith(`${f}/`)).sort((a, b) => plainTitle(a).localeCompare(plainTitle(b)));
  // A search looks through the whole library, wherever it's made.
  // It's still there on the way back from what it found.
  let query = $state<string>(history.state?.query ?? ""), field = $state<HTMLInputElement>();
  const found = $derived(query.trim() ? findBooks(app.shelf ?? [], app.folders, query) : null);
  let answer = $state.raw<Answer | null>(null);      // the papers and notes called that, and the first passage
  const KIND: Record<string, string> = { paper: tr`Paper`, document: tr`Document`, note: tr`Note` };
  // Favorites, as "*", and tags. Picking some shows the books that have them all, from every folder.
  let picked = $state<string[]>(untrack(() => folder) ? [] : history.state?.picked ?? []);
  $effect(() => { if (query !== (history.state?.query ?? "") || picked.join() !== (history.state?.picked ?? []).join()) history.replaceState({ query, picked: [...picked], page }, ""); });
  const has = (b: BookSummary, p: string) => (p === "*" ? b.star : b.tags?.includes(p));
  const own = $derived((app.shelf ?? []).filter((b) => !apart(b)));
  const matches = $derived(own.filter((b) => picked.every((p) => has(b, p))));
  /** What can still be picked, and how many books that would leave. */
  const picks = $derived([...own.some((b) => b.star) || picked.includes("*") ? ["*"] : [], ...new Set([...own.flatMap((b) => b.tags ?? []), ...picked].filter((t) => t !== "*").sort((a, b) => a.localeCompare(b)))]
    .map((tag) => ({ tag, n: matches.filter((b) => has(b, tag)).length })).filter((p) => p.n || picked.includes(p.tag)));
  const pick = (tag: string) => { picked = picked.includes(tag) ? picked.filter((t) => t !== tag) : [...picked, tag]; };
  /** How many books there are here, in folders too, or with the tags picked. */
  const count = $derived(folder ? inside(folder).length : matches.length);
  const filtering = $derived(!folder && !found && picked.length > 0);
  let growing = $state(false);
  let eager = "";
  function best() {
    const book = found?.books[0], name = answer?.query === query ? answer.names[0] : undefined;
    const to = name && same(name.label, query) && !(book && same(book.title.split(":")[0]!, query)) ? name.to
      : book ? `#/${book.id}` : found?.folders[0] ? folderPath(found.folders[0]) : name?.to ?? answer?.first;
    if (to) location.hash = to;
  }
  $effect(() => { if (answer && eager && answer.query === eager && eager === query) { eager = ""; untrack(best); } });
  function seek(e: KeyboardEvent) {
    if (e.key === "Escape") { query = ""; answer = null; }
    else if (e.key === "Enter") {
      // What's called just that comes first. Until the names of papers and notes are here, it waits for them.
      if (found?.books[0] && same(found.books[0].title.split(":")[0]!, query) || answer?.query === query) best(); else eager = query;
    } else return;
    e.preventDefault();
  }
  function keys(e: KeyboardEvent) {
    if (!field || !(e.key === "k" && (e.metaKey || e.ctrlKey) || (e.key === "/" && !(e.target as HTMLElement).closest("input")))) return;
    e.preventDefault();
    field.focus(); field.select();
  }

  // One order for the library and every folder.
  const kept = localStorage.getItem("sort")?.split(" ") ?? [];
  let sort = $state<Sort>(kept[0]! in SORTS ? kept[0] as Sort : "title"), back = $state(kept[1] === "back");
  function order(by: Sort, turned: boolean) { sort = by; back = turned; localStorage.setItem("sort", `${by}${turned ? " back" : ""}`); }
  const books = $derived(found ? found.books : sortBooks(picked.length ? matches : own.filter((b) => (b.folder ?? "") === (folder ?? "")), sort, back, app.all));
  // The folders directly in this one, or in the library.
  const folders = $derived.by(() => {
    if (found) return found.folders.map((path) => ({ name: path.split("/").at(-1)!, path, held: inside(path) }));
    if (picked.length) return [];
    const under = folder ? `${folder}/` : "";
    const names = app.folders.filter((f) => f.startsWith(under) && !f.slice(under.length).includes("/")).map((f) => f.slice(under.length));
    return sortFolders(names.map((name) => ({ name, path: under + name, held: inside(under + name) })), sort, back);
  });

  // The shelf goes on over pages. Another search, choice or order starts again from the first.
  let page = $state<number>(history.state?.page ?? 1);
  const shelf = $derived(onPage(folders, books, page));
  const listed = $derived([query.trim(), ...picked, sort, back].join("\n"));
  let before = untrack(() => listed);
  $effect.pre(() => { if (listed !== before) { before = listed; page = 1; } });
  $effect(() => { if (page !== (history.state?.page ?? 1)) history.replaceState({ ...history.state, page }, ""); });
  let numbers = $state<HTMLElement>();
  /** From the numbers below the shelf, the next page is read from its top. */
  async function turn(to: number, below: boolean) {
    page = to;
    if (!below) return;
    await tick();
    numbers?.scrollIntoView();
    numbers?.querySelector<HTMLElement>("[aria-current]")?.focus({ preventScroll: true });
  }
  const trail = $derived(folder?.split("/") ?? []);
  const above = $derived(trail.slice(0, -1).join("/"));
  const exists = $derived(!folder || app.folders.includes(folder));

  // A new folder opens on the list of books to put in it.
  let doing = $state<"" | "make" | "rename" | "delete" | "choose" | "export" | "tags">(untrack(() => folder && app.folders.includes(folder) && !inside(folder).length && !app.folders.some((f) => f.startsWith(`${folder}/`)) ? "choose" : ""));
  let name = $state(""), problem = $state(""), busy = $state(false);
  function start(what: typeof doing) { doing = what; problem = ""; name = what === "rename" ? trail.at(-1)! : ""; }
  async function change() {
    const to = name.trim();
    if (busy || (doing !== "delete" && !to)) return;
    if (doing !== "delete" && to.includes("/")) { problem = tr`A folder’s name can’t have a slash in it.`; return; }
    busy = true;
    const was = doing, path = was === "delete" ? above : [was === "make" ? folder : above, to].filter(Boolean).join("/");
    problem = await app.arrange(was === "delete" ? { do: "delete", folder: folder! } : { do: was as "make" | "rename", folder: folder ?? "", name: to });
    busy = false;
    if (problem) return;
    doing = "";
    location.hash = path ? folderPath(path) : "#/";
  }
  const day = (at: number) => new Date(at).toLocaleDateString(locale, { day: "numeric", month: "short", year: "numeric" });
  /** One line under a book: what it's sorted by, or how long it will take. */
  function status(b: BookSummary): string {
    if (!found) {
      if (sort === "added") return tr`Added ${day(b.added)}`;
      if (sort === "read" && b.read) return tr`Read ${day(b.read)}`;
      if (sort === "spent" && b.time.seconds) return tr`${lasting(b.time.seconds / 60)} spent`;
    }
    if (b.reference) return tr`Reference`;
    if (b.done === b.sections) return tr`Finished`;
    const time = lasting(minutesLeft(b, app.all), true);
    return b.read || b.done ? tr`${time} left` : tr`${time} to read`;
  }
  /** Asks first, so that a page never opens on "nothing to export". */
  async function take(what: "notes" | "text") {
    const url = `/api/export?${new URLSearchParams({ what, ...folder ? { folder } : {} })}`;
    problem = "";
    try {
      const r = await fetch(`${url}&check`);
      if (r.status === 404) { problem = what === "notes" ? (folder ? tr`You haven’t written or highlighted anything in this folder.` : tr`You haven’t written or highlighted anything yet.`) : tr`There are no books here to export.`; return; }
      if (!r.ok) throw new Error();
      location.href = url;
      doing = "";
    } catch { problem = tr`This couldn’t be exported. Check that Superbooks is running, then try again.`; }
  }
  /** Focus mode keeps its own place, which is older if you've read on without it since. */
  function resume(r: Reading) {
    if (r.id.startsWith("papers/")) return;
    const key = `place:${r.id}:${r.section}`;
    if (r.block && !localStorage.getItem(key)?.startsWith(`["${r.block}",`)) localStorage.setItem(key, JSON.stringify([r.block, 0]));
  }
  let stays = $state("");
  async function undo() { stays = await app.undrop(); }
  const ready = (el: HTMLInputElement) => { el.focus(); el.select(); };
</script>

<svelte:window onkeydown={keys} />

{#snippet pages(below: boolean)}
  {#if shelf.pages > 1}
    {#snippet buttons()}{#each { length: shelf.pages }, i}<button aria-label={tr`Page ${i + 1}`} aria-current={shelf.page === i + 1 ? "page" : undefined} onclick={() => turn(i + 1, below)}>{i + 1}</button>{/each}{/snippet}
    {#if below}<nav class="pages" aria-label={tr`Pages, below the shelf`}>{@render buttons()}</nav>
    {:else}<nav class="pages" aria-label={tr`Pages`} bind:this={numbers}>{@render buttons()}</nav>{/if}
  {/if}
{/snippet}

<main class="library">
  {#if growing}<Vine leaves={(app.shelf ?? []).filter((b) => b.sections && b.done === b.sections).length} onend={() => (growing = false)} />{/if}
  {#if folder}<a class="back" href="#/">{tr`Library`}</a>{#each trail.slice(0, -1) as name, i}<a class="back" href={folderPath(trail.slice(0, i + 1).join("/"))}>{name}</a>{/each}{/if}
  <header>
    <h1>{#if folder}{trail.at(-1)}{:else}<Logo />{/if}</h1>
    {#if app.shelf?.length && exists && doing !== "choose"}<div class="seek"><input type="search" placeholder={tr`Search titles and text`} aria-label={tr`Search your library by title or author, and the text of every book`} bind:value={query} bind:this={field} oninput={() => { eager = ""; if (!query.trim()) answer = null; if (isVine(query)) growing = true; }} onkeydown={seek} /></div>{/if}
    <div class="places"><a href="#/time">{tr`Reading time`}</a><a href="#/courses">{tr`Courses`}</a><a href="#/programming">{tr`Programming`}</a><a href="#/notes">{tr`Notes`}</a><a href="#/highlights">{tr`Highlights`}</a><a href="#/articles">{tr`Articles`}</a><a href="#/papers">{tr`Papers`}</a><a href="#/vocab">{tr`Vocab`}</a><a href="#/settings">{tr`Settings`}</a></div>
  </header>
  {#if app.gone}<p class="told" role="status">{stays || tr`Deleted “${app.gone.title}”.`} <button class="quiet" onclick={undo}>{tr`Undo`}</button></p>{/if}
  {#if !folder && !found && picks.length && doing !== "tags"}
    <div class="picks" role="group" aria-label={tr`Show only`}>
      {#each picks as { tag, n } (tag)}<button aria-pressed={picked.includes(tag)} onclick={() => pick(tag)}>{tag === "*" ? tr`Favorites` : tag} <span>{n}</span></button>{/each}
      {#if picked.length}<button class="quiet" onclick={() => (picked = [])}>{tr`Clear`}</button>{/if}
    </div>
  {/if}
  {#if !folder && !found && !filtering && doing !== "tags" && app.reading.length}
    <section class="resume" aria-labelledby="resume">
      <h2 id="resume">{tr`Pick up where you left off`}</h2>
      <div>
        {#each app.reading as r (r.id)}
          <a href="#/{r.id}/{r.section}{r.block && `/${r.block}`}" onclick={() => resume(r)}>
            {#if r.site || r.course}<span class="page" aria-hidden="true"></span>{:else}<img src="/api/fig/{r.id}/cover.png" alt="" />{/if}
            <span><strong>{r.site ? r.title : r.title.split(":")[0]}</strong><small>{r.site ?? [r.course, r.where].filter(Boolean).join(", ")}</small></span>
          </a>
        {/each}
      </div>
    </section>
  {/if}
  {#if found}
    <p class="tally" role="status">{books.length || folders.length ? [folders.length && (folders.length === 1 ? tr`1 folder` : tr`${folders.length} folders`), books.length && many(books.length)].filter(Boolean).join(", ") : ""}</p>
    {#if answer?.names.length}
      <div class="passages named"><section>
        <h3>{tr`Papers and notes`}</h3>
        {#each answer.names as n (n.to)}<a class="passage" href={n.to}><small>{[KIND[n.kind], n.where].filter(Boolean).join(": ")}</small><span>{n.label}</span></a>{/each}
      </section></div>
    {/if}
  {:else if app.shelf?.length && exists}
    {#if doing === "make" || doing === "rename"}
      <form class="arrange" onsubmit={(e) => { e.preventDefault(); void change(); }}>
        <input type="text" aria-label={tr`Folder name`} placeholder={tr`Folder name`} maxlength="80" bind:value={name} onkeydown={(e) => { if (e.key === "Escape") doing = ""; }} {@attach ready} />
        <button class="button" disabled={busy || !name.trim()}>{doing === "make" ? tr`Create` : tr`Rename`}</button>
        <button type="button" class="quiet" onclick={() => (doing = "")}>{tr`Cancel`}</button>
      </form>
    {:else if doing === "delete"}
      <div class="arrange">
        <span>{tr`Delete this folder?`}{inside(folder!).length || folders.length ? ` ${tr`What’s in it moves to ${above ? trail.at(-2) : word("your library")}.`}` : ""}</span>
        <button class="quiet" disabled={busy} onclick={change}>{tr`Delete`}</button>
        <button class="quiet" onclick={() => (doing = "")}>{tr`Keep`}</button>
      </div>
    {:else if doing === "export"}
      <div class="arrange">
        <span>{folder ? tr`Export this folder as Markdown:` : tr`Export your library as Markdown:`}</span>
        <button class="quiet" onclick={() => take("notes")}>{tr`Notes and highlights`}</button>
        <button class="quiet" onclick={() => take("text")}>{tr`Full text`}</button>
        <button class="quiet" onclick={() => { doing = ""; problem = ""; }}>{tr`Cancel`}</button>
      </div>
    {:else if doing !== "choose" && doing !== "tags"}
      <div class="arrange">
        <button class="quiet" title="{tr`Add book`} (A)" onclick={() => adder?.choose()}>{tr`Add book`}</button>
        <a class="quiet" href="#/calibre" onclick={() => (app.into = folder ?? "")}>{tr`From Calibre`}</a>
        {#if folder}<button class="quiet" onclick={() => start("choose")}>{tr`Add or remove books`}</button>{/if}
        {#if !filtering}<button class="quiet" onclick={() => start("make")}>{tr`New folder`}</button>{/if}
        {#if !folder}<button class="quiet" onclick={() => start("tags")}>{tr`Tags`}</button>{/if}
        {#if folder}
          <button class="quiet" onclick={() => start("rename")}>{tr`Rename`}</button>
          <button class="quiet" onclick={() => start("delete")}>{tr`Delete folder`}</button>
        {/if}
        {#if !filtering && (!folder || inside(folder).length)}<button class="quiet" onclick={() => start("export")}>{tr`Export`}</button>{/if}
        {#if count}<span class="sort">
          <span class="count" role="status">{many(count)}</span>
          {#if books.length + folders.length > 1}<label>{tr`Sort by`} <select value={sort} onchange={(e) => order(e.currentTarget.value as Sort, false)}>{#each Object.entries(SORTS) as [key, s]}<option value={key}>{s.name}</option>{/each}</select></label>
          <button class="quiet" aria-label={tr`${SORTS[sort].ways[back ? 1 : 0]}. Turn the order around`} onclick={() => order(sort, !back)}>{SORTS[sort].ways[back ? 1 : 0]} <span aria-hidden="true">{back ? "↑" : "↓"}</span></button>{/if}
        </span>{/if}
      </div>
    {/if}
    {#if problem}<p role="alert">{problem}</p>{/if}
  {/if}
  {#if app.shelf && exists}<ImportBook bind:this={adder} {folder} />{/if}
  {#if app.shelf?.length === 0}
    <p>{tr`No books yet. Drop an EPUB here, or choose one:`} <button class="quiet" onclick={() => adder?.choose()}>{tr`Add book`}</button> <a href="#/calibre">{tr`From Calibre`}</a></p>
    <p>{tr`Some books come from a PDF. Import those from your terminal:`}</p>
    <pre>superbooks import path/to/book.pdf</pre>
  {:else if app.shelf && !exists}
    <p>{tr`There’s no folder with this name.`}</p>
  {:else if folder && doing === "choose"}
    <ChooseBooks {folder} {above} onclose={() => (doing = "")} />
  {:else if doing === "tags" && !found && app.shelf}
    <Tags onrename={(was, now) => { picked = picked.flatMap((t) => (t === was ? now ?? [] : t)); }} onclose={() => (doing = "")} />
  {:else if filtering && !books.length}
    <p>{tr`No book has all of these.`}</p>
  {:else if app.shelf && folder && !found && !books.length && !folders.length}
    <p>{tr`This folder is empty.`}</p>
  {/if}
  {#if doing !== "choose" && (doing !== "tags" || found) && (folders.length || books.length)}
  {@render pages(false)}
  <ul>
    {#each shelf.folders as { name, path, held } (path)}
      <li>
        <a href={folderPath(path)}>
          <span class="cover stack">{#each held.slice(0, 3) as b (b.id)}<img src="/api/fig/{b.id}/cover.png" alt="" />{:else}<span class="empty"></span>{/each}</span>
          <strong>{name}</strong>
          <span>{tr`Folder, ${many(held.length)}`}</span>
        </a>
      </li>
    {/each}
    {#each shelf.books as b (b.id)}
      <li>
        <a href="#/{b.id}" title={[b.title, b.edition, b.done ? tr`${b.done} of ${b.sections} sections complete` : ""].filter(Boolean).join("\n")}>
          <span class="cover">{#if apart(b)}<span class="leaf">{b.course?.code ?? b.programming!.about}</span>{:else}<img src="/api/fig/{b.id}/cover.png" alt="" />{/if}</span>
          <strong>{b.title.split(":")[0]}</strong>
          {#if found || filtering || b.author !== trail.at(-1)}<span>{b.author}</span>{/if}
          {#if (found || filtering) && b.folder && b.folder.split("/").at(-1) !== b.author}<span>{tr`In ${b.folder.split("/").join(" / ")}`}</span>{/if}
          <span>{status(b)}</span>
        </a>
        {#if !apart(b)}<Star id={b.id} title={b.title.split(":")[0]!} on={!!b.star} />{/if}
      </li>
    {/each}
  </ul>
  {@render pages(true)}
  {/if}
  {#if found}<Passages {query} others={!!(books.length || folders.length)} bind:answer />{/if}
</main>
