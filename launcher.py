"""
Retirement Planner Launcher

This script launches the Streamlit app and opens it in the default browser.
It's designed to be packaged with PyInstaller for standalone distribution.
"""

import sys
import os
import subprocess
import webbrowser
import time
import socket
import threading
from pathlib import Path


def find_free_port(start_port=8501, max_attempts=100):
    """Find an available port starting from start_port."""
    for port in range(start_port, start_port + max_attempts):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind(('localhost', port))
                return port
        except OSError:
            continue
    return start_port  # Fallback


def get_app_path():
    """Get the path to app.py, handling both development and frozen (PyInstaller) modes."""
    if getattr(sys, 'frozen', False):
        # Running as compiled exe
        base_path = sys._MEIPASS
    else:
        # Running as script
        base_path = os.path.dirname(os.path.abspath(__file__))

    return os.path.join(base_path, 'app.py')


def open_browser_delayed(url, delay=3):
    """Open browser after a delay to allow server to start."""
    time.sleep(delay)
    webbrowser.open(url)


def main():
    """Main entry point for the launcher."""
    print("=" * 50)
    print("   Retirement Planner")
    print("   Starting application...")
    print("=" * 50)
    print()

    # Find the app
    app_path = get_app_path()

    if not os.path.exists(app_path):
        print(f"ERROR: Could not find app.py at {app_path}")
        input("Press Enter to exit...")
        sys.exit(1)

    # Find an available port
    port = find_free_port()
    url = f"http://localhost:{port}"

    print(f"Starting server on port {port}...")
    print(f"The app will open in your browser at: {url}")
    print()
    print("To stop the application, close this window or press Ctrl+C")
    print("-" * 50)

    # Start browser opener in background thread
    browser_thread = threading.Thread(target=open_browser_delayed, args=(url, 3))
    browser_thread.daemon = True
    browser_thread.start()

    # Get the directory containing app.py for proper imports
    app_dir = os.path.dirname(app_path)

    # Build streamlit command
    if getattr(sys, 'frozen', False):
        # When frozen, we need to use the bundled streamlit
        import streamlit.web.cli as stcli
        sys.argv = [
            "streamlit", "run", app_path,
            "--server.port", str(port),
            "--server.headless", "true",
            "--browser.gatherUsageStats", "false",
            "--server.fileWatcherType", "none"
        ]
        os.chdir(app_dir)
        sys.exit(stcli.main())
    else:
        # Development mode - use subprocess
        cmd = [
            sys.executable, "-m", "streamlit", "run", app_path,
            "--server.port", str(port),
            "--server.headless", "true",
            "--browser.gatherUsageStats", "false"
        ]

        try:
            process = subprocess.Popen(
                cmd,
                cwd=app_dir,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1
            )

            # Stream output
            for line in process.stdout:
                print(line, end='')

            process.wait()

        except KeyboardInterrupt:
            print("\nShutting down...")
            process.terminate()
            process.wait()


if __name__ == "__main__":
    main()
