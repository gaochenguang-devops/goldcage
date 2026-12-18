"""Render Compose only. Run from project root with Python 3, optionally --hostrun."""
import argparse
import json
import subprocess

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--hostrun", action="store_true")
args = parser.parse_args()


def render(project, *settings):
    command = ["hostrun"] if args.hostrun else []
    command += ["env", "BOX_HOSTNAME=test", "DATA_VOLUME=test-home",
                "CODE_DIR=", "DATA_DIR=", "SKILLS_DIR=", "DOWNLOADS_DIR=",
                "DESKTOP_DIR=", *settings, "docker", "compose", "-f", "compose.yaml",
                "--env-file", ".env.example", "-p", project, "config", "--format", "json"]
    return json.loads(subprocess.check_output(command))


for project, prefix, options in [
    ("gc-one", "gc-one-", []),
    ("gc-two", "gc-two-", []),
    ("gc-old", "", ["SCRATCH_BY_PROJECT="]),
]:
    config = render(project, *options)
    volumes = config["volumes"]
    assert volumes["data"]["external"] and volumes["data"]["name"] == "test-home"
    for key in ("scratch-code", "scratch-skills", "scratch-downloads", "scratch-desktop"):
        assert volumes[key]["name"] == prefix + key, (project, key, volumes[key])
    print("PASS", project)

mounts = render("gc-bind", "CODE_DIR=/tmp/gc-code")["services"]["desktop"]["volumes"]
code = next(m for m in mounts if m["target"] == "/workspace/code")
assert code["type"] == "bind" and code["source"] == "/tmp/gc-code", code
print("PASS explicit code directory")
