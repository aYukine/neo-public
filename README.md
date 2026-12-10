# Neo

A small AI companion that runs completely on your own computer: no cloud, no API keys.
Talk to it and it talks back, with an animated face in your browser. It can also see through
your webcam and comment on what it notices.

## What you need

- Linux (tested on Ubuntu 22.04)
- An NVIDIA GPU (6 GB+) with the [CUDA toolkit](https://developer.nvidia.com/cuda-downloads) installed
  (it runs without one, but slowly)
- A microphone and speakers (headphones work best), and optionally a webcam
- About 10 GB of free space

## Install

```bash
git clone https://github.com/aYukine/neo-public
cd neo-public
./install.sh
```

This takes 15–45 minutes the first time (it downloads ~4 GB of models and builds the LLM server).
If it gets interrupted, just run it again.

## Run

```
./start.sh
```
Wait for talk to Neo!, then talk. Open http://localhost:8090 to see its face.
Use the buttons to turn the mic, voice or short replies on and off, or go fullscreen.
Press Ctrl-C to stop.

## Customize

Copy settings you want to change from config.yaml into a new file called config.local.yaml
(only the lines you change). For example:

```
name: Max                  # rename it! Real names are easier for it to hear than made-up ones
voice:
  english_voice: am_puck   # other voices: am_michael, af_heart, bm_george, ...
```
To change its personality, edit persona.md.

## Problem

- **It answers itself:** use headphones or lower your volume.  
- **Replies are slow:** check llm-server.log mentions your GPU. If not, install the CUDA toolkit, delete the third-party folder and run ./install.sh again.
- **It doesn't hear you:** run .venv/bin/python -m sounddevice to check your mic is the default.

## Built with

- llama.cpp running Gemma 4 E2B,
- faster-whisper for listening,
- Kokoro for its voice and
- YOLOX for seeing.
- Each model has its own license; Gemma uses the Gemma terms.
