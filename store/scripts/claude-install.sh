#!/bin/sh
# Runs inside Arch: installs or updates Claude Code (Anthropic's official native build for Linux arm64).
# The release manifest is checked against Anthropic's signing key, then the binary against the manifest's checksum.
set -e
REPO=https://downloads.claude.ai/claude-code-releases
case "$(uname -m)" in aarch64|arm64) PLAT=linux-arm64 ;; x86_64) PLAT=linux-x64 ;; *) echo "Unsupported CPU: $(uname -m)"; exit 1 ;; esac
V=$(curl -fsSL --retry 5 $REPO/stable)
if [ -x /usr/local/bin/claude ] && [ "$(/usr/local/bin/claude --version 2>/dev/null | cut -d' ' -f1)" = "$V" ]; then echo "Claude Code $V is already the newest version."; exit 0; fi
D=/root/cc-install; rm -rf $D; mkdir -p $D /root/.gnupg; chmod 700 /root/.gnupg; cd $D
echo "Checking Anthropic's signing key..."
curl -fsSL --retry 5 https://downloads.claude.ai/keys/claude-code.asc | gpg --import 2>/dev/null
gpg --fingerprint security@anthropic.com 2>/dev/null | tr -d ' ' | grep -q 31DDDE24DDFAB679F42D7BD2BAA929FF1A7ECACE || { echo "Signing key does not match. Stopping."; exit 1; }
curl -fsSLO --retry 5 $REPO/$V/manifest.json; curl -fsSLO --retry 5 $REPO/$V/manifest.json.sig
gpg --verify manifest.json.sig manifest.json 2>&1 | grep -q "Good signature" || { echo "Release signature is not valid. Stopping."; exit 1; }
echo "Downloading Claude Code $V (about 340 MB, a few minutes)..."
curl -fSL --retry 8 -C - -o claude $REPO/$V/$PLAT/claude
want=$(python3 -c "import json;print(json.load(open('manifest.json'))['platforms']['$PLAT']['checksum'])")
got=$(sha256sum claude | cut -d' ' -f1)
[ "$want" = "$got" ] || { echo "Checksum does not match. Stopping."; cd /; rm -rf $D; exit 1; }
install -m755 claude /usr/local/bin/claude
cd /; rm -rf $D
/usr/local/bin/claude --version
echo "Done. Open it from the taskbar or the store, then sign in."
