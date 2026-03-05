#!/usr/bin/env python3
"""
runner.py

Runs a single opencode CLI command in a Docker container.
Translates absolute host paths to /workspace-relative paths so the container
can find files correctly.

Modes:
  python3 -m opencode_pipelines.core.runner run --agent my-agent "..."  # standalone or attach
  python3 -m opencode_pipelines.core.runner __serve__                      # start persistent server
  python3 -m opencode_pipelines.core.runner __stop__                       # stop persistent server
  python3 -m opencode_pipelines.core.runner __shell__ [args...]            # debug shell
"""

import contextlib
from dataclasses import dataclass
import os
from pathlib import Path
import re
import subprocess
import sys
import time

# Constants
CONTAINER_HOME = "/home/opencode"
CONTAINER_NAME = "opencode-server"
SERVER_PORT = os.environ.get("OPENCODE_SERVER_PORT", "4096")
SERVER_URL = f"http://localhost:{SERVER_PORT}"
IMAGE = "ghcr.io/anomalyco/opencode"

# Resolve PROJECT_ROOT:
# Since this file is in .opencode/pipelines/src/opencode_pipelines/core/runner.py
# The project root is 5 levels up.
SCRIPT_DIR = Path(__file__).resolve().parent
_env_root = os.environ.get("QA_PROJECT_ROOT")

if _env_root:
    PROJECT_ROOT = Path(_env_root).resolve()
else:
    # Check for ddev environment
    if Path("/workspace").exists() and (Path("/workspace") / "web").exists():
        PROJECT_ROOT = Path("/workspace")
    elif Path("/var/www/html").exists() and (Path("/var/www/html") / "web").exists():
        PROJECT_ROOT = Path("/var/www/html")
    else:
        PROJECT_ROOT = (SCRIPT_DIR / "../../../../..").resolve()

# We need the HOST project root for volume mounts if we are inside DDEV
HOST_PROJECT_ROOT = os.environ.get("HOST_PROJECT_ROOT")
if not HOST_PROJECT_ROOT and os.environ.get("IS_DDEV_PROJECT") == "true":
    # Try to extract it from .ddev/.ddev-docker-compose-full.yaml if available
    try:
        yaml_path = PROJECT_ROOT / ".ddev/.ddev-docker-compose-full.yaml"
        if yaml_path.exists():
            content = yaml_path.read_text(encoding="utf-8")
            m = re.search(r"com\.ddev\.approot:\s*(.+)$", content, re.MULTILINE)
            if m:
                HOST_PROJECT_ROOT = m.group(1).strip()
    except Exception:
        pass

if not HOST_PROJECT_ROOT:
    HOST_PROJECT_ROOT = str(PROJECT_ROOT)

# Centralized Data Root for Pipeline
# DEPRECATED: DATA_ROOT should be accessed via PipelineContext
# This is a fallback and should be removed.
DATA_ROOT = PROJECT_ROOT / ".opencode/data"


@dataclass
class CommandRunner:
    """
    Abstraction for executing shell commands and interacting with the opencode agent.
    """

    project_root: Path
    oc_run_path: Path

    def run(
        self,
        cmd: list[str],
        log_file: Path | None = None,
        cwd: Path | str | None = None,
        env: dict[str, str] | None = None,
        capture_output: bool = False,
        text: bool = False,
        timeout: int | None = None,
    ) -> int:
        """Run a command relative to project root, return exit code."""
        if log_file is not None:
            return self.run_captured(
                cmd,
                log_file=log_file,
                cwd=cwd,
                env=env,
                capture_output=capture_output,
                text=text,
                timeout=timeout,
            )[0]

        # Ensure cwd is set to project root if not provided
        effective_cwd = cwd if cwd is not None else self.project_root

        # Build environment with PYTHONPATH
        build_env: dict[str, str] = {}
        if env is not None:
            build_env.update(env)
        else:
            build_env = os.environ.copy()

        python_path = str(self.project_root / ".opencode/pipelines/src")
        current_pythonpath = build_env.get("PYTHONPATH", "")
        if current_pythonpath:
            build_env["PYTHONPATH"] = f"{python_path}:{current_pythonpath}"
        else:
            build_env["PYTHONPATH"] = python_path

        result = subprocess.run(
            cmd,
            cwd=effective_cwd,
            env=build_env,
            capture_output=capture_output,
            text=text,
            timeout=timeout,
        )
        return result.returncode

    def run_captured(
        self,
        cmd: list[str],
        log_file: Path | None = None,
        cwd: Path | str | None = None,
        env: dict[str, str] | None = None,
        capture_output: bool = False,
        text: bool = False,
        timeout: int | None = None,
    ) -> tuple[int, str]:
        """Run a command relative to project root and return (exit_code, stdout)."""
        # Ensure cwd is set to project root if not provided
        effective_cwd = cwd if cwd is not None else self.project_root

        # Build environment with PYTHONPATH
        build_env: dict[str, str] = {}
        if env is not None:
            build_env.update(env)
        else:
            build_env = os.environ.copy()

        python_path = str(self.project_root / ".opencode/pipelines/src")
        current_pythonpath = build_env.get("PYTHONPATH", "")
        if current_pythonpath:
            build_env["PYTHONPATH"] = f"{python_path}:{current_pythonpath}"
        else:
            build_env["PYTHONPATH"] = python_path

        if log_file is not None:
            with open(log_file, "a", encoding="utf-8") as fh:
                with subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    cwd=effective_cwd,
                    env=build_env,
                ) as proc:
                    output = []
                    if proc.stdout is not None:
                        for line in proc.stdout:
                            # Aggressively remove \r to prevent horizontal offsets/stair-stepping
                            clean_line = line.replace("\r\n", "\n").replace("\r", "")
                            sys.stdout.write(clean_line)
                            sys.stdout.flush()
                            fh.write(clean_line)
                            output.append(clean_line)
                    proc.wait()
                    return (proc.returncode, "".join(output))

        result = subprocess.run(
            cmd,
            cwd=effective_cwd,
            env=build_env,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return (result.returncode, result.stdout or "")

    def run_oc(
        self,
        agent: str,
        prompt: str,
        pipeline_name: str | None = None,
        cwd: Path | str | None = None,
        env: dict[str, str] | None = None,
        capture_output: bool = False,
        text: bool = False,
        timeout: int | None = None,
    ) -> int:
        """Run an opencode agent with a prompt."""
        # We call the runner module itself to ensure consistency
        cmd = [
            sys.executable,
            "-m",
            "opencode_pipelines.core.runner",
            "run",
            "--agent",
            agent,
        ]
        if pipeline_name:
            cmd.extend(["--pipeline", pipeline_name])
        cmd.append(prompt)
        return self.run(
            cmd,
            cwd=cwd,
            env=env,
            capture_output=capture_output,
            text=text,
            timeout=timeout,
        )

    def run_ddev(
        self,
        cmd: list[str],
        log_file: Path | None = None,
        cwd: Path | str | None = None,
        env: dict[str, str] | None = None,
        capture_output: bool = False,
        text: bool = False,
        timeout: int | None = None,
    ) -> tuple[int, str]:
        """Run a ddev command, optionally teeing output to a log file."""
        # If we are already inside ddev, just run the command
        if os.environ.get("IS_DDEV_PROJECT") == "true" or (
            Path("/var/www/html").exists() and (Path("/var/www/html") / "web").exists()
        ):
            effective_cwd = cwd if cwd is not None else self.project_root

            # Build environment with PYTHONPATH
            build_env: dict[str, str] = {}
            if env is not None:
                build_env.update(env)
            else:
                build_env = os.environ.copy()

            python_path = str(self.project_root / ".opencode/pipelines/src")
            current_pythonpath = build_env.get("PYTHONPATH", "")
            if current_pythonpath:
                build_env["PYTHONPATH"] = f"{python_path}:{current_pythonpath}"
            else:
                build_env["PYTHONPATH"] = python_path

            # If the command starts with 'exec', we skip 'exec' because we are already in the container
            actual_cmd = cmd
            if actual_cmd and actual_cmd[0] == "exec":
                actual_cmd = actual_cmd[1:]

            return self.run_captured(
                actual_cmd,
                log_file=log_file,
                cwd=effective_cwd,
                env=build_env,
                capture_output=capture_output,
                text=text,
                timeout=timeout,
            )

        # Otherwise, run via ddev exec from host
        python_path = "/var/www/html/.opencode/pipelines/src"
        ddev_cmd = ["ddev", "exec", f"PYTHONPATH={python_path}", *cmd]

        return self.run_captured(
            ddev_cmd,
            log_file=log_file,
            cwd=cwd,
            env=env,
            capture_output=capture_output,
            text=text,
            timeout=timeout,
        )


def translate_args(args: list[str], project_root: Path) -> list[str]:
    """Replace project_root with /workspace in all arguments."""
    root = str(project_root)
    # Filter out --agent and its value if we are going to pass them explicitly
    # But for now, just translate paths.
    return [a.replace(root, "/workspace") for a in args]


def get_agent_model(agent_name: str, project_root: Path) -> str | None:
    """
    Find the agent file and extract the model from frontmatter.
    """
    # Search in opencode_pipelines/*/agents/
    src_root = project_root / ".opencode/pipelines/src/opencode_pipelines"
    agent_files = list(src_root.glob(f"*/agents/{agent_name}.md"))

    if not agent_files:
        # Fallback to legacy path just in case
        legacy_file = project_root / f".opencode/agents/{agent_name}.md"
        if legacy_file.exists():
            agent_files = [legacy_file]

    if not agent_files:
        return None

    agent_file = agent_files[0]

    try:
        content = agent_file.read_text(encoding="utf-8")
        # Simple regex for model in frontmatter
        m = re.search(r"^model:\s*(.+)$", content, re.MULTILINE)
        if m:
            return m.group(1).strip()
    except Exception:
        pass
    return None


def common_flags(project_root: Path, pipeline_name: str | None = None) -> list[str]:
    # If we are inside DDEV, we need to find the HOST home directory.
    # We can try to infer it from PROJECT_ROOT if it contains '/home/'
    # but that's brittle. Better to check if we are in DDEV and use a specific env var
    # if provided, or fallback to Path.home().

    is_ddev = os.environ.get("IS_DDEV_PROJECT") == "true"

    if is_ddev:
        # In DDEV, HOME is usually /home/weiner (the user inside the container)
        # But we need the HOST home to mount .config/opencode etc.
        # DDEV doesn't easily provide the host's HOME path inside the container.
        # However, we know that /var/www/html (inside) is project_root (host)
        # We can try to use Path.home() and hope it's consistent, or allow override.
        home = os.environ.get("HOST_HOME") or str(Path.home())
    else:
        home = os.environ.get("HOME", str(Path.home()))

    # Inside DDEV, PROJECT_ROOT is usually /var/www/html (inside).
    # But for docker volume mounts, we need the path as seen by the docker daemon (host path).
    host_root = Path(str(HOST_PROJECT_ROOT))

    # If no pipeline specified, we can't mount its specific agents
    agent_volume = []
    if pipeline_name:
        agent_volume = [
            "-v",
            f"{host_root}/.opencode/pipelines/src/opencode_pipelines/{pipeline_name}/agents:{CONTAINER_HOME}/.config/opencode/agents:rw",
        ]

    uid_gid = f"{os.getuid()}:{os.getgid()}"
    return [
        "--init",
        "--network",
        "host",
        "--user",
        uid_gid,
        "--env",
        f"HOME={CONTAINER_HOME}",
        "--env",
        "OPENCODE_EXPERIMENTAL_LSP_TOOL=true",
        "-w",
        "/workspace",
        "-v",
        f"{host_root}:/workspace:rw",
        "-v",
        f"{home}/.local/share/opencode:{CONTAINER_HOME}/.local/share/opencode:rw",
        "-v",
        f"{home}/.cache/opencode:{CONTAINER_HOME}/.cache/opencode:rw",
        *agent_volume,
        "-v",
        f"{home}/.config/opencode:{CONTAINER_HOME}/.config/opencode:rw",
        "-v",
        f"{home}/.local/state/opencode:{CONTAINER_HOME}/.local/state/opencode:rw",
    ]


def server_is_running() -> bool:
    result = subprocess.run(
        ["docker", "ps", "--format", "{{.Names}}"],
        capture_output=True,
        text=True,
    )
    return CONTAINER_NAME in result.stdout.splitlines()


def setup_agents(project_root: Path) -> None:
    """
    Copy agents from the project to the locations where opencode expects them.
    1. ~/.config/opencode/agents/ (for the container volume mount)
    2. .opencode/agents/ (as requested by user)
    """
    # Find all agents in opencode_pipelines/*/agents/*.md
    src_root = project_root / ".opencode/pipelines/src/opencode_pipelines"
    agent_files = list(src_root.glob("*/agents/*.md"))

    if not agent_files:
        return

    # 1. Populate host config for container mount
    home = os.environ.get("HOST_HOME") or str(Path.home())
    host_agents_config = Path(home) / ".config/opencode/agents"
    host_agents_config.mkdir(parents=True, exist_ok=True)

    # 2. Populate legacy path requested by user
    legacy_agents_dir = project_root / ".opencode/agents"
    legacy_agents_dir.mkdir(parents=True, exist_ok=True)

    for agent_file in agent_files:
        content = agent_file.read_text(encoding="utf-8")

        # Write to host config
        with contextlib.suppress(Exception):
            (host_agents_config / agent_file.name).write_text(content, encoding="utf-8")

        # Write to legacy path
        with contextlib.suppress(Exception):
            (legacy_agents_dir / agent_file.name).write_text(content, encoding="utf-8")


def cmd_serve(project_root: Path, pipeline_name: str | None = None) -> None:
    # Ensure agents are installed before starting server
    setup_agents(project_root)

    subprocess.run(["docker", "stop", CONTAINER_NAME], capture_output=True)
    subprocess.run(
        [
            "docker",
            "run",
            "-d",
            "--rm",
            "--name",
            CONTAINER_NAME,
            *common_flags(project_root, pipeline_name),
            "--entrypoint",
            "/usr/local/bin/opencode",
            IMAGE,
            "serve",
            "--port",
            SERVER_PORT,
            "--hostname",
            "0.0.0.0",
        ],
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


def cmd_shell(
    extra_args: list[str], project_root: Path, pipeline_name: str | None = None
) -> None:
    subprocess.run(
        [
            "docker",
            "run",
            "--rm",
            "-it",
            *common_flags(project_root, pipeline_name),
            "--entrypoint",
            "/bin/sh",
            IMAGE,
            *extra_args,
        ],
    )


def cmd_run(args: list[str], project_root: Path) -> int:
    translated = translate_args(args, project_root)
    # Respect OPENCODE_NO_TTY environment variable to allow disabling TTY for pipelines
    is_tty = sys.stdin.isatty() and os.environ.get("OPENCODE_NO_TTY") != "true"

    # If the user is passing --dir, don't override it.
    has_dir = "--dir" in translated

    # Ensure agents are "installed" as real files in the container's config dir
    # to avoid broken symlinks inside the container.
    setup_agents(project_root)

    # Extract agent name to try and find its model
    agent_name = None
    if "--agent" in args:
        idx = args.index("--agent")
        if idx + 1 < len(args):
            agent_name = args[idx + 1]

    # Extract pipeline name if provided
    pipeline_name = None
    if "--pipeline" in translated:
        idx = translated.index("--pipeline")
        pipeline_name = translated[idx + 1]
        # Remove --pipeline from translated as it's for this runner, not opencode
        translated.pop(idx)
        translated.pop(idx)

    model = None
    if agent_name:
        model = get_agent_model(agent_name, project_root)

    # If we found a model and --model is NOT already passed, add it to translated
    if model and "--model" not in translated and "-m" not in translated:
        translated += ["--model", model]

    if server_is_running():
        exec_cmd = ["docker", "exec"]
        if is_tty:
            exec_cmd += ["-it"]
        exec_cmd += [CONTAINER_NAME, "opencode", *translated]
        if not has_dir:
            exec_cmd += ["--dir", "/workspace"]
        result = subprocess.run(exec_cmd)
    else:
        run_cmd = ["docker", "run", "--rm"]
        if is_tty:
            run_cmd += ["-it"]
        run_cmd += [
            *common_flags(project_root, pipeline_name),
            "--entrypoint",
            "/usr/local/bin/opencode",
            IMAGE,
            *translated,
        ]
        if not has_dir:
            run_cmd += ["--dir", "/workspace"]
        result = subprocess.run(run_cmd)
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
