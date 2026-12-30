/** A zip file, made one entry at a time so that a large library never has to be in memory at once. */
export function zip(entries: AsyncIterable<[name: string, text: string | Uint8Array]>, at = new Date()): ReadableStream<Uint8Array<ArrayBuffer>> {
  const time = at.getHours() << 11 | at.getMinutes() << 5 | at.getSeconds() >> 1, day = at.getFullYear() - 1980 << 9 | at.getMonth() + 1 << 5 | at.getDate();
  const bytes = new TextEncoder(), index: Uint8Array[] = [], from = entries[Symbol.asyncIterator]();
  let offset = 0;
  const record = (size: number, fields: [at: number, width: 2 | 4, value: number][], ...rest: Uint8Array[]) => {
    const out = new Uint8Array(size + rest.reduce((n, r) => n + r.length, 0)), view = new DataView(out.buffer);
    for (const [i, width, value] of fields) if (width === 2) view.setUint16(i, value, true); else view.setUint32(i, value, true);
    for (const r of rest) { out.set(r, size); size += r.length; }
    return out;
  };
  return new ReadableStream({
    async pull(out) {
      const { done, value } = await from.next();
      if (done) {
        const size = index.reduce((n, r) => n + r.length, 0);
        for (const r of index) out.enqueue(r as Uint8Array<ArrayBuffer>);
        out.enqueue(record(22, [[0, 4, 0x06054b50], [8, 2, index.length], [10, 2, index.length], [12, 4, size], [16, 4, offset]]));
        out.close();
        return;
      }
      const name = bytes.encode(value[0]), body = typeof value[1] === "string" ? bytes.encode(value[1]) : Uint8Array.from(value[1]), packed = Bun.deflateSync(body);
      const common = (i: number): [number, 2 | 4, number][] => [[i, 2, 20], [i + 2, 2, 0x800], [i + 4, 2, 8], [i + 6, 2, time], [i + 8, 2, day], [i + 10, 4, Bun.hash.crc32(body)], [i + 14, 4, packed.length], [i + 18, 4, body.length], [i + 22, 2, name.length]];
      index.push(record(46, [[0, 4, 0x02014b50], [4, 2, 20], ...common(6), [42, 4, offset]], name));
      const entry = record(30, [[0, 4, 0x04034b50], ...common(4)], name, packed);
      offset += entry.length;
      out.enqueue(entry);
    },
    async cancel() { await from.return?.(); },
  });
}
