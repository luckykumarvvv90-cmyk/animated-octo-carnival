"""Quality-preserving image I/O for the album pipeline.

Goal: nothing in the pipeline may lower photo quality beyond the unavoidable resize to the
print slot. This module is the single place that decides how photos are read and how page
images are written:

* Photos are read with their embedded colour profile honoured (Adobe RGB / Display P3 photos
  are converted to sRGB instead of having the profile silently dropped, which washes colours).
* Page images are saved as maximum-quality JPEG: quality 100, full 4:4:4 chroma (no colour
  subsampling), optimised Huffman tables, 300 DPI tag, sRGB profile embedded. At this setting
  the result is visually indistinguishable from the uncompressed canvas.
* The PDF embeds those JPEG bytes untouched (see export_pdf.write_pdf_from_jpegs), so there
  is no second compression pass.
"""

import io

from PIL import Image, ImageCms, ImageOps

JPEG_SAVE_OPTIONS = {"quality": 100, "subsampling": 0, "optimize": True, "dpi": (300, 300)}

_srgb = {"profile": None, "bytes": None}


def _srgb_profile():
    if _srgb["profile"] is None:
        _srgb["profile"] = ImageCms.createProfile("sRGB")
        _srgb["bytes"] = ImageCms.ImageCmsProfile(_srgb["profile"]).tobytes()
    return _srgb["profile"]


def srgb_icc_bytes() -> bytes:
    _srgb_profile()
    return _srgb["bytes"]


def load_photo_srgb(path: str) -> Image.Image:
    """Open a photo, apply EXIF rotation, and return an RGB image in sRGB colour space."""
    with Image.open(path) as im:
        icc = im.info.get("icc_profile")
        im = ImageOps.exif_transpose(im)
        im.load()
        if im.mode == "RGB" and icc:
            try:
                src = ImageCms.ImageCmsProfile(io.BytesIO(icc))
                if "srgb" not in ImageCms.getProfileDescription(src).lower():
                    return ImageCms.profileToProfile(
                        im, src, _srgb_profile(), outputMode="RGB",
                        renderingIntent=ImageCms.Intent.RELATIVE_COLORIMETRIC,
                        flags=ImageCms.Flags.BLACKPOINTCOMPENSATION,
                    )
            except Exception:
                pass  # unreadable/odd profile: fall back to using the pixels as they are
        return im.convert("RGB")


def save_spread(canvas: Image.Image, path: str) -> None:
    canvas.save(path, "JPEG", icc_profile=srgb_icc_bytes(), **JPEG_SAVE_OPTIONS)
