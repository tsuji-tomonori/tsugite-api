#!/usr/bin/env bash
# 同じVerify実行で合成するネイティブコードのコンパイル結果を共有する。
set -euo pipefail
if ! command -v ccache >/dev/null; then
    bash "$(dirname -- "${BASH_SOURCE[0]}")/retry_microsoft_apt.sh" sudo apt-get update -qq
    sudo apt-get install -y --no-install-recommends ccache
fi
CCACHE_DIR="$RUNNER_TEMP/tsugite-ccache" ccache --zero-stats
{
    echo "CCACHE_DIR=$RUNNER_TEMP/tsugite-ccache"
    echo "CCACHE_COMPILERCHECK=content"
    echo "CMAKE_C_COMPILER_LAUNCHER=ccache"
    echo "CMAKE_CXX_COMPILER_LAUNCHER=ccache"
} >> "$GITHUB_ENV"
