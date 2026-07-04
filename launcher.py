# =============================================================
# DeepWatch-Pro — launcher.py
# Module 1: Embedded Live Camera — System Launcher
# =============================================================
import os
import sys
import time
import signal
import socket
import subprocess
import threading
import webbrowser

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PROJECT_ROOT)

import config

_streamlit_process = None
_shutdown_event = threading.Event()
_pipeline = None  # set once the DetectionPipeline is created in main()


def print_banner():
    try:
        print("\n")
        print("  ██████╗ ███████╗███████╗██████╗ ██╗    ██╗ █████╗ ████████╗ ██████╗██╗  ██╗")
        print("  ██╔══██╗██╔════╝██╔════╝██╔══██╗██║    ██║██╔══██╗╚══██╔══╝██╔════╝██║  ██║")
        print("  ██║  ██║█████╗  █████╗  ██████╔╝██║ █╗ ██║███████║   ██║   ██║     ███████║")
        print("  ██║  ██║██╔══╝  ██╔══╝  ██╔═══╝ ██║███╗██║██╔══██║   ██║   ██║     ██╔══██║")
        print("  ██████╔╝███████╗███████╗██║     ╚███╔███╔╝██║  ██║   ██║   ╚██████╗██║  ██║")
        print("  ╚═════╝ ╚══════╝╚══════╝╚═╝      ╚══╝╚══╝ ╚═╝  ╚═╝   ╚═╝    ╚═════╝╚═╝  ╚═╝")
        print()
        print("                              X")
        print("         AI-Based Intelligent Surveillance System")
        print("              M.Sc. Final Year Project — 2026")
        print()
    except UnicodeEncodeError:
        print("\n  DEEPWATCH X")
        print("  AI-Based Intelligent Surveillance System")
        print("  M.Sc. Final Year Project - 2026\n")


def _run_api_server():
    try:
        import uvicorn
        uvicorn.run(
            "api.main:app",
            host=config.API_HOST,
            port=config.API_PORT,
            log_level="warning",
        )
    except Exception as e:
        if not _shutdown_event.is_set():
            print(f"[Launcher] API server error: {e}")


def _run_video_server():
    try:
        import uvicorn
        uvicorn.run(
            "core.video_server:app",
            host=config.VIDEO_SERVER_HOST,
            port=config.VIDEO_SERVER_PORT,
            log_level="warning",
        )
    except Exception as e:
        if not _shutdown_event.is_set():
            print(f"[Launcher] Video server error: {e}")


def _start_streamlit_subprocess():
    global _streamlit_process
    dashboard_path = os.path.join(PROJECT_ROOT, "dashboard", "app.py")

    command = [
        sys.executable, "-m", "streamlit", "run", dashboard_path,
        f"--server.port={config.DASHBOARD_PORT}",
        "--server.headless=true",
        "--server.fileWatcherType=none",
        "--browser.gatherUsageStats=false",
        "--logger.level=error",
    ]

    creation_flags = 0
    if os.name == "nt":
        creation_flags = subprocess.CREATE_NEW_PROCESS_GROUP

    subprocess_env = os.environ.copy()
    subprocess_env["PYTHONIOENCODING"] = "utf-8"

    try:
        _streamlit_process = subprocess.Popen(
            command,
            cwd=PROJECT_ROOT,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=creation_flags,
            env=subprocess_env,
        )
    except Exception as e:
        print(f"[Launcher] Failed to start Streamlit dashboard: {e}")
        _streamlit_process = None

    return _streamlit_process


def _stop_streamlit_subprocess():
    global _streamlit_process
    if _streamlit_process is None:
        return
    if _streamlit_process.poll() is not None:
        _streamlit_process = None
        return
    try:
        if os.name == "nt":
            _streamlit_process.send_signal(signal.CTRL_BREAK_EVENT)
        else:
            _streamlit_process.terminate()
        _streamlit_process.wait(timeout=8)
    except subprocess.TimeoutExpired:
        try:
            _streamlit_process.kill()
            _streamlit_process.wait(timeout=5)
        except Exception as e:
            print(f"[Launcher] Failed to force-stop Streamlit dashboard: {e}")
    except Exception as e:
        print(f"[Launcher] Error stopping Streamlit dashboard: {e}")
    finally:
        _streamlit_process = None


def _wait_for_service(host, port, name, timeout=20):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if _shutdown_event.is_set():
            return False
        try:
            with socket.create_connection((host, port), timeout=1):
                return True
        except OSError:
            time.sleep(0.5)
    print(f"[Launcher] WARNING: {name} did not respond within {timeout}s.")
    return False


def _shutdown(*_args):
    if _shutdown_event.is_set():
        return
    _shutdown_event.set()
    print("\n[Launcher] Shutdown requested — stopping services...")
    # Tell the detection loop (core/pipeline.py) to stop. Without this, the
    # camera loop never learns that Ctrl+C was pressed, because installing a
    # custom SIGINT handler (below) replaces the default KeyboardInterrupt
    # behaviour that the loop would otherwise rely on.
    if _pipeline is not None:
        _pipeline.stop()
    _stop_streamlit_subprocess()


def main():
    global _pipeline

    print_banner()

    signal.signal(signal.SIGINT, _shutdown)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _shutdown)

    print(f"[Launcher] Starting FastAPI backend     -> http://{config.API_HOST}:{config.API_PORT}")
    threading.Thread(target=_run_api_server, daemon=True).start()

    print(f"[Launcher] Starting MJPEG video server  -> http://{config.VIDEO_SERVER_HOST}:{config.VIDEO_SERVER_PORT}")
    threading.Thread(target=_run_video_server, daemon=True).start()

    print(f"[Launcher] Starting Streamlit dashboard -> http://localhost:{config.DASHBOARD_PORT}")
    _start_streamlit_subprocess()

    print("[Launcher] Waiting for services to initialise ...")
    api_ok = _wait_for_service(config.API_HOST, config.API_PORT, "API Server")
    video_ok = _wait_for_service(config.VIDEO_SERVER_HOST, config.VIDEO_SERVER_PORT, "Video Server")
    dash_ok = _wait_for_service("127.0.0.1", config.DASHBOARD_PORT, "Dashboard")

    if _shutdown_event.is_set():
        _stop_streamlit_subprocess()
        return

    if api_ok:
        print("[Launcher] API Server        OK  running")
    if video_ok:
        print("[Launcher] Video Server       OK  running")
    if dash_ok:
        print("[Launcher] Dashboard          OK  running")

    if not (api_ok and video_ok and dash_ok):
        print("\n[Launcher] One or more services failed to start.")
        print(
            "[Launcher] Ensure ports "
            f"{config.API_PORT}, {config.VIDEO_SERVER_PORT} and {config.DASHBOARD_PORT} "
            "are free and the virtual environment is active."
        )
        _stop_streamlit_subprocess()
        return

    print("[Launcher] Opening browser ...")
    try:
        webbrowser.open(f"http://localhost:{config.DASHBOARD_PORT}")
        time.sleep(0.5)
        webbrowser.open(f"http://localhost:{config.API_PORT}/docs")
    except Exception:
        pass

    print()
    print("=" * 55)
    print("  DeepWatch X — All Systems Online")
    print("=" * 55)
    print(f"  Dashboard     -> http://localhost:{config.DASHBOARD_PORT}")
    print(f"  Live Stream   -> http://localhost:{config.VIDEO_SERVER_PORT}/stream")
    print(f"  API Docs      -> http://localhost:{config.API_PORT}/docs")
    print(f"  API Status    -> http://localhost:{config.API_PORT}/api/v1/status")
    print("=" * 55)
    print()
    print("  Press Ctrl+C to stop all services.")
    print()

    try:
        from core.pipeline import DetectionPipeline
        _pipeline = DetectionPipeline()
        _pipeline.start(session_notes="DeepWatch X Live Demo")
    except KeyboardInterrupt:
        pass
    except Exception as e:
        print(f"[Launcher] Pipeline error: {e}")
    finally:
        _shutdown()
        print("[Launcher] Pipeline stopped.")
        print("[Launcher] All services have been shut down.\n")


if __name__ == "__main__":
    main()