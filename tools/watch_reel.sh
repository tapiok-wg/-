#!/usr/bin/env bash
# Usage: tools/watch_reel.sh <reel-url-or-mp4> [outdir] [fps]
# Downloads a reel (or takes a local video), extracts frames and transcribes speech.
set -euo pipefail
SRC="$1"; OUT="${2:-reel_out}"; FPS="${3:-2}"
mkdir -p "$OUT/frames"
command -v yt-dlp >/dev/null || pip install -q yt-dlp
python3 -c "import faster_whisper" 2>/dev/null || pip install -q faster-whisper
if [[ -f "$SRC" ]]; then cp "$SRC" "$OUT/video.mp4"; else yt-dlp -q -f "b[ext=mp4]/b" -o "$OUT/video.mp4" "$SRC"; fi
ffmpeg -loglevel error -y -i "$OUT/video.mp4" -vf "fps=$FPS,scale=360:-1" "$OUT/frames/f_%03d.jpg"
# Contact sheet: all frames in one picture (6 per row)
ffmpeg -loglevel error -y -i "$OUT/frames/f_%03d.jpg" -vf "tile=6x$(( ( $(ls "$OUT/frames" | wc -l) + 5 ) / 6 ))" -frames:v 1 "$OUT/sheet.jpg" || true
ffmpeg -loglevel error -y -i "$OUT/video.mp4" -vn -ac 1 -ar 16000 "$OUT/audio.wav" 2>/dev/null || echo "no audio"
if [[ -f "$OUT/audio.wav" ]]; then
HF_HUB_DISABLE_XET=1 python3 - "$OUT" <<'PY'
import sys, wave, numpy as np; from faster_whisper import WhisperModel
out=sys.argv[1]; m=WhisperModel("small", compute_type="int8")
w=wave.open(f"{out}/audio.wav"); a=np.frombuffer(w.readframes(w.getnframes()),np.int16).astype(np.float32)/32768
segs,info=m.transcribe(a, vad_filter=True)
n=0
with open(f"{out}/transcript.txt","w") as f:
    f.write(f"# language={info.language} p={info.language_probability:.2f}\n")
    for s in segs: n+=1; f.write(f"[{s.start:5.1f}-{s.end:5.1f}] {s.text.strip()}\n")
    if n==0: f.write("(no speech detected: music/sounds only)\n")
PY
fi
ffprobe -v error -show_entries format=duration -of csv=p=0 "$OUT/video.mp4" | sed 's/^/duration=/'
ls "$OUT/frames" | wc -l | sed 's/^/frames=/'
cat "$OUT/transcript.txt" 2>/dev/null || true
