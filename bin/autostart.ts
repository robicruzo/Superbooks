/** Superbooks in the background, from login on: a launchd agent on macOS. */
import { existsSync, mkdirSync, realpathSync, unlinkSync, writeFileSync } from "node:fs";
import { homedir, userInfo } from "node:os";
import { join } from "node:path";

const LABEL = "local.superbooks";
const file = join(homedir(), "Library/LaunchAgents", `${LABEL}.plist`);
const domain = `gui/${userInfo().uid}`;

const launchctl = (...args: string[]) => Bun.spawnSync(["launchctl", ...args], { stdout: "pipe", stderr: "pipe" });
const loaded = () => launchctl("print", `${domain}/${LABEL}`).exitCode === 0;
const ping = () => fetch("http://127.0.0.1:4321/api/ping", { signal: AbortSignal.timeout(800) }).then((r) => r.json()).then((r: any) => r.app === "superbooks").catch(() => false);
const escape = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;");

/** Started again whenever it stops. If a copy in a terminal has the port, it tries every 15 seconds until that one closes. */
export const plist = (command: string[], home: string) => `<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>${LABEL}</string>
  <key>ProgramArguments</key><array>${command.map((c) => `<string>${escape(c)}</string>`).join("")}</array>
  <key>EnvironmentVariables</key><dict>
    <key>PATH</key><string>${escape(join(process.execPath, ".."))}:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin</string>
    <key>SUPERBOOKS_HOME</key><string>${escape(home)}</string>
  </dict>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>ThrottleInterval</key><integer>15</integer>
  <key>StandardOutPath</key><string>/dev/null</string>
  <key>StandardErrorPath</key><string>${escape(join(home, "autostart.log"))}</string>
</dict>
</plist>
`;

async function stop() {
  if (!loaded()) return;
  launchctl("bootout", `${domain}/${LABEL}`);
  for (let i = 0; i < 40 && loaded(); i++) await Bun.sleep(250);
}

export async function autostart(what: string | undefined, home: string, fallback: string) {
  if (process.platform !== "darwin") { console.error("Autostart only works on a Mac."); process.exit(1); }
  if (what === "off") {
    await stop();
    if (existsSync(file)) unlinkSync(file);
    return console.log("Autostart is off. Superbooks runs only when you start it.");
  }
  if (what === "on") {
    const installed = Bun.which("superbooks");
    await stop();
    const already = await ping();
    mkdirSync(join(file, ".."), { recursive: true }); mkdirSync(home, { recursive: true });
    writeFileSync(file, plist([process.execPath, installed ? realpathSync(installed) : fallback], home));
    const r = launchctl("bootstrap", domain, file);
    if (r.exitCode !== 0) { console.error(`macOS didn't start it: ${r.stderr.toString().trim()}`); process.exit(1); }
    if (already) return console.log("Autostart is on. Superbooks is also running in a terminal: close that one, and the background one takes over within 15 seconds.");
    for (let i = 0; i < 40; i++) { if (await ping()) return console.log("Autostart is on. Superbooks is open at http://localhost:4321, now and after every login."); await Bun.sleep(250); }
    console.error(`Autostart is on, but Superbooks didn't answer. See ${join(home, "autostart.log")}`); process.exit(1);
  }
  if (what) { console.error("Try: superbooks autostart on, or superbooks autostart off"); process.exit(1); }
  console.log(existsSync(file) && loaded() ? "Autostart is on." : "Autostart is off.");
}
