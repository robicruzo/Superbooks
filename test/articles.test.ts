import { afterAll, expect, test } from "bun:test";
import { existsSync, mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fetchPage } from "../server/articles";
import { serve } from "../server/index";
import { blank } from "../server/words";
import { address, dated, domain, fromPaste, junk, paywalled, siteName, together } from "../web/src/lib/clip";

const home = mkdtempSync(join(tmpdir(), "superbooks-articles-"));
const app = serve(0, home), base = `http://127.0.0.1:${app.server.port}/api`;
afterAll(async () => { await app.stop(); rmSync(home, { recursive: true }); });
const put = (path: string, body: unknown, headers = {}) => fetch(base + path, { method: "PUT", body: JSON.stringify(body), headers });
const draft = { url: "https://example.com/a", title: "Rivers: A Report", author: "A. Writer", site: "Example", date: "2026-12-24",
  blocks: [{ t: "p", r: [["The river ", ""], ["rose", "i out:https://example.com/r?to:x"]] }, { t: "h2", r: [["Later", ""]] }, { t: "table", rows: [[[["a", ""]], [["b", ""]]]] }] };

test("keeps an article, archives it, finds it and deletes it with its notes", async () => {
  const { id } = await (await put("/articles", draft)).json() as any;
  expect(id).toBe("article-rivers-a-report");
  expect((await (await put("/articles", draft)).json() as any).id).toBe("article-rivers-a-report-2");
  const book = await (await fetch(`${base}/books/${id}`)).json() as any;
  expect(book.chapters[0].sections[0].blocks.map((b: any) => b.id)).toEqual(["a.1.1", "a.1.2", "a.1.3"]);
  expect(book.article.words).toBe(6);
  expect(await (await fetch(`${base}/books`)).json()).toEqual([]);

  await put(`/done/${id}/a.1`, { done: true });
  await put(`/notes/${id}/a`, { body: "Mine" });
  const word = { ...blank("rose"), at: `${id}/a.1/a.1.1`, from: "Rivers" };
  await put(`/words/${word.id}`, word);
  const find = async (q: string) => (await (await fetch(`${base}/articles?q=${q}`)).json() as any[]).map((a) => [a.id, a.done]);
  expect(await find("river%20rose")).toContainEqual([id, true]);
  expect(await find("nowhere")).toEqual([]);

  expect((await fetch(`${base}/articles/${id}`, { method: "DELETE" })).status).toBe(200);
  expect(existsSync(join(home, "articles", `${id}.json`))).toBe(false);
  expect(await find("")).toEqual([["article-rivers-a-report-2", false]]);
  expect((await fetch(`${base}/saved/${id}`)).status).toBe(404);
  expect((await (await fetch(`${base}/words`)).json() as any)[0]).toMatchObject({ word: "rose", at: "", from: "Rivers" });
});

test("refuses drafts that could carry anything but text", async () => {
  for (const bad of [{ ...draft, title: " " }, { ...draft, url: "javascript:alert(1)" }, { ...draft, blocks: [] },
    { ...draft, blocks: [{ t: "p", r: [["x", "out:javascript:alert(1)"]] }] }, { ...draft, blocks: [{ t: "fig", src: "x" }] }]) expect((await put("/articles", bad)).status).toBe(400);
  expect((await put("/articles", draft, { origin: "https://evil.example" })).status).toBe(403);
  expect((await fetch(`${base}/articles/..%2Fsuperbooks`, { method: "DELETE" })).status).toBe(404);
  for (const url of ["http://localhost:4321/", "http://127.0.0.1/", "http://192.168.1.1/", "file:///etc/hosts", "nonsense"]) expect(await (await put("/page", { url })).json()).toEqual({ problem: "address" });
});

test("tidies links, and knows the sites that need a sign-in", () => {
  expect(address("nytimes.com/2026/12/24/x.html?smid=url-share&utm_source=a#top")).toBe("https://nytimes.com/2026/12/24/x.html");
  expect(address("https://example.com/?id=4")).toBe("https://example.com/?id=4");
  expect(address("javascript:alert(1)")).toBeNull();
  expect(address("two words.com")).toBeNull();
  expect(paywalled("https://www.ft.com/content/1")).toBe(true);
  expect(paywalled("https://cooking.nytimes.com/x")).toBe(true);
  expect(paywalled("https://notft.com/")).toBe(false);
});

test("reads dates, and tells buttons from sentences", () => {
  expect(dated("https://x.com/2026/12/24/a")).toBe("2026-12-24");
  expect(["Dec. 24, 2026", "December 24th 2026", "Published 24 December 2026", "2026-12-24T08:00Z"].map(dated)).toEqual(Array(4).fill("2026-12-24"));
  expect(dated("May they 2026")).toBe("");
  expect(["Advertisement", "SKIP ADVERTISEMENT", "5 min read", "Listen to this article", "Share this article", "Share full article 312", "Ann B. Lee/AP", "Ann Lee/Getty Images"].map(junk)).toEqual(Array(8).fill(true));
  expect(["Listen to them, he said, and you will learn.", "Share prices fell.", "Image is everything in politics.", "He used the and/or rule."].map(junk)).toEqual(Array(4).fill(false));
});

test("stays out on the web, wherever a page sends it", async () => {
  const real = globalThis.fetch, asked: string[] = [];
  globalThis.fetch = (async (u: any) => {
    asked.push(String(u));
    if (String(u).endsWith("/in")) return new Response("", { status: 302, headers: { location: "http://127.0.0.1:4321/api/words" } });
    if (String(u).endsWith("/on")) return new Response("", { status: 301, headers: { location: "/there" } });
    return new Response(String(u).endsWith("/big") ? new Uint8Array(15_000_001) : "<p>Here", { headers: { "content-type": "text/html" } });
  }) as any;
  try {
    for (const at of ["http://localhost./x", "http://127.0.0.1/x", "http://a.localhost./x"]) expect(await fetchPage(at)).toEqual({ problem: "address" });
    expect(await fetchPage("https://example.com/in")).toEqual({ problem: "refused" });
    expect(await fetchPage("https://example.com/on")).toEqual({ url: "https://example.com/there", html: "<p>Here" });
    expect(await fetchPage("https://example.com/big")).toEqual({ problem: "kind" });
    expect(asked).toEqual(["https://example.com/in", "https://example.com/on", "https://example.com/there", "https://example.com/big"]);
  } finally { globalThis.fetch = real; }
});

test("the site comes from the article's address, also through a library's", () => {
  expect(siteName("https://www.theatlantic.com/a/2026/")).toBe("The Atlantic");
  expect(siteName("https://asteriskmag.com/issues/1")).toBe("asteriskmag.com");
  expect(siteName("https://harpers-org.ezp1.college.edu/archive/")).toBe("harpers.org");
  expect(siteName("https://www-economist-com.ezproxy.college.edu/a")).toBe("The Economist");
  expect(siteName("https://www.ft.com.libproxy.college.edu/a")).toBe("Financial Times");
  expect(siteName("https://my-site.example.org/a")).toBe("my-site.example.org");
  expect(siteName("https://www.proxy.com/a")).toBe("proxy.com");
  expect(domain("asteriskmag.com")).toBe("https://asteriskmag.com/");
  for (const no of ["How it ended.", "The end", "e.g. this", "3.5", ""]) expect(domain(no)).toBeNull();
});

test("a link to another site than the text is from is left for you to check", async () => {
  for (const [a, b] of [["https://m.example.org/a", "https://www.example.org"], ["https://news.bbc.co.uk/x", "https://bbc.co.uk"], ["https://archive.ph/abc", "https://example.org"], ["https://www-example-org.ezp1.college.edu/a", "https://example.org"]] as const) expect(together(a, b)).toBe(true);
  for (const [a, b] of [["https://example.org", "https://example.com"], ["https://one.co.uk", "https://two.co.uk"]] as const) expect(together(a, b)).toBe(false);
  const text = `asteriskmag.com\n\nThe Year in Rivers\n\n${"The river rose again in the spring. ".repeat(20)}`;
  const wrong = await fromPaste("", text, "https://example.com/other");
  expect([wrong.url, wrong.site, wrong.doubt]).toEqual(["", "asteriskmag.com", "https://example.com/other"]);
  const right = await fromPaste("", text, "https://asteriskmag.com/rivers");
  expect([right.url, right.doubt]).toEqual(["https://asteriskmag.com/rivers", undefined]);
});
