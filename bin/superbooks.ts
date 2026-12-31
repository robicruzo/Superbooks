#!/usr/bin/env bun
import { existsSync } from "node:fs";
import { join, resolve } from "node:path";
import { defaultHome, serve } from "../server/index";
import { addModel } from "../server/epubs";
import { autostart } from "./autostart";
import { voice } from "./voice";

const root = join(import.meta.dir, "..");
const args = process.argv.slice(2);

function run(cmd: string[], quiet = false) {
  const p = Bun.spawnSync(cmd, { cwd: root, stdout: quiet ? "pipe" : "inherit", stderr: quiet ? "pipe" : "inherit" });
  if (p.exitCode !== 0) {
    if (quiet) console.error(p.stderr?.toString());
    process.exit(p.exitCode ?? 1);
  }
}

if (args[0] === "--help" || args[0] === "-h") {
  console.log(`superbooks                 start the reader and print its link
superbooks --port 5000     use a different port
superbooks autostart on    keep the reader running in the background, from login on
                           (again after an update restarts it; "off" stops it)
superbooks voice on        have books read aloud, on a Mac with an Apple chip. This
                           downloads about 1 GB, once ("off" removes it)
superbooks model <folder>  use this classifier when an EPUB is added on the shelf
superbooks import <pdf>    add a book: "Style" (13th edition), "The Power of Logic" (5th),
                           "The Oxford Handbook of Ethiopian Languages",
                           "Modern Principles of Economics" (3rd),
                           "Working with Concepts",
                           "How to Think About Abstract Algebra"
                           "Strangers in the Land"
                           Nietzsche's "On the Genealogy of Morality"
                           Charles E. Lindblom's "The Market System", or the Very
                           Short Introductions to Kafka and literary theory
superbooks import <epub>   add Richard Overy's "Blood and Ruins", or Carter and Poston's
                           "A Critical Introduction to Knowledge-How",
                           "Imagined Communities", Weber's "Politics as a Vocation",
                           James C. Scott's "Seeing Like a State",
                           Weston's "A Rulebook for Arguments", Toulmin's
                           "The Uses of Argument",
                           Meadows's "Thinking in Systems", Dörner's "The Logic
                           of Failure", Taleb's "Skin in the Game",
                           Tanner's "Nietzsche: A Very Short Introduction",
                           Sosis's "Too Weird to Believe, Too Plausible to Deny",
                           Tooze's "The Wages of Destruction", Tetlock and Belkin's
                           "Counterfactual Thought Experiments in World Politics",
                           Turner's "Philology", Lane Greene's two books on language,
                           "Roget's Thesaurus of Words for Writers",
                           "Naked Economics", "Naked Money", "The Art of Statistics",
                           the Very Short Introductions to Kant, sociology and
                           political philosophy,
                           the complete works of Orwell, Hemingway, Camus, Kafka
                           or Henry James,
                           or an introduction to economics:
                           "Economics Without Illusions", "Economics: The User's
                           Guide", "Good Economics for Hard Times",
                           "The Worldly Philosophers" or "Economics in One Lesson"
superbooks import <folder> add the "Oromo Newspaper Reader" from its OCR text,
                           or a folder of Isaiah Berlin's, Dostoyevsky's
                           or Albert O. Hirschman's books,
                           or your course primers, once Quarto has rendered them,
                           or a programming tutorial built with Quarto or mdBook

Notes and books are kept in ${defaultHome()}`);
  process.exit();
}

if (args[0] === "import") {
  if (!args[1]) { console.error("Which book? Try: superbooks import path/to/book.pdf"); process.exit(1); }
  run(["uv", "run", "importer/import_book.py", resolve(args[1]), join(defaultHome(), "books")]);
  process.exit();
}

if (args[0] === "model") {
  if (!args[1]) { console.error("Which folder? Try: superbooks model path/to/classifier"); process.exit(1); }
  try { console.log(`EPUBs are now read with "${await addModel(resolve(args[1]), defaultHome())}".`); }
  catch (e: any) { console.error(e.message); process.exit(1); }
  process.exit();
}

if (args[0] === "voice") { await voice(args[1], defaultHome()); process.exit(); }

if (args[0] === "autostart") { await autostart(args[1], defaultHome(), join(root, "bin", "superbooks.ts")); process.exit(); }

if (!existsSync(join(root, "node_modules"))) { console.log("Installing…"); run(["bun", "install"], true); }
if (!existsSync(join(root, "dist", "index.html"))) { console.log("Building the reader…"); run(["bun", "run", "build"], true); }

const at = args.indexOf("--port");
const asked = at >= 0 ? Number(args[at + 1]) : 4321;
if (!Number.isInteger(asked) || asked < 1 || asked > 65535) { console.error("--port needs a number, such as 5000"); process.exit(1); }

for (let port = asked; port < asked + 10; port++) {
  try {
    const { stop } = serve(port);
    let going = false;
    for (const signal of ["SIGINT", "SIGTERM"] as const) process.on(signal, () => {
      if (going) process.exit(1);
      going = true;
      setTimeout(() => process.exit(1), 3000);
      void stop().finally(() => process.exit());
    });
    console.log(`\n  Superbooks is open at http://localhost:${port}\n  Press Ctrl+C to stop.\n`);
    break;
  } catch (e: any) {
    if (e?.code !== "EADDRINUSE") throw e;
    const other = await fetch(`http://127.0.0.1:${port}/api/ping`, { signal: AbortSignal.timeout(800) }).then((r) => r.json()).catch(() => null) as any;
    if (other?.app === "superbooks") { console.log(`\n  Superbooks is already running at http://localhost:${port}\n`); process.exit(); }
    if (port === asked + 9) { console.error(`Ports ${asked} to ${port} are all in use. Try --port with another number.`); process.exit(1); }
  }
}
