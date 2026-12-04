"""Face detection for cropping (idea §7 people recognition, §15 "maintain face bounding
boxes"). Scoped narrowly: only detects faces on photos actually assigned to a spread (from
spread_stage's output), not the full import -- clustering into named people is the next
stage (person_cluster_stage.py); this stage feeds crop_stage.py subject regions.

Lightweight engine: OpenCV's YuNet detector (~0.3 MB) + SFace recognizer (~37 MB), both
ONNX models loaded through cv2 itself. No insightface package, no C++ compiler, no GPU
needed, and fast on a plain CPU. Embeddings are 128-d, L2-normalised float32.

Resumable: skips file_hashes that already have a row in `faces`.
"""

import argparse
import json

import cv2
import numpy as np

from config import FACE_DETECTOR_PATH, FACE_EMBED_DIM, FACE_RECOGNIZER_PATH, require_models
from db import connect

MAX_DETECT_DIM = 1600      # downscale huge originals before detection; boxes are scaled back
SCORE_THRESHOLD = 0.70     # YuNet confidence cutoff
NMS_THRESHOLD = 0.30
MIN_FACE_PX = 24           # ignore specks (in the downscaled image)

_models = None


def get_models():
    """Returns (detector, recognizer), created once per process."""
    global _models
    if _models is None:
        require_models(FACE_DETECTOR_PATH, FACE_RECOGNIZER_PATH)
        detector = cv2.FaceDetectorYN.create(
            FACE_DETECTOR_PATH, "", (320, 320), SCORE_THRESHOLD, NMS_THRESHOLD, 5000
        )
        recognizer = cv2.FaceRecognizerSF.create(FACE_RECOGNIZER_PATH, "")
        _models = (detector, recognizer)
    return _models


def detect_faces_for_photo(models, path: str) -> list[dict]:
    detector, recognizer = models
    img = cv2.imread(path)  # applies EXIF rotation, so boxes are in "display" space
    if img is None:
        return []
    h, w = img.shape[:2]
    scale = min(1.0, MAX_DETECT_DIM / max(w, h))
    small = cv2.resize(img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA) if scale < 1.0 else img

    detector.setInputSize((small.shape[1], small.shape[0]))
    _, rows = detector.detect(small)
    if rows is None:
        return []

    out = []
    for row in rows:
        x, y, bw, bh = (float(v) for v in row[:4])
        if min(bw, bh) < MIN_FACE_PX:
            continue
        aligned = recognizer.alignCrop(small, row)
        feat = recognizer.feature(aligned).flatten().astype(np.float32)
        norm = float(np.linalg.norm(feat))
        if norm == 0 or feat.shape[0] != FACE_EMBED_DIM:
            continue
        out.append({
            "bbox": (x / scale, y / scale, (x + bw) / scale, (y + bh) / scale),  # x1, y1, x2, y2
            "embedding": (feat / norm).tobytes(),
        })
    return out


def run(db_path: str, spreads_path: str) -> None:
    with open(spreads_path, encoding="utf-8") as f:
        spreads = json.load(f)
    filenames = sorted({v["filename"] for s in spreads for v in s["slots"].values()})

    conn = connect(db_path)
    cur = conn.cursor()

    already_done = {
        row[0] for row in cur.execute(
            "SELECT DISTINCT file_hash FROM photos WHERE file_hash IN "
            "(SELECT file_hash FROM faces)"
        ).fetchall()
    }

    models = get_models()
    processed = detected = 0
    for filename in filenames:
        row = cur.execute(
            "SELECT file_hash, path FROM photos WHERE filename = ?", (filename,)
        ).fetchone()
        if not row:
            continue
        file_hash, path = row
        if file_hash in already_done:
            continue

        faces = detect_faces_for_photo(models, path)
        for f in faces:
            x1, y1, x2, y2 = f["bbox"]
            cur.execute(
                "INSERT INTO faces (file_hash, bbox_x1, bbox_y1, bbox_x2, bbox_y2, embedding) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (file_hash, x1, y1, x2, y2, f["embedding"]),
            )
        processed += 1
        detected += len(faces)
        if processed % 20 == 0:
            conn.commit()
            print(f"  {processed}/{len(filenames)} photos processed, {detected} faces so far")

    conn.commit()
    conn.close()
    print(f"Done: {processed} photos processed ({len(filenames) - processed} already had faces), "
          f"{detected} faces detected")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Face detection for spread-assigned photos")
    parser.add_argument("--db", default="cache/project_full.db")
    parser.add_argument("--spreads", default="exports/spreads.json")
    args = parser.parse_args()
    run(args.db, args.spreads)
