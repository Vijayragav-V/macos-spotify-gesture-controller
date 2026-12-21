"""Run from the repository root with python3 demo.py. No external dependencies."""
from project.gestures import Recognizer


def hand(shape, x=0, y=0):
    """Synthetic hand labelled Left by the mirrored preview in pixels, with a 100 px palm."""
    if shape == "edge":
        # Foreshorten the palm and overlap the relaxed fingers in profile.
        return [(150 + round(.18*(u-150)) + x + (3 if i == 9 else 0), v + y + (12 if i == 9 else 0))
                for i, (u, v) in enumerate(hand("palm"))]
    if shape in ("thumb_up", "thumb_down"):
        sign = -1 if shape == "thumb_up" else 1
        return [(v + x, 200 + sign*(150-u) + y) for u, v in hand("thumb")]
    if shape == "thumb_right":
        return [(300-u+x, v+y) for u, v in hand("thumb")]
    points = [(150, 240), (112, 213), (90, 185)]
    points += {
        "thumb": [(60, 184), (30, 182)],
        "palm": [(65, 162), (40, 140)],
    }.get(shape, [(115, 170), (140, 168)])
    for i, (u, v, lean) in enumerate(((100, 140, -23), (133, 128, -7),
                                      (166, 133, 9), (200, 140, 25))):
        points.append((u, v))
        if shape == "palm" or (shape == "index" and i == 0) or (shape == "peace" and i < 2):
            points.extend([(u+lean*.4, v-40), (u+lean*.7, v-65), (u+lean, v-90)])
        else:
            points.extend([(u, v-25), (u, v), (u, v+22)])
    return [(a+x, b+y) for a, b in points]


def scenarios():
    for sign, name in [(1, "Right swipe and return"), (-1, "Left swipe and return")]:
        yield name, [(50*i, hand("edge", sign*x)) for i, x in
                     enumerate([0, 12, 24, 36, 48, 60, 48, 36, 24, 12, 0])]+[(550, hand("rest"))]
    yield "Five-second palm", [(t, hand("palm")) for t in range(0, 5001, 50)] + [
        (5050, hand("rest")), (5150, hand("rest"))]
    yield "Thumb left, then tracking loss", [
        (t, hand("thumb") if t < 1750 else None) for t in range(0, 2501, 50)]
    yield "Thumb right, then release", [
        (t, hand("thumb_right" if t < 1000 else "rest")) for t in range(0, 1150, 50)]
    yield "Ordinary motion", [(t, hand("rest", t/3)) for t in range(0, 501, 50)] + [
        (550+t, hand("index", t/20, t/3)) for t in range(0, 301, 50)] + [
        (900, hand("palm")), (1100, hand("rest"))]

    for direction, sign in [("up", -1), ("down", 1)]:
        yield f"Thumb {direction}, move twice and return", [
            (t, hand("thumb_" + direction, y=sign*offset))
            for t, offset in [(0, 0), (150, 0), (300, 40), (450, 40),
                              (600, 0), (750, 40), (900, 0)]] + [(950, None)]


REASONS = {
    "volume_pending": "vertical thumb, start timer",
    "volume_active": "150 ms reached, change volume once",
    "locked": "only open palm and peace sign available",
    "wake_pending": "hold the V for 400 ms",
    "idle": "pose released, clear history",
    "swipe": "start tracking the center of the side-facing hand",
    "returning": "horizontal threshold met, suppress return stroke",
    "palm_pending": "spread palm facing camera, start timer",
    "palm_latched": "350 ms reached, block toggles until release",
    "thumb_pending": "thumb extended, start timer",
    "thumb_latched": "hold confirmed, seek once and wait for release",
}


if __name__ == "__main__":
    for title, samples in scenarios():
        print(title)
        recognizer = Recognizer()
        count = 0
        wake = [] if title == "Five-second palm" else [(-401, hand("peace")), (-1, hand("peace"))]
        for t, points in wake + samples:
            before = recognizer.state
            command = recognizer.update(t, points, "Left")
            after = recognizer.state
            if before != after or command:
                reason = REASONS[after]
                if recognizer.activated:
                    reason = "gesture controls active"
                elif points is None:
                    reason = "tracking lost, reset gesture"
                elif before == after == "volume_active":
                    reason = "thumb moved another step in the requested direction"
                elif before == "returning":
                    reason = "return detected, ready to repeat in the same direction"
                action = " -> " + " ".join(command) if command else ""
                print(f"  {t:4} ms  {before} -> {after}  ({reason}){action}")
                count += bool(command)
        print(f"  {count} commands through {t} ms\n")
