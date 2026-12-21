# Hand motion

On this Mac, double-click **Start.command** and allow camera access for Terminal if prompted. Click the preview, press **Space** to freeze or resume, and **Q** or **Esc** to quit. Pausing keeps the camera open. The script processes frames locally and saves no video. For a second camera, run `./Start.command --camera 1` from this folder.

The launcher creates `.venv` and installs requirements on first launch. For manual setup use Python 3.9 on Apple silicon in a virtual environment, run `python -m pip install -r requirements.txt`, then `python preview.py`. Keep the [Google Hand Landmarker model](https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task) beside preview.py.

## Reading the preview

OpenCV flips each frame horizontally before MediaPipe sees it. The mirrored image has its origin at the upper left, with x increasing rightward and y downward. Moving toward your right increases x. For image width W and height H, normalized (x, y) maps to pixel (round(x × (W − 1)), round(y × (H − 1))). Depth helps distinguish the pinky edge during swipes. See the [MediaPipe guide](https://ai.google.dev/edge/mediapipe/solutions/vision/hand_landmarker/python).

Mint tracks the hand center and gold tracks the wrist. The thicker end
is newer. Trails cover the last 500 ms. Missing detections and resuming
clear the history. Keep one hand in view.

For track changes, open your right hand naturally with the pinky side
toward the camera. Swipe left for previous or right for next. Bring your
hand back to repeat. Pause near the start for 150 ms to switch directions.
For play/pause, face the camera with a spread palm and hold still.

## Gesture recognition

Hold an open palm for 350 ms to play or pause at any time.
To unlock swipes, seeking and volume, spread your index and middle fingers into a V
and curl your ring and little fingers for 400 ms. The notch confirms
activation. These controls lock after five seconds without a command. Wake
them again with a fresh peace sign. You can gesture in front of your face.

The preview prints recognized commands without controlling playback by default.
Use `./Start.command --spotify` for live playback. See the [gesture guide](../README.md#gesture-controls)
for the offline demo, pose rules, and state transitions.
