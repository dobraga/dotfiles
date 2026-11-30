#!/usr/bin/env bash
# Usage: transcribe.sh <url-or-audio-file> [out_dir] [extra whisper-ctranslate2 args...]
# Downloads audio (yt-dlp) if given a URL, then transcribes on GPU (CUDA, float16)
# with automatic CPU int8 fallback. Writes txt, srt, vtt, json (word-level via --word_timestamps True)
# and tsv; prints "txt: <path>" and "srt: <path>" as the last two lines.
set -euo pipefail

SRC=${1:?usage: transcribe.sh <url-or-file> [out_dir] [whisper args...]}
OUT=${2:-$(mktemp -d)}
shift $(( $# >= 2 ? 2 : 1 ))
MODEL=${WHISPER_MODEL:-large-v3-turbo}
mkdir -p "$OUT"

if [[ -f "$SRC" ]]; then
  AUDIO=$SRC
else
  uvx yt-dlp --js-runtimes node --no-playlist -x --audio-format mp3 \
    -o "$OUT/%(id)s.%(ext)s" "$SRC" >&2
  AUDIO=$(ls -t "$OUT"/*.mp3 | head -1)
fi

gpu() { uvx --with nvidia-cublas-cu12 --with nvidia-cudnn-cu12 --from whisper-ctranslate2 "$@"; }
COMMON=(--model "$MODEL" --output_format all --output_dir "$OUT")

if LIBS=$(gpu python -c "import nvidia.cublas.lib as a, nvidia.cudnn.lib as b; print(list(a.__path__)[0]+':'+list(b.__path__)[0])" 2>/dev/null | tail -1) \
   && [[ -n $LIBS ]] \
   && LD_LIBRARY_PATH="$LIBS${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" \
      gpu whisper-ctranslate2 "$AUDIO" "${COMMON[@]}" --device cuda --compute_type float16 "$@" >&2; then
  :
else
  echo "GPU transcription failed, falling back to CPU int8" >&2
  uvx whisper-ctranslate2 "$AUDIO" "${COMMON[@]}" --device cpu --compute_type int8 "$@" >&2
fi

BASE="$OUT/$(basename "${AUDIO%.*}")"
echo "txt: $BASE.txt"
echo "srt: $BASE.srt"
