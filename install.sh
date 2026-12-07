#!/usr/bin/env bash
# Install everything Neo needs, once:  ./install.sh   (safe to run again: it skips what's done)
set -euo pipefail
cd "$(dirname "$0")"

LLAMA_VERSION="1a3011cc0c183f184849b5fa4fa15ab0399f17d8"
say() { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }

say "1/4 System packages"
missing=()
for p in python3-venv python3-dev build-essential cmake git curl libportaudio2; do
    dpkg -s "$p" >/dev/null 2>&1 || missing+=("$p")
done
if (( ${#missing[@]} )); then
    sudo apt-get update && sudo apt-get install -y "${missing[@]}"
fi

say "2/4 Python libraries"
[[ -x .venv/bin/python ]] || python3 -m venv .venv
.venv/bin/python -m pip install -q --upgrade pip
.venv/bin/python -m pip install -q -r requirements.txt

say "3/4 LLM server (llama.cpp)"
SERVER=third-party/llama.cpp/build/bin/llama-server
if [[ -x "$SERVER" ]]; then
    echo "already built"
else
    OPTIONS=(-DCMAKE_BUILD_TYPE=Release -DLLAMA_CURL=OFF)
    if nvidia-smi >/dev/null 2>&1 && command -v nvcc >/dev/null; then
        OPTIONS+=(-DGGML_CUDA=ON); echo "building for your NVIDIA GPU (10-30 minutes)"
    else
        echo "no NVIDIA GPU or CUDA toolkit found: building for the CPU (Neo will be slow)"
        echo "(for the GPU: install https://developer.nvidia.com/cuda-downloads, delete third-party/, run again)"
    fi
    mkdir -p third-party/llama.cpp && cd third-party/llama.cpp
    [[ -d .git ]] || { git init -q && git remote add origin https://github.com/ggml-org/llama.cpp; }
    git fetch -q --depth 1 origin "$LLAMA_VERSION" && git checkout -q FETCH_HEAD
    cmake -S . -B build "${OPTIONS[@]}" >/dev/null
    cmake --build build --config Release -j "$(nproc)" --target llama-server
    cd ../..
fi

say "4/4 Models (~4 GB)"
fetch() {   # fetch <url> <file>
    if [[ -f "$2" ]]; then echo "have $(basename "$2")"; return; fi
    mkdir -p "$(dirname "$2")"
    echo "downloading $(basename "$2")"
    curl -L --fail -C - --progress-bar -o "$2.part" "$1"
    mv "$2.part" "$2"
}
HF=https://huggingface.co
fetch "$HF/unsloth/gemma-4-E2B-it-GGUF/resolve/main/gemma-4-E2B-it-Q4_K_M.gguf" models/llm/gemma-4-E2B-it-Q4_K_M.gguf
ln -sfn gemma-4-E2B-it-Q4_K_M.gguf models/llm/model.gguf          # config.yaml points at model.gguf
KOKORO=https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0
fetch "$KOKORO/kokoro-v1.0.onnx" models/tts/kokoro-v1.0.onnx
fetch "$KOKORO/voices-v1.0.bin"  models/tts/voices-v1.0.bin
fetch "https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0/yolox_nano.onnx" models/vision/yolox_nano.onnx
.venv/bin/python -c 'from faster_whisper.utils import download_model; download_model("base.en", cache_dir="models/asr")'

say "Done! Start Neo with:  ./start.sh"