"""One-click installer for Album Studio.

Run via Install_AlbumStudio.bat (Windows) or `python install.py`. It needs nothing but Python
and an internet connection, and it does everything else by itself:

  1. creates a private virtual environment (.venv) and installs the Python packages
  2. detects your RAM / GPU and picks a lightweight setup that fits (override with flags)
  3. downloads llama.cpp (the engine that runs the vision-language model)
  4. downloads the Qwen3-VL vision-language model (2B or 4B, 4-bit)
  5. downloads the two small face models (OpenCV YuNet + SFace)
  6. checks that every piece actually loads, and writes models/settings.json

It is safe to run again: finished downloads are skipped, interrupted ones resume.

Standard library only, so it works before any package is installed.
"""

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

MODELS = ROOT / "models"
VENV = ROOT / ".venv"
IS_WIN = os.name == "nt"
VENV_PY = VENV / ("Scripts/python.exe" if IS_WIN else "bin/python")
USER_AGENT = "AlbumStudio-Installer/1.0"

LLAMA_API = "https://api.github.com/repos/ggml-org/llama.cpp/releases/latest"
HF = "https://huggingface.co/{repo}/resolve/main/{file}"
FACE_FILES = {
    # file name -> list of mirrors, tried in order
    "face_detection_yunet_2023mar.onnx": [
        "https://huggingface.co/opencv/face_detection_yunet/resolve/main/face_detection_yunet_2023mar.onnx",
        "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx",
    ],
    "face_recognition_sface_2021dec.onnx": [
        "https://huggingface.co/opencv/face_recognition_sface/resolve/main/face_recognition_sface_2021dec.onnx",
        "https://github.com/opencv/opencv_zoo/raw/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx",
    ],
}


# ---------------------------------------------------------------- helpers
def say(msg: str = "") -> None:
    print(msg, flush=True)


def step(n: int, total: int, title: str) -> None:
    say(f"\n[{n}/{total}] {title}")


def human(nbytes: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if nbytes < 1024 or unit == "GB":
            return f"{nbytes:.0f} {unit}" if unit == "B" else f"{nbytes:.1f} {unit}"
        nbytes /= 1024
    return f"{nbytes:.1f} GB"


def _open(url: str, headers: dict | None = None):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **(headers or {})})
    return urllib.request.urlopen(req, timeout=60)


def remote_size(url: str) -> int | None:
    try:
        with _open(url, {"Range": "bytes=0-0"}) as r:
            rng = r.headers.get("Content-Range")  # "bytes 0-0/12345"
            if rng and "/" in rng:
                return int(rng.rsplit("/", 1)[1])
            length = r.headers.get("Content-Length")
            return int(length) if length else None
    except Exception:
        return None


def download(urls: list[str] | str, dest: Path, label: str, retries: int = 4) -> None:
    """Download with resume + retry. Tries each mirror in turn. Raises RuntimeError on failure."""
    urls = [urls] if isinstance(urls, str) else urls
    dest.parent.mkdir(parents=True, exist_ok=True)
    last_err = None
    for url in urls:
        total = remote_size(url)
        if dest.exists() and total and dest.stat().st_size == total:
            say(f"  {label}: already downloaded ({human(total)})")
            return
        part = dest.with_suffix(dest.suffix + ".part")
        for attempt in range(1, retries + 1):
            have = part.stat().st_size if part.exists() else 0
            try:
                headers = {"Range": f"bytes={have}-"} if have else {}
                with _open(url, headers) as r:
                    status = getattr(r, "status", 200)
                    if have and status != 206:      # server ignored Range: start over
                        have = 0
                    mode = "ab" if have else "wb"
                    size_left = int(r.headers.get("Content-Length", 0))
                    grand = (have + size_left) if size_left else (total or 0)
                    done, shown = have, -1
                    with open(part, mode) as out:
                        while True:
                            chunk = r.read(1 << 20)
                            if not chunk:
                                break
                            out.write(chunk)
                            done += len(chunk)
                            pct = int(done * 100 / grand) if grand else -1
                            if pct != shown and (pct % 5 == 0 or pct == 100):
                                shown = pct
                                tail = f"{pct}%" if pct >= 0 else human(done)
                                print(f"\r  {label}: {tail} of {human(grand) if grand else '?'}   ", end="", flush=True)
                print()
                if total and part.stat().st_size != total:
                    raise RuntimeError(f"incomplete download ({part.stat().st_size} of {total} bytes)")
                part.replace(dest)
                return
            except Exception as e:  # network hiccup -> resume
                last_err = e
                print(f"\n  {label}: attempt {attempt}/{retries} failed ({e}); retrying...", flush=True)
    raise RuntimeError(f"could not download {label}: {last_err}")


def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, **kw)


# ---------------------------------------------------------------- hardware
def total_ram_gb() -> float:
    try:
        if IS_WIN:
            import ctypes

            class MEMSTATUS(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            st = MEMSTATUS()
            st.dwLength = ctypes.sizeof(MEMSTATUS)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st))
            return st.ullTotalPhys / 1024 ** 3
        if Path("/proc/meminfo").exists():
            for line in Path("/proc/meminfo").read_text().splitlines():
                if line.startswith("MemTotal"):
                    return int(line.split()[1]) / 1024 ** 2
        if sys.platform == "darwin":
            return int(subprocess.check_output(["sysctl", "-n", "hw.memsize"])) / 1024 ** 3
    except Exception:
        pass
    return 8.0


def gpu_names() -> list[str]:
    """Names of real GPUs (not the basic Microsoft display adapter). Empty list = none found."""
    names: list[str] = []
    try:
        if shutil.which("nvidia-smi"):
            out = subprocess.check_output(["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"],
                                          text=True, timeout=20)
            names += [n.strip() for n in out.splitlines() if n.strip()]
        if IS_WIN and not names:
            out = subprocess.check_output(
                ["powershell", "-NoProfile", "-Command",
                 "(Get-CimInstance Win32_VideoController).Name -join \"`n\""],
                text=True, timeout=30)
            names += [n.strip() for n in out.splitlines()
                      if n.strip() and "basic" not in n.lower() and "remote" not in n.lower()]
    except Exception:
        pass
    return names


def choose_plan(vlm_flag: str | None, backend_flag: str | None) -> dict:
    ram = total_ram_gb()
    gpus = gpu_names()
    vlm = (vlm_flag or ("4b" if ram >= 14 else "2b")).lower()
    backend = (backend_flag or ("vulkan" if gpus else "cpu")).lower()
    return {"ram_gb": round(ram, 1), "gpus": gpus, "vlm": vlm, "backend": backend,
            "gpu_layers": 99 if backend != "cpu" else 0}


# ---------------------------------------------------------------- llama.cpp
def pick_llama_asset(assets: list[dict], backend: str) -> dict | None:
    """Choose the Windows zip for this backend from a GitHub release's asset list."""
    key = {"cpu": "bin-win-cpu-x64.zip", "vulkan": "bin-win-vulkan-x64.zip"}[backend]
    for a in assets:
        name = a.get("name", "")
        if name.startswith("llama-") and name.endswith(key) and "cudart" not in name:
            return a
    return None


def server_binary() -> Path:
    return MODELS / "llama-cpp" / "server" / ("llama-server.exe" if IS_WIN else "llama-server")


def install_llama(backend: str) -> str:
    """Download + unpack llama.cpp. Returns the backend that actually works (Vulkan falls back to CPU)."""
    if not IS_WIN:
        if server_binary().exists():
            say("  llama-server already present")
            return backend
        found = shutil.which("llama-server")
        if found:
            dest = server_binary()
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(f"#!/bin/sh\nexec '{found}' \"$@\"\n")
            dest.chmod(0o755)
            say(f"  using llama-server found on PATH: {found}")
            return backend
        raise RuntimeError("On macOS/Linux, install llama.cpp first (e.g. `brew install llama.cpp`) "
                           "and re-run; the automatic download here is Windows-only.")

    for attempt_backend in ([backend, "cpu"] if backend != "cpu" else ["cpu"]):
        if server_binary().exists() and smoke_test_server():
            say(f"  llama-server already installed and working ({attempt_backend})")
            return attempt_backend
        with _open(LLAMA_API) as r:
            release = json.load(r)
        asset = pick_llama_asset(release.get("assets", []), attempt_backend)
        if not asset:
            raise RuntimeError(f"no {attempt_backend} Windows build in llama.cpp release {release.get('tag_name')}")
        say(f"  llama.cpp {release.get('tag_name')} ({attempt_backend} build)")
        zip_path = MODELS / "llama-cpp" / asset["name"]
        download(asset["browser_download_url"], zip_path, "llama.cpp")
        target = MODELS / "llama-cpp" / "server"
        if target.exists():
            shutil.rmtree(target)
        target.mkdir(parents=True)
        with zipfile.ZipFile(zip_path) as z:
            z.extractall(target)
        exe = next(target.rglob("llama-server.exe"), None)
        if exe is None:
            raise RuntimeError("llama-server.exe not found inside the downloaded zip")
        if exe.parent != target:                      # zip had a top-level folder: flatten it
            for item in exe.parent.iterdir():
                shutil.move(str(item), str(target / item.name))
        zip_path.unlink(missing_ok=True)
        if smoke_test_server():
            return attempt_backend
        say(f"  the {attempt_backend} build did not start on this PC; trying the CPU build instead")
    raise RuntimeError("llama-server would not start (even the CPU build)")


def smoke_test_server() -> bool:
    try:
        r = run([str(server_binary()), "--version"], capture_output=True, timeout=60)
        return r.returncode == 0
    except Exception:
        return False


# ---------------------------------------------------------------- python env
def ensure_venv() -> None:
    if not VENV_PY.exists():
        say("  creating private Python environment (.venv)")
        run([sys.executable, "-m", "venv", str(VENV)], check=True)
    run([str(VENV_PY), "-m", "pip", "install", "--upgrade", "pip", "--quiet", "--disable-pip-version-check"])
    say("  installing packages (a few minutes the first time)")
    r = run([str(VENV_PY), "-m", "pip", "install", "-r", str(ROOT / "requirements.txt"),
             "--prefer-binary", "--disable-pip-version-check"])
    if r.returncode != 0:
        raise RuntimeError("pip could not install the Python packages (see the messages above)")


def verify_python_side() -> None:
    code = (
        "import sys; sys.path.insert(0, r'%s');"
        "import cv2, numpy, PIL, imagehash, requests;"
        "from config import FACE_DETECTOR_PATH as D, FACE_RECOGNIZER_PATH as R;"
        "cv2.FaceDetectorYN.create(D, '', (320, 320));"
        "cv2.FaceRecognizerSF.create(R, '');"
        "print('ok')" % (ROOT / "src")
    )
    r = run([str(VENV_PY), "-c", code], capture_output=True, text=True)
    if r.returncode != 0 or "ok" not in r.stdout:
        raise RuntimeError("face models failed to load:\n" + (r.stderr or r.stdout)[-800:])


# ---------------------------------------------------------------- main
def main() -> int:
    ap = argparse.ArgumentParser(description="Album Studio installer")
    ap.add_argument("--vlm", choices=["2b", "4b", "8b"], help="vision-language model size (default: auto by RAM)")
    ap.add_argument("--backend", choices=["cpu", "vulkan"], help="llama.cpp build (default: vulkan if a GPU is found)")
    ap.add_argument("--check", action="store_true", help="only report what is installed; download nothing")
    ap.add_argument("--skip-python", action="store_true", help="skip the virtual environment + pip step")
    args = ap.parse_args()

    if sys.version_info < (3, 10):
        say("Python 3.10 or newer is required. Install it from https://www.python.org/downloads/ and run again.")
        return 1

    from config import FACE_DETECTOR_FILE, FACE_RECOGNIZER_FILE, SETTINGS_PATH, VLM_PRESETS  # noqa: E402

    plan = choose_plan(args.vlm, args.backend)
    repo, model_file, mmproj_file, size_gb = VLM_PRESETS[plan["vlm"]]
    qwen_dir = MODELS / "qwen3-vl"
    face_dir = MODELS / "face"

    say("Album Studio installer")
    say(f"  RAM {plan['ram_gb']} GB | GPU: {', '.join(plan['gpus']) or 'none found (CPU mode)'}")
    say(f"  plan: Qwen3-VL {plan['vlm'].upper()} (~{size_gb} GB) + llama.cpp {plan['backend']} + YuNet/SFace faces")

    if args.check:
        items = {
            "llama-server": server_binary(), "Qwen3-VL model": qwen_dir / model_file,
            "Qwen3-VL mmproj": qwen_dir / mmproj_file, "face detector": face_dir / FACE_DETECTOR_FILE,
            "face recognizer": face_dir / FACE_RECOGNIZER_FILE, "virtual env": VENV_PY,
        }
        for name, path in items.items():
            say(f"  {'OK     ' if path.exists() else 'MISSING'} {name}: {path}")
        return 0 if all(p.exists() for p in items.values()) else 2

    total = 5 if not args.skip_python else 4
    n = 0
    try:
        if not args.skip_python:
            n += 1
            step(n, total, "Python environment and packages")
            ensure_venv()

        n += 1
        step(n, total, "Face models (YuNet + SFace, ~37 MB)")
        for fname, mirrors in FACE_FILES.items():
            download(mirrors, face_dir / fname, fname)

        n += 1
        step(n, total, "llama.cpp (runs the vision-language model)")
        backend = install_llama(plan["backend"])
        plan["backend"], plan["gpu_layers"] = backend, (99 if backend != "cpu" else 0)

        n += 1
        step(n, total, f"Qwen3-VL {plan['vlm'].upper()} vision-language model (~{size_gb} GB)")
        download(HF.format(repo=repo, file=model_file), qwen_dir / model_file, model_file)
        download(HF.format(repo=repo, file=mmproj_file), qwen_dir / mmproj_file, mmproj_file)

        n += 1
        step(n, total, "Checking everything loads")
        SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
        SETTINGS_PATH.write_text(json.dumps({
            "vlm": plan["vlm"], "backend": plan["backend"], "gpu_layers": plan["gpu_layers"],
            "context_size": 8192, "max_image_dim": 768,
        }, indent=2), encoding="utf-8")
        if not args.skip_python:
            verify_python_side()
        say("  all good")
    except Exception as e:
        say(f"\nInstall stopped: {e}")
        say("Run the installer again; finished downloads are kept and interrupted ones resume.")
        return 1

    say("\nDone. Start the app with run_album_studio.bat (it opens in your browser).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
