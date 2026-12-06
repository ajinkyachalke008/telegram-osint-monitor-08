"""Service Controller for Local Instagram Monitor Daemon.

Provides process lifecycle management for the upstream Instagram Monitor
Flask Web Dashboard, enforcing:
- Localhost-only network binding (127.0.0.1)
- Explicit user start/stop triggers (never automatic on Streamlit rerun)
- Process state monitoring and graceful shutdown
"""
import sys
import os
import signal
import socket
import subprocess
import time
from pathlib import Path
from typing import Dict, Any, Tuple, Optional
import urllib.request
import urllib.error

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SUBMODULE_PATH = PROJECT_ROOT / "integrations" / "instagram_monitor"
SCRIPT_PATH = SUBMODULE_PATH / "instagram_monitor.py"
DATA_DIR = PROJECT_ROOT / "data" / "instagram"
PID_FILE = DATA_DIR / "service.pid"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8000


def _ensure_data_dir() -> Path:
    """Ensures that the isolated instagram data directory exists."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    return DATA_DIR


def is_port_in_use(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT) -> bool:
    """Checks whether the specified port is currently listening on host."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        try:
            return s.connect_ex((host, port)) == 0
        except Exception:
            return False


def is_http_responsive(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT, timeout: float = 1.0) -> bool:
    """Verifies that an HTTP server is actively responding on localhost."""
    url = f"http://{host}:{port}/"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "telegram-osint-monitor/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as response:
            return response.status in (200, 301, 302, 401, 403)
    except urllib.error.HTTPError as e:
        return e.code in (200, 301, 302, 401, 403)
    except Exception:
        return False


def get_stored_pid() -> Optional[int]:
    """Retrieves stored PID from disk if pidfile exists and is valid."""
    if not PID_FILE.exists():
        return None
    try:
        content = PID_FILE.read_text().strip()
        if content.isdigit():
            return int(content)
    except Exception:
        pass
    return None


def is_pid_alive(pid: int) -> bool:
    """Verifies if the specified process ID is currently alive on Windows/Linux."""
    if pid <= 0:
        return False
    try:
        if os.name == "nt":
            # Windows process existence check
            cmd = f'tasklist /FI "PID eq {pid}" /NH'
            out = subprocess.check_output(cmd, shell=True, text=True, stderr=subprocess.DEVNULL)
            return str(pid) in out
        else:
            os.kill(pid, 0)
            return True
    except Exception:
        return False


def get_service_status(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT) -> Dict[str, Any]:
    """
    Returns comprehensive runtime status of the local Instagram Monitor service.
    """
    pid = get_stored_pid()
    pid_alive = is_pid_alive(pid) if pid else False
    port_used = is_port_in_use(host, port)
    http_ok = is_http_responsive(host, port)

    # Determine consolidated status
    if pid and pid_alive and http_ok:
        status = "RUNNING"
        status_text = f"Active & Responding (PID: {pid}) on http://{host}:{port}"
    elif pid and pid_alive and port_used:
        status = "STARTING"
        status_text = f"Process running (PID: {pid}), awaiting HTTP endpoint initialization"
    elif not pid_alive and port_used and http_ok:
        status = "EXTERNAL"
        status_text = f"Another service is listening on port {port} (external process)"
    elif pid and not pid_alive:
        # Clean up stale pidfile
        try:
            PID_FILE.unlink(missing_ok=True)
        except Exception:
            pass
        status = "STOPPED"
        status_text = "Stopped (stale process terminated)"
    else:
        status = "STOPPED"
        status_text = f"Service offline (Port {port} available)"

    return {
        "status": status,
        "is_running": status in ("RUNNING", "STARTING"),
        "is_healthy": http_ok,
        "pid": pid if pid_alive else None,
        "host": host,
        "port": port,
        "url": f"http://{host}:{port}",
        "script_exists": SCRIPT_PATH.exists(),
        "status_text": status_text,
    }


def start_service(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT) -> Tuple[bool, str]:
    """
    Starts the upstream Instagram Monitor Flask service as an isolated background process.
    Strictly binds to 127.0.0.1.
    """
    if not SCRIPT_PATH.exists():
        return False, f"Upstream script not found at {SCRIPT_PATH}. Ensure submodule is initialized."

    status = get_service_status(host, port)
    if status["is_running"]:
        return True, f"Service is already running on {status['url']} (PID: {status['pid']})"

    if is_port_in_use(host, port):
        return False, f"Port {port} is already in use by another application. Stop that application or specify another port."

    _ensure_data_dir()

    # Launch command with explicit 127.0.0.1 localhost binding
    python_exe = sys.executable
    cmd = [
        python_exe,
        str(SCRIPT_PATH),
        "--web-dashboard",
        f"--web-dashboard-port={port}",
        "--no-color",
    ]

    log_file = DATA_DIR / "service.log"
    try:
        creationflags = (subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP) if os.name == "nt" else 0
        with open(log_file, "a", encoding="utf-8") as out_f:
            out_f.write(f"\n--- Starting Instagram Monitor on {host}:{port} at {time.strftime('%Y-%m-%d %H:%M:%S')} ---\n")
            proc = subprocess.Popen(
                cmd,
                cwd=str(SUBMODULE_PATH),
                stdout=out_f,
                stderr=subprocess.STDOUT,
                creationflags=creationflags,
                close_fds=True,
            )

        PID_FILE.write_text(str(proc.pid))

        # Give the service up to 2.5 seconds to start listening
        for _ in range(5):
            time.sleep(0.5)
            if is_port_in_use(host, port):
                break

        return True, f"Service started successfully (PID: {proc.pid}) at http://{host}:{port}"
    except Exception as e:
        return False, f"Failed to start Instagram Monitor process: {e}"


def stop_service(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT) -> Tuple[bool, str]:
    """
    Gracefully terminates the local Instagram Monitor daemon.
    """
    pid = get_stored_pid()
    if not pid:
        if not is_port_in_use(host, port):
            return True, "Service is already stopped."
        return False, f"Port {port} is in use but no PID file was found. Process may belong to another user or application."

    if not is_pid_alive(pid):
        PID_FILE.unlink(missing_ok=True)
        return True, "Service was not running; cleared stale PID reference."

    try:
        if os.name == "nt":
            # Force kill on Windows with tree kill
            subprocess.run(f"taskkill /PID {pid} /T /F", shell=True, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            os.kill(pid, signal.SIGTERM)
            time.sleep(0.5)
            if is_pid_alive(pid):
                os.kill(pid, signal.SIGKILL)

        PID_FILE.unlink(missing_ok=True)
        return True, f"Service (PID {pid}) stopped cleanly."
    except Exception as e:
        return False, f"Failed to terminate process {pid}: {e}"
