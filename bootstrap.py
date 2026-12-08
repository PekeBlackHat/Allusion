"""One-time environment setup and local launch. Uses only Python's standard library."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import venv
import webbrowser

ROOT = Path(__file__).resolve().parent


def prepare():
    if sys.version_info < (3, 11, 5):
        raise RuntimeError("Python 3.11.5 or newer is required for patched dependencies; Python 3.12 is recommended.")
    environment = ROOT / ".venv"
    python = environment / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if python.exists():
        compatible = subprocess.run([str(python), '-c', 'import sys; sys.exit(sys.version_info < (3,11,5))'], capture_output=True).returncode == 0
        if not compatible:
            # Preserve the old environment; never move a linked external path.
            if environment.resolve().parent != ROOT.resolve() or environment.is_symlink():
                raise RuntimeError('The existing environment points outside this installation. Use a fresh extracted Allusion folder with Python 3.12.')
            backup = ROOT / ('.venv-python-backup-' + str(time.time_ns()))
            if backup.resolve().parent != ROOT.resolve():raise RuntimeError('Invalid environment backup path.')
            environment.rename(backup)
            print('Preserved the older Python environment as ' + backup.name + '. Preparing its replacement; your research and model cache stay in place.', flush=True)
    if not python.exists():
        print("Creating Allusion's private Python environment...", flush=True)
        venv.EnvBuilder(with_pip=True).create(environment)
    requirements = ROOT / "requirements-core.txt"
    fingerprint = hashlib.sha256(requirements.read_bytes()).hexdigest()
    marker = environment / ".allusion-requirements"
    installing = not marker.exists() or marker.read_text().strip() != fingerprint
    if installing:
        print("Installing research dependencies. This can take a few minutes...", flush=True)
        subprocess.run([str(python), "-m", "pip", "install", "-r", str(requirements)], check=True, cwd=ROOT)
    probe=[str(python), '-c', 'import allusion, fastembed, onnxruntime, tokenizers']
    try:
        subprocess.run(probe, check=True, cwd=ROOT)
    except subprocess.CalledProcessError:
        if installing:raise RuntimeError('Dependencies installed, but the application could not import them. Read the preceding error; research files were not changed.')
        print('Repairing an incomplete dependency installation...', flush=True)
        subprocess.run([str(python), '-m', 'pip', 'install', '--force-reinstall', '-r', str(requirements)],check=True,cwd=ROOT)
        subprocess.run(probe,check=True,cwd=ROOT)
    marker.write_text(fingerprint, encoding="ascii")
    return python


def health(port):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=1) as response:
            data = json.loads(response.read(65536))
            return data if isinstance(data, dict) else None
    except (OSError, ValueError, urllib.error.URLError):
        return None


def port_available(port):
    """Check without displacing another local app (including on Windows)."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        if os.name == "nt":
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            probe.bind(("127.0.0.1", port))
            return True
        except OSError:
            return False


def choose_port(preferred, attempts=20):
    if not 1 <= preferred <= 65535:
        raise ValueError("Choose a port between 1 and 65535.")
    for port in range(preferred, min(preferred + attempts, 65536)):
        status = health(port)
        if status and status.get('app') == 'allusion' and not status.get('workspace'):
            raise RuntimeError('An older Allusion server is already running. Close its launcher window, then launch again so the updated copy can open safely.')
        # Another extracted copy can have different private research. Reuse only
        # the same installation and data root, never any app with the same name.
        from app_paths import workspace_id
        if status and status.get("app") == "allusion" and status.get('workspace') == workspace_id():
            return port, True
        if port_available(port):
            return port, False
    raise RuntimeError(f"No available local port near {preferred}. Try Start Allusion with --port 8800.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--setup-only", action="store_true")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    python = prepare()
    if args.setup_only:
        print("Allusion is ready. Double-click Start Allusion to launch.")
        return
    port, already_running = choose_port(args.port)
    url = f"http://127.0.0.1:{port}"
    if port != args.port:
        print(f"Port {args.port} belongs to another app. Using {url} instead.", flush=True)
    if already_running:
        print("Allusion is already running at " + url)
        if not args.no_browser:
            webbrowser.open(url)
        return
    print("Starting Allusion. Close this window or press Ctrl+C to stop the local server.", flush=True)
    # This is the user's launcher console; the server stays attached to it and
    # is not installed as a hidden service or a startup task.
    process = subprocess.Popen([str(python), str(ROOT / "server.py"), "--port", str(port)], cwd=ROOT)
    try:
        for _ in range(60):
            if process.poll() is not None:
                raise RuntimeError("Server stopped during startup. Check whether the port is already in use.")
            status = health(port)
            if status and status.get("app") == "allusion":
                print("Open Allusion at " + url, flush=True)
                if not args.no_browser:
                    webbrowser.open(url)
                break
            time.sleep(.25)
        else:
            raise RuntimeError("Server did not start within 15 seconds.")
        process.wait()
    except KeyboardInterrupt:
        pass
    finally:
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=10)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
        print("Allusion setup: " + str(error), file=sys.stderr)
        sys.exit(1)
