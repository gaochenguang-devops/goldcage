#!/bin/sh
# Run from a checkout accessible to the Docker CLI, including via hostrun.
set -eu
cd "$(dirname "$0")/../.."
docker build -t goldcage-fastbuild-dev:check ./desktop
docker build --network none -t goldcage-fastbuild-dev:tests ./tools/desktop-test
docker run --rm --network none --cpus 2 --memory 2g --pids-limit 512 \
  --shm-size 256m --security-opt no-new-privileges --cap-drop ALL \
  --entrypoint /usr/bin/timeout goldcage-fastbuild-dev:tests 120 bash -ec '
    bash tools/desktop-test/isolate.sh /usr/bin/python3 -B tools/desktop-test/settings.py
    bash tools/desktop-test/isolate.sh bash tools/desktop-test/smoke.sh
  '
