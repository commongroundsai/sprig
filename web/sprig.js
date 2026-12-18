// The Sprig runtime as WebAssembly, for a page or for Node. It asks nothing of its host: no imports.
// A request goes in as text, and what a terminal would show comes out as text (rust/src/page.rs).

export const FUEL = 20000000;
export const SPACE = 10000000;

export async function load(bytes) {
  const { instance } = await WebAssembly.instantiate(bytes, {});
  const { memory, sprig_alloc, sprig_free, sprig_answer } = instance.exports;
  const encoder = new TextEncoder(), decoder = new TextDecoder();

  function answer(request) {
    const sent = encoder.encode(request), at = sprig_alloc(sent.length);
    new Uint8Array(memory.buffer, at, sent.length).set(sent);
    const out = sprig_answer(at, sent.length);
    const size = new DataView(memory.buffer).getUint32(out, true);
    const text = decoder.decode(new Uint8Array(memory.buffer, out + 4, size));
    sprig_free(at, sent.length);
    sprig_free(out, size + 4);
    return text;
  }

  // kind is "run", "eval" or "compile". Gives { ok, text }: whether it ended well, and what to show.
  function ask(kind, source, words = [], fuel = FUEL, space = SPACE) {
    const text = answer([kind, fuel, space, words.length, ...words, source].join("\n"));
    const line = text.indexOf("\n");
    return { ok: text.slice(0, line) === "ok", text: text.slice(line + 1) };
  }

  return { ask, answer };
}
