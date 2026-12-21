"""Local gesture control for Spotify on macOS."""
import argparse
import os
from pathlib import Path
import plistlib
import subprocess
import sys
import time

LABEL = "local.gestureplayer.worker"
HOME = Path.home()
ROOT = HOME / "Library/Application Support/GesturePlayer"
LOGIN = HOME / "Library/LaunchAgents" / (LABEL + ".plist")
SESSION = ROOT / "session.plist"
DOMAIN = f"gui/{os.getuid()}"
SERVICE = f"{DOMAIN}/{LABEL}"
EXE = ROOT / "GesturePlayer.app/Contents/MacOS/GesturePlayer"
LOG = ROOT / "worker.log"


def job(camera):
    return dict(Label=LABEL, ProgramArguments=[str(EXE), "_worker", "--camera", str(camera)],
                RunAtLoad=True, KeepAlive={"SuccessfulExit": False}, ThrottleInterval=30,
                ProcessType="Background", StandardErrorPath=str(LOG))


def loaded():
    return subprocess.run(["launchctl", "print", SERVICE],
                          capture_output=True, text=True)


def stop():
    if loaded().returncode == 0:
        subprocess.run(["launchctl", "bootout", SERVICE], check=True)
    for path in (LOGIN, SESSION):
        path.unlink(missing_ok=True)


def start(camera, login):
    if not EXE.is_file():
        raise SystemExit("Run install.sh before starting the background service.")
    if loaded().returncode == 0:
        raise SystemExit("Already started. Run gestures stop before changing settings.")
    stop()
    path = LOGIN if login else SESSION
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(plistlib.dumps(job(camera)))
    try:
        subprocess.run(["launchctl", "bootstrap", DOMAIN, str(path)], check=True)
    except subprocess.CalledProcessError:
        path.unlink(missing_ok=True)
        raise
    print(f"Requested camera {camera}. Allow Camera and Spotify Automation when prompted.")
    print("Run gestures status to check startup. Run gestures stop to turn off the camera.")


def worker(camera):
    from project.preview import cv2, detector, detect, notify_activation, Recognizer
    import spotifyctl
    cap = cv2.VideoCapture(camera)
    try:
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        with detector() as tracker:
            recognizer = Recognizer()
            failures = 0
            while True:
                started = time.monotonic()
                ok, frame = cap.read()
                if not ok or frame is None or not frame.size:
                    recognizer = Recognizer()
                    failures += 1
                    if failures >= 10:
                        raise SystemExit(f"Camera {camera} unavailable. Check permissions or camera index.")
                    time.sleep(.25)
                    continue
                failures = 0
                now = time.monotonic_ns() // 1_000_000
                _, _, points, side, world = detect(frame, tracker, now)
                command = recognizer.update(now, points, side, world)
                if recognizer.activated:
                    notify_activation()
                if command:
                    spotifyctl.main(list(command))
                time.sleep(max(0, 1/15 - (time.monotonic() - started)))
    finally:
        cap.release()


def main():
    parser = argparse.ArgumentParser(prog="gestures", description=__doc__)
    parser.add_argument("action", choices=["preview", "start", "stop", "status", "check",
                                           "uninstall", "_worker"])
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--at-login", action="store_true",
                        help="also start camera control at every login until stopped")
    args = parser.parse_args()
    if args.at_login and args.action != "start":
        parser.error("--at-login requires start")
    if args.camera < 0:
        parser.error("use a non-negative camera index")
    os.environ.setdefault("MPLCONFIGDIR", str(HOME / "Library/Caches/GesturePlayer"))
    if args.action == "check":
        from project.preview import detector, detect, np, Recognizer
        with detector() as tracker:
            _, _, points, side, world = detect(np.zeros((480, 640, 3), dtype=np.uint8), tracker, 1)
            assert Recognizer().update(1, points, side, world) is None
        print("Detector ready. No camera or Spotify used.")
    elif args.action == "preview":
        if loaded().returncode == 0:
            raise SystemExit("Run gestures stop before previewing.")
        from project import preview
        preview.main(["--camera", str(args.camera)])
    elif args.action == "_worker":
        worker(args.camera)
    elif args.action == "status":
        result = loaded()
        print("Login startup", "enabled" if LOGIN.exists() else "disabled")
        print("Agent", "loaded" if result.returncode == 0 else "stopped")
        for line in result.stdout.splitlines():
            if line.strip().startswith(("state =", "pid =", "last exit code =")):
                print(line.strip())
        print("Diagnostics", LOG)
    elif args.action == "start":
        start(args.camera, args.at_login)
    else:
        stop()
        print("Stopped background control and removed login startup.")
        if args.action == "uninstall":
            import shutil
            link = HOME / ".local/bin/gestures"
            if link.is_symlink() and link.resolve() == EXE:
                link.unlink()
            if EXE.is_file() and not ROOT.is_symlink():
                shutil.rmtree(ROOT / "GesturePlayer.app")
            LOG.unlink(missing_ok=True)
            print("Removed GesturePlayer.")


if __name__ == "__main__":
    main()
