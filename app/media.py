"""Bounded media decoding, sampled-frame colour analysis, and server speech."""
import io
import json
import os
import shutil
import subprocess
import tempfile
import wave
from array import array
from pathlib import Path
from threading import BoundedSemaphore
from unicodedata import category, normalize

from PIL import Image, ImageOps, UnidentifiedImageError

from . import sarvam, wispr

Image.MAX_IMAGE_PIXELS = 24_000_000
FFMPEG = shutil.which("ffmpeg")
FFPROBE = shutil.which("ffprobe")
ESPEAK = shutil.which("espeak-ng")
WHISPER = shutil.which("whisper-cli")
MODEL = Path(os.environ.get("FARM_WHISPER_MODEL", "models/ggml-large-v3-turbo-q5_0.bin"))
HEAVY_JOBS = BoundedSemaphore(2)
FARM_VOCABULARY = {
    "hi": "खेती, धान, गेहूँ, कपास, टमाटर, पत्तियाँ, मक्का, धब्बे, पीलापन, मिट्टी, सिंचाई, बारिश।",
    "te": "వ్యవసాయం, వరి, మొక్కజొన్న, పత్తి, టమాటా, ఆకు మచ్చలు, పురుగులు, పసుపు రంగు, నేల, వర్షం.",
}


class MediaError(ValueError):
    pass


def capabilities():
    return {
        "transcribe": bool(WHISPER and MODEL.is_file() and FFMPEG),
        "wispr": bool(FFMPEG and wispr.configured_key()),
        "sarvam": bool(sarvam.configured_key()),
        "synthesize": bool(ESPEAK and FFMPEG),
        "video": bool(FFMPEG and FFPROBE),
    }


def run(args, *, data=None, timeout=12):
    try:
        return subprocess.run(args, input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              check=True, timeout=timeout).stdout
    except (subprocess.SubprocessError, OSError) as exc:
        raise MediaError("decode") from exc


def ffmpeg_input(path):
    return [FFMPEG, "-nostdin", "-v", "error", "-protocol_whitelist", "file,pipe",
            "-threads", "1", "-i", str(path)]


def load_image(data):
    try:
        with Image.open(io.BytesIO(data), formats=("JPEG", "PNG", "WEBP", "GIF", "BMP", "TIFF")) as source:
            if source.width * source.height > Image.MAX_IMAGE_PIXELS:
                raise MediaError("decode")
            frame = ImageOps.exif_transpose(source).convert("RGB")
            frame.thumbnail((1000, 1000))
            return frame
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError) as exc:
        raise MediaError("decode") from exc


def video_frames(data):
    if not (FFMPEG and FFPROBE):
        raise MediaError("unavailable")
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "clip"
        path.write_bytes(data)
        info = run([FFPROBE, "-v", "error", "-protocol_whitelist", "file,pipe",
                    "-format_whitelist", "mov,matroska,mpegts,avi,ogg", "-select_streams", "v:0",
                    "-show_entries", "format=duration:stream=width,height", "-of", "json", str(path)])
        try:
            details = json.loads(info)
            duration = float(details["format"]["duration"])
            frame = details["streams"][0]
            if frame["width"] * frame["height"] > 9_000_000 or not 0 < duration <= 30.5:
                raise MediaError("video_length")
        except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
            raise MediaError("decode") from exc
        frames = []
        for fraction in (0.15, 0.5, 0.85):
            cmd = ffmpeg_input(path)
            cmd[6:6] = ["-format_whitelist", "mov,matroska,mpegts,avi,ogg",
                        "-ss", str(duration * fraction)]
            out = run([*cmd, "-an", "-frames:v", "1", "-vf", "scale=480:480:force_original_aspect_ratio=decrease",
                       "-f", "image2pipe", "-c:v", "mjpeg", "pipe:1"])
            if out:
                frames.append(load_image(out))
        if not frames:
            raise MediaError("decode")
        return frames


def inspect(data, kind, include_frames=None):
    if not HEAVY_JOBS.acquire(blocking=False):
        raise MediaError("busy")
    try:
        frames = video_frames(data) if kind == "video" else [load_image(data)]
        coloured_total = discoloured_total = pixels = 0
        for frame in frames:
            sample = frame.crop((frame.width * .15, frame.height * .15,
                                 frame.width * .85, frame.height * .85))
            sample.thumbnail((160, 160))
            hsv = sample.convert("HSV")
            pixels += hsv.width * hsv.height
            for hue, saturation, value in hsv.get_flattened_data():
                if 8 <= hue <= 100 and saturation >= 55 and value >= 45:
                    coloured_total += 1
                    discoloured_total += hue <= 46
        ratio = round(100 * discoloured_total / max(1, coloured_total))
        preview = io.BytesIO()
        frames[0].thumbnail((640, 640))
        frames[0].save(preview, format="JPEG", quality=79)
        result = preview.getvalue(), {"count": len(frames), "pct": ratio,
                                      "unclear": coloured_total < pixels * .12}
        if include_frames is None:
            return result
        encoded = []
        if include_frames:
            encoded.append(preview.getvalue())
            for frame in frames[1:3]:
                frame.thumbnail((640, 640))
                output = io.BytesIO()
                frame.save(output, format="JPEG", quality=79)
                encoded.append(output.getvalue())
        return (*result, encoded)
    finally:
        HEAVY_JOBS.release()


class ServerSpeech:
    def __init__(self, languages):
        self.languages = tuple(languages)
        self.language_names = tuple(name for entry in languages.values() for name in entry[5])
        directory = os.environ.get("FARM_LANGUAGE_DATA")
        self.detector = None
        if directory:
            from .language_id import SpokenLanguageDetector

            self.detector = SpokenLanguageDetector(directory, languages)

    def transcribe(self, data, language, fallback="en", *, provider="local", language_choice=False):
        key = wispr.configured_key() if provider == "wispr" else ""
        local_available = capabilities()["transcribe"]
        if provider == "wispr" and not (key and FFMPEG):
            raise MediaError("wisprUnavailable")
        if provider == "local" and not local_available:
            raise MediaError("unavailable")
        if not HEAVY_JOBS.acquire(blocking=False):
            raise MediaError("busy")
        try:
            with tempfile.TemporaryDirectory() as temp:
                source, wav_path = Path(temp) / "speech", Path(temp) / "speech.wav"
                source.write_bytes(data)
                cmd = ffmpeg_input(source)
                cmd[6:6] = ["-format_whitelist", "matroska,mov,wav,ogg,mp3"]
                run([*cmd, "-t", "45", "-vn", "-ar", "16000", "-ac", "1",
                     "-c:a", "pcm_s16le", str(wav_path)])
                with wave.open(str(wav_path)) as wav_file:
                    samples = array("h", wav_file.readframes(wav_file.getnframes()))
                if len(samples) < 2500 or max(map(abs, samples)) < 180:
                    return {"text": "", "language": None, "provider": provider}
                if key:
                    try:
                        return wispr.transcribe(wav_path.read_bytes(), language, self.languages, key)
                    except wispr.WisprError:
                        if not local_available:
                            raise MediaError("wisprUnavailable") from None
                if language_choice:
                    return self.transcribe_language_choice(wav_path, samples, fallback)
                return self.transcribe_local(wav_path, samples, language, fallback)
        finally:
            HEAVY_JOBS.release()

    def transcribe_local(self, wav_path, samples, language, fallback):
        if language == "auto" and self.detector:
            language = self.detector.detect(samples) or fallback
            if language == "la":
                # Latin is a known false detection on short farm replies in the local model.
                language = fallback
            if language not in self.languages:
                return {"text": "", "language": language, "provider": "local"}
        return self.decode_whisper(wav_path, samples, language)

    def transcribe_language_choice(self, wav_path, samples, fallback):
        # A single name may be too short to identify the spoken language. Check
        # the same recording under the supported locales until a name is present.
        detected = self.detector.detect(samples) if self.detector else None
        first = {"text": "", "language": None, "provider": "local"}
        for locale in dict.fromkeys((detected, fallback, *self.languages)):
            if locale not in self.languages:
                continue
            result = self.decode_whisper(wav_path, samples, locale, language_choice=True)
            if not first["text"]:
                first = result
            clean = "".join(char if category(char)[0] in "LM" else " "
                            for char in normalize("NFC", result["text"]).lower())
            phrase = f" {' '.join(clean.split())} "
            if any(f" {name} " in phrase for name in self.language_names):
                return result
        return first

    def decode_whisper(self, wav_path, samples, language, *, language_choice=False):
        # Whisper uses 50 encoder steps a second. Leave context for trailing silence
        # without running a full 30-second window on every short reply.
        minimum_context = 384 if language == "en" else 768
        if language_choice:
            minimum_context = 256
        audio_context = min(1500, max(minimum_context, len(samples) // 320 + 128))
        hint = FARM_VOCABULARY.get(language) if not language_choice else None
        domain_hint = ["--prompt", hint] if hint else []
        threads = min(4, os.cpu_count() or 1)
        prefix = wav_path.with_name("transcript")
        run([WHISPER, "-m", str(MODEL), "-f", str(wav_path), "-l", language, "-ng",
             "-t", str(threads), "-ac", str(audio_context), "-oj", "-of", str(prefix),
             "-bs", "2", "-bo", "2", "-tpi", "0.4", "-sns", "-nt", *domain_hint],
            timeout=32 if language_choice else 90)
        try:
            result = json.loads(prefix.with_suffix(".json").read_text(encoding="utf-8", errors="replace"))
        except (OSError, json.JSONDecodeError) as exc:
            raise MediaError("decode") from exc
        text = " ".join(part["text"].strip() for part in result.get("transcription", []))
        if text.startswith(("[", "(", "♪", "♫")) and text.endswith(("]", ")", "♪", "♫")):
            text = ""
        return {"text": text[:1600], "language": result.get("result", {}).get("language"),
                "provider": "local"}

    def synthesize(self, text, voice):
        if not capabilities()["synthesize"]:
            raise MediaError("unavailable")
        wav = run([ESPEAK, "-b", "1", "-s", "150", "-v", f"{voice}+f3", "--stdout", "--stdin"],
                  data=text.encode("utf-8"))
        return run([FFMPEG, "-v", "error", "-f", "wav", "-i", "pipe:0", "-ac", "1",
                    "-c:a", "libmp3lame", "-b:a", "40k", "-f", "mp3", "pipe:1"], data=wav)
