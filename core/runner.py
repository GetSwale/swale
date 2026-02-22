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

from dataclasses import dataclass, field
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Optional


@dataclass
class CommandRunner:
    """
    Abstraction for executing shell commands and interacting with the opencode agent.
    """
    project_root: Path
    oc_run_path: Path

    def run(self, cmd: list[str], **kwargs: Any) -> int:
        """Run a command relative to project root, return exit code."""
        # Ensure cwd is set if not provided
        if 'cwd' not in kwargs:
            kwargs['cwd'] = self.project_root

        result = subprocess.run(cmd, **kwargs)
        return result.returncode

    def run_captured(self, cmd: list[str], log_file: Optional[Path] = None, **kwargs: Any) -> subprocess.CompletedProcess[str]:
        """Run a command relative to project root and return the completed process with output."""
        if 'cwd' not in kwargs:
            kwargs['cwd'] = self.project_root

        if log_file:
            with open(log_file, "a", encoding="utf-8") as fh:
                with subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    cwd=kwargs['cwd'],
                ) as proc:
                    output = []
                    if proc.stdout:
                        for line in proc.stdout:
                            print(line, end="")
                            fh.write(line)
                            output.append(line)
                    proc.wait()
                    return subprocess.CompletedProcess(cmd, proc.returncode, "".join(output), "")

        kwargs.setdefault('capture_output', True)
        kwargs.setdefault('text', True)
        return subprocess.run(cmd, **kwargs)

    def run_oc(self, agent: str, prompt: str) -> int:
        """Run an opencode agent with a prompt."""
        return self.run(['bash', str(self.oc_run_path), 'run', '--agent', agent, prompt])

    def run_ddev(self, cmd: list[str], log_file: Optional[Path] = None) -> int:
        """Run a ddev command, optionally teeing output to a log file."""
        if not log_file:
            return self.run(["ddev"] + cmd)

        with open(log_file, "w", encoding="utf-8") as fh:
            with subprocess.Popen(
                ["ddev"] + cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                cwd=self.project_root,
            ) as proc:
                if proc.stdout:
                    for line in proc.stdout:
                        print(line, end="")
                        fh.write(line)
                proc.wait()
                return proc.returncode


def translate_args(args: list[str], project_root: Path) -> list[str]:
    """Replace project_root with /workspace in all arguments."""
    root = str(project_root)
    return [a.replace(root, "/workspace") for a in args]


def common_flags(project_root: Path) -> list[str]:
    home = os.environ.get("HOME", str(Path.home()))
    uid_gid = f"{os.getuid()}:{os.getgid()}"
    return [
        "--init",
        "--network", "host",
        "--user", uid_gid,
        "--env", f"HOME={CONTAINER_HOME}",
        "--env", "OPENCODE_EXPERIMENTAL_LSP_TOOL=true",
        "-w", "/workspace",
        "-v", f"{project_root}:/workspace:rw",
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


def cmd_serve(project_root: Path) -> None:
    subprocess.run(["docker", "stop", CONTAINER_NAME],
                   capture_output=True)
    subprocess.run(
        ["docker", "run", "-d", "--rm",
         "--name", CONTAINER_NAME,
         *common_flags(project_root),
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


def cmd_shell(extra_args: list[str], project_root: Path) -> None:
    subprocess.run(
        ["docker", "run", "--rm", "-it",
         *common_flags(project_root),
         "--entrypoint", "/bin/sh",
         IMAGE,
         *extra_args],
    )


def cmd_run(args: list[str], project_root: Path) -> int:
    translated = translate_args(args, project_root)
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
             *common_flags(project_root),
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
        cmd_serve(PROJECT_ROOT)
    elif mode == "__stop__":
        cmd_stop()
    elif mode == "__shell__":
        cmd_shell(args[1:], PROJECT_ROOT)
    else:
        sys.exit(cmd_run(args, PROJECT_ROOT))


if __name__ == "__main__":
    main()
