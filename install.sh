#!/usr/bin/env bash
# Adds the aliases of all tools to .zshrc (safe to run more than once).
set -eu
dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
rc="${ZDOTDIR:-$HOME}/.zshrc"
line="source \"$dir/aliases.zsh\""
touch "$rc"
if grep -qxF "$line" "$rc"; then
  echo "Already installed in $rc"
else
  printf '\n%s\n' "$line" >> "$rc"
  echo "Added to $rc. Now run: source $rc"
fi
