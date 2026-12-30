/** The dictionary that comes with macOS, asked directly. Other systems get no answer. */
import { dlopen, FFIType, ptr, type Pointer } from "bun:ffi";
import { parse, type Definition } from "./entries";

const UTF8 = 0x08000100;

function connect() {
  if (process.platform !== "darwin") return null;
  try {
    const cf = dlopen("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation", {
      CFStringCreateWithCString: { args: [FFIType.ptr, FFIType.ptr, FFIType.u32], returns: FFIType.ptr },
      CFStringGetLength: { args: [FFIType.ptr], returns: FFIType.i64 },
      CFStringGetCString: { args: [FFIType.ptr, FFIType.ptr, FFIType.i64, FFIType.u32], returns: FFIType.bool },
      CFRelease: { args: [FFIType.ptr], returns: FFIType.void },
    }).symbols;
    // The range is a pair of integers, which travels just as two arguments would.
    const dcs = dlopen("/System/Library/Frameworks/CoreServices.framework/CoreServices", {
      DCSCopyTextDefinition: { args: [FFIType.ptr, FFIType.ptr, FFIType.i64, FFIType.i64], returns: FFIType.ptr },
    }).symbols;
    return { cf, dcs };
  } catch { return null; }
}
let lib: ReturnType<typeof connect> | undefined;

/** The whole entry, as one run of text. */
export function entry(word: string): string | null {
  lib ??= connect();
  if (!lib || !word || word.includes("\0")) return null;
  const { cf, dcs } = lib;
  const asked = cf.CFStringCreateWithCString(null, ptr(Buffer.from(`${word}\0`)), UTF8);
  if (!asked) return null;
  let found: ReturnType<typeof dcs.DCSCopyTextDefinition> = null;
  try {
    found = dcs.DCSCopyTextDefinition(null, asked, 0, word.length);
    if (!found) return null;
    const out = Buffer.alloc(Number(cf.CFStringGetLength(found)) * 4 + 1);
    return cf.CFStringGetCString(found, ptr(out), out.length, UTF8) ? out.toString("utf8", 0, out.indexOf(0)) : null;
  } finally { cf.CFRelease(asked); if (found) cf.CFRelease(found); }
}

export const define = (word: string): Definition | null => {
  const text = entry(word.normalize("NFC").trim());
  return text ? parse(text) : null;
};
