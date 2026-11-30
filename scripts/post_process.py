#!/usr/bin/env python3
"""
Post-Processing Pipeline for Roblox Comedy Shorts
Repo: mhsasn5672-cell/roblox-ai-blender-studio
- Mixes voiceover.mp3 + procedural comic SFX + light comedy BGM
- Syncs & burns bold white, black-outlined top-center YouTube Shorts captions
- Outputs: output/roblox_short.mp4
"""

import os
import re
import sys
import glob
import json
import math
import wave
import shlex
import struct
import random
import shutil
import subprocess

# ---------------------------------------------------------------------------
# PATHS & SCRIPT
# ---------------------------------------------------------------------------
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
ASSETS_DIR = os.path.join(REPO_ROOT, "assets")
OUTPUT_DIR = os.path.join(REPO_ROOT, "output")

RAW_VIDEO_PATH = os.path.join(OUTPUT_DIR, "raw_video.mp4")
BEATS_META_PATH = os.path.join(OUTPUT_DIR, "beats.json")
SFX_DIR = os.path.join(OUTPUT_DIR, "_sfx")
CAPTIONS_ASS_PATH = os.path.join(OUTPUT_DIR, "captions.ass")
FINAL_VIDEO_PATH = os.path.join(OUTPUT_DIR, "roblox_short.mp4")

SAMPLE_RATE = 44100

STORY_SENTENCES = [
    'I caught a falling bookshelf with my bare hands, and Madison screamed, "Get your hands off my reserved shelf!"',
    'I just stared. Bob was fast asleep under it, and the whole shelf was tipping at his nose.',
    'She grabbed the other side and yanked, and the books slid off one inch above his face.',
    'I smiled. "You know, it\'s impressive. You reserved a shelf in a place where every shelf is free."',
    'She screamed, "Be quiet! This is a library!" at the top of her lungs.',
    'I nodded. "That shelf isn\'t reserved, Madison. You\'re just shelfish."',
    'Her face turned redder than the overdue stamp. She hugged her side of the shelf and yelled, "Mine!"',
    'Then the librarian slowly lowered her glasses and whispered, "Madison, you don\'t reserve that shelf. You owe it 214 books."',
    'Madison turned pale and bolted out the door, and the librarian chased her with a receipt.',
    'Bob finally woke up and said, "What did I miss?"',
    'I set the shelf back up and shrugged. "Nothing. Just somebody being shelfish."',
]

# Normalized timing anchors matching the story beats (fallback if beats.json absent)
DEFAULT_BEAT_FRACTIONS = {
    "beat1_catch_start": 0.000,
    "beat1_madison_scream": 0.055,
    "beat2_bob_asleep": 0.117,
    "beat3_yank_books": 0.228,
    "beat4_narrator_smile": 0.333,
    "beat5_madison_library": 0.438,
    "beat6_shelfish_pun": 0.525,
    "beat7_red_mine": 0.586,
    "beat8_librarian": 0.698,
    "beat9_pale_chase": 0.821,
    "beat10_bob_wake": 0.920,
    "beat11_shrug_end": 0.952,
}


# ---------------------------------------------------------------------------
# FILE & MEDIA PROBE HELPERS
# ---------------------------------------------------------------------------
def find_voiceover_path():
    candidates = [
        os.path.join(REPO_ROOT, "voiceover.mp3"),
        os.path.join(ASSETS_DIR, "voiceover.mp3"),
        os.path.join(REPO_ROOT, "audio", "voiceover.mp3"),
        os.path.join(REPO_ROOT, "input", "voiceover.mp3"),
    ]
    for path in candidates:
        if os.path.isfile(path):
            return path
    found = glob.glob(os.path.join(REPO_ROOT, "**", "voiceover.mp3"), recursive=True)
    if found:
        return found[0]
    raise FileNotFoundError("voiceover.mp3 not found in repository!")


def probe_duration(media_path):
    res = subprocess.run(
        [
            "ffprobe",
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            media_path,
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return float(res.stdout.strip())


def detect_speech_bounds(mp3_path, total_duration):
    """Uses ffmpeg silencedetect to find exact voice start/end timestamps."""
    res = subprocess.run(
        [
            "ffmpeg",
            "-i", mp3_path,
            "-af", "silencedetect=noise=-34dB:d=0.18",
            "-f", "null", "-",
        ],
        capture_output=True,
        text=True,
    )
    silences = []
    cur_start = None
    for line in res.stderr.splitlines():
        m_start = re.search(r"silence_start:\s*([0-9.]+)", line)
        m_end = re.search(r"silence_end:\s*([0-9.]+)", line)
        if m_start:
            cur_start = float(m_start.group(1))
        elif m_end and cur_start is not None:
            silences.append((cur_start, float(m_end.group(1))))
            cur_start = None
    if cur_start is not None:
        silences.append((cur_start, total_duration))

    speech_start = 0.05
    speech_end = max(total_duration - 0.10, 0.5)
    if silences and silences[0][0] < 0.15:
        speech_start = min(silences[0][1], total_duration * 0.15)
    if silences and silences[-1][1] >= total_duration - 0.15:
        speech_end = max(silences[-1][0], speech_start + 1.0)

    return speech_start, speech_end, silences


# ---------------------------------------------------------------------------
# PROCEDURAL COMIC SOUND EFFECTS & LIGHT BGM SYNTHESIZER (STEREO 44.1KHZ WAV)
# ---------------------------------------------------------------------------
def write_stereo_wav(filepath, samples_float):
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    pcm = bytearray()
    for s in samples_float:
        clamped = max(-0.98, min(0.98, s))
        val = int(clamped * 32767.0)
        pcm.extend(struct.pack("<hh", val, val))
    with wave.open(filepath, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(bytes(pcm))


def synth_vine_boom(filepath):
    dur = 0.95
    n = int(SAMPLE_RATE * dur)
    out = []
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        freq = 36.0 + 95.0 * math.exp(-t * 14.0)
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        env = min(1.0, t / 0.008) * math.exp(-t * 3.8)
        raw = math.sin(phase) + 0.35 * math.sin(2.0 * phase)
        sat = math.tanh(raw * 1.9) * env * 0.92
        out.append(sat)
    write_stereo_wav(filepath, out)


def synth_whoosh(filepath):
    dur = 0.30
    n = int(SAMPLE_RATE * dur)
    rng = random.Random(101)
    out = []
    lp = 0.0
    prev = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        norm = t / dur
        env = math.sin(math.pi * norm) ** 1.3
        noise = rng.uniform(-1.0, 1.0)
        # Dynamic bandpass sweep
        alpha_lp = 0.06 + 0.38 * math.sin(math.pi * norm)
        lp = lp + alpha_lp * (noise - lp)
        hp = lp - prev * 0.88
        prev = lp
        out.append(math.tanh(hp * 2.4) * env * 0.72)
    write_stereo_wav(filepath, out)


def synth_impact_thud(filepath):
    dur = 0.42
    n = int(SAMPLE_RATE * dur)
    rng = random.Random(202)
    out = []
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        freq = 44.0 + 140.0 * math.exp(-t * 28.0)
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        thud = math.sin(phase) * math.exp(-t * 11.0)
        rattle = rng.uniform(-1.0, 1.0) * math.exp(-t * 22.0) * 0.45
        env = min(1.0, t / 0.003)
        out.append(math.tanh((thud + rattle) * 1.6) * env * 0.90)
    write_stereo_wav(filepath, out)


def synth_boing(filepath):
    dur = 0.55
    n = int(SAMPLE_RATE * dur)
    out = []
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        wobble = math.sin(2.0 * math.pi * 16.0 * t) * 75.0 * math.exp(-t * 3.5)
        freq = 240.0 + 260.0 * (1.0 - math.exp(-t * 8.0)) + wobble
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        env = min(1.0, t / 0.01) * math.exp(-t * 4.5)
        sig = (math.sin(phase) + 0.3 * math.sin(2.0 * phase)) * env * 0.70
        out.append(sig)
    write_stereo_wav(filepath, out)


def synth_angry_sting(filepath):
    dur = 0.50
    n = int(SAMPLE_RATE * dur)
    out = []
    p1 = p2 = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        f1 = 380.0 + 480.0 * (t / dur)
        f2 = f1 * 1.414
        p1 += 2.0 * math.pi * f1 / SAMPLE_RATE
        p2 += 2.0 * math.pi * f2 / SAMPLE_RATE
        env = min(1.0, t / 0.015) * math.exp(-t * 4.2)
        sig = math.tanh((math.sin(p1) + 0.6 * math.sin(p2)) * 1.4) * env * 0.55
        out.append(sig)
    write_stereo_wav(filepath, out)


def synth_chime_ding(filepath):
    dur = 0.65
    n = int(SAMPLE_RATE * dur)
    out = []
    for i in range(n):
        t = i / SAMPLE_RATE
        env = min(1.0, t / 0.005) * math.exp(-t * 5.2)
        sig = (
            0.65 * math.sin(2.0 * math.pi * 1318.5 * t)
            + 0.35 * math.sin(2.0 * math.pi * 1975.5 * t)
        ) * env * 0.65
        out.append(sig)
    write_stereo_wav(filepath, out)


def synth_comedy_bgm(filepath, total_duration):
    """Playful staccato pizzicato comedy loop matching upbeat Roblox shorts."""
    n = int(SAMPLE_RATE * (total_duration + 0.5))
    out = [0.0] * n
    bpm = 128.0
    beat_sec = 60.0 / bpm
    # C5, E5, G5, A4, F5, D5, G4, E5 bouncy pattern + bass
    melody = [523.25, 659.25, 783.99, 440.00, 698.46, 587.33, 392.00, 659.25]
    bass = [130.81, 130.81, 110.00, 110.00, 174.61, 146.83, 196.00, 130.81]

    step_sec = beat_sec * 0.5
    num_steps = int((total_duration + 0.5) / step_sec) + 1
    for step in range(num_steps):
        t0 = step * step_sec
        idx0 = int(t0 * SAMPLE_RATE)
        mf = melody[step % len(melody)]
        bf = bass[step % len(bass)]
        note_len = int(SAMPLE_RATE * 0.19)
        for j in range(note_len):
            pos = idx0 + j
            if pos >= n:
                break
            lt = j / SAMPLE_RATE
            env_m = min(1.0, lt / 0.006) * math.exp(-lt * 16.0)
            env_b = min(1.0, lt / 0.008) * math.exp(-lt * 10.0)
            m_wave = (math.sin(2.0 * math.pi * mf * lt) + 0.25 * math.sin(4.0 * math.pi * mf * lt)) * env_m * 0.25
            b_wave = math.sin(2.0 * math.pi * bf * lt) * env_b * 0.30 if step % 2 == 0 else 0.0
            out[pos] += m_wave + b_wave

    write_stereo_wav(filepath, out)


def prepare_sfx_files(total_duration):
    os.makedirs(SFX_DIR, exist_ok=True)
    sfx_map = {
        "boom": os.path.join(SFX_DIR, "vine_boom.wav"),
        "whoosh": os.path.join(SFX_DIR, "whoosh.wav"),
        "thud": os.path.join(SFX_DIR, "impact_thud.wav"),
        "boing": os.path.join(SFX_DIR, "boing.wav"),
        "sting": os.path.join(SFX_DIR, "angry_sting.wav"),
        "ding": os.path.join(SFX_DIR, "chime_ding.wav"),
        "bgm": os.path.join(SFX_DIR, "bgm_comedy.wav"),
    }
    synth_vine_boom(sfx_map["boom"])
    synth_whoosh(sfx_map["whoosh"])
    synth_impact_thud(sfx_map["thud"])
    synth_boing(sfx_map["boing"])
    synth_angry_sting(sfx_map["sting"])
    synth_chime_ding(sfx_map["ding"])
    synth_comedy_bgm(sfx_map["bgm"], total_duration)
    return sfx_map


# ---------------------------------------------------------------------------
# CAPTION SYNC & VIRAL TOP-CENTER ASS SUBTITLE GENERATOR
# ---------------------------------------------------------------------------
def pick_bold_font_name():
    preferred = ["Impact", "Komika Axis", "Montserrat ExtraBold", "DejaVu Sans", "Liberation Sans", "Ubuntu"]
    try:
        res = subprocess.run(["fc-list", ":", "family"], capture_output=True, text=True)
        installed = res.stdout.lower()
        for font in preferred:
            if font.lower() in installed:
                return font
    except Exception:
        pass
    return "DejaVu Sans"


def format_ass_time(sec):
    sec = max(0.0, sec)
    cs_total = int(round(sec * 100.0))
    cs = cs_total % 100
    s_total = cs_total // 100
    s = s_total % 60
    m_total = s_total // 60
    m = m_total % 60
    h = m_total // 60
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def build_word_timings_whisper(mp3_path):
    """Optional high-precision word alignment if faster_whisper or whisper is available."""
    try:
        from faster_whisper import WhisperModel
        model = WhisperModel("tiny", device="cpu", compute_type="int8")
        segments, _ = model.transcribe(mp3_path, word_timestamps=True)
        words = []
        for seg in segments:
            if seg.words:
                for w in seg.words:
                    txt = w.word.strip()
                    if txt:
                        words.append((txt, float(w.start), float(w.end)))
        if len(words) >= 20:
            print(f"[INFO] Aligned {len(words)} words via faster-whisper.")
            return words
    except Exception:
        pass
    return None


def align_script_words_proportional(mp3_path, total_duration):
    """
    Maps the exact script words cleanly onto the detected spoken interval
    using character-weight + punctuation pause weighting.
    """
    speech_start, speech_end, _ = detect_speech_bounds(mp3_path, total_duration)
    active_dur = max(speech_end - speech_start, 1.0)

    raw_tokens = " ".join(STORY_SENTENCES).split()
    weights = []
    for tok in raw_tokens:
        clean_len = max(len(re.sub(r"[^A-Za-z0-9]", "", tok)), 1)
        w = 0.22 + 0.085 * clean_len
        if tok.endswith((".", "!", "?", '."', '!"', '?"')):
            w += 0.34
        elif tok.endswith((",", ',"')):
            w += 0.16
        weights.append(w)

    total_weight = sum(weights)
    aligned = []
    cursor = speech_start
    for tok, w in zip(raw_tokens, weights):
        dur = active_dur * (w / total_weight)
        aligned.append((tok, cursor, cursor + dur))
        cursor += dur
    return aligned


def chunk_words_viral(word_timings):
    """Groups words into punchy 1-2 word uppercase Shorts chunks."""
    chunks = []
    i = 0
    n = len(word_timings)
    while i < n:
        w1, s1, e1 = word_timings[i]
        clean1 = w1.strip('"').upper()
        # Keep dramatic single-word punchlines alone or pair short adjacent words
        is_end1 = w1.endswith((".", "!", "?", '."', '!"', '?"', ",", ',"'))
        if i + 1 < n and not is_end1 and len(clean1) <= 7:
            w2, s2, e2 = word_timings[i + 1]
            clean2 = w2.strip('"').upper()
            if len(clean1) + 1 + len(clean2) <= 13:
                chunks.append((f"{clean1} {clean2}", s1, e2))
                i += 2
                continue
        chunks.append((clean1, s1, e1))
        i += 1
    return chunks


def generate_ass_subtitles(mp3_path, total_duration, ass_path):
    # Prefer exact script text aligned cleanly; use whisper if available for timing guide
    word_timings = align_script_words_proportional(mp3_path, total_duration)
    whisper_words = build_word_timings_whisper(mp3_path)
    if whisper_words and abs(len(whisper_words) - len(word_timings)) <= 12:
        # Transfer whisper timestamps smoothly when word counts closely match
        mapped = []
        ratio = len(whisper_words) / len(word_timings)
        for idx, (tok, _, _) in enumerate(word_timings):
            wi = min(int(idx * ratio), len(whisper_words) - 1)
            _, ws, we = whisper_words[wi]
            mapped.append((tok, ws, max(we, ws + 0.08)))
        # Ensure monotonic non-overlapping order
        for idx in range(len(mapped) - 1):
            t, s, e = mapped[idx]
            _, ns, _ = mapped[idx + 1]
            if e > ns:
                mapped[idx] = (t, s, max(s + 0.05, ns))
        word_timings = mapped

    chunks = chunk_words_viral(word_timings)
    font_name = pick_bold_font_name()
    print(f"[INFO] Caption font selected: {font_name} | Total chunks: {len(chunks)}")

    header = f"""[Script Info]
Title: Roblox Shorts Captions
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: TopViral,{font_name},96,&H00FFFFFF,&H00FFFFFF,&H00000000,&H90000000,-1,0,0,0,100,100,1.5,0,1,11,4,8,60,60,230,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]
    for idx, (text, start_s, end_s) in enumerate(chunks):
        if idx + 1 < len(chunks):
            end_s = min(end_s, chunks[idx + 1][1])
        end_s = max(end_s, start_s + 0.08)
        escaped = text.replace("{", "(").replace("}", ")")
        # Subtle punchy pop-in matching viral Roblox Shorts captions
        pop_tag = r"{\fscx92\fscy92\t(0,55,\fscx108\fscy108)\t(55,115,\fscx100\fscy100)}"
        lines.append(
            f"Dialogue: 0,{format_ass_time(start_s)},{format_ass_time(end_s)},TopViral,,0,0,0,,{pop_tag}{escaped}\n"
        )

    os.makedirs(os.path.dirname(ass_path), exist_ok=True)
    with open(ass_path, "w", encoding="utf-8") as f:
        f.writelines(lines)
    return ass_path


# ---------------------------------------------------------------------------
# FINAL FFMPEG COMPOSITING (AUDIO MIX + SFX + TOP CAPTIONS)
# ---------------------------------------------------------------------------
def load_beat_times(total_duration):
    if os.path.isfile(BEATS_META_PATH):
        try:
            with open(BEATS_META_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            if "beats" in data:
                return {k: float(v) for k, v in data["beats"].items()}
        except Exception:
            pass
    return {k: v * total_duration for k, v in DEFAULT_BEAT_FRACTIONS.items()}


def compose_final_short(raw_video, mp3_path, sfx_map, beats, ass_path, out_path):
    # Exact comic SFX cue sheet matched to story beats & camera cuts
    sfx_events = [
        (sfx_map["thud"],   max(0.02, beats["beat1_catch_start"]), 0.90),
        (sfx_map["boom"],   beats["beat1_madison_scream"],         0.75),
        (sfx_map["whoosh"], beats["beat2_bob_asleep"],             0.65),
        (sfx_map["thud"],   beats["beat3_yank_books"] + 0.18,      0.85),
        (sfx_map["whoosh"], beats["beat3_yank_books"],             0.65),
        (sfx_map["whoosh"], beats["beat4_narrator_smile"],         0.55),
        (sfx_map["boom"],   beats["beat5_madison_library"],        0.80),
        (sfx_map["boom"],   beats["beat6_shelfish_pun"] + 0.35,    0.85),
        (sfx_map["sting"],  beats["beat7_red_mine"],               0.65),
        (sfx_map["ding"],   beats["beat8_librarian"] + 0.25,       0.75),
        (sfx_map["boom"],   beats["beat8_librarian"] + 2.40,       0.80),
        (sfx_map["whoosh"], beats["beat9_pale_chase"],             0.80),
        (sfx_map["boing"],  beats["beat10_bob_wake"],              0.75),
        (sfx_map["boom"],   beats["beat11_shrug_end"] + 0.40,      0.85),
    ]

    cmd = ["ffmpeg", "-y", "-i", raw_video, "-i", mp3_path, "-i", sfx_map["bgm"]]
    for sfx_path, _, _ in sfx_events:
        cmd.extend(["-i", sfx_path])

    filter_parts = [
        "[1:a]aformat=sample_rates=44100:channel_layouts=stereo,volume=1.35[vo]",
        "[2:a]aformat=sample_rates=44100:channel_layouts=stereo,volume=0.14[bgm]",
    ]
    mix_inputs = ["[vo]", "[bgm]"]

    for idx, (_, ts, vol) in enumerate(sfx_events):
        in_idx = 3 + idx
        delay_ms = max(0, int(round(ts * 1000)))
        lbl = f"sfx{idx}"
        filter_parts.append(
            f"[{in_idx}:a]aformat=sample_rates=44100:channel_layouts=stereo,adelay={delay_ms}|{delay_ms},volume={vol:.2f}[{lbl}]"
        )
        mix_inputs.append(f"[{lbl}]")

    total_audio_streams = len(mix_inputs)
    filter_parts.append(
        f"{''.join(mix_inputs)}amix=inputs={total_audio_streams}:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.95[aout]"
    )

    # Use relative path inside ffmpeg ass= filter to prevent Windows/Unix colon escaping issues
    rel_ass = os.path.relpath(ass_path, os.getcwd()).replace("\\", "/")
    filter_parts.append(f"[0:v]ass='{rel_ass}'[vout]")

    filter_complex = ";".join(filter_parts)
    cmd.extend([
        "-filter_complex", filter_complex,
        "-map", "[vout]",
        "-map", "[aout]",
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", "18",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-movflags", "+faststart",
        "-shortest",
        out_path,
    ])

    print("[INFO] Running ffmpeg final composite...")
    print(" ", " ".join(shlex.quote(c) for c in cmd[:12]), "...")
    subprocess.run(cmd, check=True)


def main():
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise RuntimeError("ffmpeg and ffprobe must be installed and on PATH.")
    if not os.path.isfile(RAW_VIDEO_PATH):
        raise FileNotFoundError(f"Raw video not found: {RAW_VIDEO_PATH}. Run render_roblox_scene.py first.")

    mp3_path = find_voiceover_path()
    vo_duration = probe_duration(mp3_path)
    vid_duration = probe_duration(RAW_VIDEO_PATH)
    total_duration = min(vo_duration, vid_duration) if vid_duration > 1.0 else vo_duration

    print(f"[INFO] Voiceover: {mp3_path} ({vo_duration:.2f}s) | Raw Video: {vid_duration:.2f}s")

    sfx_map = prepare_sfx_files(vo_duration)
    beats = load_beat_times(vo_duration)
    generate_ass_subtitles(mp3_path, vo_duration, CAPTIONS_ASS_PATH)

    compose_final_short(
        raw_video=RAW_VIDEO_PATH,
        mp3_path=mp3_path,
        sfx_map=sfx_map,
        beats=beats,
        ass_path=CAPTIONS_ASS_PATH,
        out_path=FINAL_VIDEO_PATH,
    )
    print(f"[SUCCESS] Final YouTube Short created at: {FINAL_VIDEO_PATH}")


if __name__ == "__main__":
    main()
