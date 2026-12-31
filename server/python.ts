/** Finds a Python that can do what's asked, and runs programs that may not go on forever. */
import { existsSync, readFileSync } from "node:fs";
import { homedir } from "node:os";
import { basename, join } from "node:path";

/** What an import couldn't do, in one word. The page has the sentence for it. */
export class Problem extends Error {}
export const problemOf = (e: unknown) => (e instanceof Problem ? e.message : "broken");

const NEEDS = { reads: "import lxml.etree, PIL.Image", counts: "import numpy" };

/** The Pythons on this computer: one that can read a file, and one that can do the sums. They needn't be the same. */
export class Pythons {
  private found: { reads?: string; counts?: string } = {};
  constructor(private home: string) {}

  async find(what: "reads" | "counts"): Promise<string | undefined> {
    if (this.found[what] && existsSync(this.found[what]!)) return this.found[what];
    let said: string | undefined;
    try { said = JSON.parse(readFileSync(join(this.home, "import.json"), "utf8"))[what]; } catch { /* none was named */ }
    const dirs = [...new Set([...(process.env.PATH ?? "").split(":"), "/opt/homebrew/bin", "/usr/local/bin", join(homedir(), ".local/bin"), "/usr/bin"])].filter(Boolean);
    const names = ["python3", "python3.15", "python3.14", "python3.13", "python3.12", "python3.11"];
    for (const at of said ? [said] : dirs.flatMap((d) => names.map((n) => join(d, n)))) {
      if (!existsSync(at)) continue;
      const p = Bun.spawn([at, ...(what === "reads" ? ["-I"] : []), "-c", NEEDS[what]], { stdin: "ignore", stdout: "ignore", stderr: "ignore", timeout: 20_000 });
      if (await p.exited === 0) return (this.found[what] = at);
    }
    return undefined;
  }
}

/** Runs one program to its end, or ends it and what it started. */
export async function run(cmd: string[], more: { cwd: string; signal: AbortSignal; until: number; env?: Record<string, string>; to?: string }): Promise<string> {
  if (more.signal.aborted) throw new Problem("stopped");
  const p = Bun.spawn(cmd, {
    cwd: more.cwd, detached: true, stdin: "ignore", stderr: "pipe", stdout: more.to ? Bun.file(more.to) : "pipe",
    env: { PATH: process.env.PATH ?? "", HOME: homedir(), PYTHONDONTWRITEBYTECODE: "1", PYTHONIOENCODING: "utf-8", ...more.env },
  });
  let late = false;
  const end = () => { try { process.kill(-p.pid, "SIGKILL"); } catch { /* it has ended */ } };
  const timer = setTimeout(() => { late = true; end(); }, Math.max(0, more.until - Date.now()));
  more.signal.addEventListener("abort", end);
  try {
    const [said, errors, code] = await Promise.all([more.to ? "" : new Response(p.stdout as ReadableStream).text(), new Response(p.stderr).text(), p.exited]);
    if (more.signal.aborted) throw new Problem("stopped");
    if (late) throw new Problem("size");
    if (code !== 0) throw new Error(`${basename(cmd.at(-1)!)}: ${errors.slice(-600)}`);
    return said;
  } finally { clearTimeout(timer); more.signal.removeEventListener("abort", end); }
}
