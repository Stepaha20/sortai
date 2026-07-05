"""Image file analyzer — EXIF data, dimensions, face detection hints."""

from __future__ import annotations

from pathlib import Path
from typing import Any


class ImageAnalyzer:
    """Analyze image files for metadata, content hints, and categorization."""

    IMAGE_EXTENSIONS = {
        ".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".tiff", ".tif",
        ".svg", ".ico", ".raw", ".cr2", ".nef", ".arw", ".heic", ".heif",
    }

    def analyze(self, path: Path) -> dict[str, Any]:
        """Analyze an image file and return metadata + summary."""
        result: dict[str, Any] = {
            "metadata": {},
            "summary": "",
            "tags": [],
            "subcategory": "",
        }

        if path.suffix.lower() not in self.IMAGE_EXTENSIONS:
            return result

        # Try to read basic image info
        try:
            from PIL import Image, ExifTags

            with Image.open(path) as img:
                width, height = img.size
                result["metadata"]["width"] = width
                result["metadata"]["height"] = height
                result["metadata"]["format"] = img.format
                result["metadata"]["mode"] = img.mode

                # EXIF data
                exif_data = img.getexif()
                if exif_data:
                    exif = {}
                    for tag_id, value in exif_data.items():
                        tag = ExifTags.TAGS.get(tag_id, tag_id)
                        if isinstance(value, bytes):
                            try:
                                value = value.decode("utf-8", errors="replace")
                            except Exception:
                                value = str(value)
                        exif[str(tag)] = value
                    result["metadata"]["exif"] = exif

                    # Camera info
                    make = exif.get("Make", "")
                    model = exif.get("Model", "")
                    if make or model:
                        result["metadata"]["camera"] = f"{make} {model}".strip()

                    # Date taken
                    date_taken = exif.get("DateTimeOriginal") or exif.get("DateTime")
                    if date_taken:
                        result["metadata"]["date_taken"] = str(date_taken)

                    # GPS (stored but not resolved to place names without external API)
                    gps_info = exif.get("GPSInfo")
                    if gps_info:
                        result["tags"].append("geotagged")

                # Determine subcategory
                result["subcategory"] = self._classify_image(width, height, exif_data, path)

                # Build summary
                parts = [f"{width}x{height}"]
                if result["metadata"].get("camera"):
                    parts.append(result["metadata"]["camera"])
                if result["metadata"].get("date_taken"):
                    parts.append(result["metadata"]["date_taken"])
                result["summary"] = " | ".join(parts)

                # Tags
                if width > 3000 or height > 3000:
                    result["tags"].append("high-resolution")
                if path.suffix.lower() in {".raw", ".cr2", ".nef", ".arw"}:
                    result["tags"].append("raw")
                if path.suffix.lower() in {".gif"}:
                    result["tags"].append("animated")
                if path.suffix.lower() in {".heic", ".heif"}:
                    result["tags"].append("apple")
                if path.suffix.lower() in {".svg"}:
                    result["tags"].append("vector")

        except ImportError:
            # PIL not available — fall back to basic info
            result["metadata"]["size_bytes"] = path.stat().st_size
            result["summary"] = f"Image file ({path.suffix})"
        except Exception as e:
            result["summary"] = f"Image file — analysis error: {e}"

        return result

    def _classify_image(
        self, width: int, height: int, exif: Any, path: Path
    ) -> str:
        """Classify image into subcategory."""
        name_lower = path.name.lower()

        # Screenshot detection
        if "screenshot" in name_lower or "screen shot" in name_lower:
            return "screenshots"
        aspect = max(width, height) / max(min(width, height), 1)
        if 1.7 < aspect < 1.85 and min(width, height) >= 1080:
            return "screenshots"

        # Wallpaper detection (common resolutions)
        wallpaper_res = {(1920, 1080), (2560, 1440), (3840, 2160), (1440, 900)}
        if (width, height) in wallpaper_res:
            return "wallpapers"

        # Meme / social media sized
        if width == height and width <= 1500:
            return "social"

        # General photos
        if exif and any(str(exif.get(k, "")).strip() for k in [0x0110, 0x010F]):
            return "camera_photos"

        return ""
