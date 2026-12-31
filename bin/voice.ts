/** superbooks voice on, which sets up reading aloud, and off, which takes it away again. */
import { existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";
import { VOICES } from "../server/listen";
import { canSpeak, replace, SAMPLE, settle, Speaker, voiceEnv } from "../server/voice";

const importer = join(import.meta.dir, "..", "importer");

export async function voice(what: string | undefined, home: string): Promise<void> {
  const dir = join(home, "voice"), next = join(home, "voice.part");
  const stop = (why: string): never => { rmSync(next, { recursive: true, force: true }); console.error(why); process.exit(1); };
  settle(home);
  if (what === "off") {
    if (!existsSync(dir)) { console.log("The voice isn’t set up."); return; }
    for (const d of [join(home, "voice.was"), dir]) rmSync(d, { recursive: true, force: true });
    rmSync(join(home, "audio"), { recursive: true, force: true });
    console.log("The voice and the audio it made are gone. How you had names said is kept, for when you turn it on again.");
    return;
  }
  if (what !== "on") stop("superbooks voice on, or superbooks voice off?");
  if (!canSpeak()) stop("Reading aloud needs a Mac with an Apple chip.");
  const needs = readFileSync(join(importer, "voice.txt"), "utf8"), version = new Bun.CryptoHasher("sha256").update(needs).digest("hex");
  if (existsSync(join(dir, "ready.json")) && JSON.parse(readFileSync(join(dir, "ready.json"), "utf8")).version === version) { console.log("The voice is already set up. Open a book and press Listen, or L."); return; }
  const uv = Bun.which("uv") ?? ["/opt/homebrew/bin/uv", "/usr/local/bin/uv", join(homedir(), ".local/bin/uv")].find(existsSync) ?? stop("This needs uv. Get it from https://docs.astral.sh/uv, then try again.");
  const python = join(next, "env", "bin", "python");
  const run = (says: string, cmd: string[], env?: Record<string, string>) => {
    console.log(says);
    if (Bun.spawnSync(cmd, { stdin: "ignore", stdout: "ignore", stderr: "inherit", env: env ?? (process.env as Record<string, string>) }).exitCode !== 0) stop("That didn’t work, so nothing was changed. If you’re offline, connect and try again.");
  };

  // Made beside the real one, and moved there once it has spoken.
  rmSync(next, { recursive: true, force: true });
  mkdirSync(join(next, "samples"), { recursive: true });
  console.log("Setting up the voice. This downloads about 1 GB, once.\n");
  run("1 of 3  Python and what the voice needs", [uv as string, "venv", "--quiet", "--relocatable", "-p", "3.12", join(next, "env")]);
  run("        …", [uv as string, "pip", "install", "--quiet", "--no-deps", "-p", python, "-r", join(importer, "voice.txt")]);
  run("2 of 3  The voices", [python, "-I", join(importer, "voice.py"), "get"], voiceEnv(next, true));
  console.log("3 of 3  A first sentence from each");
  const speaker = new Speaker(next);
  try { for (const [is] of VOICES) await speaker.say(SAMPLE, is, 0.1, join(next, "samples", `${is}.mp3`)); }
  catch (e) { speaker.stop(); stop(`The voice was set up, but it couldn’t speak: ${(e as Error).message}`); }
  speaker.stop();
  writeFileSync(join(next, "ready.json"), JSON.stringify({ version, added: Date.now() }));
  replace(home, next);
  console.log("\nDone. Reload Superbooks, open a book and press Listen, or L. From here on it all works offline.");
}
