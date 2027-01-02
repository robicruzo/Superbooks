<script lang="ts">
  import type { PDFDocumentProxy } from "pdfjs-dist";
  import type { Entry, Flow } from "./flow";
  import { flowing, lib, openPdf } from "./pdf";
  import { EventBus, LinkTarget, PDFFindController, PDFLinkService, PDFViewer } from "pdfjs-dist/web/pdf_viewer.mjs";
  import { onMount, tick, untrack } from "svelte";
  import { inOrder, type Paper } from "../../../server/papers";
  import type { Highlight, Span } from "../../../server/types";
  import { tr, word as named } from "./lang";
  import PaperNotes from "./PaperNotes.svelte";
  import PdfText from "./PdfText.svelte";
  import { cited, joined, plain } from "./quote";
  import { app, COLORS, laid, save } from "./state.svelte";
  import { guest } from "./half";
  import { tabs } from "./tabs.svelte";

  /** A paper's pages, as they were printed. "spot" is where a link leads: "p.3", and a highlight or a height on it. */
  let { paper, spot }: { paper: Paper; spot: string[] } = $props();
  const url = untrack(() => `/api/papers/${paper.id}`);

  let box: HTMLDivElement, sheets: HTMLDivElement, finder = $state<HTMLInputElement>();
  let viewer: PDFViewer, bus: EventBus;
  let ready = $state(false), failed = $state(""), scan = $state(false);
  let highlights = $state<Highlight[]>([]);
  let page = $state(1), pages = $state(0), query = $state(""), hits = $state<{ current: number; total: number } | null>(null);
  let dark = $state(localStorage.getItem("pdf-dark") === "on"), notes = $state(innerWidth > 900 && localStorage.getItem("pdf-notes") !== "off"), written = $state(0);

  // The same words as text that rewraps, for PDFs that allow it, and the contents beside either.
  let doc = $state.raw<PDFDocumentProxy>(), text = $state.raw<Flow | null>(null), flowed = $state<PdfText>();
  let reading = $state(localStorage.getItem(`text:${untrack(() => paper.id)}`) === "on"), by = $state(Number(localStorage.getItem("pdf-text-size")) || 1);
  let contents = $state(localStorage.getItem("pdf-contents") === "on" && innerWidth > 900), here = $state.raw({ p: 1, y: 0 });
  // Why there's no text view is said until it's closed, once for each paper.
  let hushed = $state(localStorage.getItem(`why:${untrack(() => paper.id)}`) === "off");
  const why = $derived(!text?.bad ? "" : text.bad === "scan" ? tr`There’s no text view, since this is a scan.` : tr`There’s no text view, since this PDF’s text is too mixed up to rearrange.`);
  function hushWhy() { hushed = true; localStorage.setItem(`why:${paper.id}`, "off"); box.focus({ preventScroll: true }); }
  const inText = $derived(reading && !!text && !text.bad);
  const current = $derived(text?.contents.findLastIndex((e) => e.p < here.p || (e.p === here.p && e.y <= here.y + 30)) ?? -1);

  type Place = { x: number; y: number };
  let picked = $state.raw<{ spans: Span[]; at: Place } | null>(null);
  let editing = $state<{ id: string; at: Place } | null>(null);
  const edited = $derived(editing && highlights.find((h) => h.id === editing!.id));
  let told = $state.raw<{ copied: boolean; at: Place } | null>(null), hush: ReturnType<typeof setTimeout> | undefined;
  const listed = $derived(inOrder(highlights));

  const sheet = (n: number): HTMLElement | undefined => viewer.getPageView(n - 1)?.div;
  const number = (section = "") => Number(section.match(/^p\.(\d+)$/)?.[1]);

  onMount(() => {
    let task: ReturnType<typeof openPdf> | undefined, gone = false, moved = false;
    bus = new EventBus();
    const links = new PDFLinkService({ eventBus: bus, externalLinkTarget: LinkTarget.BLANK, externalLinkRel: "noopener noreferrer" });
    const find = new PDFFindController({ eventBus: bus, linkService: links });
    // Links in the PDF work, but not its forms or scripts.
    viewer = new PDFViewer({ container: box, viewer: sheets, eventBus: bus, linkService: links, findController: find, annotationMode: lib.AnnotationMode.ENABLE, removePageBorders: true });
    links.setViewer(viewer);
    bus.on("pagesinit", () => { viewer.currentScaleValue = localStorage.getItem("pdf-scale") ?? "auto"; });
    bus.on("scalechanging", (e: { presetValue?: string }) => { fitted = e.presetValue === "page-width"; });
    bus.on("pagechanging", (e: { pageNumber: number }) => { page = e.pageNumber; });
    bus.on("pagerendered", (e: { pageNumber: number }) => draw(e.pageNumber));
    const count = (e: { matchesCount: { current: number; total: number } }) => { hits = e.matchesCount; };
    bus.on("updatefindmatchescount", count);
    bus.on("updatefindcontrolstate", count);
    // Where you are is kept once you've moved, so that following a link doesn't lose your place.
    bus.on("updateviewarea", ({ location: l }: { location: { pageNumber: number; top: number } }) => {
      if (inText) return;
      if (text) here = { p: l.pageNumber, y: Math.max(0, (text.tops[l.pageNumber - 1] ?? l.top) - l.top) };
      if (moved && ready && !guest(`papers/${paper.id}`)) save(`${url}/last`, { section: `p.${l.pageNumber}`, block: `y${Math.round(l.top)}` }, 700);
    });
    const move = () => {
      moved = true;
      // From here on, reloading goes to where you've read to rather than where a link led.
      if (ready && location.hash.startsWith(`#/papers/${paper.id}/`)) history.replaceState(history.state, "", `#/papers/${paper.id}`);
    };
    for (const e of ["wheel", "pointerdown", "keydown", "touchmove"]) box.addEventListener(e, move, { passive: true });

    void (async () => {
      try {
        await app.settle();
        const r = await fetch(`${url}/marks`);
        if (!r.ok) throw new Error();
        const kept = await r.json() as { highlights: Highlight[]; last: string | null; at: string | null; letters: number | null };
        task = openPdf({ url: `${url}/pdf?${paper.pdf}` });
        const pdf = await task.promise;
        if (gone) return;
        highlights = laid(kept.highlights, `${url}/highlights`); pages = pdf.numPages; scan = kept.letters !== null && kept.letters < 40 * pages;
        const drawn = new Promise((done) => bus.on("pagesloaded", done, { once: true }));
        links.setDocument(pdf);
        viewer.setDocument(pdf);
        await drawn;
        if (gone) return;
        doc = pdf;
        const place = number(spot[0]) ? spot : kept.last ? [kept.last, kept.at ?? ""] : null;
        // A highlight is on the page, wherever you were reading.
        if (place && highlights.some((h) => h.id === place[1])) reading = false;
        if (place) show(place);
        ready = true;
        void flowing(`${url}/pdf?${paper.pdf}`, () => gone).then(async (f) => {
          if (!f || gone) return;
          text = f;
          if (f.bad) reading = false;
          const l = (viewer as unknown as { _location?: { pageNumber: number; top: number } })._location;
          if (l) here = { p: l.pageNumber, y: Math.max(0, (f.tops[l.pageNumber - 1] ?? l.top) - l.top) };
          if (inText) { await tick(); toPlace(place ?? []); }
        });
        // Not from under someone who's already writing in the notes.
        if (!document.activeElement?.closest("input, textarea, [contenteditable]")) box.focus({ preventScroll: true });
      } catch { if (!gone) failed = tr`This PDF couldn’t be opened. You can put another copy in its place from its details.`; }
    })();
    // A page that fits keeps fitting.
    const fit = new ResizeObserver(() => { if (ready && box.clientWidth && ["auto", "page-width"].includes(viewer.currentScaleValue)) { const v = viewer.currentScaleValue; viewer.currentScaleValue = v; } });
    fit.observe(box);
    return () => { gone = true; fit.disconnect(); viewer.cleanup(); void task?.destroy(); };
  });
  $effect(() => { const { id, title } = paper; untrack(() => tabs.visitPaper(id, title)); });
  // A link to another place in the paper that's already open.
  $effect(() => { const to = [...spot]; if (untrack(() => ready) && number(to[0])) untrack(() => show(to)); });
  $effect(() => { void $state.snapshot(highlights); void editing?.id; if (ready) for (let n = 1; n <= pages; n++) draw(n); });

  /** Goes to a page, a highlight on it, or a height in points: "y640" puts it at the top, "t640" a little below. */
  function show([section, block = ""]: string[]) {
    if (inText && !highlights.some((h) => h.id === block)) return toPlace([section!, block]);
    const n = Math.min(number(section), pages), h = highlights.find((h) => h.id === block), high = block.match(/^([yt])(-?\d+)$/);
    if (h) return reveal(h);
    viewer.scrollPageIntoView({ pageNumber: n, destArray: high ? [null, { name: "XYZ" }, null, Number(high[2]) + (high[1] === "t" ? 60 : 0), null] : null, allowNegativeOffset: true } as any);
  }
  /** The same place in the text. */
  function toPlace([section = "", block = ""]: string[]) {
    const p = Math.min(number(section) || 1, pages), high = block.match(/^[yt](-?\d+)$/);
    here = { p, y: high ? Math.max(0, text!.tops[p - 1]! - Number(high[1])) : 0 };
    page = p;
    flowed?.go(p, here.y);
  }
  async function read(on: boolean) {
    if (on === reading) return;
    const { p, y } = here;
    if (query) { query = ""; look(false); }
    reading = on; editing = picked = null;
    localStorage.setItem(`text:${paper.id}`, on ? "on" : "off");
    await tick();
    if (inText) { page = p; flowed?.go(p, y); flowed?.focus(); }
    else if (!on) { toPage(p, y); box.focus({ preventScroll: true }); }
  }
  const toPage = (p: number, y: number) => viewer.scrollPageIntoView({ pageNumber: p, destArray: y && text ? [null, { name: "XYZ" }, null, text.tops[p - 1]! - y + 12, null] : null, allowNegativeOffset: true } as any);
  function seePage(p: number, y: number) { here = { p, y }; void read(false); }
  function goTo(e: Entry) {
    if (innerWidth <= 900) contents = false;
    if (inText) flowed?.go(e.p, e.y); else { toPage(e.p, e.y); box.focus({ preventScroll: true }); }
  }
  function placed(p: number, y: number, moved: boolean) {
    page = p; here = { p, y };
    if (moved && !guest(`papers/${paper.id}`)) save(`${url}/last`, { section: `p.${p}`, block: y ? `y${Math.round(text!.tops[p - 1]! - y)}` : "" }, 700);
  }
  function reveal(h: Highlight) {
    if (reading) { reading = false; localStorage.setItem(`text:${paper.id}`, "off"); }
    const { p, at } = h.spans[0]!, el = p && sheet(p);
    if (!el || !at?.[0]) return;
    if (innerWidth <= 900) notes = false;
    void tick().then(() => {
      box.scrollTop = el.offsetTop + at[0]![1] * el.clientHeight - box.clientHeight / 3;
      const left = el.offsetLeft + Math.min(...at.map((r) => r[0])) * el.clientWidth - 24;
      if (left < box.scrollLeft || left > box.scrollLeft + box.clientWidth / 2) box.scrollLeft = left;
      flash = h.id;
      draw(p);
      setTimeout(() => { if (flash === h.id) flash = ""; }, 2300);
    });
  }
  let flash = "";
  // Following a link inside the paper, to a reference say, leaves a way back.
  let from = $state<{ page: number; top: number } | null>(null);
  function leave(e: MouseEvent) {
    const a = (e.target as HTMLElement).closest(".annotationLayer a");
    if (a && !a.getAttribute("target")) from = { page, top: box.scrollTop / box.scrollHeight };
  }
  function back() { box.scrollTop = from!.top * box.scrollHeight; from = null; box.focus({ preventScroll: true }); }

  /** The highlights on a page, over it. Clicks go through them to the text. */
  function draw(n: number) {
    const el = viewer.getPageView(n - 1)?.div as HTMLElement | undefined;
    if (!el) return;
    el.querySelector(":scope > .marks")?.remove();
    const mine = highlights.flatMap((h) => h.spans.filter((s) => s.p === n).map((s) => ({ h, s })));
    if (!mine.length) return;
    const over = document.createElement("div");
    over.className = "marks";
    for (const { h, s } of mine) for (const [x, y, w, t] of s.at ?? []) {
      const line = document.createElement("i");
      line.className = [h.color, h.note.trim() && "with", editing?.id === h.id && "active", flash === h.id && "found"].filter(Boolean).join(" ");
      Object.assign(line.style, { left: `${x * 100}%`, top: `${y * 100}%`, width: `${w * 100}%`, height: `${t * 100}%` });
      over.append(line);
    }
    el.append(over);
  }

  /** What's selected, as the lines it covers on each page. */
  function selected(): Span[] | null {
    const sel = getSelection();
    if (!sel?.rangeCount || sel.isCollapsed) return null;
    const range = sel.getRangeAt(0), out: Span[] = [];
    if (!sheets.contains(range.commonAncestorContainer)) return null;
    for (let n = 1; n <= pages; n++) {
      const el = sheet(n), layer = el?.querySelector(".textLayer");
      if (!el || !layer || !range.intersectsNode(layer)) continue;
      const base = el.getBoundingClientRect(), lines: string[] = [""], rects: [number, number, number, number][] = [];
      const walk = document.createTreeWalker(layer, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
      for (let node = walk.nextNode(); node; node = walk.nextNode()) {
        if (!range.intersectsNode(node)) continue;
        if (node.nodeName === "BR") { if (lines.at(-1)) lines.push(""); continue; }
        if (!(node instanceof Text)) continue;
        const from = node === range.startContainer ? range.startOffset : 0, to = node === range.endContainer ? range.endOffset : node.length;
        if (from >= to) continue;
        lines[lines.length - 1] += node.data.slice(from, to);
        if (!node.data.slice(from, to).trim()) continue;
        const part = document.createRange();
        part.setStart(node, from); part.setEnd(node, to);
        for (const r of part.getClientRects()) {
          if (r.width < 1 || r.height < 1) continue;
          const now: typeof rects[number] = [(r.left - base.left) / base.width, (r.top - base.top) / base.height, r.width / base.width, r.height / base.height], was = rects.at(-1);
          // The pieces of a line become one.
          if (was && Math.abs(was[1] + was[3] / 2 - now[1] - now[3] / 2) < Math.max(was[3], now[3]) / 2 && now[0] > was[0] && now[0] - was[0] - was[2] < 0.03) {
            const bottom = Math.max(was[1] + was[3], now[1] + now[3]);
            was[2] = now[0] + now[2] - was[0]; was[1] = Math.min(was[1], now[1]); was[3] = bottom - was[1];
          } else rects.push(now);
        }
      }
      const q = joined(lines);
      if (q && rects.length) out.push({ b: "", s: 0, e: q.length, q, p: n, at: rects.map((r) => r.map((v) => Math.round(v * 1e5) / 1e5) as typeof r) });
    }
    return out.length ? out : null;
  }

  /** Under a line, as a place in what scrolls. */
  function under({ p, at }: Span): Place {
    const el = sheet(p!)!, [x, y, w, h] = at!.at(-1)!;
    const left = el.offsetLeft + (x + w / 2) * el.clientWidth;
    return { x: left, y: el.offsetTop + (y + h) * el.clientHeight + 8 };
  }
  /** Puts what opens there under the line, but never past the sides, whatever its width. */
  const put = (at: Place) => (el: HTMLElement) => {
    el.style.maxWidth = `${box.clientWidth - 16}px`;
    const half = el.offsetWidth / 2 + 8, least = box.scrollLeft + half;
    el.style.left = `${Math.max(least, Math.min(at.x, box.scrollLeft + box.clientWidth - half))}px`;
    el.style.top = `${at.y}px`;
  };
  function pick() {
    const spans = selected();
    if (spans) editing = null;
    picked = spans && { spans, at: under(spans.at(-1)!) };
  }
  function add(color: string): Highlight {
    const id = crypto.randomUUID().slice(0, 12), h: Highlight = { id, section: `p.${picked!.spans[0]!.p}`, spans: picked!.spans.map((s) => ({ ...s, b: id })), color, note: "", created: Date.now() };
    highlights.push(h);
    keep(h, 0);
    getSelection()?.removeAllRanges();
    picked = null;
    return h;
  }
  const keep = (h: Highlight, wait = 500) => save(`${url}/highlights/${h.id}`, $state.snapshot(h), wait);
  const edit = (h: Highlight) => { picked = null; editing = { id: h.id, at: under(h.spans.at(-1)!) }; };
  /** Highlights made in the other half. */
  async function again() {
    const were = JSON.stringify(highlights), r = ready && await fetch(`${url}/marks`).catch(() => null);
    if (!r || !r.ok) return;
    const now = laid((await r.json()).highlights, `${url}/highlights`);
    if (!editing && JSON.stringify(highlights) === were && JSON.stringify(now) !== were) highlights = now;
  }
  function remove(h: Highlight) { highlights = highlights.filter((x) => x.id !== h.id); editing = null; save(`${url}/highlights/${h.id}`, null, 0); }
  /** Puts its words in the notes, with a link back to them. */
  function quote(h: Highlight) {
    const said = `> ${plain(h.spans.map((s) => s.q).join(" "))}\n>\n> [${tr`Page ${h.spans[0]!.p!}`}](#/papers/${paper.id}/${h.section}/${h.id})\n\n`, was = paper.note.trimEnd();
    app.notePaper(paper.id, `${was}${was && "\n\n"}${said}`);
    editing = null; notes = true; written++;
  }

  /** Copies its words with the citation, to paste in any note. */
  async function copy(h: Highlight) {
    const at = under(h.spans.at(-1)!);
    editing = null;
    clearTimeout(hush);
    const copied = await navigator.clipboard.writeText(cited(paper.id, h, tr`Page ${h.spans[0]!.p!}`, paper.doc ? paper.title : undefined)).then(() => true, () => false);
    told = { copied, at };
    hush = setTimeout(() => (told = null), copied ? 1500 : 5000);
  }

  function click(e: MouseEvent) {
    const el = (e.target as HTMLElement).closest<HTMLElement>(".page");
    if (!el || (e.target as HTMLElement).closest("a, .pop") || !getSelection()?.isCollapsed) return;
    const n = Number(el.dataset.pageNumber), r = el.getBoundingClientRect(), x = (e.clientX - r.left) / r.width, y = (e.clientY - r.top) / r.height;
    const h = highlights.findLast((h) => h.spans.some((s) => s.p === n && s.at?.some(([a, b, w, t]) => x >= a && x <= a + w && y >= b && y <= b + t)));
    if (h) edit(h);
  }
  function away(e: PointerEvent) { if (!(e.target as HTMLElement).closest(".pop")) editing = null; }

  let fitted = $state(false);
  function zoom(by_: number) {
    if (inText) { by = Math.min(2, Math.max(0.7, Math.round((by + by_ / 10) * 10) / 10)); if (by === 1) localStorage.removeItem("pdf-text-size"); else localStorage.setItem("pdf-text-size", String(by)); }
    else if (by_) { viewer.updateScale({ steps: by_ }); localStorage.setItem("pdf-scale", String(viewer.currentScale)); }
    else { viewer.currentScaleValue = "page-width"; localStorage.setItem("pdf-scale", "page-width"); }
  }
  const look = (again: boolean, back = false) => { if (inText) return flowed?.look(query, again, back); if (!query.trim()) hits = null; bus.dispatch("find", { source: null, type: again ? "again" : "", query: query.trim(), caseSensitive: false, entireWord: false, highlightAll: true, findPrevious: back, matchDiacritics: false }); };
  function endFind() { query = ""; hits = null; if (inText) { flowed?.look(""); flowed?.focus(); return; } bus.dispatch("find", { source: null, type: "", query: "", highlightAll: false }); bus.dispatch("findbarclose", { source: null }); box.focus({ preventScroll: true }); }
  function turn(e: Event & { currentTarget: HTMLInputElement }) {
    const n = Number(e.currentTarget.value);
    if (Number.isInteger(n) && n >= 1 && n <= pages) if (inText) { flowed?.go(n); page = n; } else viewer.currentPageNumber = n;
    e.currentTarget.value = String(page);
  }
  function keys(e: KeyboardEvent) {
    if (e.key === "f" && (e.metaKey || e.ctrlKey) && !e.shiftKey && !e.altKey) { e.preventDefault(); finder?.focus(); finder?.select(); }
    else if (e.key === "Escape" && (editing || picked)) { editing = picked = null; }
    // In a narrow window the notes cover the pages, and this leads back to them.
    else if (e.key === "Escape" && !e.defaultPrevented && notes && !(contents && text?.contents.length) && matchMedia("(max-width: 900px)").matches) {
      e.preventDefault();
      notes = false;
      void tick().then(() => { if (inText) flowed?.focus(); else box.focus({ preventScroll: true }); });
    }
  }
  const setDark = () => { dark = !dark; localStorage.setItem("pdf-dark", dark ? "on" : "off"); };
  const setContents = () => { contents = !contents; localStorage.setItem("pdf-contents", contents ? "on" : "off"); };
  const setNotes = () => { notes = !notes; localStorage.setItem("pdf-notes", notes ? "on" : "off"); };
  const focus = (el: HTMLElement) => { el.focus({ preventScroll: true }); };
</script>

<svelte:window {@attach (w) => { w.addEventListener("stale", again); return () => w.removeEventListener("stale", again); }} onkeydown={keys} onpointerdown={away} />
<svelte:document onselectionchange={() => { if (getSelection()?.isCollapsed) picked = null; }} />

<main class={["reader", { split: notes, listing: contents && !!text?.contents.length, dark }]}>
  <header>
    <a class="up" href={paper.doc ? "#/papers/documents" : "#/papers"}>{paper.doc ? tr`Documents` : tr`Papers`}</a>
    <h1 title={paper.title}>{paper.title}</h1>
    <a class="quiet" href="#/papers/{paper.id}/details">{tr`Details`}</a>
    <button class="quiet" aria-pressed={notes} onclick={setNotes}>{tr`Notes`}</button>
  </header>
  <div class="tools" role="toolbar" aria-label={tr`Pages`}>
    {#if text?.contents.length}<button class="quiet" aria-pressed={contents} onclick={setContents}>{tr`Contents`}</button>{/if}
    <span class="group views">
      <button aria-pressed={!reading} onclick={() => read(false)}>{tr`Pages`}</button>
      <button aria-pressed={reading} disabled={!ready || !!text?.bad} title={why || undefined} onclick={() => read(true)}>{tr`Text`}</button>
    </span>
    <label><span class="none">{tr`Page`}</span> <input class="pageno" inputmode="numeric" value={page} onchange={turn} disabled={!ready} /> <span class="none">/ {pages || "–"}</span></label>
    <span class="group">
      <button class="step" aria-label={tr`Smaller`} title={tr`Smaller`} disabled={!ready} onclick={() => zoom(-1)}>−</button>
      <button class="step" aria-label={tr`Larger`} title={tr`Larger`} disabled={!ready} onclick={() => zoom(1)}>+</button>
      {#if !reading}<button class="quiet" aria-pressed={fitted} disabled={!ready} onclick={() => zoom(0)}>{tr`Fit width`}</button>{/if}
    </span>
    {#if from && !reading}<button class="quiet" onclick={back}>{tr`Back to page ${from.page}`}</button>{/if}
    {#if !reading}<button class="quiet" aria-pressed={dark} onclick={setDark}>{tr`Dark pages`}</button>{/if}
    <span class="group within">
      <input type="search" aria-label={tr`Find in this PDF`} placeholder={tr`Find in this PDF`} bind:value={query} bind:this={finder} disabled={!ready || scan} oninput={() => look(false)}
        onkeydown={(e) => { if (e.key === "Enter") { e.preventDefault(); look(true, e.shiftKey); } else if (e.key === "Escape") { e.stopPropagation(); endFind(); } }} />
      <span class="none" role="status">{!query.trim() || !hits ? "" : hits.total ? tr`${hits.current} of ${hits.total}` : tr`Not found`}</span>
    </span>
  </div>
  {#if why && !hushed}<p class="none why">{why} <button aria-label={tr`Close`} title={tr`Close`} onclick={hushWhy}>×</button></p>{/if}
  <div class="desk">
    {#if contents && text?.contents.length}
      <nav class="listing" aria-label={tr`Contents`}>
        {#each text.contents as e, n}<button style:--in={Math.min(e.level, 4) - 1} aria-current={n === current ? "location" : undefined} onclick={() => goTo(e)}>{e.title}</button>{/each}
      </nav>
    {/if}
    <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
    <div class={["sheets", { away: reading }]} bind:this={box} tabindex="0" inert={reading} onpointerup={(e) => { if (!(e.target as HTMLElement).closest(".pop")) setTimeout(pick); }} onkeyup={(e) => { if (e.shiftKey || e.key === "Shift") pick(); }} onclickcapture={leave} onclick={click}>
      <div class="pdfViewer" bind:this={sheets}></div>
      {#if picked}
        <div class="pop bar" role="toolbar" aria-label={tr`Highlight`} {@attach put(picked.at)}>
          {#each COLORS as c}<button class="swatch {c}" aria-label={tr`Highlight in ${named(c)}`} title={tr`Highlight in ${named(c)}`} onpointerdown={(e) => e.preventDefault()} onclick={() => add(c)}></button>{/each}
          <button class="quiet" onpointerdown={(e) => e.preventDefault()} onclick={() => edit(add("yellow"))}>{tr`Add note`}</button>
          <button class="quiet" onpointerdown={(e) => e.preventDefault()} onclick={() => quote(add("yellow"))}>{tr`Quote in notes`}</button>
          <button class="quiet" onpointerdown={(e) => e.preventDefault()} onclick={() => copy(add("yellow"))}>{paper.doc ? tr`Copy quote with a link` : tr`Copy cited quote`}</button>
        </div>
      {:else if edited && editing}
        <div class="pop" role="dialog" aria-label={tr`Edit highlight`} {@attach put(editing.at)}>
          {#key edited.id}<textarea class="grow" rows="3" placeholder={tr`Add a note`} aria-label={tr`Note`} {@attach focus} value={edited.note} oninput={(e) => { edited.note = e.currentTarget.value; keep(edited); }}></textarea>{/key}
          <div class="bar">
            {#each COLORS as c}<button class={["swatch", c, { on: edited.color === c }]} aria-label={tr`Change to ${named(c)}`} title={tr`Change to ${named(c)}`} onclick={() => { edited.color = c; keep(edited, 0); }}></button>{/each}
            <button class="quiet" onclick={() => remove(edited)}>{tr`Remove`}</button>
            <button class="quiet" onclick={() => (editing = null)}>{tr`Done`}</button>
          </div>
          <button class="quiet" onclick={() => quote(edited)}>{tr`Quote in notes`}</button>
          <button class="quiet" onclick={() => copy(edited)}>{paper.doc ? tr`Copy quote with a link` : tr`Copy cited quote`}</button>
        </div>
      {:else if told}
        <div class="pop bar" role="status" {@attach put(told.at)}>{told.copied ? tr`Copied` : tr`It couldn’t be copied. Try again.`}</div>
      {/if}
    </div>
    {#if inText && doc && text}<PdfText pdf={doc} {text} {by} bind:this={flowed} onplace={placed} onpage={seePage} onhits={(h) => (hits = h)} />{/if}
    {#if failed}<p class="none over" role="alert">{failed}</p>{:else if !ready || (reading && !text)}<p class="none over">{tr`Opening…`}</p>{/if}
    {#if notes}
      <div class="papers beside">
        {#if scan}<p class="none">{tr`This is a scan, a picture of each page, so its text can’t be selected or searched.`}</p>{/if}
        <PaperNotes {paper} {written} />
        {#if listed.length}
          <section class="listed">
            <h2>{tr`Highlights`}</h2>
            {#each listed as h (h.id)}
              <button class={h.color} onclick={() => reveal(h)}><small>{tr`Page ${h.spans[0]!.p!}`}</small><span>{h.spans.map((s) => s.q).join(" ")}</span>{#if h.note.trim()}<b>{h.note}</b>{/if}</button>
            {/each}
          </section>
        {/if}
      </div>
    {/if}
  </div>
</main>
