#!/bin/zsh
set -eu
umask 077
cd "${0:A:h}"
if [[ "$(uname -sm)" != "Darwin arm64" ]]; then
  echo "This build needs an Apple silicon Mac running a native terminal." >&2
  exit 1
fi
root="$HOME/Library/Application Support/GesturePlayer"
link="$HOME/.local/bin/gestures"
app="$root/GesturePlayer.app"
exe="$app/Contents/MacOS/GesturePlayer"
if [[ -e "$app" || -L "$app" || -e "$link" || -L "$link" ]]; then
  echo "GesturePlayer or $link already exists. Uninstall the old copy before installing." >&2
  exit 1
fi
codesign --verify --deep --strict GesturePlayer.app
mkdir -p "$root" "$HOME/.local/bin"
ditto GesturePlayer.app "$app"
ln -s "$exe" "$link"
echo "Installed $link. Camera is off."
if [[ ":$PATH:" != *":$HOME/.local/bin:"* ]]; then
  echo 'Add this line to ~/.zshrc and run it in this terminal:'
  echo 'export PATH="$HOME/.local/bin:$PATH"'
fi
echo "Run gestures preview to check the camera, then gestures start --at-login to enable background control."
