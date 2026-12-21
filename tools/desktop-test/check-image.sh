#!/bin/sh
# Run from a checkout accessible to the Docker CLI, including via hostrun.
set -eu
cd "$(dirname "$0")/../.."
cmp CHANGELOG.md desktop/root/usr/local/share/studio/CHANGELOG.md || { echo "请同步工作台 CHANGELOG.md" >&2; exit 1; }
for release in $(grep '^## v' CHANGELOG.md | cut -d' ' -f2); do
    grep -Fq "## $release " desktop/root/usr/local/share/studio/CHANGELOG.en.md || exit 1
done
docker build ${SSH_DEBIAN_MIRROR:+--build-arg SSH_DEBIAN_MIRROR} -t goldcage-fastbuild-dev:check ./desktop
# Reproduce an old root-owned cache on a disposable volume.
docker run --rm --network none --memory 128m --entrypoint /bin/bash goldcage-fastbuild-dev:check -ec '
    mkdir -p /config/.cache
    chown root:root /config/.cache
    chmod 700 /config/.cache
    touch /config/.cache/untouched
    bash /custom-cont-init.d/29-user-cache
    bash /custom-cont-init.d/29-user-cache
    /command/s6-setuidgid abc mkdir -p /config/.cache/claude/staging
    test "$(stat -c %a /config/.cache)" = 700
    test "$(stat -c %u /config/.cache/untouched)" = 0
    echo "PASS Claude staging writable and unrelated cache entries unchanged"
  '
# Anonymous volumes are removed with this container. Match Compose PUID/PGID.
docker run --rm --network none --memory 128m --user 1000:1000 \
  -v /skills -v /workspace/Desktop -v /workspace/Downloads -v /workspace/code \
  --entrypoint /bin/sh goldcage-fastbuild-dev:check -ec '
    for dir in /skills /workspace/Desktop /workspace/Downloads /workspace/code; do
      echo ok > "$dir/.write-test"
    done
    echo "PASS unprivileged writes to fresh volumes"
  '
docker build --network none -t goldcage-fastbuild-dev:tests ./tools/desktop-test
docker run --rm --network none --memory 128m --user 1000:1000 \
  --entrypoint /usr/bin/python3 goldcage-fastbuild-dev:tests -B tools/desktop-test/doctor.py
docker run --rm --network none --cpus 2 --memory 2g --pids-limit 512 \
  --shm-size 256m --security-opt no-new-privileges --cap-drop ALL \
  --entrypoint /usr/bin/timeout goldcage-fastbuild-dev:tests 120 bash -ec '
    bash tools/desktop-test/isolate.sh /usr/bin/python3 -B tools/desktop-test/settings.py
    TEST_SIZE=800x600 bash tools/desktop-test/isolate.sh /usr/bin/python3 -B tools/desktop-test/ai.py
    TEST_SIZE=800x600 bash tools/desktop-test/isolate.sh /usr/bin/python3 -B tools/desktop-test/toolchains.py
    TEST_SIZE=800x600 bash tools/desktop-test/isolate.sh /usr/bin/python3 -B tools/desktop-test/resources.py
    bash tools/desktop-test/isolate.sh bash tools/desktop-test/glass.sh
    bash tools/desktop-test/isolate.sh /usr/bin/python3 -B tools/desktop-test/worktrees.py
    TEST_SIZE=800x600 bash tools/desktop-test/isolate.sh /usr/bin/python3 -B tools/desktop-test/studio3.py
    TEST_SIZE=1920x1200 TEST_SCALE=2 bash tools/desktop-test/isolate.sh /usr/bin/python3 -B tools/desktop-test/studio3.py
    bash tools/desktop-test/isolate.sh /usr/bin/python3 -B tools/desktop-test/ssh.py
    bash tools/desktop-test/isolate.sh /usr/bin/python3 -B tools/desktop-test/git_center.py
    bash tools/desktop-test/isolate.sh /usr/bin/python3 -B tools/desktop-test/projects.py
    bash tools/desktop-test/isolate.sh /usr/bin/python3 -B tools/desktop-test/dropdowns.py
    bash tools/desktop-test/isolate.sh /usr/bin/python3 -B tools/desktop-test/services.py
    bash tools/desktop-test/isolate.sh bash tools/desktop-test/smoke.sh
  '
