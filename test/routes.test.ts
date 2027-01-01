import { expect, test } from "bun:test";
import { bookOf, fieldOf, isNote, isPreview, isSeen, isSmall, isTold, isWritten, itemOf, noteAt, paperOf, pathOf, vaultAt } from "../server/routes";

test("an address says what's saved there", () => {
  const is = (url: string) => Object.entries({ note: isNote, written: isWritten, small: isSmall, seen: isSeen, told: isTold }).filter(([, f]) => f(url)).map(([n]) => n).join(" ");
  for (const [url, said] of [
    ["/api/notes/emma/c1", "note written seen told"], ["/api/vault/Ideas%2FToday", "note written seen told"], ["/api/vault/last", "note written seen told"], ["/api/papers/abebe-2020/note", "note written seen told"],
    ["/api/answers/emma/c1.q1", "written seen"], ["/api/highlights/emma/h1", "written seen"],
    ["/api/papers/abebe-2020", "written seen told"], ["/api/papers/abebe-2020/highlights/h1", "written seen told"],
    ["/api/papers/abebe-2020/groups", "written small seen told"], ["/api/papers/abebe-2020/last", "written small told"],
    ["/api/done/emma/c1.1", "small seen"], ["/api/bookmarks/emma/c1", "small seen"],
    ["/api/star/emma", "small"], ["/api/tags/emma", "small"], ["/api/last/emma/c1.1", "small"], ["/api/marks/emma/c1.q1", "small"], ["/api/time/emma/s1", "small"],
    ["/api/graphs/emma/c1.q1", ""], ["/api/words/w1", ""], ["/api/articles/article-a", ""], ["/api/notes", ""], ["/api/vault", ""],
  ] as const) expect([url, is(url)]).toEqual([url, said]);
});

test("and what it's about", () => {
  const path = "Ideas/50% “done”?";
  expect(vaultAt("Recovered notes")).toBe("/api/vault/Recovered%20notes");
  expect(pathOf(vaultAt(path))).toBe(path);
  expect([pathOf("/api/vault"), pathOf("/api/notes/emma/c1")]).toEqual([undefined, undefined]);
  expect([fieldOf(vaultAt(path)), fieldOf("/api/notes/emma/c1")]).toEqual(["text", "body"]);
  // A paper, a note or a word can have a book's name.
  expect(["/api/notes/emma/c1", "/api/star/emma", "/api/papers/emma/note", "/api/vault/emma", "/api/words/emma"].map(bookOf)).toEqual(["emma", "emma", undefined, undefined, undefined]);
  expect([paperOf("/api/papers/emma/note"), paperOf("/api/notes/emma/c1"), paperOf("/api/papers")]).toEqual(["emma", undefined, undefined]);
  expect(itemOf(`/api/answers/emma/${encodeURIComponent("c1/q 1")}`)).toBe("c1/q 1");
  expect(["/api/notes/import-0123abcd-0123/c1", "/api/star/import-0123abcd-0123", "/api/vault/import-0123abcd-0123", "/api/notes/import-tax/c1"].map(isPreview)).toEqual([true, true, false, false]);
});

test("the server knows a note by the same rule, from an address it has taken apart", () => {
  for (const url of ["/api/notes/emma/c1", vaultAt("Ideas/Today"), "/api/papers/p/note", "/api/papers/p/groups", "/api/vault", "/api/notes/emma", "/api/answers/emma/q"])
    expect([url, noteAt(url.split("/").filter(Boolean).map(decodeURIComponent).slice(1))]).toEqual([url, isNote(url)]);
});
