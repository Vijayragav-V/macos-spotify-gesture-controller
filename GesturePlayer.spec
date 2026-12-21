from PyInstaller.utils.hooks import collect_dynamic_libs
a = Analysis(['gesture_cli.py'], pathex=['.'],
             binaries=collect_dynamic_libs('mediapipe') + [('build/NowPlaying', '.')],
             datas=[('project/hand_landmarker.task', 'project')])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='GesturePlayer',
          console=True, argv_emulation=False)
coll = COLLECT(exe, a.binaries, a.datas, name='GesturePlayer')
app = BUNDLE(coll, name='GesturePlayer.app', bundle_identifier='local.gestureplayer.app',
             info_plist=dict(LSUIElement=True, CFBundleShortVersionString='0.1.0',
                 NSCameraUsageDescription='Detect hand gestures locally to control Spotify.',
                 NSAppleEventsUsageDescription='Send playback commands to Spotify for your gestures.'))
