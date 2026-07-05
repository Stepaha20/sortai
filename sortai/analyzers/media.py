"""Media file analyzer — audio/video metadata, duration, resolution."""

from __future__ import annotations

from pathlib import Path
from typing import Any


class MediaAnalyzer:
    """Extract metadata from audio and video files."""

    AUDIO_EXTENSIONS = {".mp3", ".wav", ".flac", ".ogg", ".aac", ".wma", ".m4a", ".opus", ".ape", ".alac"}
    VIDEO_EXTENSIONS = {".mp4", ".avi", ".mkv", ".mov", ".wmv", ".flv", ".webm", ".m4v", ".mpg", ".mpeg", ".3gp"}

    def analyze(self, path: Path) -> dict[str, Any]:
        """Analyze an audio or video file."""
        result: dict[str, Any] = {
            "metadata": {},
            "summary": "",
            "tags": [],
            "subcategory": "",
        }

        ext = path.suffix.lower()
        is_audio = ext in self.AUDIO_EXTENSIONS
        is_video = ext in self.VIDEO_EXTENSIONS

        if not is_audio and not is_video:
            return result

        result["metadata"]["media_type"] = "audio" if is_audio else "video"

        # Try mutagen for audio metadata
        if is_audio:
            result.update(self._analyze_audio(path))
        else:
            result.update(self._analyze_video(path))

        return result

    def _analyze_audio(self, path: Path) -> dict[str, Any]:
        """Extract audio metadata using mutagen."""
        result: dict[str, Any] = {"metadata": {}, "tags": []}

        try:
            from mutagen import File as MutagenFile
            from mutagen.easyid3 import EasyID3

            audio = MutagenFile(str(path))
            if audio is None:
                return result

            info = audio.info
            if info:
                result["metadata"]["duration"] = getattr(info, "length", 0)
                result["metadata"]["bitrate"] = getattr(info, "bitrate", 0)
                result["metadata"]["sample_rate"] = getattr(info, "sample_rate", 0)
                result["metadata"]["channels"] = getattr(info, "channels", 0)

                duration = getattr(info, "length", 0)
                result["summary"] = self._format_duration(duration)

            # ID3 tags for MP3
            if path.suffix.lower() == ".mp3":
                try:
                    tags = EasyID3(str(path))
                    artist = tags.get("artist", [""])[0]
                    title = tags.get("title", [""])[0]
                    album = tags.get("album", [""])[0]
                    genre = tags.get("genre", [""])[0]

                    if artist:
                        result["metadata"]["artist"] = artist
                    if title:
                        result["metadata"]["title"] = title
                    if album:
                        result["metadata"]["album"] = album
                    if genre:
                        result["metadata"]["genre"] = genre
                        result["tags"].append(genre.lower())

                    # Subcategory by genre
                    if genre:
                        result["subcategory"] = genre
                    elif artist:
                        result["subcategory"] = "Music"
                    else:
                        result["subcategory"] = "Audio"

                    # Build richer summary
                    parts = []
                    if title:
                        parts.append(title)
                    if artist:
                        parts.append(f"by {artist}")
                    if album:
                        parts.append(f"({album})")
                    duration_str = self._format_duration(result["metadata"].get("duration", 0))
                    if duration_str:
                        parts.append(duration_str)
                    result["summary"] = " — ".join(parts) if parts else duration_str

                except Exception:
                    pass

            # Generic tags for other audio formats
            elif audio.tags:
                for key in ("artist", "title", "album", "genre"):
                    for tag_key in audio.tags:
                        if key in str(tag_key).lower():
                            val = str(audio.tags[tag_key])
                            result["metadata"][key] = val
                            if key == "genre":
                                result["tags"].append(val.lower())

        except ImportError:
            # mutagen not installed
            result["summary"] = f"Audio file ({path.suffix})"
            result["subcategory"] = "Audio"
        except Exception as e:
            result["summary"] = f"Audio — {e}"

        return result

    def _analyze_video(self, path: Path) -> dict[str, Any]:
        """Extract video metadata."""
        result: dict[str, Any] = {"metadata": {}, "tags": []}

        # Try ffprobe if available
        try:
            import subprocess
            import json as json_mod

            cmd = [
                "ffprobe", "-v", "quiet", "-print_format", "json",
                "-show_format", "-show_streams", str(path),
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
            if proc.returncode == 0:
                data = json_mod.loads(proc.stdout)

                # Format info
                fmt = data.get("format", {})
                duration = float(fmt.get("duration", 0))
                result["metadata"]["duration"] = duration
                result["metadata"]["format_name"] = fmt.get("format_name", "")
                result["metadata"]["size_bytes"] = int(fmt.get("size", 0))
                bitrate = int(fmt.get("bit_rate", 0))
                result["metadata"]["bitrate"] = bitrate

                # Stream info
                for stream in data.get("streams", []):
                    codec_type = stream.get("codec_type", "")
                    if codec_type == "video":
                        result["metadata"]["width"] = stream.get("width", 0)
                        result["metadata"]["height"] = stream.get("height", 0)
                        result["metadata"]["video_codec"] = stream.get("codec_name", "")
                        fps = stream.get("r_frame_rate", "0/1")
                        if "/" in str(fps):
                            num, den = str(fps).split("/")
                            result["metadata"]["fps"] = round(int(num) / max(int(den), 1), 2)
                    elif codec_type == "audio":
                        result["metadata"]["audio_codec"] = stream.get("codec_name", "")
                        result["metadata"]["audio_sample_rate"] = stream.get("sample_rate", "")

                # Resolution tags
                h = result["metadata"].get("height", 0)
                if h >= 2160:
                    result["tags"].append("4k")
                elif h >= 1080:
                    result["tags"].append("1080p")
                elif h >= 720:
                    result["tags"].append("720p")

                # Subcategory
                if duration > 3600:
                    result["subcategory"] = "Long Videos"
                elif duration > 600:
                    result["subcategory"] = "Medium Videos"
                else:
                    result["subcategory"] = "Short Videos"

                # Build summary
                parts = []
                w = result["metadata"].get("width", 0)
                h = result["metadata"].get("height", 0)
                if w and h:
                    parts.append(f"{w}x{h}")
                parts.append(self._format_duration(duration))
                if result["metadata"].get("video_codec"):
                    parts.append(result["metadata"]["video_codec"].upper())
                result["summary"] = " | ".join(parts)

            else:
                result["summary"] = f"Video file ({path.suffix})"

        except FileNotFoundError:
            # ffprobe not available
            result["summary"] = f"Video file ({path.suffix})"
            result["subcategory"] = "Video"
        except Exception:
            result["summary"] = f"Video file ({path.suffix})"

        return result

    @staticmethod
    def _format_duration(seconds: float) -> str:
        """Format duration in seconds to HH:MM:SS."""
        if seconds <= 0:
            return ""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        if hours > 0:
            return f"{hours}:{minutes:02d}:{secs:02d}"
        return f"{minutes}:{secs:02d}"
