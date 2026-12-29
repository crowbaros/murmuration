#!/bin/sh
# Build a CrowbarOS player against the Void sysroot that supplies Base.
set -eu

die() {
    printf '%s\n' "build-void.sh: $*" >&2
    exit 2
}

root=${VOID_SYSROOT:-}
[ -n "$root" ] || die "set VOID_SYSROOT to a populated x86_64 Void root"
root=$(CDPATH='' cd -- "$root" && pwd)
case "$root" in
    *[[:space:]]*) die "VOID_SYSROOT may not contain whitespace" ;;
esac

target=${CARGO_BUILD_TARGET:-x86_64-unknown-linux-gnu}
[ "$target" = x86_64-unknown-linux-gnu ] || die "only x86_64-unknown-linux-gnu is supported"

linker="$root/usr/bin/x86_64-unknown-linux-gnu-gcc"
[ -x "$linker" ] || linker="$root/usr/bin/x86_64-linux-gnu-gcc"
[ -x "$linker" ] || die "Void sysroot has no x86_64 GCC linker"

target_dir=${CARGO_TARGET_DIR:-$PWD/target-void}
export CARGO_TARGET_DIR="$target_dir"
export CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER="$linker"
export CC_x86_64_unknown_linux_gnu="$linker"
# The relocated GCC still searches the host's /usr/include by default.
# Rust's link arguments do not reach the QuickJS and WebP compilations.
export CFLAGS_x86_64_unknown_linux_gnu="${CFLAGS_x86_64_unknown_linux_gnu:+$CFLAGS_x86_64_unknown_linux_gnu }--sysroot=$root"
export CXXFLAGS_x86_64_unknown_linux_gnu="${CXXFLAGS_x86_64_unknown_linux_gnu:+$CXXFLAGS_x86_64_unknown_linux_gnu }--sysroot=$root"
if [ -x "$root/usr/bin/x86_64-unknown-linux-gnu-g++" ]; then
    export CXX_x86_64_unknown_linux_gnu="$root/usr/bin/x86_64-unknown-linux-gnu-g++"
fi

pkgconfig=
for directory in "$root/usr/lib/pkgconfig" "$root/usr/lib64/pkgconfig" "$root/usr/share/pkgconfig"; do
    if [ -d "$directory" ]; then
        pkgconfig=${pkgconfig:+$pkgconfig:}$directory
    fi
done
[ -n "$pkgconfig" ] || die "Void sysroot has no pkg-config directories"
unset PKG_CONFIG_PATH \
    PKG_CONFIG_PATH_X86_64_UNKNOWN_LINUX_GNU \
    PKG_CONFIG_PATH_x86_64_unknown_linux_gnu \
    TARGET_PKG_CONFIG_PATH \
    TARGET_PKG_CONFIG_PATH_X86_64_UNKNOWN_LINUX_GNU \
    TARGET_PKG_CONFIG_PATH_x86_64_unknown_linux_gnu \
    HOST_PKG_CONFIG_PATH \
    PKG_CONFIG_LIBDIR_X86_64_UNKNOWN_LINUX_GNU \
    PKG_CONFIG_LIBDIR_x86_64_unknown_linux_gnu \
    TARGET_PKG_CONFIG_LIBDIR \
    TARGET_PKG_CONFIG_LIBDIR_X86_64_UNKNOWN_LINUX_GNU \
    TARGET_PKG_CONFIG_LIBDIR_x86_64_unknown_linux_gnu \
    HOST_PKG_CONFIG_LIBDIR \
    PKG_CONFIG_SYSROOT_DIR_X86_64_UNKNOWN_LINUX_GNU \
    PKG_CONFIG_SYSROOT_DIR_x86_64_unknown_linux_gnu \
    TARGET_PKG_CONFIG_SYSROOT_DIR \
    TARGET_PKG_CONFIG_SYSROOT_DIR_X86_64_UNKNOWN_LINUX_GNU \
    TARGET_PKG_CONFIG_SYSROOT_DIR_x86_64_unknown_linux_gnu \
    HOST_PKG_CONFIG_SYSROOT_DIR
export PKG_CONFIG_SYSROOT_DIR="$root"
export PKG_CONFIG_LIBDIR="$pkgconfig"
export PKG_CONFIG_ALLOW_CROSS=1

export RUSTFLAGS="${RUSTFLAGS:+$RUSTFLAGS }-C link-arg=--sysroot=$root"
env \
    -u PKG_CONFIG_PATH_x86_64-unknown-linux-gnu \
    -u PKG_CONFIG_LIBDIR_x86_64-unknown-linux-gnu \
    -u PKG_CONFIG_SYSROOT_DIR_x86_64-unknown-linux-gnu \
    -u TARGET_PKG_CONFIG_PATH_x86_64-unknown-linux-gnu \
    -u TARGET_PKG_CONFIG_LIBDIR_x86_64-unknown-linux-gnu \
    -u TARGET_PKG_CONFIG_SYSROOT_DIR_x86_64-unknown-linux-gnu \
    -u HOST_PKG_CONFIG_PATH_x86_64-unknown-linux-gnu \
    -u HOST_PKG_CONFIG_LIBDIR_x86_64-unknown-linux-gnu \
    -u HOST_PKG_CONFIG_SYSROOT_DIR_x86_64-unknown-linux-gnu \
    -u CC_x86_64-unknown-linux-gnu \
    -u CXX_x86_64-unknown-linux-gnu \
    -u CFLAGS_x86_64-unknown-linux-gnu \
    -u CXXFLAGS_x86_64-unknown-linux-gnu \
    -u CARGO_ENCODED_RUSTFLAGS \
    cargo build --release --locked --target "$target" "$@"

player="$target_dir/$target/release/fjord"
[ -x "$player" ] || die "cargo did not produce $player"
python3 "$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)/void_runtime.py" "$player" "$root"
printf 'Void-compatible player: %s\n' "$player"
