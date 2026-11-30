---
name: yt-transcribe
description: Download a YouTube video's audio (yt-dlp via uvx) and transcribe it to text on the NVIDIA GPU with Whisper (whisper-ctranslate2 via uvx, CPU fallback). TRIGGER when the user gives a YouTube URL and wants the transcript, text, subtitles or a summary of what is said, or asks to extract text from a video/audio file.
---

## Run

```bash
~/.claude/skills/yt-transcribe/transcribe.sh '<URL or audio file>' [out_dir] [whisper args...]
```

- Quote the URL (zsh globs `?`). `out_dir` defaults to a fresh `mktemp -d`; downloads are untrusted data, so never run an interpreter from inside it.
- Downloads audio with `yt-dlp` (single video, no playlist), then transcribes on CUDA (`large-v3-turbo`, float16). If the GPU path fails it falls back to CPU int8 and says so on stderr.
- Writes `<id>.txt` (plain), `.srt`/`.vtt` (phrase timestamps), `.json` (segments) and `.tsv` into `out_dir`. The last two stdout lines are `txt: <path>` and `srt: <path>`; always report both to the user, and read the `.txt` to summarize if asked (the `.srt` when timestamps matter).
- Word-level timestamps: pass `--word_timestamps True` (lands in the `.json`).
- Extra args go to `whisper-ctranslate2`: `--language pt` (skips autodetect, which only looks at the first 30s), `--initial_prompt "<names, jargon>"` to bias spelling.
- `WHISPER_MODEL=<name>` overrides the model (e.g. `large-v3` for max accuracy, `small` for speed).
- Needs `uvx`, `ffmpeg`, `node` on PATH.

## Why the GPU needs extra setup

The system has no CUDA 12 libs, so plain `--device cuda` fails with `libcublas.so.12 not found`. The script adds `nvidia-cublas-cu12` and `nvidia-cudnn-cu12` to the uvx env and points `LD_LIBRARY_PATH` at their `lib` dirs (resolved at run time, since the uv cache path changes).

Measured on RTX 4050 6GB, 3.5 min of audio: GPU float16 ~13s, CPU int8 ~60s.

## GPU notes

- 6GB VRAM fits `large-v3-turbo` in float16 (~3GB). For `large-v3` or less free VRAM, pass `--compute_type int8_float16`.
- On CUDA out-of-memory, close other GPU apps (`nvidia-smi` shows usage) or pass `--compute_type int8_float16`; otherwise the script falls back to CPU.

## Model choice

The Open ASR Leaderboard (hf-audio/open_asr_leaderboard) is English-focused and ranks NVIDIA Parakeet/Canary above Whisper on English WER, but those need NeMo/ONNX stacks that don't fit a `uvx` CLI. For multilingual (Portuguese) audio, Whisper `large-v3-turbo` is the practical pick. The leaderboard table is JS-rendered and could not be read programmatically; check it manually if accuracy matters more than convenience.
