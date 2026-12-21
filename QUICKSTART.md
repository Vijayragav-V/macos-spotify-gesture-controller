# GesturePlayer for Apple silicon Macs

This local development build includes Python, the hand model and the gesture
recognizer. Install the Spotify desktop app separately. The app has a local
signature only. Use a signed and notarized release for public distribution.

From the extracted folder in Terminal, run

```sh
./install.sh
export PATH="$HOME/.local/bin:$PATH"
gestures check
gestures preview --camera 0
```

The check uses a blank image. Preview uses the camera but sends no commands.
Allow camera access when prompted. Press Q to close the preview. If the
preview shows your phone, try camera 1. Use the same number when starting.
To keep the command on your path, add the export line to ~/.zshrc.

For continuous control until logout, run `gestures start --camera 0`.
To run now and at every login instead, use

```sh
gestures start --camera 0 --at-login
gestures status
```

Allow Spotify automation when prompted. macOS may also ask you to allow
background activity. Once started, Terminal can close. The selected camera
stays on while the worker is running, including when Spotify is closed.
A gesture may launch Spotify. Use one hand. Anyone in view may trigger commands.
Camera indexes can change when devices reconnect. Video and landmarks are
processed locally and discarded. Continuous processing uses battery.

Hold an open palm for 350 ms to play or pause at any time.
To unlock swipes, seeking and volume, spread your index and middle fingers into a V
and curl your ring and little fingers for 400 ms. The notch confirms
activation. These controls lock after five seconds without a command. Wake
them again with a fresh peace sign. You can gesture in front of your face.

* Open your right hand with the pinky edge facing the camera. Swipe left
  for previous or right for next. Return to repeat. Pause at the start for
  150 ms before changing directions.
* Spread your open palm facing the camera for 350 ms to play or pause.
* Curl your fingers and point your thumb right for 100 ms to seek forward
  ten seconds. Hold it straight left for 400 ms to rewind ten seconds. Relax between gestures.

* Hold a thumbs-up or thumbs-down for 150 ms to raise or lower Spotify
  volume by five points. Move it farther in the same direction by about a
  third of a palm width per step. Holding still or returning adds no steps.

Run `gestures stop` to stop the service and disable login startup. Close
any separate preview with Q. Stop before changing cameras. If the service
exits unexpectedly, launchd retries it. Check `gestures status` and
`tail "$HOME/Library/Application Support/GesturePlayer/worker.log"`.
Check Camera and Automation in System Settings under Privacy & Security.
Run `gestures uninstall` to stop and remove the installed app and CLI.
