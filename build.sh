#!/bin/zsh
set -eu
cd "${0:A:h}"
export PYINSTALLER_CONFIG_DIR="$PWD/build/pyinstaller-cache"
export MPLCONFIGDIR="$PWD/build/mpl"
export PYTHONPYCACHEPREFIX="$PWD/build/bytecode"
./project/build-overlay.sh
build/env/bin/python -m PyInstaller --noconfirm --log-level WARN GesturePlayer.spec
app=dist/GesturePlayer.app
codesign --verify --deep --strict "$app"
"$app/Contents/MacOS/GesturePlayer" check
cp install.sh QUICKSTART.md dist/
build/env/bin/python - <<'PY'
from pathlib import Path
import sys, sysconfig, importlib.metadata
with Path("dist/THIRD-PARTY.txt").open("w") as out:
    print("Python", sys.version, file=out)
    print((Path(sysconfig.get_path("stdlib"))/"LICENSE.txt").read_text(), file=out)
    for d in importlib.metadata.distributions():
        print(d.name, d.version, file=out)
        for f in d.files or []:
            if f.name.lower().startswith(("license", "copying", "notice")) and f.locate().is_file():
                print(f.locate().read_text(errors="replace"), file=out)
PY
cd dist
COPYFILE_DISABLE=1 tar -czf GesturePlayer-arm64.tar.gz GesturePlayer.app install.sh QUICKSTART.md THIRD-PARTY.txt
shasum -a 256 GesturePlayer-arm64.tar.gz > GesturePlayer-arm64.tar.gz.sha256
