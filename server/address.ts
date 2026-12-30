/** Names and addresses of notes, for the server and the page alike. */

/** How many tags a book can have, or groups a paper can be in. */
export const TAGS = 30;
const LONGEST = 240, bytes = (s: string) => new TextEncoder().encode(s).length;
/** A name with something after it, shortened where they wouldn't fit together. */
export function fit(name: string, end: string): string {
  const all = [...name];
  while (bytes(all.join("").trimEnd() + end) > LONGEST) all.pop();
  return all.join("").trimEnd() + end;
}
/** What a note or folder can be called. Some editors can't open files with the rest. */
export const goodName = (n: unknown): n is string => typeof n === "string" && n === n.trim() && !!n && !n.startsWith(".") && !/[/\\:\x00-\x1f]/.test(n) && bytes(n) <= LONGEST;
/** A note's address in the app, as it's written in a link. */
export const address = (path: string) => `#/notes/${path.split("/").map((s) => encodeURIComponent(s).replace(/[()!*']/g, (c) => `%${c.charCodeAt(0).toString(16)}`)).join("/")}`;
export const nameOf = (path: string) => path.slice(path.lastIndexOf("/") + 1);
/** The folder something is in, or "". */
export const folderOf = (path: string) => path.slice(0, Math.max(0, path.lastIndexOf("/")));
