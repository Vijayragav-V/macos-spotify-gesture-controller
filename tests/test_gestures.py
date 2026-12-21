import unittest

from demo import hand, scenarios
from project.gestures import Recognizer
from spotifyctl import apple_script


def awake():
    recognizer = Recognizer()
    recognizer.update(-401, hand("peace"))
    recognizer.update(-1, hand("peace"))
    assert recognizer.activated
    return recognizer


def replay(samples):
    recognizer = awake()
    events = []
    for t, points in samples:
        command = recognizer.update(t, points, "Left")
        if command:
            events.append((t, command))
    return events


class WakeTests(unittest.TestCase):
    def test_locked_allows_only_palm(self):
        for title, frames in scenarios():
            r = Recognizer()
            for t, points in frames:
                expected = ("toggle",) if title == "Five-second palm" and t == 350 else None
                self.assertEqual(r.update(t, points, "Left"), expected, title)
                self.assertFalse(r.active)

    def test_palm_does_not_unlock_other_controls(self):
        r = Recognizer()
        for t, shape in [(0, "palm"), (350, "palm"), (400, "rest"), (450, "palm"),
                         (550, "rest"), (650, "rest"), (700, "thumb_right"),
                         (900, "thumb_right"), (1000, "palm"), (1350, "palm")]:
            expected = ("toggle",) if t in (350, 1350) else None
            self.assertEqual(r.update(t, hand(shape), "Left"), expected)
            self.assertFalse(r.active)

    def test_palm_hold_across_timeout(self):
        r = awake()
        self.assertIsNone(r.update(4800, hand("palm"), "Left"))
        self.assertEqual(r.update(5150, hand("palm"), "Left"), ("toggle",))
        self.assertFalse(r.active)
        r = awake()
        events = [r.update(t, hand("palm"), "Left") for t in range(0, 6100, 50)]
        self.assertEqual([event for event in events if event], [("toggle",)])
        self.assertFalse(r.active)

    def test_only_spread_peace_wakes_once(self):
        r = Recognizer()
        together = hand("peace")
        together[8] = (111, 50)
        for t in (0, 400):
            r.update(t, together)
            self.assertFalse(r.active)
        for t in (500, 899):
            r.update(t, hand("peace"))
            self.assertFalse(r.active)
        self.assertIsNone(r.update(900, hand("peace")))
        self.assertTrue(r.activated)
        for t in range(1000, 6500, 100):
            self.assertIsNone(r.update(t, hand("peace")))
            self.assertFalse(r.activated)
        self.assertFalse(r.active)
        r.update(6500, hand("rest"))
        r.update(6600, hand("peace"))
        r.update(7000, hand("peace"))
        self.assertTrue(r.activated)

    def test_loss_interrupts_wake(self):
        r = Recognizer()
        for t, points in [(0, hand("peace")), (300, None), (400, hand("peace")),
                          (550, hand("peace")), (1200, hand("peace"))]:
            r.update(t, points)
            self.assertFalse(r.active)

    def test_command_extends_timer_but_motion_does_not(self):
        r = awake()
        r.update(4500, hand("palm"), "Left")
        self.assertEqual(r.update(4850, hand("palm"), "Left"), ("toggle",))
        r.update(5500, None)
        self.assertTrue(r.active)
        r.update(9600, hand("edge"))
        self.assertIsNone(r.update(9850, hand("edge", 70)))
        self.assertFalse(r.active)
        self.assertEqual(r.state, "locked")


class GestureTests(unittest.TestCase):
    def test_demo(self):
        self.assertEqual([replay(samples) for _, samples in scenarios()], [
            [(200, ("next",))], [(200, ("previous",))], [(350, ("toggle",))],
            [(400, ("seek-back", "10"))], [(100, ("seek-forward", "10"))], [],
            [(t, ("volume-up",)) for t in (150, 300, 750)],
            [(t, ("volume-down",)) for t in (150, 300, 750)]])

    def test_volume_hold_jitter_and_return(self):
        for direction, sign in (("up", -1), ("down", 1)):
            samples = [(t, hand("thumb_" + direction, y=(t//50)%4))
                       for t in range(0, 5001, 50)]
            samples += [(t, hand("thumb_" + direction, y=sign*y))
                        for t, y in [(5100, 40), (5200, 80), (5300, 0), (5400, 40)]]
            self.assertEqual(replay(samples), [(t, ("volume-" + direction,))
                                               for t in (150, 5100, 5200, 5400)])

    def test_volume_loss_release_and_direction(self):
        up, down = hand("thumb_up"), hand("thumb_down")
        self.assertEqual(replay([(0, up), (149, up), (150, None),
                                 (200, up), (350, up), (400, hand("rest")),
                                 (450, up), (500, down), (600, down),
                                 (750, down), (800, None), (850, down), (1000, down)]),
                         [(350, ("volume-up",)), (750, ("volume-down",)),
                          (1000, ("volume-down",))])

    def test_volume_scale_and_horizontal_motion(self):
        samples = [(t, [(2*x, 2*y-offset) for x, y in hand("thumb_up", x=t)])
                   for t, offset in [(0, 0), (150, 0), (300, 69), (450, 70)]]
        self.assertEqual(replay(samples), [(150, ("volume-up",)), (450, ("volume-up",))])

    def test_finger_swipe_and_moving_front_palm_are_ignored(self):
        for shape in ("index", "palm"):
            self.assertEqual(replay([(t, hand(shape, t/3)) for t in range(0, 900, 50)]), [])

    def test_pinky_edge_and_repeated_swipes_with_depth(self):
        for sign, action in [(-1, "previous"), (1, "next")]:
            for edge in (1, -1):
                r = awake()
                world = [(0, y*.001, -edge*x*.001) for x,y in hand("palm")]
                events = []
                for t, dx in [(0, 0), (160, 70), (300, 120), (450, 30),
                              (600, -20), (750, 55), (950, 0)]:
                    cmd = r.update(t, hand("edge", sign*dx), "Right", world)
                    if cmd:
                        events.append(cmd)
                self.assertEqual(events, [(action,), (action,)] if edge == 1 else [])

    def test_hand_can_turn_during_return_without_skip_or_toggle(self):
        samples = [(0, hand("edge")), (160, hand("edge", -80)),
                   (240, hand("palm", -120)), (360, hand("palm", -85)),
                   (520, hand("palm", -55)), (740, hand("palm", 0)),
                   (850, hand("edge", 5)), (1050, hand("edge", -65))]
        self.assertEqual(replay(samples), [(160, ("previous",)), (1050, ("previous",))])

    def test_swipe_bounds(self):
        for t, dx, dy, ok in [(109, 60, 0, False), (110, 42, 0, True),
                              (500, 48, 32, True), (501, 50, 0, False),
                              (200, 41, 0, False), (200, 70, 60, False)]:
            with self.subTest(t=t, dx=dx, dy=dy):
                events = replay([(0, hand("edge")), (t, hand("edge", dx, dy))])
                self.assertEqual(events, [(t, ("next",))] if ok else [])

    def test_scale_and_return(self):
        samples = [(t, [(x*2, y*2) for x, y in hand("edge", offset)])
                   for t, offset in [(0, 0), (150, 30), (200, 55), (450, 110),
                                     (700, 55), (950, 0), (1100, 0), (1250, -60)]]
        self.assertEqual(replay(samples), [(200, ("next",)), (1250, ("previous",))])

    def test_return_overshoot_and_immediate_repeat(self):
        for sign, command in [(-1, "previous"), (1, "next")]:
            samples = [(t, hand("edge", sign*x, y)) for t, x, y in [
                (0, 0, 0), (125, 44, 20), (220, 110, 30), (330, 20, 35),
                (460, -33, 35), (610, 15, 35), (740, 75, 35), (900, -33, 35)]]
            self.assertEqual(replay(samples), [(125, (command,)), (610, (command,))])

    def test_return_survives_pose_change_or_tracking_loss(self):
        for interruption in (None, hand("rest")):
            samples = [(0, hand("edge")), (150, hand("edge", -55)),
                       (220, interruption), (360, interruption),
                       (450, hand("edge", -95)), (650, hand("edge", -25)),
                       (850, hand("edge", 30)), (1000, hand("edge", -30))]
            self.assertEqual(replay(samples), [(150, ("previous",)), (1000, ("previous",))])

    def test_pausing_halfway_back_does_not_arm_opposite_swipe(self):
        samples = [(t, hand("edge", x)) for t, x in [
            (0, 0), (150, -55), (300, -160), (450, -85), (700, -85), (850, 0),
            (1000, -55)]]
        self.assertEqual(replay(samples), [(150, ("previous",)), (1000, ("previous",))])

    def test_no_swipe_across_loss(self):
        self.assertEqual(replay([(0, hand("edge")), (100, None),
                                 (200, hand("edge", 90))]), [])

    def test_palm_release(self):
        palm = hand("palm")
        self.assertEqual(replay([(0, palm), (349, palm), (350, palm), (400, hand("rest")), (500, hand("rest")),
                                 (550, palm), (900, palm)]),
                         [(350, ("toggle",)), (900, ("toggle",))])

    def test_palm_orientation_and_spread(self):
        palm = hand("palm")
        closed = palm.copy()
        closed[8] = closed[12]
        mirror = [(300-x, y) for x, y in palm]
        for points, side, expected in [
            (palm, "Left", ("toggle",)), (mirror, "Right", ("toggle",)),
            (palm, "Right", None), (mirror, "Left", None), (closed, "Left", None),
        ]:
            r = awake()
            r.update(0, points, side)
            self.assertEqual(r.update(350, points, side), expected)

    def test_rewind_needs_deliberate_horizontal_hold(self):
        thumb = hand("thumb")
        self.assertEqual(replay([(0, thumb), (399, thumb), (400, hand("rest"))]), [])
        for tip in [(44, 182), (30, 155)]:
            casual = thumb.copy()
            casual[4] = tip
            self.assertEqual(replay([(0, casual), (400, casual)]), [])
        self.assertEqual(replay([(0, thumb), (300, thumb), (350, None),
                                 (400, thumb), (500, thumb)]), [])

    def test_thumb_rearms_after_release(self):
        thumb = hand("thumb")
        samples = [(t, thumb) for t in range(0, 4001, 50)]
        samples += [(4050, hand("rest")), (4150, hand("rest")),
                    (4200, thumb), (4600, thumb)]
        self.assertEqual(replay(samples), [(400, ("seek-back", "10")),
                                           (4600, ("seek-back", "10"))])

    def test_thumb_rejects_flicker_direction_changes_and_tracking_gaps(self):
        thumb = hand("thumb")
        right = [(300-x, y) for x, y in thumb]
        self.assertEqual(replay([(0, thumb), (99, thumb), (100, None),
                                 (150, thumb), (200, right), (270, right),
                                 (500, thumb), (1200, thumb)]), [])
        self.assertEqual(replay([(0, thumb), (400, thumb), (450, hand("rest")),
                                 (500, thumb), (900, thumb)]), [(400, ("seek-back", "10"))])

    def test_forward_once_per_hold_and_direction_timer(self):
        right = hand("thumb_right")
        samples = [(0, hand("thumb")), (90, right), (100, right), (190, right)]
        samples += [(t, right) for t in range(200, 4001, 50)]
        samples += [(4050, hand("rest")), (4150, hand("rest")), (4200, right), (4300, right)]
        self.assertEqual(replay(samples), [(190, ("seek-forward", "10")),
                                           (4300, ("seek-forward", "10"))])

    def test_forward_with_short_projected_thumb_and_one_occluded_finger(self):
        points = hand("thumb_right")
        points[3], points[4] = (228, 174), (246, 159)
        points[8] = (249, 140)
        self.assertEqual(replay([(0, points), (100, points), (250, points)]),
                         [(100, ("seek-forward", "10"))])

    def test_tucked_and_upright_thumbs_do_not_seek(self):
        for tip in [(236, 185), (246, 110)]:
            points = hand("thumb_right")
            points[3], points[4] = (226, 163), tip
            if tip[1] == 185:
                points[8] = tip
            self.assertEqual(replay([(0, points), (150, points)]), [])

    def test_brief_misclassification_does_not_unlock(self):
        palm = hand("palm")
        self.assertEqual(replay([(0, palm), (350, palm), (400, hand("rest")),
                                 (450, palm), (800, palm)]), [(350, ("toggle",))])
        self.assertEqual(replay([(0, hand("edge")), (200, hand("edge", 60)),
                                 (230, hand("rest")), (260, hand("edge", 60)),
                                 (470, hand("edge"))]), [(200, ("next",))])

    def test_foreshortened_hand(self):
        def narrow(dx):
            return [(x*.2+dx, y) for x, y in hand("edge")]
        self.assertEqual(replay([(0, narrow(0)), (200, narrow(15))]), [])

    def test_world_joints_resolve_projected_curl(self):
        r = awake()
        world = [(x*.001, y*.001, 0) for x, y in hand("index")]
        for t, dx in [(0, 0), (200, 60)]:
            command = r.update(t, hand("edge", dx), "Left", world)
        self.assertIsNone(command)

    def test_timestamp_order(self):
        r = awake()
        r.update(100, hand("rest"))
        with self.assertRaises(ValueError):
            r.update(100, hand("edge"))


class ControllerTests(unittest.TestCase):
    def test_spotify_volume_only(self):
        for action, delta in (("volume-up", "+ 5"), ("volume-down", "- 5")):
            script = apple_script(action)
            self.assertIn('tell application "Spotify"', script)
            self.assertIn("set oldVolume to sound volume", script)
            self.assertIn("set newVolume to oldVolume " + delta, script)
            self.assertIn("return oldVolume", script)
            self.assertIn("if newVolume > 100 then set newVolume to 100", script)
            self.assertIn("if newVolume < 0 then set newVolume to 0", script)
            self.assertIn("set sound volume to newVolume", script)
            self.assertNotIn("player position", script)
            self.assertNotIn("playpause", script)

    def test_palm_routes_to_spotify_playpause_once(self):
        samples = [(t, hand("palm")) for t in range(0, 5001, 50)]
        scripts = [apple_script(*command) for _, command in replay(samples)]
        self.assertEqual(scripts, ['tell application "Spotify"\n    playpause\nend tell'])

    def test_previous_near_start_and_halfway(self):
        # Simulate both common player behaviors using the actual script lines.
        _, samples = list(scenarios())[1]
        for start in (1, 90):
            for restart_after_three in (True, False):
                track, position = 4, start
                for _, args in replay(samples):
                    for line in apple_script(*args).splitlines()[1:-1]:
                        if line.strip() == "set player position to 0":
                            position = 0
                        elif line.strip() == "previous track":
                            if not restart_after_three or position <= 3:
                                track -= 1
                            position = 0
                        else:
                            self.fail(line)
                self.assertEqual((track, position), (3, 0))

    def test_forward_clamps_without_playback_commands(self):
        script = apple_script("seek-forward", 10)
        self.assertIn("set targetPos to startPos + 10", script)
        self.assertIn("if targetPos > lastPos then set targetPos to lastPos", script)
        self.assertIn("if targetPos > startPos then set player position to targetPos", script)
        self.assertNotIn("playpause", script)
        self.assertNotIn("next track", script)

    def test_seek_only_changes_position(self):
        [(stamp, command)] = replay([(0, hand("thumb")), (400, hand("thumb"))])
        script = apple_script(command[0], int(command[1]))
        self.assertEqual([line.strip() for line in script.splitlines()[1:-1]], [
            "if player position > 10 then",
            "set player position to (player position - 10)",
            "else", "set player position to 0", "end if"])


if __name__ == "__main__":
    unittest.main()
