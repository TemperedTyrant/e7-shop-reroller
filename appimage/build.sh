#!/usr/bin/env bash
set -euo pipefail

root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
output="$(realpath -m "${1:-"$root/dist"}")"
work="$(mktemp -d)"
trap 'rm -r -- "$work"' EXIT
appdir="$work/AppDir"
python="${PYTHON:-python3}"
tool_dest="$appdir/usr/bin"
notices="$appdir/usr/share/doc/e7-shop-reroller"
mkdir -p "$tool_dest" "$notices" "$output"

download() {
    local url=$1 destination=$2 checksum=$3
    curl --fail --silent --show-error --location --retry 3 "$url" -o "$destination"
    printf '%s  %s\n' "$checksum" "$destination" | sha256sum --check
}

download 'https://github.com/jinliu/kdotool/releases/download/v0.3.0/kdotool-0.3.0-x86_64-unknown-linux-gnu.tar.gz' \
    "$work/kdotool.tar.gz" '2079cc1d492b6e83e04def4d9376e34fcb36a4e3bdc637c8c2ee6fa547ce90ff'
mkdir "$work/kdotool"
tar -xzf "$work/kdotool.tar.gz" -C "$work/kdotool"
kdotool="$(find "$work/kdotool" -type f -name kdotool -print -quit)"
test -n "$kdotool"
install -m755 "$kdotool" "$tool_dest/kdotool"
find "$work/kdotool" -type f -iname 'license*' -exec cp {} "$notices/" \;

ydotool_commit=57ba7d0af525e82da2de0e275d169477f293b197
git init --quiet "$work/ydotool"
git -C "$work/ydotool" fetch --quiet --depth=1 https://github.com/ReimuNotMoe/ydotool.git "$ydotool_commit"
git -C "$work/ydotool" checkout --quiet --detach "$ydotool_commit"
cmake -S "$work/ydotool" -B "$work/ydotool-build" -DCMAKE_BUILD_TYPE=Release
cmake --build "$work/ydotool-build" --target ydotool ydotoold --parallel
install -m755 "$work/ydotool-build/ydotool" "$work/ydotool-build/ydotoold" "$tool_dest/"
git -C "$work/ydotool" archive --format=tar.gz --prefix=ydotool-v1.0.4/ \
    -o "$notices/ydotool-v1.0.4-source.tar.gz" HEAD

"$python" -m PyInstaller --noconfirm --clean --workpath "$work/pyinstaller" \
    --distpath "$appdir/usr/lib" "$root/appimage/e7-shop-reroller.spec"
install -m755 "$root/appimage/AppRun" "$appdir/AppRun"
sed 's|^Exec=.*|Exec=e7-shop-reroller|' "$root/arch/e7-shop-reroller.desktop" > "$appdir/e7-shop-reroller.desktop"
install -m644 "$root/assets/gui/covenant.png" "$appdir/e7-shop-reroller.png"
install -m644 "$root/README.md" "$root/LICENSE" "$notices/"

download 'https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage' \
    "$work/appimagetool" 'e8c1169c4af66c3184d7ee110713d4be04befe671fa358e2c1591ee840553b03'
download 'https://github.com/AppImage/type2-runtime/releases/download/continuous/runtime-x86_64' \
    "$work/runtime-x86_64" '617aa77314d57c8b8e4fae9c3f0b35af7b30d5529cb69e98f64f92510ed98a46'
chmod +x "$work/appimagetool"

name='E7-Shop-Reroller-SteamDeck-x86_64.AppImage'
ARCH=x86_64 APPIMAGE_EXTRACT_AND_RUN=1 "$work/appimagetool" --runtime-file "$work/runtime-x86_64" \
    "$appdir" "$output/$name"
(
    cd "$output"
    sha256sum "$name" > steamdeck.sha256
)
