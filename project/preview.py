"""Local mirrored hand preview. Q or Escape quits."""
import argparse
import json
from collections import deque
from pathlib import Path
import subprocess
import sys
import time

if __package__:
    from .gestures import FORWARD, REWIND, THUMB_MS, VOLUME_MS, WAKE_MS, Recognizer, palm_center, SWIPE_MAX_MS
else:
    from gestures import FORWARD, REWIND, THUMB_MS, VOLUME_MS, WAKE_MS, Recognizer, palm_center, SWIPE_MAX_MS

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks.python import vision

WINDOW = "Hand motion"
MODEL = Path(__file__).with_name("hand_landmarker.task")
SPAN = SWIPE_MAX_MS
MINT, GOLD = (169, 250, 75), (64, 193, 255)  # BGR
INK, WHITE = (32, 23, 19), (250, 249, 245)
AA = cv2.LINE_AA
FONT = cv2.FONT_HERSHEY_SIMPLEX


def detector():
    return vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(MODEL), delegate=mp.tasks.BaseOptions.Delegate.CPU),
        running_mode=vision.RunningMode.VIDEO, num_hands=1))


def update(history, now, hands, width, height):
    if not hands:
        history.clear()  # Avoid drawing jumps across a loss of tracking.
        return
    while history and now - history[0][0] > SPAN:
        history.popleft()
    pixels = [(p.x * (width - 1), p.y * (height - 1)) for p in hands[0]]
    points = np.array([palm_center(pixels), pixels[0]])
    history.append((now, points))


def excursions(history):
    delta = np.stack([points for _, points in history]) - history[0][1]
    wrist = delta[:, 1]
    relative = delta[:, 0] - wrist
    return [np.linalg.norm(path, axis=1).max() for path in (relative, wrist)]


def badge(frame, text, x, y, color, scale):
    (w, h), base = cv2.getTextSize(text, FONT, scale, 1)
    x = max(0, min(x, frame.shape[1] - w - 16))
    y = max(0, min(y, frame.shape[0] - h - base - 12))
    cv2.rectangle(frame, (x, y), (x+w+16, y+h+base+12), INK, -1)
    cv2.putText(frame, text, (x+8, y+h+6), FONT, scale, color, 1, AA)
    return x+w+23


def render(frame, history, now):
    height, width = frame.shape[:2]
    scale = min(.68, width / 950)
    x = badge(frame, f"{SPAN} ms", 10, 10, WHITE, scale)
    if not history:
        badge(frame, "Show one hand", x, 10, WHITE, scale)
        return
    relative, wrist = excursions(history)
    x = badge(frame, f"Hand vs wrist  {relative:.0f} px", x, 10, MINT, scale)
    badge(frame, f"Wrist  {wrist:.0f} px", x, 10, GOLD, scale)
    for i, (name, color) in enumerate((("Hand center", MINT), ("Wrist", GOLD))):
        prev = None
        layer = frame.copy()
        for stamp, points in history:
            p = tuple(np.rint(points[i]).astype(int).tolist())
            if prev is not None:
                strength = 1 - (now - stamp) / SPAN
                cv2.line(layer, prev, p, color, 1 + round(6*strength), AA)
            prev = p
        cv2.addWeighted(layer, .88, frame, .12, 0, frame)
        cv2.circle(frame, p, 9, INK, -1, AA)
        cv2.circle(frame, p, 6, color, -1, AA)
        tw = cv2.getTextSize(name, FONT, scale, 1)[0][0]
        x = p[0]+14 if p[0]+tw+32 < width else p[0]-tw-30
        # Prefer the side away from the trail, with vertical clearance.
        if history[0][1][i, 0] > p[0] and p[0] > tw + 30:
            x = p[0] - tw - 30
        above = (i == 0 and p[1] >= 105) or p[1] > height - 60
        badge(frame, name, x, p[1] - 55 if above else p[1] + 15, color, scale)


def detect(raw, tracker, now):
    frame = cv2.flip(raw, 1)
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
    result = tracker.detect_for_video(image, now)
    points = side = world = None
    if result.hand_landmarks:
        h, w = frame.shape[:2]
        points = [(p.x * (w-1), p.y * (h-1)) for p in result.hand_landmarks[0]]
        if result.handedness and result.handedness[0]:
            side = result.handedness[0][0].category_name
        if result.hand_world_landmarks:
            world = [(p.x, p.y, p.z) for p in result.hand_world_landmarks[0]]
    return frame, result.hand_landmarks, points, side, world


def notify_activation():
    base = Path(sys._MEIPASS) if getattr(sys, "frozen", False) else MODEL.parent.parent / "build"
    try:
        subprocess.Popen([str(base / "NowPlaying"), "--active"], stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, start_new_session=True)
    except OSError as exc:
        print(f"Activation overlay unavailable: {exc}", file=sys.stderr)


def process(raw, tracker, history, now, recognizer, trace=None):
    frame, hands, points, side, world = detect(raw, tracker, now)
    update(history, now, hands, frame.shape[1], frame.shape[0])
    render(frame, history, now)
    if points:
        for x, y in points:
            cv2.circle(frame, (round(x), round(y)), 3, WHITE, -1, AA)
    command = recognizer.update(now, points, side, world)
    state = recognizer.state
    if trace is not None:
        trace.write(json.dumps(dict(ms=now, points=points, side=side, world=world,
                                    state=state, active=recognizer.active, command=command)) + "\n")
    target = {"wake_pending": WAKE_MS, "palm_pending": 350,
              "thumb_pending": THUMB_MS.get(recognizer.thumb_kind), "volume_pending": VOLUME_MS}.get(state)
    if target:
        state += f"  {now-recognizer.since}/{target} ms"
    if recognizer.active:
        state = f"ACTIVE  {(recognizer.active_until-now)/1000:.1f}s   {state}"
    elif state == "locked":
        state = "Palm: play/pause   V: unlock other controls"
    scale = min(.6, frame.shape[1]/1050)
    badge(frame, f"{side or '-'}   {recognizer.detail}", 10, frame.shape[0]-85, WHITE, scale)
    badge(frame, state, 10, frame.shape[0]-45, MINT, scale)
    return frame, command


def read_frame(camera, index):
    """Retry dropped frames, then reopen the same device at native settings."""
    interrupted = False
    for attempt in range(2):
        deadline = time.monotonic() + 2
        while camera.isOpened():
            try:
                ok, raw = camera.read()
            except cv2.error:
                break
            if ok and raw is not None and raw.size:
                return raw, interrupted
            interrupted = True
            if time.monotonic() >= deadline:
                break
            if cv2.waitKey(50) & 255 in (27, ord("q"), ord("Q")):
                return None, True
        if not attempt:
            interrupted = True
            print(f"Camera {index} unavailable. Reopening at default resolution...",
                  file=sys.stderr, flush=True)
            camera.release()
            camera.open(index)
    raise SystemExit(
        f"Camera {index} supplied no frames after retrying. Close other camera apps, "
        "check System Settings > Privacy & Security > Camera for Terminal, "
        f"or restart with --camera {1 if index == 0 else 0}."
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--spotify", action="store_true", help="send commands to Spotify")
    parser.add_argument("--trace", type=argparse.FileType("x"),
                        help="write landmarks and decisions to a new JSONL file")
    args = parser.parse_args(argv)
    controller = Path(__file__).resolve().parent.parent / "spotifyctl.py"
    recognizer = Recognizer()
    camera = cv2.VideoCapture(args.camera)
    try:
        if camera.isOpened():
            camera.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
            camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        history = deque()
        now = -1
        last_action = -2000
        with detector() as tracker:
            cv2.namedWindow(WINDOW, cv2.WINDOW_AUTOSIZE)
            while True:
                raw, interrupted = read_frame(camera, args.camera)
                if raw is None:
                    return
                if interrupted:
                    history.clear()
                    recognizer = Recognizer()
                    last_action = -2000
                now = max(now + 1, time.monotonic_ns() // 1_000_000)
                frame, command = process(raw, tracker, history, now, recognizer, args.trace)
                if recognizer.activated:
                    notify_activation()
                    print("Gesture controls active", flush=True)
                    last_action = now
                    label = "Gesture controls active"
                if command:
                    last_action = now
                    action = "Play / Pause" if command == ("toggle",) else " ".join(command)
                    if command == REWIND:
                        action = f"Rewind {REWIND[1]} seconds"
                    elif command == FORWARD:
                        action = f"Forward {FORWARD[1]} seconds"
                    elif command[0] in ("volume-up", "volume-down"):
                        action = "Volume +5" if command[0] == "volume-up" else "Volume -5"
                    label = ("LIVE " if args.spotify else "DRY RUN ") + action
                if now - last_action < 1200:
                    badge(frame, label, 10, 55, GOLD, .8)
                cv2.imshow(WINDOW, frame)
                if command:
                    print(now, "live" if args.spotify else "dry run", *command, flush=True)
                    if args.spotify:
                        result = subprocess.run([sys.executable, str(controller), *command])
                        if result.returncode:
                            label = "Spotify command failed - check Terminal"
                            last_action = time.monotonic_ns() // 1_000_000
                paused = False
                while True:
                    key = cv2.waitKey(30 if paused else 1) & 255
                    if key in (27, ord('q'), ord('Q')) or cv2.getWindowProperty(
                            WINDOW, cv2.WND_PROP_VISIBLE) < 1:
                        return
                    if key == ord(" "):
                        if paused:
                            history.clear()
                            recognizer = Recognizer()
                            break
                        paused = True
                    if not paused:
                        break
    finally:
        if args.trace:
            args.trace.close()
        camera.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
