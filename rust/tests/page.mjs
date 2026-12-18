// Asks the WebAssembly runtime the requests in a JSON file, and prints its answers as JSON. node page.mjs sprig.wasm requests.json
import { readFileSync } from "node:fs";
const { instance, module } = await WebAssembly.instantiate(readFileSync(process.argv[2]), {});
if (WebAssembly.Module.imports(module).length) throw new Error("it asks its host for something: " + JSON.stringify(WebAssembly.Module.imports(module)));
const { memory, sprig_alloc, sprig_free, sprig_answer } = instance.exports;
function ask(request) {
  const bytes = new TextEncoder().encode(request), at = sprig_alloc(bytes.length);
  new Uint8Array(memory.buffer, at, bytes.length).set(bytes);
  const out = sprig_answer(at, bytes.length), size = new DataView(memory.buffer).getUint32(out, true);
  const answer = new TextDecoder().decode(new Uint8Array(memory.buffer, out + 4, size));
  sprig_free(at, bytes.length); sprig_free(out, size + 4);
  return answer;
}
console.log(JSON.stringify(JSON.parse(readFileSync(process.argv[3], "utf8")).map(ask)));
