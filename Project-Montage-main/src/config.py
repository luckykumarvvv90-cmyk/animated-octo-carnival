"""Central model/runtime settings for Album Studio (lightweight, auto-installed).

Everything the AI stages need -- which vision-language model, where llama-server lives, which
face models -- is resolved here, so the stages never hardcode paths. `install.py` downloads
the files and writes `models/settings.json`; this module reads it. Environment variables
still override everything (ALBUM_STUDIO_*), so a custom setup keeps working.

Defaults are deliberately light:
  * VLM: Qwen3-VL 4B (Q4_K_M, ~2.5 GB) or 2B on low-RAM machines, instead of the 8B model.
  * Faces: OpenCV's YuNet (detector, ~0.3 MB) + SFace (recognizer, ~37 MB). No extra Python
    package and no C++ compiler needed -- both ship inside opencv-python.
"""

import json
import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = REPO_ROOT / "models"
SETTINGS_PATH = MODELS_DIR / "settings.json"

# preset -> (huggingface repo, model file, mmproj file, approx download size in GB)
VLM_PRESETS = {
    "2b": ("Qwen/Qwen3-VL-2B-Instruct-GGUF", "Qwen3VL-2B-Instruct-Q4_K_M.gguf",
           "mmproj-Qwen3VL-2B-Instruct-Q8_0.gguf", 1.8),
    "4b": ("Qwen/Qwen3-VL-4B-Instruct-GGUF", "Qwen3VL-4B-Instruct-Q4_K_M.gguf",
           "mmproj-Qwen3VL-4B-Instruct-Q8_0.gguf", 3.1),
    "8b": ("Qwen/Qwen3-VL-8B-Instruct-GGUF", "Qwen3VL-8B-Instruct-Q4_K_M.gguf",
           "mmproj-Qwen3VL-8B-Instruct-Q8_0.gguf", 6.2),
}
DEFAULT_VLM = "4b"

FACE_DETECTOR_FILE = "face_detection_yunet_2023mar.onnx"
FACE_RECOGNIZER_FILE = "face_recognition_sface_2021dec.onnx"
FACE_EMBED_DIM = 128                 # SFace embedding size
FACE_CLUSTER_THRESHOLD = 0.40        # cosine; OpenCV's documented same-person cutoff is 0.363,
                                     # a little stricter here so clusters split rather than merge
                                     # (merging two clusters in the People screen is one click)


def _load_settings() -> dict:
    try:
        return json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


SETTINGS = _load_settings()


def _env_or(name: str, default):
    value = os.environ.get(name)
    return value if value else default


VLM = _env_or("ALBUM_STUDIO_VLM", SETTINGS.get("vlm", DEFAULT_VLM)).lower()
if VLM not in VLM_PRESETS:
    VLM = DEFAULT_VLM
_, _model_file, _mmproj_file, _ = VLM_PRESETS[VLM]

_exe = "llama-server.exe" if os.name == "nt" else "llama-server"
LLAMA_SERVER = _env_or("ALBUM_STUDIO_LLAMA_SERVER", str(MODELS_DIR / "llama-cpp" / "server" / _exe))
MODEL_PATH = _env_or("ALBUM_STUDIO_QWEN_MODEL", str(MODELS_DIR / "qwen3-vl" / _model_file))
MMPROJ_PATH = _env_or("ALBUM_STUDIO_QWEN_MMPROJ", str(MODELS_DIR / "qwen3-vl" / _mmproj_file))

# 99 = offload everything to the GPU (Vulkan/CUDA build); 0 = pure CPU build.
GPU_LAYERS = int(_env_or("ALBUM_STUDIO_NGL", SETTINGS.get("gpu_layers", 99)))
# Small context + a single slot keeps RAM/VRAM low (llama-server otherwise reserves the
# model's full, very large context and splits it across parallel slots).
CONTEXT_SIZE = int(_env_or("ALBUM_STUDIO_CTX", SETTINGS.get("context_size", 8192)))
# Photos are downscaled before the VLM sees them; smaller = faster, 768 is plenty for
# "what event is this / is it album-worthy".
MAX_IMAGE_DIM = int(_env_or("ALBUM_STUDIO_IMAGE_DIM", SETTINGS.get("max_image_dim", 768)))

FACE_DETECTOR_PATH = _env_or("ALBUM_STUDIO_FACE_DETECTOR", str(MODELS_DIR / "face" / FACE_DETECTOR_FILE))
FACE_RECOGNIZER_PATH = _env_or("ALBUM_STUDIO_FACE_RECOGNIZER", str(MODELS_DIR / "face" / FACE_RECOGNIZER_FILE))


def missing_models() -> list[str]:
    """Paths of required AI files that are not on disk yet (empty list = ready to run)."""
    required = [LLAMA_SERVER, MODEL_PATH, MMPROJ_PATH, FACE_DETECTOR_PATH, FACE_RECOGNIZER_PATH]
    return [p for p in required if not Path(p).exists()]


def require_models(*paths: str) -> None:
    gone = [p for p in paths if not Path(p).exists()]
    if gone:
        raise FileNotFoundError(
            "Missing AI file(s):\n  " + "\n  ".join(gone) +
            "\nRun Install_AlbumStudio.bat (or `python install.py`) once to download them."
        )
