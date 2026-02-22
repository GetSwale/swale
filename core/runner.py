#!/usr/bin/env python3
"""
oc_run.py

Runs a single opencode CLI command in a Docker container.
Translates absolute host paths to /workspace-relative paths so the container
can find files correctly.

Modes:
  python3 oc_run.py run --agent qa-planner "..."  # standalone or attach
  python3 oc_run.py __serve__                      # start persistent server
  python3 oc_run.py __stop__                       # stop persistent server
  python3 oc_run.py __shell__ [args...]            # debug shell
"""

import os
import subprocess
import sys
import time
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
_env_root = os.environ.get("QA_PROJECT_ROOT")
PROJECT_ROOT = Path(_env_root).resolve() if _env_root else (SCRIPT_DIR / "../../../..").resolve()

CONTAINER_HOME = "/home/opencode"
CONTAINER_NAME = "opencode-server"
SERVER_PORT = os.environ.get("OPENCODE_SERVER_PORT", "4096")
SERVER_URL = f"http://localhost:{SERVER_PORT}"
IMAGE = "ghcr.io/anomalyco/opencode"


def translate_args(args: list[str]) -> list[str]:
    """Replace PROJECT_ROOT with /workspace in all arguments."""
    root = str(PROJECT_ROOT)
    return [a.replace(root, "/workspace") for a in args]


def common_flags() -> list[str]:
    home = os.environ.get("HOME", str(Path.home()))
    uid_gid = f"{os.getuid()}:{os.getgid()}"
    return [
        "--init",
        "--network", "host",
        "--user", uid_gid,
        "--env", f"HOME={CONTAINER_HOME}",
        "--env", "OPENCODE_EXPERIMENTAL_LSP_TOOL=true",
        "-w", "/workspace",
        "-v", f"{PROJECT_ROOT}:/workspace:rw",
        "-v", f"{home}/.local/share/opencode:{CONTAINER_HOME}/.local/share/opencode:rw",
        "-v", f"{home}/.cache/opencode:{CONTAINER_HOME}/.cache/opencode:rw",
        "-v", f"{home}/.config/opencode:{CONTAINER_HOME}/.config/opencode:rw",
        "-v", f"{home}/.local/state/opencode:{CONTAINER_HOME}/.local/state/opencode:rw",
    ]


def server_is_running() -> bool:
    result = subprocess.run(
        ["docker", "ps", "--format", "{{.Names}}"],
        capture_output=True, text=True,
    )
    return CONTAINER_NAME in result.stdout.splitlines()


def cmd_serve() -> None:
    subprocess.run(["docker", "stop", CONTAINER_NAME],
                   capture_output=True)
    subprocess.run(
        ["docker", "run", "-d", "--rm",
         "--name", CONTAINER_NAME,
         *common_flags(),
         "--entrypoint", "/usr/local/bin/opencode",
         IMAGE,
         "serve", "--port", SERVER_PORT, "--hostname", "0.0.0.0"],
        check=True,
    )
    print(f"opencode server started at {SERVER_URL}")
    for _ in range(10):
        result = subprocess.run(
            ["curl", "-sf", SERVER_URL],
            capture_output=True,
        )
        if result.returncode == 0:
            print("Server is ready")
            break
        time.sleep(1)


def cmd_stop() -> None:
    result = subprocess.run(
        ["docker", "stop", CONTAINER_NAME],
        capture_output=True,
    )
    if result.returncode == 0:
        print("opencode server stopped")
    else:
        print("No server running")


def cmd_shell(extra_args: list[str]) -> None:
    subprocess.run(
        ["docker", "run", "--rm", "-it",
         *common_flags(),
         "--entrypoint", "/bin/sh",
         IMAGE,
         *extra_args],
    )


def cmd_run(args: list[str]) -> int:
    translated = translate_args(args)
    is_tty = sys.stdin.isatty()

    if server_is_running():
        exec_cmd = ["docker", "exec"]
        if is_tty:
            exec_cmd += ["-it"]
        exec_cmd += [CONTAINER_NAME, "opencode", *translated, "--dir", "/workspace"]
        result = subprocess.run(exec_cmd)
    else:
        result = subprocess.run(
            ["docker", "run", "--rm",
             *common_flags(),
             "--entrypoint", "/usr/local/bin/opencode",
             IMAGE,
             *translated],
        )
    return result.returncode


def main() -> None:
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        sys.exit(1)

    mode = args[0]

    if mode == "__serve__":
        cmd_serve()
    elif mode == "__stop__":
        cmd_stop()
    elif mode == "__shell__":
        cmd_shell(args[1:])
    else:
        sys.exit(cmd_run(args))


if __name__ == "__main__":
    main()
