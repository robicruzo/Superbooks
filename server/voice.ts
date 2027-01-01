/** Reading aloud. The voice is optional: "superbooks voice on" puts it in voice/, and without that nothing here does anything.
 *
 *  voice/env, voice/hf       Python with what the voice needs, and the voice itself
 *        ready.json          written last, so that half a voice isn't taken for one
 *        samples/            each voice saying the same sentence
 *  voice.json                the voice you chose, and how names are said
 *  audio/<book>/<sha>.mp3    each sentence that's been read, by its words and its voice
 *              <sha>.json    when each of its words begins */
import { existsSync, mkdirSync, readFileSync, renameSync, rmSync, writeFileSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";
import { alike, following, pronounced, script, spoken, timed, VOICES, type Choice, type Line, type Said, type Timed, type VoiceName, type VoiceState } from "./listen";
import { weigh } from "./size";
import type { Book } from "./types";

const WORKER = join(import.meta.dir, "..", "importer", "voice.py");
/** With nobody listening for this long, the voice leaves the memory. */
const IDLE = 5 * 60_000;
/** One sentence may take this long, the first with the voice still to be loaded. */
const LIMIT = 50_000;
/** Sentences made ahead of the one that's playing: some two minutes, into the next section too. It makes them seven times as fast as they're heard. */
const AHEAD = 24;

export const SAMPLE = "The sentence being read is marked on the page, and you can click another to go on from there.";
export class Silent extends Error {}
/** Nobody waits for it any more. */
export class Dropped extends Error {}

export const canSpeak = () => process.platform === "darwin" && process.arch === "arm64";
export const validVoice = (v: unknown): v is VoiceName => VOICES.some(([is]) => is === v);
export const validSaid = (v: unknown): v is Said[] => Array.isArray(v) && v.length <= 1000 && v.every((x) => Array.isArray(x) && x.length === 2 && x.every((s) => typeof s === "string" && !!s.trim() && s.length <= 120));
/** Words with how each is said from now on. With nothing given, it's said as it was before. */
export const validSaying = (v: unknown): v is Said[] => Array.isArray(v) && v.length <= 1000 && v.every((x) => Array.isArray(x) && x.length === 2 && x.every((s) => typeof s === "string" && s.length <= 120) && !!x[0].trim());
/** A voice that's set up anew takes the place of the one before. If that's cut off in the middle, the one before comes back. */
export function settle(home: string) {
  const dir = join(home, "voice"), was = join(home, "voice.was");
  if (existsSync(was) && !existsSync(dir)) renameSync(was, dir);
}
export function replace(home: string, next: string) {
  const dir = join(home, "voice"), was = join(home, "voice.was");
  settle(home);
  rmSync(was, { recursive: true, force: true });
  if (existsSync(dir)) renameSync(dir, was);
  try { renameSync(next, dir); } catch (e) { settle(home); throw e; }
  rmSync(was, { recursive: true, force: true });
}
/** For the voice's programs. Nothing they do goes online but its setup. */
export const voiceEnv = (dir: string, online = false) => ({ PATH: process.env.PATH ?? "", HOME: homedir(), HF_HOME: join(dir, "hf"), HF_HUB_DISABLE_TELEMETRY: "1", HF_HUB_VERBOSITY: "error", PYTHONDONTWRITEBYTECODE: "1", PYTHONUTF8: "1", ...online ? {} : { HF_HUB_OFFLINE: "1", TRANSFORMERS_OFFLINE: "1" } });

/** The program that speaks, started when it's first needed. One sentence at a time. */
export class Speaker {
  private p: Bun.Subprocess<"pipe", "pipe", "pipe"> | null = null;
  private asked = new Map<number, { done: (words: Timed) => void; fail: (e: Error) => void }>();
  private n = 0;
  private idle: Timer | undefined;
  constructor(private dir: string) {}

  private start() {
    const p = Bun.spawn([join(this.dir, "env", "bin", "python"), "-I", WORKER], { stdin: "pipe", stdout: "pipe", stderr: "pipe", env: voiceEnv(this.dir) });
    this.p = p;
    let errors = "";
    const heard = (async () => { const text = new TextDecoder(); for await (const bytes of p.stderr) errors = (errors + text.decode(bytes, { stream: true })).slice(-600); })();
    void (async () => {
      let rest = "";
      const text = new TextDecoder();
      for await (const bytes of p.stdout) {
        const lines = (rest + text.decode(bytes, { stream: true })).split("\n");
        rest = lines.pop()!;
        for (const line of lines) {
          const said = JSON.parse(line) as { id?: number; error?: string; words?: unknown }, job = this.asked.get(said.id ?? -1);
          if (said.error) job?.fail(new Silent(said.error)); else job?.done(timed(said.words));
        }
      }
    })().catch(() => p.kill("SIGKILL")).then(() => Promise.all([p.exited, heard])).then(() => {
      if (this.p !== p) return;
      this.p = null;
      for (const job of [...this.asked.values()]) job.fail(new Error(`The voice stopped. ${errors.trim()}`));
    });
    return p;
  }
  async say(text: string, voice: VoiceName, rest: number, to: string): Promise<Timed> {
    clearTimeout(this.idle);
    const p = this.p ?? this.start(), id = ++this.n;
    let late: Timer | undefined;
    try {
      return await new Promise<Timed>((done, fail) => {
        this.asked.set(id, { done, fail });
        late = setTimeout(() => { fail(new Error("The voice took too long")); this.stop(); }, LIMIT);
        p.stdin.write(`${JSON.stringify({ id, text, voice, rest, to })}\n`);
        void Promise.resolve(p.stdin.flush()).catch(() => { /* it has ended, which is told above */ });
      });
    } finally {
      clearTimeout(late); this.asked.delete(id);
      if (!this.asked.size) { clearTimeout(this.idle); this.idle = setTimeout(() => this.stop(), IDLE); }
    }
  }
  stop() {
    clearTimeout(this.idle);
    const p = this.p;
    this.p = null;
    p?.kill("SIGKILL");
    for (const job of [...this.asked.values()]) job.fail(new Error("The voice stopped"));
  }
}

export interface Sound { sound: Blob; words: Timed }
/** "since": how often the audio had been cleared when it was asked for. */
interface Job { book: string; line: Line; voice: VoiceName; said: Said[]; since: string }

export class Voice {
  readonly dir: string;
  private audio: string;
  private speaker: Speaker;
  private making = new Map<string, { sound: Promise<Sound>; waits: number }>();
  private line: Promise<unknown> = Promise.resolve();
  private wanted = 0;      // sentences somebody is waiting for
  private ahead: Job[] = [];
  private running = false;
  private closed = false;
  /** How often a book's audio was thrown away, and all of it (""), so that what was being made isn't kept. */
  private cleared = new Map<string, number>();
  private since = (book: string) => `${this.cleared.get("") ?? 0} ${this.cleared.get(book) ?? 0}`;
  private scripts = new WeakMap<Book, Map<string, Line[]>>();

  constructor(private home: string) { this.dir = join(home, "voice"); this.audio = join(home, "audio"); this.speaker = new Speaker(this.dir); settle(home); }

  get on() { return existsSync(join(this.dir, "ready.json")); }
  private get choice(): Choice {
    try {
      const { voice, said } = JSON.parse(readFileSync(join(this.home, "voice.json"), "utf8")) as Partial<Choice>;
      return { voice: validVoice(voice) ? voice : "bf_emma", said: validSaid(said) ? said : [] };
    } catch { return { voice: "bf_emma", said: [] }; }
  }
  state = (): VoiceState => ({ on: this.on, can: canSpeak(), ...this.choice });
  /** Another voice, or how some words are said. The other words stay as they are, since another tab may have added them. False if there would be too many. */
  choose(voice?: VoiceName, say: Said[] = []): boolean {
    const now = this.choice, said = [...now.said], file = join(this.home, "voice.json");
    for (const [name, sounds] of say) {
      const at = said.findIndex(([n]) => alike(n) === alike(name)), as: Said[] = sounds.trim() ? [[name.trim(), sounds.trim()]] : [];
      if (at >= 0) said.splice(at, 1, ...as); else said.push(...as);
    }
    if (!validSaid(said)) return false;
    writeFileSync(`${file}.part`, JSON.stringify({ voice: voice ?? now.voice, said }, null, 1));
    renameSync(`${file}.part`, file);
    this.ahead = [];
    return true;
  }
  sample = (voice: string) => (validVoice(voice) ? join(this.dir, "samples", `${voice}.mp3`) : "");

  private lines(book: Book, section: string): Line[] {
    const kept = this.scripts.get(book) ?? new Map<string, Line[]>();
    this.scripts.set(book, kept);
    const lines = kept.get(section) ?? script(book, section);
    if (lines.length) kept.set(section, lines);      // not for every address that's made up
    return lines;
  }
  private file({ book, line, voice, said }: Job) {
    const text = pronounced(line.say, said);
    // What was kept of words like "denied" from before voice.py was taught them is made again.
    const taught = /\p{L}ied(?!\p{L})/iu.test(text) ? 2 : 1;
    return { text, file: join(this.audio, book, `${new Bun.CryptoHasher("sha256").update(JSON.stringify([taught, voice, line.rest, text])).digest("hex").slice(0, 32)}.mp3`) };
  }

  /** One sentence of a section, made now if it hasn't been. The ones after it follow. */
  async read(book: Book, section: string, n: number, signal?: AbortSignal): Promise<Sound | null> {
    const lines = this.lines(book, section), line = lines[n];
    if (!line) return null;
    const { voice, said } = this.choice, since = this.since(book.id), job = (line: Line): Job => ({ book: book.id, line, voice, said, since });
    this.wanted++;
    try { return await this.make(job(line), signal); }
    finally {
      this.wanted--;
      if (since === this.since(book.id) && !signal?.aborted) {
        const next = lines.slice(n + 1, n + 1 + AHEAD), more = next.length < AHEAD ? following(book, section) : undefined;
        if (more) next.push(...this.lines(book, more.id).slice(0, AHEAD - next.length));
        this.ahead = next.map(job);
      }
      void this.go();
    }
  }
  /** Something typed in the settings. It isn't kept. */
  async try(text: string): Promise<ArrayBuffer> {
    const say = spoken(text), to = join(this.dir, "try.mp3");
    if (!say) throw new Silent("nothing to say");
    this.wanted++;
    try { return await this.next(async () => { if (this.closed) throw new Error("Superbooks is stopping"); await this.speaker.say(say, this.choice.voice, 0.1, to); return Bun.file(to).arrayBuffer(); }); }
    finally { this.wanted--; void this.go(); }
  }

  private next<T>(work: () => Promise<T>): Promise<T> {
    const now = this.line.then(work);
    this.line = now.catch(() => { /* whoever asked is told */ });
    return now;
  }
  private make(job: Job, signal?: AbortSignal): Promise<Sound> {
    const { text, file } = this.file(job);
    const times = file.replace(/mp3$/, "json");
    // One kept from before its words were timed is made again.
    if (existsSync(file) && existsSync(times)) return Bun.file(times).json().catch(() => []).then((words) => ({ sound: Bun.file(file), words: timed(words) }));
    const waits = (m: { waits: number }) => { if (signal?.aborted) return; m.waits++; signal?.addEventListener("abort", () => m.waits--, { once: true }); };
    const going = this.making.get(file);
    if (going) { waits(going); return going.sound; }
    const it = { waits: 0 } as { sound: Promise<Sound>; waits: number };
    waits(it);
    it.sound = this.next(async () => {
      if (!it.waits) { this.making.delete(file); throw new Dropped(); }
      if (this.closed) throw new Error("Superbooks is stopping");
      const part = join(this.dir, "making.mp3");
      const words = await this.speaker.say(text, job.voice, job.line.rest, part);
      // Cleared meanwhile: whoever waits for it hears it, but it isn't kept.
      if (job.since !== this.since(job.book)) return { sound: new Blob([await Bun.file(part).arrayBuffer()]), words };
      mkdirSync(join(this.audio, job.book), { recursive: true });
      writeFileSync(times, JSON.stringify(words));
      renameSync(part, file);
      return { sound: Bun.file(file), words };
    }).finally(() => { if (this.making.get(file) === it) this.making.delete(file); });
    this.making.set(file, it);
    return it.sound;
  }
  /** Makes what's coming, whenever nobody is waiting for a sentence. */
  private async go() {
    if (this.running) return;
    this.running = true;
    try { while (!this.wanted && !this.closed && this.ahead.length) await this.make(this.ahead.shift()!).catch((e) => { if (!(e instanceof Silent)) this.ahead = []; }); }
    finally { this.running = false; }
  }

  /** Nobody listens any more. */
  rest() { this.ahead = []; }
  /** How many bytes of audio are kept. */
  size(): Promise<number> { return weigh(this.audio); }
  /** Throws away the audio of one book, or all of it. It can be made again. */
  clear(book?: string) {
    this.cleared.set(book ?? "", (this.cleared.get(book ?? "") ?? 0) + 1);
    this.ahead = book ? this.ahead.filter((j) => j.book !== book) : [];
    rmSync(book ? join(this.audio, book) : this.audio, { recursive: true, force: true });
  }
  stop() { this.closed = true; this.ahead = []; this.speaker.stop(); }
}
