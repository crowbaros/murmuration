#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-$PWD/bridge/target}"
python3 shaders.py
cargo build --manifest-path bridge/Cargo.toml --release --locked
install -m755 "$CARGO_TARGET_DIR/release/libfjord_godot.so" runtime/libfjord_godot.so
mkdir -p .godot
if [[ ! -e .godot/extension_list.cfg ]]; then
    printf '%s\n' 'res://fjord.gdextension' > .godot/extension_list.cfg
fi
"${GODOT:-godot}" --headless --path . --check-only --script res://fjord.gd
