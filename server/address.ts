/** Names and addresses of notes, for the server and the page alike. */

/** What a note or folder can be called. Some editors can't open files with the rest. */
export const goodName = (n: unknown): n is string => typeof n === "string" && n === n.trim() && !!n && !n.startsWith(".") && !/[/\\:\x00-\x1f]/.test(n) && new TextEncoder().encode(n).length <= 240;
/** A note's address in the app, as it's written in a link. */
export const address = (path: string) => `#/notes/${path.split("/").map((s) => encodeURIComponent(s).replace(/[()!*']/g, (c) => `%${c.charCodeAt(0).toString(16)}`)).join("/")}`;
export const nameOf = (path: string) => path.slice(path.lastIndexOf("/") + 1);
/** The folder something is in, or "". */
export const folderOf = (path: string) => path.slice(0, Math.max(0, path.lastIndexOf("/")));
