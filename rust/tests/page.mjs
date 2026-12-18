// Asks the WebAssembly runtime the requests in a JSON file, through the same module that the page uses, and
// prints its answers as JSON. node page.mjs sprig.wasm requests.json
import { readFileSync } from "node:fs";
import { load } from "../../web/sprig.js";
const bytes = readFileSync(process.argv[2]);
const asked = WebAssembly.Module.imports(new WebAssembly.Module(bytes));
if (asked.length) throw new Error("it asks its host for something: " + JSON.stringify(asked));
const { answer, ask } = await load(bytes);
const hello = ask("run", 'def hello(print, name):\n    print("hello")\n    print(name)\n', ["you"]);
if (!hello.ok || hello.text !== "hello\nyou\n") throw new Error("ask: " + JSON.stringify(hello));
console.log(JSON.stringify(JSON.parse(readFileSync(process.argv[3], "utf8")).map(answer)));
