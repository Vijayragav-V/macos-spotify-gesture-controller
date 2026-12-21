#!/bin/zsh
set -eu
cd "${0:A:h}"
mkdir -p ../build
if [[ ! -x ../build/NowPlaying || NowPlaying.swift -nt ../build/NowPlaying ]]; then
  swiftc -swift-version 5 -module-cache-path ../build/swift-cache -target "$(uname -m)-apple-macosx12.0" NowPlaying.swift -o ../build/NowPlaying
fi
