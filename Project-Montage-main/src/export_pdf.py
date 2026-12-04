"""Print-production preflight + PDF export (idea §19).

Preflight checks run against the rendered spread JPEGs (render_stage.py output) before
assembly, so problems are caught before a print-ready PDF is produced:

- canvas size matches the expected print dimensions exactly (catches a stale/mismatched
  render if layout_geometry.py's canvas size ever changes without re-rendering).
- effective DPI (pixels / inches) is at least MIN_DPI -- a hard-coded minimum since this
  project has one fixed canvas size for now (see layout_geometry.py's provisional note);
  each rendered spread is already produced at the canvas's native resolution, so this
  mainly guards against a corrupted/resized file rather than a real per-photo upsampling
  risk (crop_stage.py never upsamples above image_size).

PDF assembly embeds each rendered spread's JPEG bytes as-is (no second compression pass --
Pillow's own PDF writer would re-encode every page at quality 75). No bleed marks or colour
management here, since the project doesn't have a real print-size/finishing feature yet
(flagged in layout_geometry.py as provisional).
"""

import argparse
import json
import os

from PIL import Image

from layout_geometry import DEFAULT_ORIENTATION, DEFAULT_SIZE, get_geometry

def write_pdf_from_jpegs(jpeg_paths: list[str], out_pdf: str, dpi: float = 300.0) -> None:
    """Minimal PDF writer: one page per JPEG, the JPEG stream embedded byte-for-byte
    (DCTDecode), page size = pixels / dpi. Streams file data in chunks, so multi-gigabyte
    albums never need to fit in memory."""
    infos = []
    for path in jpeg_paths:
        with Image.open(path) as im:
            if im.format != "JPEG" or im.mode != "RGB":
                raise ValueError(f"{path} is not an RGB JPEG")
            infos.append((path, im.size[0], im.size[1], os.path.getsize(path)))

    n = len(infos)
    offsets: dict[int, int] = {}
    with open(out_pdf, "wb") as out:
        def w(data: bytes) -> None:
            out.write(data)

        def begin(obj_id: int) -> None:
            offsets[obj_id] = out.tell()
            w(f"{obj_id} 0 obj\n".encode())

        w(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        # object ids: 1 catalog, 2 pages, then per page: page, content, image
        begin(1)
        w(b"<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")
        begin(2)
        kids = " ".join(f"{3 + 3 * i} 0 R" for i in range(n))
        w(f"<< /Type /Pages /Kids [{kids}] /Count {n} >>\nendobj\n".encode())
        for i, (path, px_w, px_h, nbytes) in enumerate(infos):
            page_id, content_id, image_id = 3 + 3 * i, 4 + 3 * i, 5 + 3 * i
            pt_w, pt_h = px_w * 72.0 / dpi, px_h * 72.0 / dpi
            begin(page_id)
            w((f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {pt_w:.3f} {pt_h:.3f}] "
               f"/Resources << /XObject << /Im0 {image_id} 0 R >> >> /Contents {content_id} 0 R >>\n"
               f"endobj\n").encode())
            content = f"q {pt_w:.3f} 0 0 {pt_h:.3f} 0 0 cm /Im0 Do Q".encode()
            begin(content_id)
            w(f"<< /Length {len(content)} >>\nstream\n".encode() + content + b"\nendstream\nendobj\n")
            begin(image_id)
            w((f"<< /Type /XObject /Subtype /Image /Width {px_w} /Height {px_h} "
               f"/ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode "
               f"/Length {nbytes} >>\nstream\n").encode())
            with open(path, "rb") as src:
                while True:
                    chunk = src.read(1 << 20)
                    if not chunk:
                        break
                    w(chunk)
            w(b"\nendstream\nendobj\n")
        total = 2 + 3 * n
        xref_pos = out.tell()
        w(f"xref\n0 {total + 1}\n".encode())
        w(b"0000000000 65535 f \n")
        for obj_id in range(1, total + 1):
            w(f"{offsets[obj_id]:010d} 00000 n \n".encode())
        w(f"trailer\n<< /Size {total + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode())


MIN_DPI = 250  # below this, print quality is visibly soft; 300 is the design target


def preflight_check(image_path: str, geometry) -> dict:
    issues = []
    with Image.open(image_path) as img:
        w, h = img.size

    if (w, h) != (geometry.canvas_w, geometry.canvas_h):
        issues.append(
            f"size mismatch: {w}x{h}px, expected {geometry.canvas_w}x{geometry.canvas_h}px "
            f"(stale render vs. current --size selection / layout_geometry canvas size)"
        )

    dpi_w = w / geometry.width_in
    dpi_h = h / geometry.height_in
    if dpi_w < MIN_DPI or dpi_h < MIN_DPI:
        issues.append(f"low effective DPI: {dpi_w:.0f}x{dpi_h:.0f} (minimum {MIN_DPI})")

    return {"path": image_path, "size": [w, h], "ok": not issues, "issues": issues}


def run_preflight(rendered_dir: str, spreads_path: str, size: str = DEFAULT_SIZE,
                   orientation: str = DEFAULT_ORIENTATION) -> list[dict]:
    with open(spreads_path, encoding="utf-8") as f:
        spreads = {s["spread"]: s for s in json.load(f)}
    geometry = get_geometry(size, orientation)

    results = []
    for n in sorted(spreads):
        spread = spreads[n]
        image_path = os.path.join(rendered_dir, f"spread_{n:03d}_{spread['layout']}.jpg")
        if not os.path.exists(image_path):
            results.append({"path": image_path, "ok": False, "issues": ["rendered file missing"]})
            continue
        results.append(preflight_check(image_path, geometry))
    return results


def export_pdf(rendered_dir: str, spreads_path: str, out_pdf: str, skip_failed: bool = False,
                size: str = DEFAULT_SIZE, orientation: str = DEFAULT_ORIENTATION) -> None:
    with open(spreads_path, encoding="utf-8") as f:
        spreads = {s["spread"]: s for s in json.load(f)}

    preflight = {r["path"]: r for r in run_preflight(rendered_dir, spreads_path, size, orientation)}
    failed = [r for r in preflight.values() if not r["ok"]]
    if failed and not skip_failed:
        print(f"Preflight failed for {len(failed)} spread(s):")
        for r in failed:
            print(f"  {r['path']}: {'; '.join(r['issues'])}")
        raise SystemExit("Preflight check failed. Fix the issues above, or pass --skip-failed to export anyway.")

    pages = []  # paths of the spread JPEGs that passed preflight, in page order
    for n in sorted(spreads):
        spread = spreads[n]
        image_path = os.path.join(rendered_dir, f"spread_{n:03d}_{spread['layout']}.jpg")
        result = preflight.get(image_path)
        if result and not result["ok"]:
            print(f"Skipping spread {n} due to preflight issues: {'; '.join(result['issues'])}")
            continue
        pages.append(image_path)

    if not pages:
        raise SystemExit("No spreads passed preflight; nothing to export.")

    os.makedirs(os.path.dirname(out_pdf) or ".", exist_ok=True)
    write_pdf_from_jpegs(pages, out_pdf, dpi=300.0)
    print(f"Exported {len(pages)} spreads to {out_pdf}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Preflight-check and export rendered spreads to a PDF")
    parser.add_argument("--rendered-dir", default="exports/rendered_spreads")
    parser.add_argument("--spreads", default="exports/spreads.json")
    parser.add_argument("--out", default="exports/album.pdf")
    parser.add_argument("--preflight-only", action="store_true", help="Run preflight checks and print a report, no PDF")
    parser.add_argument("--skip-failed", action="store_true", help="Export anyway, skipping spreads that fail preflight")
    parser.add_argument("--size", default=DEFAULT_SIZE, help="Print size (see layout_geometry.PRINT_SIZES)")
    parser.add_argument("--orientation", default=DEFAULT_ORIENTATION, choices=["landscape", "portrait"])
    args = parser.parse_args()

    if args.preflight_only:
        results = run_preflight(args.rendered_dir, args.spreads, args.size, args.orientation)
        n_ok = sum(1 for r in results if r["ok"])
        print(f"Preflight: {n_ok}/{len(results)} spreads passed")
        for r in results:
            if not r["ok"]:
                print(f"  FAIL {r['path']}: {'; '.join(r['issues'])}")
    else:
        export_pdf(args.rendered_dir, args.spreads, args.out, args.skip_failed, args.size, args.orientation)
