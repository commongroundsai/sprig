#!/bin/sh
# Builds the runtime as WebAssembly and puts it beside the page. Then serve this folder: python3 -m http.server
set -e
here="$(cd "$(dirname "$0")" && pwd)"
cargo build --release --locked --target wasm32-unknown-unknown --lib --manifest-path "$here/../rust/Cargo.toml"
cp "$here/../rust/target/wasm32-unknown-unknown/release/sprig_runtime.wasm" "$here/sprig.wasm"
ls -l "$here/sprig.wasm"
