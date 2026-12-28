<script lang="ts">
  import type { BookSummary, Reading } from "../../../server/types";
  import { untrack } from "svelte";
  import ChooseBooks from "./ChooseBooks.svelte";
  import Star from "./Star.svelte";
  import Tags from "./Tags.svelte";
  import { findBooks } from "./find";
  import Passages from "./Passages.svelte";
  import { lasting } from "../../../server/pace";
  import { minutesLeft, plainTitle, sortBooks, sortFolders, SORTS, type Sort } from "./sort";
  import { apart, app, folderPath } from "./state.svelte";

  let { folder }: { folder?: string } = $props();
  const inside = (f: string) => (app.shelf ?? []).filter((b) => b.folder === f || b.folder?.startsWith(`${f}/`)).sort((a, b) => plainTitle(a).localeCompare(plainTitle(b)));
  // A search looks through the whole library, wherever it's made.
  // It's still there on the way back from what it found.
  let query = $state<string>(history.state?.query ?? ""), field = $state<HTMLInputElement>();
  const found = $derived(query.trim() ? findBooks(app.shelf ?? [], app.folders, query) : null);
  let passage = $state("");      // the address of the first one
  // Favorites, as "*", and tags. Picking some shows the books that have them all, from every folder.
  let picked = $state<string[]>(untrack(() => folder) ? [] : history.state?.picked ?? []);
  $effect(() => { if (query !== (history.state?.query ?? "") || picked.join() !== (history.state?.picked ?? []).join()) history.replaceState({ query, picked: [...picked] }, ""); });
  const has = (b: BookSummary, p: string) => (p === "*" ? b.star : b.tags?.includes(p));
  const own = $derived((app.shelf ?? []).filter((b) => !apart(b)));
  const matches = $derived(own.filter((b) => picked.every((p) => has(b, p))));
  /** What can still be picked, and how many books that would leave. */
  const picks = $derived([...own.some((b) => b.star) || picked.includes("*") ? ["*"] : [], ...new Set([...own.flatMap((b) => b.tags ?? []), ...picked].filter((t) => t !== "*").sort((a, b) => a.localeCompare(b)))]
    .map((tag) => ({ tag, n: matches.filter((b) => has(b, tag)).length })).filter((p) => p.n || picked.includes(p.tag)));
  const pick = (tag: string) => { picked = picked.includes(tag) ? picked.filter((t) => t !== tag) : [...picked, tag]; };
  const filtering = $derived(!folder && !found && picked.length > 0);
  function seek(e: KeyboardEvent) {
    if (e.key === "Escape") query = "";
    else if (e.key === "Enter") {
      const to = found?.books[0] ? `#/${found.books[0].id}` : found?.folders[0] && folderPath(found.folders[0]) || passage;
      if (to) location.hash = to;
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
    if (doing !== "delete" && to.includes("/")) { problem = "A folder’s name can’t have a slash in it."; return; }
    busy = true;
    const was = doing, path = was === "delete" ? above : [was === "make" ? folder : above, to].filter(Boolean).join("/");
    problem = await app.arrange(was === "delete" ? { do: "delete", folder: folder! } : { do: was as "make" | "rename", folder: folder ?? "", name: to });
    busy = false;
    if (problem) return;
    doing = "";
    location.hash = path ? folderPath(path) : "#/";
  }
  const day = (at: number) => new Date(at).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
  /** One line under a book: what it's sorted by, or how long it will take. */
  function status(b: BookSummary): string {
    if (!found) {
      if (sort === "added") return `Added ${day(b.added)}`;
      if (sort === "read" && b.read) return `Read ${day(b.read)}`;
      if (sort === "spent" && b.time.seconds) return `${lasting(b.time.seconds / 60)} spent`;
    }
    if (b.reference) return "Reference";
    if (b.done === b.sections) return "Finished";
    return `${lasting(minutesLeft(b, app.all), true)} ${b.read || b.done ? "left" : "to read"}`;
  }
  /** Asks first, so that a page never opens on "nothing to export". */
  async function take(what: "notes" | "text") {
    const url = `/api/export?${new URLSearchParams({ what, ...folder ? { folder } : {} })}`;
    problem = "";
    try {
      const r = await fetch(`${url}&check`);
      if (r.status === 404) { problem = what === "notes" ? `You haven’t written or highlighted anything ${folder ? "in this folder" : "yet"}.` : "There are no books here to export."; return; }
      if (!r.ok) throw new Error();
      location.href = url;
      doing = "";
    } catch { problem = "This couldn’t be exported. Check that Superbooks is running, then try again."; }
  }
  /** Focus mode keeps its own place, which is older if you've read on without it since. */
  function resume(r: Reading) {
    const key = `place:${r.id}:${r.section}`;
    if (r.block && !localStorage.getItem(key)?.startsWith(`["${r.block}",`)) localStorage.setItem(key, JSON.stringify([r.block, 0]));
  }
  const ready = (el: HTMLInputElement) => { el.focus(); el.select(); };
</script>

<svelte:window onkeydown={keys} />

<main class="library">
  {#if folder}<a class="back" href="#/">Library</a>{#each trail.slice(0, -1) as name, i}<a class="back" href={folderPath(trail.slice(0, i + 1).join("/"))}>{name}</a>{/each}{/if}
  <header>
    <h1>{trail.at(-1) ?? "Your library"}</h1>
    {#if app.shelf?.length && exists && doing !== "choose"}<div class="seek"><input type="search" placeholder="Search titles and text" aria-label="Search your library by title or author, and the text of every book" bind:value={query} bind:this={field} onkeydown={seek} /></div>{/if}
    <div class="places"><a href="#/time">Reading time</a><a href="#/courses">Courses</a><a href="#/programming">Programming</a><a href="#/articles">Articles</a><a href="#/vocab">Vocab</a><a href="#/settings">Settings</a></div>
  </header>
  {#if !folder && !found && picks.length && doing !== "tags"}
    <div class="picks" role="group" aria-label="Show only">
      {#each picks as { tag, n } (tag)}<button aria-pressed={picked.includes(tag)} onclick={() => pick(tag)}>{tag === "*" ? "Favorites" : tag} <span>{n}</span></button>{/each}
      {#if picked.length}<button class="quiet" onclick={() => (picked = [])}>Clear</button>{/if}
    </div>
  {/if}
  {#if !folder && !found && !filtering && doing !== "tags" && app.reading.length}
    <section class="resume" aria-labelledby="resume">
      <h2 id="resume">Pick up where you left off</h2>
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
    <p class="tally" role="status">{books.length || folders.length ? [folders.length && `${folders.length} ${folders.length === 1 ? "folder" : "folders"}`, books.length && `${books.length} ${books.length === 1 ? "book" : "books"}`].filter(Boolean).join(", ") : "No title or author matches."}</p>
  {:else if app.shelf?.length && exists}
    {#if doing === "make" || doing === "rename"}
      <form class="arrange" onsubmit={(e) => { e.preventDefault(); void change(); }}>
        <input type="text" aria-label="Folder name" placeholder="Folder name" maxlength="80" bind:value={name} onkeydown={(e) => { if (e.key === "Escape") doing = ""; }} {@attach ready} />
        <button class="button" disabled={busy || !name.trim()}>{doing === "make" ? "Create" : "Rename"}</button>
        <button type="button" class="quiet" onclick={() => (doing = "")}>Cancel</button>
      </form>
    {:else if doing === "delete"}
      <div class="arrange">
        <span>Delete this folder?{inside(folder!).length || folders.length ? ` What’s in it moves to ${above ? trail.at(-2) : "your library"}.` : ""}</span>
        <button class="quiet" disabled={busy} onclick={change}>Delete</button>
        <button class="quiet" onclick={() => (doing = "")}>Keep</button>
      </div>
    {:else if doing === "export"}
      <div class="arrange">
        <span>Export {folder ? "this folder" : "your library"} as Markdown:</span>
        <button class="quiet" onclick={() => take("notes")}>Notes and highlights</button>
        <button class="quiet" onclick={() => take("text")}>Full text</button>
        <button class="quiet" onclick={() => { doing = ""; problem = ""; }}>Cancel</button>
      </div>
    {:else if doing !== "choose" && doing !== "tags"}
      <div class="arrange">
        {#if folder}<button class="quiet" onclick={() => start("choose")}>Add or remove books</button>{/if}
        {#if !filtering}<button class="quiet" onclick={() => start("make")}>New folder</button>{/if}
        {#if !folder}<button class="quiet" onclick={() => start("tags")}>Tags</button>{/if}
        {#if folder}
          <button class="quiet" onclick={() => start("rename")}>Rename</button>
          <button class="quiet" onclick={() => start("delete")}>Delete folder</button>
        {/if}
        {#if !filtering && (!folder || inside(folder).length)}<button class="quiet" onclick={() => start("export")}>Export</button>{/if}
        {#if books.length + folders.length > 1}<span class="sort">
          <label>Sort by <select value={sort} onchange={(e) => order(e.currentTarget.value as Sort, false)}>{#each Object.entries(SORTS) as [key, s]}<option value={key}>{s.name}</option>{/each}</select></label>
          <button class="quiet" aria-label="{SORTS[sort].ways[back ? 1 : 0]}. Turn the order around" onclick={() => order(sort, !back)}>{SORTS[sort].ways[back ? 1 : 0]} <span aria-hidden="true">{back ? "↑" : "↓"}</span></button>
        </span>{/if}
      </div>
    {/if}
    {#if problem}<p role="alert">{problem}</p>{/if}
  {/if}
  {#if app.shelf?.length === 0}
    <p>No books yet. Import one from your terminal:</p>
    <pre>superbooks import path/to/book.pdf</pre>
  {:else if app.shelf && !exists}
    <p>There’s no folder with this name.</p>
  {:else if folder && doing === "choose"}
    <ChooseBooks {folder} {above} onclose={() => (doing = "")} />
  {:else if doing === "tags" && !found && app.shelf}
    <Tags onrename={(was, now) => { picked = picked.flatMap((t) => (t === was ? now ?? [] : t)); }} onclose={() => (doing = "")} />
  {:else if filtering && !books.length}
    <p>No book has all of these.</p>
  {:else if app.shelf && folder && !found && !books.length && !folders.length}
    <p>This folder is empty.</p>
  {/if}
  {#if doing !== "choose" && (doing !== "tags" || found) && (folders.length || books.length)}
  <ul>
    {#each folders as { name, path, held } (path)}
      <li>
        <a href={folderPath(path)}>
          <span class="cover stack">{#each held.slice(0, 3) as b (b.id)}<img src="/api/fig/{b.id}/cover.png" alt="" />{:else}<span class="empty"></span>{/each}</span>
          <strong>{name}</strong>
          <span>Folder, {held.length} {held.length === 1 ? "book" : "books"}</span>
        </a>
      </li>
    {/each}
    {#each books as b (b.id)}
      <li>
        <a href="#/{b.id}" title={[b.title, b.edition, b.done ? `${b.done} of ${b.sections} sections complete` : ""].filter(Boolean).join("\n")}>
          <span class="cover">{#if apart(b)}<span class="leaf">{b.course?.code ?? b.programming!.about}</span>{:else}<img src="/api/fig/{b.id}/cover.png" alt="" />{/if}</span>
          <strong>{b.title.split(":")[0]}</strong>
          {#if found || filtering || b.author !== trail.at(-1)}<span>{b.author}</span>{/if}
          {#if (found || filtering) && b.folder && b.folder.split("/").at(-1) !== b.author}<span>In {b.folder.split("/").join(" / ")}</span>{/if}
          <span>{status(b)}</span>
        </a>
        {#if !apart(b)}<Star id={b.id} title={b.title.split(":")[0]!} on={!!b.star} />{/if}
      </li>
    {/each}
  </ul>
  {/if}
  {#if found}<Passages {query} bind:first={passage} />{/if}
</main>
