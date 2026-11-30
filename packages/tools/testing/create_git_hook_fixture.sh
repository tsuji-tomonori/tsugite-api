#!/usr/bin/env bash
set -euo pipefail

source=$1
work=$2

mkdir -- "$work"
git -C "$source" archive --format=tar HEAD | tar -xf - -C "$work"
git -C "$work" init --quiet --initial-branch=hook-check
git -C "$work" config --local user.name 'Hook test'
git -C "$work" config --local user.email 'hook-test@example.invalid'
git -C "$work" config --local commit.gpgsign false
git -C "$work" add --force -- .
git -C "$work" -c core.hooksPath=/dev/null commit --quiet -m 'test: フック検証の初期状態'
