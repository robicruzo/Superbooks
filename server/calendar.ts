/** Calendar files, as Brightspace writes them: what's due, and when. What's in them comes from outside, and is only ever shown as text. */
import { outside } from "./articles";

export interface Entry { uid: string; title: string; at: number; allDay?: true; /** The course, as it's called there. */ from: string; about: string; url: string }

const MOST = 5000;
/** A whole calendar, in bytes, and one thing in it, in letters. A term's is a small part of this. */
export const BIGGEST = 2_000_000;
const LONGEST = 20_000;
const plain = (s: string) => s.replace(/\\([nN,;\\])/g, (_, c) => (/n/i.test(c) ? "\n" : c));
const NAMED: Record<string, string> = { nbsp: " ", amp: "&", lt: "<", gt: ">", quot: '"', apos: "'", ndash: "–", mdash: "—", lsquo: "‘", rsquo: "’", ldquo: "“", rdquo: "”", hellip: "…", bull: "•", middot: "·" };
/** The words of a description that may be a page's. Each part looks at a letter once, so that a tag that never ends can't hold everything up. */
const words = (s: string) => s.replace(/<(script|style)\b[\s\S]*?(?:<\/\1>|$)/gi, "").replace(/<li\b[^<>]*>/gi, "\n• ").replace(/<br\b[^<>]*>|<\/(p|div|h\d|tr|ul|ol)>/gi, "\n").replace(/<\/?[a-z][^<>]*>/gi, "")
  .replace(/&(#x[\da-f]{1,6}|#\d{1,7}|[a-z]+);/gi, (all, n: string) => {
    if (n[0] !== "#") return NAMED[n.toLowerCase()] ?? all;
    const code = /^#x/i.test(n) ? parseInt(n.slice(2), 16) : Number(n.slice(1));
    return code > 31 && code <= 0x10ffff ? String.fromCodePoint(code) : " ";
  });

/** The time on a clock in some zone. One that isn't known goes by this computer's. */
function inZone(y: number, mo: number, d: number, h: number, mi: number, s: number, zone: string): number {
  try {
    const clock = new Intl.DateTimeFormat("en-US", { timeZone: zone, hourCycle: "h23", year: "numeric", month: "numeric", day: "numeric", hour: "numeric", minute: "numeric", second: "numeric" });
    const ahead = (t: number) => { const p = Object.fromEntries(clock.formatToParts(t).map((x) => [x.type, Number(x.value)])); return Date.UTC(p.year!, p.month! - 1, p.day, p.hour, p.minute, p.second) - t; };
    const there = Date.UTC(y, mo, d, h, mi, s);
    return there - ahead(there - ahead(there));
  } catch { return new Date(y, mo, d, h, mi, s).getTime(); }
}
/** A day without a time lasts until its end. */
function moment(value: string, zone?: string): { at: number; allDay?: true } | null {
  const m = value.trim().match(/^(\d{4})(\d\d)(\d\d)(?:T(\d\d)(\d\d)(\d\d)?(Z)?)?$/);
  if (!m) return null;
  const [y, mo, d, h, mi, s] = [m[1], Number(m[2]) - 1, m[3], m[4], m[5], m[6] ?? 0].map(Number) as [number, number, number, number, number, number];
  if (mo > 11 || d < 1 || d > 31) return null;
  if (m[4] === undefined) return { at: new Date(y, mo, d, 23, 59).getTime(), allDay: true };
  return { at: m[7] ? Date.UTC(y, mo, d, h, mi, s) : zone ? inZone(y, mo, d, h, mi, s, zone) : new Date(y, mo, d, h, mi, s).getTime() };
}

/** What's due in a calendar, or null if it isn't a whole one. When something opens or closes is left out. */
export function entries(text: string): Entry[] | null {
  if (text.length > BIGGEST) return null;
  const all = text.replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n").replace(/\n[ \t]/g, "").trim();
  if (!/^BEGIN:VCALENDAR\b/i.test(all) || !/\nEND:VCALENDAR$/i.test(all)) return null;
  const out = new Map<string, Entry>();
  for (const part of all.split(/^BEGIN:VEVENT$/im).slice(1, MOST + 1)) {
    const said: Record<string, { value: string; zone?: string }> = {};
    for (const line of part.split(/^END:VEVENT$/im)[0]!.split("\n")) {
      const m = line.match(/^([\w-]+)((?:;[\w-]+=(?:"[^"]*"|[^;:"]*))*):(.*)$/);
      if (m) said[m[1]!.toUpperCase()] ??= { value: m[3]!.slice(0, LONGEST), zone: m[2]!.match(/;TZID="?([^";:]+)/i)?.[1] };
    }
    const get = (k: string) => plain(said[k]?.value ?? "").trim(), when = said.DTSTART && moment(said.DTSTART.value, said.DTSTART.zone);
    const name = get("SUMMARY"), uid = get("UID");
    if (!when || !name || !uid || get("STATUS").toUpperCase() === "CANCELLED" || / - (Available|Availability Ends)$/i.test(name)) continue;
    const title = words(name.replace(/ - Due$/i, "").replace(/^Submission Folder Special Access: /i, "")).trim().slice(0, 300);
    const told = plain(said.DESCRIPTION?.value ?? ""), links = [...told.matchAll(/ - (https:\/\/[^\s<>"]+)/g)].map((m) => m[1]!).filter((u) => outside(URL.parse(u)));
    const about = words(told.replace(/View event - \S+/g, "").replace(/(^|\n)(Assignments|Materials|Discussions|Surveys|Quizzes|Checklists):\n[\s\S]*?(?=\n\n|$)/g, "$1"))
      .split("\n").map((l) => l.trim()).join("\n").replace(/\n{3,}/g, "\n\n").replace(/\n\n(?=•)/g, "\n").trim();
    out.set(uid, { uid, title, ...when, from: words(get("LOCATION")).trim().slice(0, 200), about: (about.split("\n")[0] === title ? about.slice(title.length).trim() : about).slice(0, 4000), url: links[0] ?? "" });
  }
  return [...out.values()];
}
