#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# Pin the release's checksum file as well as verifying the downloaded archive.
set -euo pipefail
case "$(uname -m)" in
  x86_64) arch=amd64; trivy_arch=64bit; gitleaks_arch=x64 ;;
  aarch64|arm64) arch=arm64; trivy_arch=ARM64; gitleaks_arch=arm64 ;;
  *) printf '%s\n' 'unsupported CI tool architecture' >&2; exit 2 ;;
esac
case "$1" in
  actionlint)
    project=rhysd/actionlint
    version=1.7.12
    platform=linux_$arch
    checksum=433028cf0ba3c42163ea1a668dedce30fcdbe84fe912b1a5e288c006eab8a4f5
    ;;
  trivy)
    project=aquasecurity/trivy
    version=0.77.0
    platform=Linux-$trivy_arch
    checksum=8bae635124385ea8e63dfbf5308ea30df8de6326a01be38368360b67de65977a
    ;;
  gitleaks)
    project=gitleaks/gitleaks
    version=8.30.1
    platform=linux_$gitleaks_arch
    checksum=061476c21adaf5441516f96f185c1a4706a83cd6329b9b38762271b3d4a52fae
    ;;
  *) exit 2 ;;
esac
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$work"
base="https://github.com/$project/releases/download/v$version"
asset="${1}_${version}_$platform.tar.gz"
curl -fsSL --proto '=https' --connect-timeout 15 --max-time 180 --max-filesize 1048576 "$base/${1}_${version}_checksums.txt" -o sums
printf '%s  sums\n' "$checksum" | sha256sum --check
curl -fsSL --proto '=https' --connect-timeout 15 --max-time 180 --max-filesize 200000000 "$base/$asset" -o "$asset"
awk -v file="$asset" '$2==file' sums | sha256sum --check
tar xzf "$asset" "$1"
install -m 755 "$1" "${RUNNER_TEMP:?}/$1"
