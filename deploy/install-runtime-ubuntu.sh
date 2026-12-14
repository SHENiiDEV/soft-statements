#!/bin/sh
# Install native runtime on Ubuntu 22.04/24.04 (amd64/arm64). Run with sudo.
set -eu
[ "$(id -u)" = 0 ] || { echo 'Run with sudo' >&2; exit 1; }
. /etc/os-release
[ "$ID" = ubuntu ] || { echo 'Ubuntu is required' >&2; exit 1; }
case "$VERSION_ID" in 22.04|24.04) ;; *) echo 'Supported: Ubuntu 22.04 or 24.04' >&2; exit 1;; esac
runtime_arch=$(dpkg --print-architecture)
case "$runtime_arch" in amd64|arm64) ;; *) echo 'Supported: amd64 or arm64' >&2; exit 1;; esac
apt-get update
apt-get install -y --no-install-recommends python3 python3-venv python3-pip \
    ca-certificates curl gnupg fontconfig fonts-dejavu-core fonts-liberation
# Node >=14.14 is required by fs.rmSync; use the NodeSource Node 22 repository.
install -d -m 755 /etc/apt/keyrings
runtime_tmp=$(mktemp -d)
trap 'rm -rf "$runtime_tmp"' EXIT HUP INT TERM
curl --fail --location --retry 3 https://deb.nodesource.com/gpgkey/nodesource-repo.gpg.key -o "$runtime_tmp/node.key"
gpg --batch --yes --dearmor -o /etc/apt/keyrings/nodesource.gpg "$runtime_tmp/node.key"
chmod 644 /etc/apt/keyrings/nodesource.gpg
printf 'deb [arch=%s signed-by=/etc/apt/keyrings/nodesource.gpg] https://deb.nodesource.com/node_22.x nodistro main\n' "$runtime_arch" > /etc/apt/sources.list.d/nodesource.list
apt-get update
apt-get install -y nodejs
# Use patched Qt for Swedbank HTML headers/footers. Ubuntu's wkhtmltopdf package lacks it.
curl --fail --location --retry 3 \
    "https://github.com/wkhtmltopdf/packaging/releases/download/0.12.6.1-3/wkhtmltox_0.12.6.1-3.jammy_${runtime_arch}.deb" \
    -o "$runtime_tmp/wkhtmltox.deb"
chmod 755 "$runtime_tmp"
chmod 644 "$runtime_tmp/wkhtmltox.deb"
apt-get install -y --no-install-recommends "$runtime_tmp/wkhtmltox.deb"
wkhtmltopdf --version | grep 'patched qt'
node --version
python3 --version
