# The page

A plain terminal for Sprig in a browser: a program on the left, what it prints on the right.

```sh
./build.sh                  # builds the runtime as WebAssembly, and puts sprig.wasm here
python3 -m http.server      # then open http://localhost:8000
```

Three files: `index.html`, [`sprig.js`](sprig.js), which loads the runtime and asks it things, and `sprig.wasm`, about 215 KB with
the compiler inside. Nothing is fetched from anywhere else, and nothing that is typed leaves the page.

A run happens on the page's own thread, so the page waits while it runs. It is given 20 million units of fuel, which takes
under a second.
