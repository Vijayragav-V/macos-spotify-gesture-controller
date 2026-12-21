"""One mirrored hand, MediaPipe landmark order, pixel coordinates, milliseconds."""
from collections import deque
from math import dist, isfinite

SWIPE_DISTANCE = .42
SWIPE_MIN_MS = 110
SWIPE_MAX_MS = 500
WAKE_MS = 400
INACTIVITY_MS = 5000
NEXT = ("next",)
PREVIOUS = ("previous",)
TOGGLE = ("toggle",)
REWIND = ("seek-back", "10")
FORWARD = ("seek-forward", "10")
THUMB_MS = {"thumb": 400, "thumb_right": 100}
VOLUME_MS = 150
VOLUME_TRAVEL = .35
VOLUME = {"thumb_up": ("volume-up",), "thumb_down": ("volume-down",)}


def classify(p, side, width, world=None):
    # Use 3D joint distances when available so a bent finger pointing
    # toward the lens doesn't look straight in the projected image.
    joints = world if world is not None else p
    fingers = []
    for base in (5, 9, 13, 17):
        knuckle, joint, dip, tip = joints[base:base+4]
        length = dist(knuckle, joint) + dist(joint, dip) + dist(dip, tip)
        straight = dist(knuckle, tip) / max(length, 1e-9)
        reach = (dist(joints[0], tip) - dist(joints[0], joint)) / max(length, 1e-9)
        if straight >= .86 and reach > .16:
            fingers.append("up")
        elif straight < .74 or reach < .04:
            fingers.append("bent")
        else:
            fingers.append("?")

    status = "I M R P: " + " ".join(fingers)
    if fingers == ["up", "up", "bent", "bent"]:
        if dist(p[8], p[12]) >= .42 * width:
            return "peace", "Peace sign"
        return "neutral", "Spread index and middle fingers into a V"
    if fingers.count("bent") >= 3 and "up" not in fingers:
        dx, dy = p[4][0] - p[2][0], p[4][1] - p[2][1]
        # Image y increases downward. Check the vertical axis separately
        # from seeking, leaving diagonal poses neutral.
        if abs(dy) > 1.35 * abs(dx) and abs(dy) >= .40 * width:
            sign = 1 if dy > 0 else -1
            edge = max(sign * p[i][1] for i in (5, 9, 13, 17))
            if (sign * p[4][1] > sign * p[3][1] > sign * p[2][1]
                    and sign * p[4][1] > edge + .20 * width):
                return ("thumb_down", "Thumb down") if dy > 0 else ("thumb_up", "Thumb up")
            return "neutral", "Extend thumb beyond your fist"
        if dx > 0:
            # A curled finger may be occluded. Require the thumb past three
            # fingertips and the palm edge, ignoring a single tip outlier.
            tips = sorted(p[i][0] for i in (8, 12, 16, 20))
            edge = max(tips[2], p[5][0], p[17][0])
            if dx < .32 * width or not p[2][0] < p[3][0] < p[4][0]:
                return "neutral", "Extend thumb to the right"
            if dx <= 1.2 * abs(dy):
                return "neutral", "Point thumb more horizontally to the right"
            if (p[4][0] <= edge + .04 * width
                    or min(dist(p[4], p[i]) for i in (8, 12, 16, 20)) < .10 * width):
                return "neutral", "Move thumb past the right edge of your fist"
            return "thumb_right", "Thumb right"
        edge = min(p[i][0] for i in (5, 8, 12, 16, 17, 20))
        if (fingers.count("bent") == 4 and -dx >= .50 * width and -dx > 2.25 * abs(dy)
                and p[4][0] < p[3][0] < p[2][0]
                and p[4][0] < edge - .22 * width):
            return "thumb", "Hold thumb left to rewind"
        return "neutral", "Fist - extend thumb left or right to seek"
    wrist, a, b = p[0], p[5], p[17]
    area = ((a[0]-wrist[0]) * (b[1]-wrist[1])
            - (a[1]-wrist[1]) * (b[0]-wrist[0]))
    length = dist(wrist, p[9])
    # Fingers overlap in profile. Allow some curl and an occluded finger.
    # Depth disambiguates the pinky edge without relying on handedness labels.
    if fingers.count("up") >= 3 or (fingers.count("up") >= 2 and "bent" not in fingers):
        projected = abs(area) / (length * length)
        edge_on = projected <= .45
        if world is not None:
            span = dist(world[5], world[17])
            depth = (world[5][2] - world[17][2]) / max(span, 1e-9)
            edge_on = depth > -.3 and (edge_on or (depth > .55 and projected < .70))
        if edge_on:
            return "swipe", "Open hand - swipe left or right"
    if fingers != ["up"] * 4:
        return "neutral", status

    # With this preview's mirrored MediaPipe input and downward y axis,
    # a camera-facing palm labelled Left has positive signed area.
    if area * {"Left": 1, "Right": -1}.get(side, 0) <= .45 * dist(wrist, p[9])**2:
        return "neutral", "Turn palm toward camera"
    if dist(p[4], p[2]) < .4 * width or dist(p[4], p[9]) < .85 * width:
        return "neutral", "Extend thumb away from palm"
    gaps = [dist(p[i], p[i+4]) / width for i in (4, 8, 12, 16)]
    if min(gaps) < .27 or sum(gaps[1:]) < 1.15:
        return "neutral", "Spread fingers farther apart"
    return "palm", "Open palm"


def palm_center(points):
    return tuple(sum(points[i][axis] for i in (0, 5, 9, 13, 17)) / 5
                 for axis in (0, 1))


def pose(p, side, width):
    return classify(p, side, width)[0]


class Recognizer:
    def __init__(self):
        self.last = None
        self.detail = "Show one hand"
        self.release = None
        self.thumb_kind = None
        self.volume_kind = None
        self.path = deque()
        self.swipe_direction = 0
        self.settling = None
        self.active_until = float("-inf")
        self.activated = False
        self.peace_held = False
        self._enter("locked", 0)

    @property
    def active(self):
        return self.last is not None and self.last < self.active_until

    def _enter(self, state, now):
        self.release = None
        self.state = state
        self.since = now
        self.path.clear()
        self.settling = None

    def update(self, now, points, side=None, world=None):
        """Return a single CLI argument tuple or None. Pass None for a missed frame."""
        if not isfinite(now) or (self.last is not None and now <= self.last):
            raise ValueError("timestamps must be finite and strictly increasing")
        gap = self.last is not None and now - self.last > 500
        self.last = now
        self.activated = False
        if not self.active:
            self.swipe_direction = 0
        # Palm holds and their release latch survive the wake window expiring.
        if gap or (not self.active and self.state not in (
                "locked", "wake_pending", "palm_pending", "palm_latched")):
            self._enter("idle" if self.active else "locked", now)
        self.detail = "Tracking lost"
        if (points is None or len(points) != 21
                or any(len(q) != 2 or not all(map(isfinite, q)) for q in points)
                or dist(points[0], points[9]) < 1):
            self.peace_held = False
            self._enter("idle" if self.active else "locked", now)
            return
        width = max(dist(points[5], points[17]), .70 * dist(points[0], points[9]))
        kind, self.detail = classify(points, side, width, world)
        if kind != "peace":
            self.peace_held = False
        if kind != "swipe":
            self.settling = None
        # Don't unlock a completed gesture on one misclassified frame.
        # Pending holds still require continuous valid input.
        locked = {"palm_latched": "palm", "thumb_latched": self.thumb_kind,
                  "volume_active": self.volume_kind, "returning": "swipe"}.get(self.state)
        if locked and kind != locked:
            if self.release is None:
                self.release = now
            if now - self.release < 100:
                self.detail = "Confirming release"
                return
        self.release = None
        if not self.active and kind != "palm":
            if kind != "peace" or self.peace_held:
                self._enter("locked", now)
                if self.peace_held:
                    self.detail = "Release the V before waking again"
            elif self.state != "wake_pending":
                self._enter("wake_pending", now)
            elif now - self.since >= WAKE_MS:
                self._enter("idle", now)
                self.activated = True
                self.peace_held = True
                self.active_until = now + INACTIVITY_MS
            return

        command = self._recognize(now, points, width, kind)
        if command and command not in (NEXT, PREVIOUS):
            self.swipe_direction = 0
        if command and self.active:
            self.active_until = now + INACTIVITY_MS
        return command

    def _recognize(self, now, points, width, kind):
        if kind in VOLUME:
            return self._volume(now, kind, points[4][1], width)
        if kind == "swipe":
            # The knuckle span collapses side-on. Use palm length for scale.
            return self._swipe(now, palm_center(points), dist(points[0], points[9]))
        if kind == "palm":
            if self.state == "palm_latched":
                return
            # A moving hand turning toward the camera isn't a pause hold.
            center = palm_center(points)
            if self.state != "palm_pending" or dist(center, self.palm_anchor) > .25 * width:
                self.palm_anchor = center
                self._enter("palm_pending", now)
            elif now - self.since >= 350:
                self._enter("palm_latched", now)
                return TOGGLE
        elif kind in ("thumb", "thumb_right"):
            if self.state == "thumb_latched":
                self.detail = "Relax thumb to seek again"
                return
            if self.state != "thumb_pending" or self.thumb_kind != kind:
                self.thumb_kind = kind
                self._enter("thumb_pending", now)
            elif now - self.since >= THUMB_MS[kind]:
                self._enter("thumb_latched", now)
                return FORWARD if kind == "thumb_right" else REWIND
        else:
            self._enter("idle", now)

    def _volume(self, now, kind, y, width):
        # Increasing values always mean movement in the requested direction.
        pos = -y if kind == "thumb_up" else y
        if self.state != "volume_active" or kind != self.volume_kind:
            if self.state != "volume_pending" or kind != self.volume_kind:
                self.volume_kind = kind
                self._enter("volume_pending", now)
                return
            if now - self.since < VOLUME_MS:
                return
            self._enter("volume_active", now)
        else:
            # Follow the return stroke without sending an opposite command.
            self.volume_origin = min(self.volume_origin, pos)
            progress = (pos - self.volume_origin) / self.volume_distance
            self.detail += f"  next step {min(100, int(progress * 100))}%"
            if progress < 1:
                return
        # One step per observed movement, never queue steps for a large jump.
        self.volume_origin = pos
        self.volume_distance = VOLUME_TRAVEL * width
        return VOLUME[kind]

    def _swipe(self, now, center, length):
        if self.state not in ("swipe", "returning"):
            self._enter("returning" if self.swipe_direction else "swipe", now)

        if self.swipe_direction:
            # Keep the guard across pose flicker and missed frames. Use x only:
            # the hand often returns at a different height.
            offset = self.swipe_direction * (center[0] - self.origin_x)
            if self.state == "returning":
                self.farthest = max(self.farthest, offset)
                self.detail = "Return hand to start"
                if offset > .25 * length and self.farthest - offset < SWIPE_DISTANCE * length:
                    return
                self._enter("swipe", now)

            # A reversal is immediately eligible for another same-way swipe.
            # Permit the opposite direction only after a stationary return.
            if offset > .25 * length:
                self.settling = None
            elif self.settling is None or abs(center[0] - self.settling[1]) > .10 * length:
                self.settling = now, center[0]
            elif now - self.settling[0] >= 150:
                self.swipe_direction = 0
                self.path.clear()
                self.settling = None

        while self.path and now - self.path[0][0] > SWIPE_MAX_MS:
            self.path.popleft()
        if self.path:
            start, origin, scale = self.path[0]
            self.detail = (f"Hand  x {(center[0]-origin[0])/scale:+.2f} / {SWIPE_DISTANCE:.2f}"
                           f"  y {(center[1]-origin[1])/scale:+.2f}  {now-start} ms")
        for start, origin, scale in self.path:
            if now - start < SWIPE_MIN_MS:
                break
            dx, dy = center[0] - origin[0], center[1] - origin[1]
            if dx * self.swipe_direction < 0:
                continue
            if abs(dx) >= SWIPE_DISTANCE * scale and abs(dx) >= 1.5 * abs(dy):
                self.swipe_direction = 1 if dx > 0 else -1
                self.origin_x = origin[0]
                self.farthest = abs(dx)
                self._enter("returning", now)
                return NEXT if dx > 0 else PREVIOUS
        self.path.append((now, center, length))
