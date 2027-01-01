import { afterAll, expect, test } from "bun:test";
import { linkSync, mkdirSync, mkdtempSync, rmSync, symlinkSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { serve } from "../server/index";
import { weigh } from "../server/size";

const home = mkdtempSync(join(tmpdir(), "superbooks-size-"));
const app = serve(0, home);
afterAll(async () => { await app.stop(); rmSync(home, { recursive: true }); });

test("weighs the library, without the voice", async () => {
  const put = (path: string, bytes: number) => { mkdirSync(join(home, path, ".."), { recursive: true }); writeFileSync(join(home, path), "x".repeat(bytes)); };
  put("books/a/fig/1.png", 3000); put("books/a/scan.txt", 50); put("translations/a/1.txt", 7);
  put("papers/p.pdf", 400); put("articles/n.json", 20); put(".trash/b/fig/1.png", 90); put("audio/a/1.mp3", 60); put("voice/env/big", 9000);
  symlinkSync(join(home, "voice"), join(home, "books", "a", "elsewhere")); symlinkSync(join(home, "voice"), join(home, "corrections"));
  put("imports/deck/1.png", 500); linkSync(join(home, "books", "a", "scan.txt"), join(home, "articles", "same.txt"));
  const size = await (await fetch(`http://127.0.0.1:${app.server.port}/api/size`)).json() as any;
  expect(size).toMatchObject({ books: 3557, papers: 400, articles: 20, deleted: 90, audio: 60 });
  expect(size.notes).toBeGreaterThan(0);
  expect(size.search).toBeGreaterThan(0);
  expect(await weigh(join(home, "nowhere"))).toBe(0);
});
