# macOS Spotify Gesture Controller

Control the Spotify desktop app with one hand and your Mac’s camera. Show an open palm to pause a song, swipe to change tracks, or point your thumb to seek and adjust volume. A small Now Playing card confirms each command.

Try the gestures in a mirrored preview first. For everyday use, the controller can run in the background and start when you log in.

[Quick start](#quick-start) · [Gesture controls](#gesture-controls) · [Background control](#background-control) · [How it works](#how-it-works) · [Troubleshooting](#troubleshooting)

## Quick start

These instructions assume an Apple silicon Mac running macOS 12 or later, a webcam, and Apple’s Command Line Tools for Python and Swift. Run `xcode-select --install` if the tools are missing. For live playback, install the Spotify desktop app, sign in, and load a song.

If you already have the packaged GesturePlayer app, follow the [installation guide](QUICKSTART.md). To run from source, open Terminal in the repository root.

### 1. Try a gesture without changing playback

```sh
./project/Start.command
```

On first launch, the script creates a Python environment in `project/.venv`, downloads the [dependencies](project/requirements.txt), and builds the Swift overlay. The hand-tracking model is included. Allow camera access when prompted.

Face your palm toward the camera, spread your fingers, and hold still for about half a second. Look for **DRY RUN** and `toggle` in the preview. Keep holding to check that the command fires only once.

Click the preview and press **Space** to freeze or resume recognition. The camera stays open while frozen. Press **Q** or **Esc** to quit and release it.

### 2. Control Spotify

Close the dry run, start a song in Spotify, then run

```sh
./project/Start.command --spotify
```

Allow the launching app to control Spotify if macOS asks. Try the open palm again. The song should pause and a card should appear near the camera cutout or at the top center of the display. Lower your hand and repeat to resume.

## Gesture controls

Keep one hand in view. Left and right follow **your perspective** in the mirrored preview.

**Play/pause always works.** For all other commands, first hold a peace sign for 400 ms. Spread your index and middle fingers into a V and curl the other two fingers. Watch for “Gesture controls active.” Each command resets the five-second countdown. Once it expires, release your hand and show the V again.

| Action | Gesture |
| --- | --- |
| Play or pause | Show a spread palm facing the camera. Hold still for 350 ms, then relax before repeating. |
| Next track | Open your right hand with the pinky edge facing the camera. Swipe the whole hand right. |
| Previous track | Keep the same edge-on pose and swipe left. |
| Rewind 10 seconds | Curl your fingers and point your thumb straight left for 400 ms. |
| Advance 10 seconds | Curl your fingers and point your thumb right for 100 ms. |
| Raise or lower Spotify volume | Hold a thumbs-up or thumbs-down for 150 ms for a five-point change. Move farther in that direction for more steps. |

**Repeating a gesture**

- **Swipe** back to your starting position to prepare for another skip. The return motion is ignored. To switch directions, pause near the start for 150 ms.
- **Seek** once per hold. Relax your thumb, then point again for another ten seconds. Seeking stays within the current track and preserves the playback state.
- **Volume** changes by another five points for roughly every third of a palm length you move. Holding still stops the changes. This adjusts Spotify’s own volume.

## Background control

The packaged command-line tool is called `gestures`. [Build and install it locally](#build-and-install-locally) or use the [packaged quick start](QUICKSTART.md). Close any open preview before starting the background worker.

| Command | Effect |
| --- | --- |
| `gestures check` | Test the detector on a blank image without opening the camera. |
| `gestures preview --camera 0` | Open a camera preview with playback commands disabled. |
| `gestures start --camera 0` | Run in the background until logout or until stopped. |
| `gestures start --camera 0 --at-login` | Start now and again at each login. |
| `gestures status` | Show login settings, worker status, and the log path. |
| `gestures stop` | Stop the worker and disable login startup. |
| `gestures uninstall` | Stop the worker and remove the installed app and command. |

You can close Terminal after starting the worker. **The camera stays on while the worker runs**, even when gestures are locked or Spotify is closed. Anyone in view can trigger a command, which may open Spotify. Continuous tracking uses battery power.

## How it works

1. **Capture.** [OpenCV reads and mirrors each frame](project/preview.py). MediaPipe Hand Landmarker estimates 21 points on the hand, including the wrist, knuckles, and fingertips.
2. **Identify the pose.** [The recognizer](project/gestures.py) compares the straight-line distance from each knuckle to its fingertip with the total length along the finger joints. A curled finger has a shorter straight-line distance. Using 3D landmarks helps when a finger points toward the camera.
3. **Interpret motion over time.** A state machine remembers how long a pose has been held and where a swipe began. It measures travel relative to hand size so you can move closer to the camera. A swipe must take 110–500 ms and travel mostly horizontally. Losing tracking clears the motion history.
4. **Control playback.** [The Spotify controller](spotifyctl.py) sends AppleScript commands to the local desktop app. [The Swift overlay](project/NowPlaying.swift) displays the current track, playback progress, or volume for about three seconds.

The pretrained model finds the hand. The gesture rules are ordinary Python, so you can tune hold times and movement thresholds in `project/gestures.py` without retraining the model.

### Camera data and privacy

Frames and landmarks are processed locally and discarded by default. The overlay may fetch album artwork from Spotify over HTTPS. To inspect a recognition problem, explicitly record a dry run with a new filename each time.

```sh
./project/Start.command --trace trial.jsonl
```

The trace contains timestamps, landmarks, handedness, recognizer states, and commands. It contains no video or audio. Trace files are ignored by Git. See the [preview guide](project/README.md) for help reading the trails and coordinates.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| The preview shows your phone or a black frame | Close other camera apps and try `./project/Start.command --camera 1`. Check **System Settings → Privacy & Security → Camera**. |
| Play/pause works but swipes do nothing | Show the V until activation is confirmed. Turn your pinky edge toward the camera and move your whole right hand. |
| The preview recognizes commands but Spotify ignores them | Check for **LIVE**, load a track, and enable Spotify for the launching app under **Privacy & Security → Automation**. Run `python3 spotifyctl.py toggle` to test playback independently of tracking. |
| The background worker stops or uses the wrong camera | Run `gestures status`, inspect the log below, then run `gestures stop` before changing camera indexes or previewing. |
| Playback works but the card is missing | Run `./project/build-overlay.sh`, then `./build/NowPlaying` with a song loaded to test the overlay. |

```sh
tail "$HOME/Library/Application Support/GesturePlayer/worker.log"
```

## Development

### Run the demo and tests

The [demo](demo.py) feeds simulated hand movements into the recognizer. The demo and core tests run with Python 3.9+ without camera libraries or Spotify.

```sh
python3 demo.py
python3 -m unittest discover -s tests -v
```

After the first source preview, run the camera recovery tests with its Python environment. These tests simulate dropped frames and unavailable cameras.

```sh
project/.venv/bin/python -m unittest project.test_camera
```

### Build and install locally

On Apple silicon, install [uv](https://docs.astral.sh/uv/) and Apple’s Command Line Tools. For a fresh build environment, run

```sh
uv venv --managed-python --python 3.11 build/env
uv pip install --python build/env/bin/python -r project/requirements.txt pyinstaller==6.22.3
```

With the build environment ready, package the app and install it for your account.

```sh
./build.sh
./dist/install.sh
export PATH="$HOME/.local/bin:$PATH"
gestures check
```

The installer places GesturePlayer in `~/Library/Application Support/GesturePlayer` and links `gestures` into `~/.local/bin`. Add the export line to `~/.zshrc` to keep it available in new Terminal windows.

The build creates an ad hoc signed development app, an archive, and a SHA-256 checksum in `dist/`. Public distribution requires Developer ID signing, appropriate entitlements, notarization, and a review of model and dependency redistribution terms.
