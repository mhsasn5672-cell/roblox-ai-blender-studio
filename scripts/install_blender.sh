#!/usr/bin/env bash
# Installs headless Blender 4.2 LTS (Linux x64) to /opt/blender and links /usr/local/bin/blender.
# Resolves the newest 4.2.x tarball from the release directory listing (so we never
# hard-code a version that may have been removed), tries mirrors, then falls back to snap.
set -euo pipefail

if command -v blender >/dev/null 2>&1 && blender --background --version >/dev/null 2>&1; then
  blender --background --version | head -1
  exit 0
fi

BASES=(
  "https://download.blender.org/release/Blender4.2"
  "https://mirrors.ocf.berkeley.edu/blender/release/Blender4.2"
  "https://ftp.nluug.nl/pub/graphics/blender/release/Blender4.2"
)
FALLBACK_FILE="blender-4.2.11-linux-x64.tar.xz"
TMP="$(mktemp -d)"

for base in "${BASES[@]}"; do
  latest="$(curl -fsSL --retry 3 "$base/" 2>/dev/null \
    | grep -oE 'blender-4\.2\.[0-9]+-linux-x64\.tar\.xz' | sort -uV | tail -1 || true)"
  for file in $latest "$FALLBACK_FILE"; do
    [ -z "$file" ] && continue
    echo "Trying $base/$file"
    if curl -fL --retry 3 --retry-delay 5 -o "$TMP/blender.tar.xz" "$base/$file" \
        && tar -tf "$TMP/blender.tar.xz" >/dev/null 2>&1; then
      sudo mkdir -p /opt/blender
      sudo tar -xf "$TMP/blender.tar.xz" -C /opt/blender --strip-components=1
      sudo ln -sf /opt/blender/blender /usr/local/bin/blender
      rm -rf "$TMP"
      blender --background --version | head -1
      exit 0
    fi
  done
done

echo "Tarball download failed on all mirrors - falling back to snap"
sudo snap install blender --classic
sudo ln -sf /snap/bin/blender /usr/local/bin/blender
blender --background --version | head -1
