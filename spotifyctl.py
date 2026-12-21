#!/usr/bin/env python3
"""Control the Spotify macOS desktop app with AppleScript."""

import argparse
from pathlib import Path
import subprocess
import sys
from typing import List, Optional


def positive_seconds(value: str) -> int:
    try:
        seconds = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("seconds must be a positive integer") from exc
    if seconds <= 0:
        raise argparse.ArgumentTypeError("seconds must be a positive integer")
    return seconds


def apple_script(action: str, seconds: Optional[int] = None) -> str:
    commands = {
        "next": "next track",
        "toggle": "playpause",
    }
    if action in ("volume-up", "volume-down"):
        delta = "+ 5" if action == "volume-up" else "- 5"
        return (
            'tell application "Spotify"\n'
            "    set oldVolume to sound volume\n"
            f"    set newVolume to oldVolume {delta}\n"
            "    if newVolume > 100 then set newVolume to 100\n"
            "    if newVolume < 0 then set newVolume to 0\n"
            "    set sound volume to newVolume\n"
            "    return oldVolume\n"
            "end tell"
        )
    if action == "previous":
        return (
            'tell application "Spotify"\n'
            "    set player position to 0\n"
            "    previous track\n"
            "end tell"
        )
    if action == "seek-forward":
        # Spotify returns duration in milliseconds and position in seconds.
        return (
            'tell application "Spotify"\n'
            "    set startPos to player position\n"
            "    set lastPos to ((duration of current track) / 1000.0) - 0.1\n"
            f"    set targetPos to startPos + {seconds}\n"
            "    if targetPos > lastPos then set targetPos to lastPos\n"
            "    if targetPos > startPos then set player position to targetPos\n"
            "end tell"
        )
    if action == "seek-back":
        return (
            'tell application "Spotify"\n'
            f"    if player position > {seconds} then\n"
            f"        set player position to (player position - {seconds})\n"
            "    else\n"
            "        set player position to 0\n"
            "    end if\n"
            "end tell"
        )
    return f'tell application "Spotify"\n    {commands[action]}\nend tell'


def show_now_playing(action, output=""):
    base = Path(__file__).resolve().parent
    helper = base / "NowPlaying" if getattr(sys, "frozen", False) else base / "build/NowPlaying"
    command = [str(helper)]
    if action in ("volume-up", "volume-down"):
        command.append("--volume")
        previous = output.strip()
        if previous.isdecimal() and 0 <= int(previous) <= 100:
            command.append(previous)
    try:
        subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         start_new_session=True)
    except OSError as exc:
        print(f"Now Playing unavailable: {exc}. Run ./project/build-overlay.sh", file=sys.stderr)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Control the Spotify desktop app on macOS."
    )
    subparsers = parser.add_subparsers(dest="action", required=True)
    for action, help_text in (
        ("next", "play the next track"),
        ("previous", "play the previous track"),
        ("toggle", "toggle playback"),
        ("volume-up", "raise Spotify volume by 5 points"),
        ("volume-down", "lower Spotify volume by 5 points"),
    ):
        subparsers.add_parser(action, help=help_text)
    for action, direction in (("seek-back", "backward"), ("seek-forward", "forward")):
        seek_parser = subparsers.add_parser(action, help=f"seek {direction} by N seconds")
        seek_parser.add_argument("seconds", type=positive_seconds, metavar="N")
    args = parser.parse_args(argv)

    if sys.platform != "darwin":
        parser.error("this controller requires macOS")

    script = apple_script(args.action, getattr(args, "seconds", None))
    try:
        result = subprocess.run(
            ["osascript", "-e", script],
            check=False,
            text=True,
            capture_output=True,
        )
    except OSError as exc:
        print(f"spotifyctl: could not run osascript: {exc}", file=sys.stderr)
        return 1

    if result.returncode:
        message = result.stderr.strip() or f"osascript exited with status {result.returncode}"
        print(f"spotifyctl: {message}", file=sys.stderr)
    else:
        show_now_playing(args.action, result.stdout)
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
