"""Department 3: Studio Engine — ElevenLabs 11-key rotation + Edge-TTS fallback + Whisper + 1080x1920 60fps FFmpeg."""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import subprocess
import textwrap
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import requests
from PIL import Image, ImageDraw, ImageFont

from core.auto_learn import log_mistake_and_adapt
from core.config import OUTPUT_DIR, TEMP_DIR, get_elevenlabs_keys


@dataclass
class RenderedMedia:
    video_path: Path
    cover_path: Path
    audio_path: Path
    duration_sec: float
    tts_engine: str
    captions: list[dict[str, Any]]


def _find_ffmpeg() -> str:
    env_ff = os.getenv("FFMPEG_PATH", "").strip()
    if env_ff and Path(env_ff).exists():
        return env_ff
    sys_ff = shutil.which("ffmpeg")
    if sys_ff:
        return sys_ff
    local_static = Path(r"C:\Users\being\.gemini\antigravity\scratch\viral-reel-2d\node_modules\ffmpeg-static\ffmpeg.exe")
    if local_static.exists():
        return str(local_static)
    return "ffmpeg"


def _synthesize_elevenlabs(text: str, out_mp3: Path) -> bool:
    """Try each configured ElevenLabs API key in rotation until one succeeds."""
    keys = get_elevenlabs_keys()
    voice_id = os.getenv("ELEVENLABS_VOICE_ID", "").strip() or "nPczCjzI2devNBz1zQrb"
    if not keys:
        return False

    for idx, key in enumerate(keys, start=1):
        try:
            resp = requests.post(
                f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}",
                headers={"xi-api-key": key, "Content-Type": "application/json"},
                json={
                    "text": text,
                    "model_id": "eleven_multilingual_v2",
                    "voice_settings": {
                        "stability": 0.34,
                        "similarity_boost": 0.78,
                        "style": 0.45,
                        "use_speaker_boost": True,
                    },
                },
                timeout=45,
            )
            if resp.status_code == 200 and len(resp.content) > 2000:
                out_mp3.write_bytes(resp.content)
                return True
        except Exception as exc:
            log_mistake_and_adapt("studio_engine", f"ElevenLabs key #{idx} error: {exc}", "Rotated to next key")
    return False


async def _synthesize_edge_tts_async(text: str, out_mp3: Path) -> None:
    import edge_tts

    communicate = edge_tts.Communicate(text, voice="hi-IN-MadhurNeural", rate="+12%", pitch="-2Hz")
    await communicate.save(str(out_mp3))


def generate_voiceover(text: str, slug: str) -> tuple[Path, str]:
    """Generate expressive voiceover via ElevenLabs pool, falling back to free Edge-TTS."""
    raw_mp3 = TEMP_DIR / f"{slug}_voice.mp3"
    if _synthesize_elevenlabs(text, raw_mp3):
        return raw_mp3, "elevenlabs"

    try:
        asyncio.run(_synthesize_edge_tts_async(text, raw_mp3))
        return raw_mp3, "edge-tts"
    except Exception as exc:
        log_mistake_and_adapt("studio_engine", f"Edge-TTS failed: {exc}", "Generated silent fallback tone")
        wav_path = TEMP_DIR / f"{slug}_voice.wav"
        sr = 24000
        samples = np.zeros(sr * 15, dtype=np.int16)
        with wave.open(str(wav_path), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            wf.writeframes(samples.tobytes())
        return wav_path, "silent-fallback"


def extract_word_timestamps(audio_path: Path, script_text: str, duration_sec: float) -> list[dict[str, Any]]:
    """Run faster-whisper if available, otherwise distribute words proportionally."""
    try:
        from faster_whisper import WhisperModel

        model = WhisperModel("tiny", device="cpu", compute_type="int8")
        segments, _ = model.transcribe(str(audio_path), word_timestamps=True)
        words: list[dict[str, Any]] = []
        for seg in segments:
            for w in getattr(seg, "words", []) or []:
                words.append({"word": w.word.strip(), "start": round(w.start, 2), "end": round(w.end, 2)})
        if words:
            return words
    except Exception:
        pass

    tokens = script_text.split()
    step = max(duration_sec / max(len(tokens), 1), 0.15)
    return [
        {"word": tok, "start": round(i * step, 2), "end": round((i + 1) * step, 2)}
        for i, tok in enumerate(tokens)
    ]


def _build_sfx_bed(duration_sec: float, out_wav: Path) -> None:
    """Synthesize subtle cyber-pop/whoosh SFX cues + ambient pulse cleanly in pure numpy."""
    sr = 24000
    total_samples = max(int(duration_sec * sr), sr)
    buf = np.zeros(total_samples, dtype=np.float32)

    for sec in range(0, int(duration_sec), 3):
        idx = int(sec * sr)
        n_pop = min(int(0.08 * sr), total_samples - idx)
        if n_pop > 10:
            t = np.linspace(0, 0.08, n_pop, endpoint=False)
            pop = np.sin(2 * np.pi * (420 - 240 * t / 0.08) * t) * np.exp(-35 * t) * 0.18
            buf[idx : idx + n_pop] += pop

    pcm = np.clip(buf * 32767, -32768, 32767).astype(np.int16)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Load a crisp TrueType font across Ubuntu GitHub Actions and Windows."""
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/segoeui.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _render_scene_cards(
    caption_lines: list[str], topic: str, slug: str, video_format: str = "short"
) -> list[Path]:
    """Create crisp, large-font 2D editorial cards (1080x1920 vertical or 1920x1080 long-form)."""
    cards: list[Path] = []
    is_long = video_format == "long"
    width, height = (1920, 1080) if is_long else (1080, 1920)
    lines = caption_lines or [topic[:60], "FREE AI WORKFLOW", "NEXTLEVEL AI"]
    palettes = [
        ("#070B14", "#00F0FF", "#F8FAFC"),
        ("#110918", "#FF2A4B", "#F8FAFC"),
        ("#06130F", "#22C55E", "#F8FAFC"),
        ("#0B1020", "#FACC15", "#F8FAFC"),
    ]
    font_tag = _load_font(34 if is_long else 32)
    font_main = _load_font(68 if is_long else 62)
    font_sub = _load_font(32 if is_long else 28)

    for idx, line in enumerate(lines):
        bg, accent, fg = palettes[idx % len(palettes)]
        img = Image.new("RGB", (width, height), bg)
        draw = ImageDraw.Draw(img)
        for y in range(0, height, 80):
            draw.line([(0, y), (width, y)], fill="#141C2B", width=1)
        for x in range(0, width, 80):
            draw.line([(x, 0), (x, height)], fill="#141C2B", width=1)

        box = [130, 140, 1790, 940] if is_long else [70, 480, 1010, 1420]
        draw.rounded_rectangle(box, radius=40, fill="#0F172A", outline=accent, width=6)

        pill = [box[0] + 55, box[1] + 55, box[0] + 540, box[1] + 125]
        draw.rounded_rectangle(pill, radius=20, fill=accent)
        draw.text((pill[0] + 24, pill[1] + 16), f"NEXTLEVEL AI  •  STEP {idx + 1}/{len(lines)}", fill="#050810", font=font_tag)

        wrapped = textwrap.fill(line.strip(), width=34 if is_long else 22)
        draw.multiline_text((box[0] + 55, box[1] + 200), wrapped, fill=fg, font=font_main, spacing=18)

        topic_line = textwrap.fill(topic.strip(), width=54 if is_long else 34)
        draw.multiline_text((box[0] + 55, box[3] - 160), topic_line, fill="#94A3B8", font=font_sub, spacing=10)

        prog_w = int((box[2] - box[0] - 110) * ((idx + 1) / max(len(lines), 1)))
        draw.rounded_rectangle([box[0] + 55, box[3] - 48, box[2] - 55, box[3] - 30], radius=9, fill="#1E293B")
        draw.rounded_rectangle([box[0] + 55, box[3] - 48, box[0] + 55 + prog_w, box[3] - 30], radius=9, fill=accent)

        card_path = TEMP_DIR / f"{slug}_card_{idx:02d}.png"
        img.save(card_path)
        cards.append(card_path)
    return cards


def _write_srt(captions: list[dict[str, Any]], srt_path: Path, words_per_chunk: int = 4) -> None:
    """Write a clean .srt subtitle file grouped in punchy 3-4 word chunks."""
    def _fmt(sec: float) -> str:
        ms = int(round((sec % 1) * 1000))
        s = int(sec) % 60
        m = (int(sec) // 60) % 60
        h = int(sec) // 3600
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

    lines: list[str] = []
    idx = 1
    for i in range(0, len(captions), words_per_chunk):
        chunk = captions[i : i + words_per_chunk]
        if not chunk:
            continue
        start = float(chunk[0]["start"])
        end = max(float(chunk[-1]["end"]), start + 0.25)
        text = " ".join(str(w["word"]) for w in chunk).strip()
        if text:
            lines.extend([str(idx), f"{_fmt(start)} --> {_fmt(end)}", text, ""])
            idx += 1
    srt_path.write_text("\n".join(lines), encoding="utf-8")


def render_vertical_video(
    script_text: str,
    caption_lines: list[str],
    topic: str,
    slug: str,
    fps: int = 60,
    video_format: str = "short",
) -> RenderedMedia:
    """Assemble voiceover, SFX bed, active 2D zoompan motion & synced captions via FFmpeg."""
    ffmpeg = _find_ffmpeg()
    voice_path, tts_engine = generate_voiceover(script_text, slug)
    duration_sec = max(len(script_text.split()) / 2.6, 12.0)

    sfx_wav = TEMP_DIR / f"{slug}_sfx.wav"
    _build_sfx_bed(duration_sec, sfx_wav)

    mixed_wav = TEMP_DIR / f"{slug}_mixed.wav"
    subprocess.run(
        [
            ffmpeg,
            "-y",
            "-i",
            str(voice_path),
            "-i",
            str(sfx_wav),
            "-filter_complex",
            "[0:a]silenceremove=stop_periods=-1:stop_duration=0.25:stop_threshold=-40dB[v];"
            "[v][1:a]amix=inputs=2:duration=first:weights=1 0.35[a]",
            "-map",
            "[a]",
            str(mixed_wav),
        ],
        capture_output=True,
        check=False,
    )
    final_audio = mixed_wav if mixed_wav.exists() else voice_path

    width, height = (1920, 1080) if video_format == "long" else (1080, 1920)
    cards = _render_scene_cards(caption_lines, topic, slug, video_format=video_format)
    list_file = TEMP_DIR / f"{slug}_cards.txt"
    per_card = max(duration_sec / len(cards), 1.8)
    list_lines: list[str] = []
    for c in cards:
        list_lines.append(f"file '{c.as_posix()}'")
        list_lines.append(f"duration {per_card:.2f}")
    list_lines.append(f"file '{cards[-1].as_posix()}'")
    list_file.write_text("\n".join(list_lines), encoding="utf-8")

    captions = extract_word_timestamps(final_audio, script_text, duration_sec)
    (TEMP_DIR / f"{slug}_captions.json").write_text(json.dumps(captions, indent=2), encoding="utf-8")
    srt_path = TEMP_DIR / f"{slug}.srt"
    _write_srt(captions, srt_path)

    out_mp4 = OUTPUT_DIR / f"{slug}.mp4"
    srt_esc = srt_path.as_posix().replace(":", r"\:")
    vf_chain = (
        f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
        f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,"
        f"zoompan=z='min(zoom+0.0008,1.08)':d=1:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={width}x{height}:fps={fps},"
        f"subtitles='{srt_esc}':force_style='FontSize=20,PrimaryColour=&H00FFE600,OutlineColour=&H00000000,BorderStyle=1,Outline=2,Alignment=2,MarginV=65'"
    )
    proc = subprocess.run(
        [
            ffmpeg,
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(list_file),
            "-i",
            str(final_audio),
            "-vf",
            vf_chain,
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "20",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-shortest",
            str(out_mp4),
        ],
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0 or not out_mp4.exists():
        subprocess.run(
            [
                ffmpeg,
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(list_file),
                "-i",
                str(final_audio),
                "-vf",
                f"fps={fps},scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2",
                "-c:v",
                "libx264",
                "-preset",
                "fast",
                "-crf",
                "20",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-shortest",
                str(out_mp4),
            ],
            capture_output=True,
            check=False,
        )

    cover_path = OUTPUT_DIR / f"{slug}_cover.jpg"
    cover_img = Image.new("RGB", (width, height), "#07090F")
    cdraw = ImageDraw.Draw(cover_img)
    cbox = [110, 110, 1810, 970] if video_format == "long" else [70, 280, 1010, 1640]
    cdraw.rounded_rectangle(cbox, radius=48, fill="#0F172A", outline="#00F0FF", width=8)
    cdraw.rounded_rectangle([cbox[0] + 55, cbox[1] + 55, cbox[0] + 560, cbox[1] + 135], radius=24, fill="#FF2A4B")
    cdraw.text((cbox[0] + 85, cbox[1] + 75), "NEXTLEVEL AI  •  INDIA", fill="#FFFFFF", font=_load_font(36))
    hook_txt = textwrap.fill((caption_lines[0] if caption_lines else topic).strip(), width=30 if video_format == "long" else 19)
    cdraw.multiline_text((cbox[0] + 55, cbox[1] + 210), hook_txt, fill="#FFE600", font=_load_font(74 if video_format == "long" else 68), spacing=20)
    sub_txt = textwrap.fill(topic.strip(), width=44 if video_format == "long" else 28)
    cdraw.multiline_text((cbox[0] + 55, cbox[3] - 210), sub_txt, fill="#E2E8F0", font=_load_font(38 if video_format == "long" else 34), spacing=14)
    cover_img.save(cover_path, quality=92)

    return RenderedMedia(
        video_path=out_mp4,
        cover_path=cover_path,
        audio_path=final_audio,
        duration_sec=round(duration_sec, 2),
        tts_engine=tts_engine,
        captions=captions,
    )
