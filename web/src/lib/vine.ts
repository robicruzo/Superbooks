/** ሐረግ, however it's spelled, or in Latin letters. */
export const isVine = (typed: string) => /^([ሐሀሃኀሓኃ]ረግ|har[ae]g)$/i.test(typed.trim());

export const MIDDLE = 26, SWAY = 8;
/** A vine this wide with this many leaves: how far apart its strands cross, and where each leaf grows. No more than four share a place. */
export function vine(leaves: number, width: number) {
  const places = Math.max(Math.ceil(width / 28), Math.ceil(leaves / 4)), step = width / places;
  return { places, step, leaves: Array.from({ length: leaves }, (_, i) => {
    const up = i % 2 === 0, right = i % 4 < 2, x = (Math.floor(((i + 0.5) * places) / leaves) + 0.5) * step;
    return { x, y: MIDDLE + (up ? -SWAY : SWAY), turn: up ? (right ? -38 : -142) : right ? 38 : 142 };
  }) };
}
/** A strand from one crossing to another. It leaves the first one upwards if "up". */
export function strand(from: number, to: number, step: number, up: boolean) {
  let d = `M${(from * step).toFixed(1)} ${MIDDLE}`;
  for (let i = from; i < to; i++) {
    const y = MIDDLE + ((i - from) % 2 === 0 === up ? -1 : 1) * SWAY * 1.33;
    d += `C${((i + 0.36) * step).toFixed(1)} ${y} ${((i + 0.64) * step).toFixed(1)} ${y} ${((i + 1) * step).toFixed(1)} ${MIDDLE}`;
  }
  return d;
}
