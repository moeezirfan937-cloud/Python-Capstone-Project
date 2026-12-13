#!/usr/bin/env bash
# Original Colab build workflow, consolidated with fail-fast execution.
set -euo pipefail
cd "$(dirname "$0")"
PYTHON=${PYTHON:-python}
apt-get -qq update
apt-get -qq install -y build-essential gfortran libx11-dev cmake git xvfb xauth
"$PYTHON" -m pip install -r requirements.txt
SOURCE=/content/xfoil_source
if [ ! -d "$SOURCE/.git" ]; then
    git clone https://github.com/RobotLocomotion/xfoil.git "$SOURCE"
fi
cmake -S "$SOURCE" -B "$SOURCE/build" -DCMAKE_INSTALL_PREFIX=/usr/local
cmake --build "$SOURCE/build" -j2
cmake --install "$SOURCE/build"
test -x /usr/local/bin/xfoil
"$PYTHON" patch_aerosandbox.py
printf 'QUIT\n' | xvfb-run -a /usr/local/bin/xfoil
printf '\nXFOIL source revision: '
git -C "$SOURCE" rev-parse HEAD
"$PYTHON" -c 'import importlib.metadata as m; import sys; print(sys.version); print({p:m.version(p) for p in ["aerosandbox","numpy","pandas","matplotlib"]})'
