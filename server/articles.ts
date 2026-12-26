/** Articles kept from the web. Each is stored as a book with one section, so everything that works in a book works in it. */
import { existsSync, mkdirSync, readdirSync, unlinkSync } from "node:fs";
import { join } from "node:path";
import { countWords, type Draft } from "./draft";
import type { Book } from "./types";

export class Articles {
  constructor(private dir: string) {}
  file = (id: string) => join(this.dir, `${id}.json`);
  ids = () => (existsSync(this.dir) ? readdirSync(this.dir).filter((f) => /^article-[\w-]+\.json$/.test(f)).map((f) => f.slice(0, -5)) : []);

  async add(d: Draft): Promise<string> {
    mkdirSync(this.dir, { recursive: true });
    const slug = d.title.normalize("NFKD").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 50).replace(/-$/, "") || "untitled";
    let id = `article-${slug}`;
    for (let n = 2; existsSync(this.file(id)); n++) id = `article-${slug}-${n}`;
    const title = d.title.trim(), author = d.author.trim();
    const book: Book = {
      id, title, author, edition: "", pageOffset: 0, answers: {}, answersIntro: [], linked: true,
      article: { url: d.url, site: d.site.trim(), date: d.date, words: countWords(d.blocks), added: Date.now() },
      chapters: [{ id: "a", label: "", title, part: null, epigraph: null, ...(author && { by: author }), sections: [
        { id: "a.1", title, page: 1, blocks: d.blocks.map((b, i) => ({ ...b, id: `a.1.${i + 1}`, page: 1 })) as any }] }],
    };
    await Bun.write(this.file(id), JSON.stringify(book));
    return id;
  }
  remove(id: string) { if (this.ids().includes(id)) unlinkSync(this.file(id)); }
}

/** Fetches a page as anyone would see it, without the reader's sign-ins. */
export async function fetchPage(address: string): Promise<{ url: string; html: string } | { problem: "address" | "refused" | "missing" | "unreachable" | "kind" }> {
  const url = URL.parse(address);
  if (!url || !/^https?:$/.test(url.protocol) || !url.hostname.includes(".") || /^(127|10|0|169\.254|192\.168|172\.(1[6-9]|2\d|3[01]))\.|\.(local|localhost|internal)$/.test(url.hostname)) return { problem: "address" };
  try {
    const r = await fetch(url, { signal: AbortSignal.timeout(20_000), headers: { "user-agent": "Mozilla/5.0 (compatible; personal reader)", accept: "text/html,application/xhtml+xml" } });
    if (r.status === 404 || r.status === 410) return { problem: "missing" };
    if (!r.ok) return { problem: r.status >= 500 ? "unreachable" : "refused" };
    const type = r.headers.get("content-type") ?? "";
    if (!/html/.test(type)) return { problem: "kind" };
    const data = await r.arrayBuffer();
    if (data.byteLength > 15_000_000) return { problem: "kind" };
    const named = type.match(/charset=["']?([\w-]+)/i)?.[1] ?? new TextDecoder("latin1").decode(data.slice(0, 3000)).match(/<meta[^>]+charset=["']?([\w-]+)/i)?.[1] ?? "utf-8";
    let decoder: TextDecoder;
    try { decoder = new TextDecoder(named as any); } catch { decoder = new TextDecoder(); }
    return { url: r.url || url.href, html: decoder.decode(data) };
  } catch { return { problem: "unreachable" }; }
}
