import subprocess
import sys
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def main() -> None:
    api = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", "8000"],
        cwd=ROOT,
    )
    time.sleep(2)
    ui = subprocess.Popen(
        [sys.executable, "-m", "streamlit", "run", "frontend/app.py", "--server.headless", "true",
         "--server.port", "8501"],
        cwd=ROOT,
    )
    print("SupportIQ API: http://127.0.0.1:8000")
    print("SupportIQ UI:  http://127.0.0.1:8501")
    print("Press Ctrl+C to stop.")
    try:
        api.wait()
        ui.wait()
    except KeyboardInterrupt:
        api.terminate()
        ui.terminate()
        api.wait()
        ui.wait()


if __name__ == "__main__":
    main()
