#!/bin/bash
# Prepares a Render Sandbox for the Claude Managed Agents worker and the plan engine.
set -euo pipefail
readonly VERSION="2.1.0"
readonly RELEASE_BASE="https://github.com/anthropics/anthropic-cli/releases/download/v${VERSION}"
readonly INSTALL_DIR="/workspace/.managed-agent/bin"
case "$(uname -m)" in
  x86_64|amd64) arch="amd64"; checksum="32d15351a159b0b882aa42e1a47183b3a3d1fec1056d1a874e324bc582dd87b9" ;;
  aarch64|arm64) arch="arm64"; checksum="5f91d98884a8c15ca9f197a900128c66138fb06dcf900d4ee744fdd31dfdb687" ;;
  *) echo "Unsupported arch $(uname -m)" >&2; exit 1 ;;
esac
# The worker runs its bash tool in a PTY; Render Sandboxes boot without devpts (from Render's template).
if ! grep -qs ' /dev/pts devpts ' /proc/mounts; then
  mkdir -p /dev/pts; mount -t devpts devpts /dev/pts -o newinstance,ptmxmode=0666,mode=0620; ln -sf /dev/pts/ptmx /dev/ptmx
fi
mkdir -p "$INSTALL_DIR" /workspace/output
curl -fsSL "${RELEASE_BASE}/ant_${VERSION}_linux_${arch}.tar.gz" -o /tmp/ant.tar.gz
printf '%s  %s\n' "$checksum" /tmp/ant.tar.gz | sha256sum --check -
tar -xzf /tmp/ant.tar.gz -C "$INSTALL_DIR" ant && chmod 0755 "$INSTALL_DIR/ant" && rm -f /tmp/ant.tar.gz
# Plan engine needs Python 3 + shapely
if ! command -v python3 >/dev/null; then (apt-get update -qq && apt-get install -y -qq python3 python3-pip) >/dev/null; fi
python3 -c "import shapely" 2>/dev/null || python3 -m pip install -q --break-system-packages shapely 2>/dev/null || python3 -m pip install -q shapely
python3 -c "import shapely; print('engine deps ok', shapely.__version__)"
"$INSTALL_DIR/ant" --version
