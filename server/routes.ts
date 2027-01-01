/**
 * The addresses things are saved at, for the server and the page alike. What's known about an address from the way it's written is here, and nowhere else.
 * A book's are /api/<kind>/<book>/<item>, a paper's /api/papers/<paper>/<kind>, and a note's outside them /api/vault/<path>.
 * Drafts in the browser go by these, so changing one would lose the drafts under it.
 */

/** What comes after /api/. The server has it already, decoded. */
const parts = (url: string) => url.split("/").slice(2);

/** Everything you write. */
const WRITTEN = ["notes", "vault", "papers", "answers", "highlights"];
/** What can be let go of when the server won't have it. */
const SMALL = ["tags", "star", "bookmarks", "last", "time", "done", "marks"];
/** What can be on the screen in the other half too. */
const SEEN = [...WRITTEN, "done", "bookmarks"];
/** What a page says "Saved" about. */
const TOLD = ["notes", "vault", "papers"];

/** Notes: in a book, on a paper, or outside them. They're guarded against other tabs, and a draft is kept of them. */
export const noteAt = ([kind, of, item, ...more]: string[]) => !!of && !more.length && (kind === "vault" ? item === undefined : kind === "notes" ? !!item : kind === "papers" && item === "note");
export const isNote = (url: string) => noteAt(parts(url));
const among = (kinds: string[]) => (url: string) => { const [kind, of] = parts(url); return of !== undefined && kinds.includes(kind!); };
export const isWritten = among(WRITTEN), isTold = among(TOLD);
export const isSmall = (url: string) => { const [kind, , item, ...more] = parts(url); return among(SMALL)(url) || kind === "papers" && !more.length && (item === "groups" || item === "last"); };
/** Where you are in something isn't for the other half to know. */
export const isSeen = (url: string) => among(SEEN)(url) && !(paperOf(url) && parts(url)[2] === "last");
/** What's looked at before it's on the shelf goes by a name like this. A note can begin with the same word. */
export const isPreview = (url: string) => { const [kind, of = ""] = parts(url); return kind !== "vault" && /^import-[\da-f]{8}-[\da-f]{4}$/.test(of); };

/** The book or article it's about, if it's about one. */
export const bookOf = (url: string) => { const [kind, of] = parts(url); return kind === "papers" || kind === "vault" || kind === "words" ? undefined : of; };
export const paperOf = (url: string) => { const [kind, of] = parts(url); return kind === "papers" && of ? of : undefined; };
/** What it is there: a chapter, an exercise, a highlight. */
export const itemOf = (url: string) => decodeURIComponent(url.slice(url.lastIndexOf("/") + 1));
/** A note outside the books, by its path. These can move to another address. */
export const vaultAt = (path: string) => `/api/vault/${encodeURIComponent(path)}`;
export const pathOf = (url: string) => { const [kind, of] = parts(url); return kind === "vault" && of ? decodeURIComponent(of) : undefined; };
/** What the text of a note is called when it's sent. */
export const fieldOf = (url: string) => (pathOf(url) === undefined ? "body" : "text");
