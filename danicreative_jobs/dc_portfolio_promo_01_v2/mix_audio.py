"""Deterministic 3-Tier Cloud Audio Mixer for DaniCreative.Co (runs on GitHub Actions TL-002).

Reads sfx_cues.json and builds a clean FFmpeg filter_complex graph implementing
STYLE_GUIDE.md Section 5.5:
  - VO: prominent clear broadcast voice (-6 dB peak target)
  - SFX: real recorded Mixkit cues on hero hits (-10 to -20 dB)
  - Music: unique BGM around -20 dB with vocal frequency pocket (1200 Hz, -5 dB)
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


def main() -> int:
    job_dir = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path.cwd()
    out_wav = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else job_dir / "master_mix.wav"
    spec = json.loads((job_dir / "sfx_cues.json").read_text(encoding="utf-8"))

    dur = float(spec["duration_sec"])
    inputs: list[str] = []
    filters: list[str] = []
    mix_labels: list[str] = []

    # Input 0: BGM trimmed to exact duration, vocal pocket carved out, fades applied
    bgm = spec["bgm"]
    inputs.extend(["-i", str(job_dir / bgm["file"])])
    fade_out_start = max(0.0, dur - float(bgm["fade_out_sec"]))
    filters.append(
        f"[0:a]atrim=0:{dur:.3f},asetpts=PTS-STARTPTS,"
        f"aformat=sample_rates=48000:channel_layouts=stereo,"
        f"{bgm['vocal_pocket_eq']},"
        f"volume={bgm['gain_db']}dB,"
        f"afade=t=in:st=0:d={bgm['fade_in_sec']},"
        f"afade=t=out:st={fade_out_start:.3f}:d={bgm['fade_out_sec']}[bgm]"
    )
    mix_labels.append("[bgm]")

    # Input 1: Voiceover delayed to start_sec, broadcast loudnorm + headroom
    vo = spec["vo"]
    inputs.extend(["-i", str(job_dir / vo["file"])])
    vo_delay_ms = int(round(float(vo["start_sec"]) * 1000))
    filters.append(
        f"[1:a]aformat=sample_rates=48000:channel_layouts=stereo,"
        f"highpass=f=85,loudnorm=I=-16:TP=-6:LRA=9,"
        f"volume={vo['gain_db']}dB,"
        f"adelay={vo_delay_ms}|{vo_delay_ms}[vo]"
    )
    mix_labels.append("[vo]")

    # Inputs 2..N: Hero-hit Mixkit SFX cues
    for idx, cue in enumerate(spec.get("sfx", []), start=2):
        inputs.extend(["-i", str(job_dir / cue["file"])])
        delay_ms = int(round(float(cue["at_sec"]) * 1000))
        label = f"sfx{idx}"
        filters.append(
            f"[{idx}:a]aformat=sample_rates=48000:channel_layouts=stereo,"
            f"volume={cue['gain_db']}dB,"
            f"adelay={delay_ms}|{delay_ms}[{label}]"
        )
        mix_labels.append(f"[{label}]")

    n_tracks = len(mix_labels)
    filters.append(
        f"{''.join(mix_labels)}amix=inputs={n_tracks}:duration=longest:dropout_transition=0:normalize=0,"
        f"atrim=0:{dur:.3f},alimiter=limit=0.89:attack=5:release=50[out]"
    )

    cmd = [
        "ffmpeg", "-y",
        *inputs,
        "-filter_complex", ";".join(filters),
        "-map", "[out]",
        "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
        str(out_wav),
    ]
    print(f"Mixing {n_tracks} audio stems -> {out_wav} ({dur}s)")
    subprocess.run(cmd, check=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
