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

const BIGGEST = 15_000_000;
/** Whether an address is out on the web, and not this computer or one beside it. */
export const outside = (url: URL | null): url is URL => {
  const host = url?.hostname.replace(/\.$/, "") ?? "";
  return !!url && /^https?:$/.test(url.protocol) && host.includes(".") && !/^(127|10|0|169\.254|192\.168|172\.(1[6-9]|2\d|3[01]))\.|\.(local|localhost|internal)$/.test(host);
};
/** The whole answer, or null when it's too big. */
export async function read(r: Response, most = BIGGEST): Promise<Uint8Array | null> {
  const parts: Uint8Array[] = [];
  let size = 0;
  for await (const part of r.body ?? []) { if ((size += part.byteLength) > most) return null; parts.push(part); }
  return Buffer.concat(parts);
}

/** Asks for an address, and for those it's sent on to. Each is looked at first. Null when one isn't allowed. */
export async function follow(url: URL, accept: string, allowed: (u: URL | null) => u is URL = outside): Promise<{ r: Response; url: URL } | null> {
  const signal = AbortSignal.timeout(20_000), ask = (to: URL) => fetch(to.href, { signal, redirect: "manual", headers: { "user-agent": "Mozilla/5.0 (compatible; personal reader)", accept } });
  let r = await ask(url);
  for (let n = 0; [301, 302, 303, 307, 308].includes(r.status) && r.headers.has("location"); n++) {
    await r.body?.cancel();
    const to = URL.parse(r.headers.get("location")!, url.href);
    if (n > 9 || !allowed(to)) return null;
    r = await ask(url = to);
  }
  return { r, url };
}

/** Fetches a page as anyone would see it, without the reader's sign-ins. */
export async function fetchPage(address: string): Promise<{ url: string; html: string } | { problem: "address" | "refused" | "missing" | "unreachable" | "kind" }> {
  const first = URL.parse(address);
  if (!outside(first)) return { problem: "address" };
  try {
    const got = await follow(first, "text/html,application/xhtml+xml");
    if (!got) return { problem: "refused" };
    const { r, url } = got;
    if (r.status === 404 || r.status === 410) return { problem: "missing" };
    if (!r.ok) return { problem: r.status >= 500 ? "unreachable" : "refused" };
    const type = r.headers.get("content-type") ?? "";
    if (!/html/.test(type)) return { problem: "kind" };
    const data = await read(r);
    if (!data) return { problem: "kind" };
    const named = type.match(/charset=["']?([\w-]+)/i)?.[1] ?? new TextDecoder("latin1").decode(data.slice(0, 3000)).match(/<meta[^>]+charset=["']?([\w-]+)/i)?.[1] ?? "utf-8";
    let decoder: TextDecoder;
    try { decoder = new TextDecoder(named as any); } catch { decoder = new TextDecoder(); }
    return { url: url.href, html: decoder.decode(data) };
  } catch { return { problem: "unreachable" }; }
}
