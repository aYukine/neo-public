import queue
import threading
from collections import deque
from pathlib import Path
import time

import numpy as np
import sounddevice as sd

RATE = 16000     # samples per second: what the voice detector and Whisper want
FRAME = 512      # samples per chunk = 32 ms: what the voice detector wants


class VoiceDetector:
    """Silero VAD: 512 samples in, 'how likely is this a voice' (0..1) out."""

    def __init__(self):
        import faster_whisper
        import onnxruntime as ort
        model = sorted((Path(faster_whisper.__file__).parent / "assets").glob("silero*.onnx"))[-1]
        self.session = ort.InferenceSession(str(model), providers=["CPUExecutionProvider"])
        self.inputs = {i.name for i in self.session.get_inputs()}
        self.h = self.c = np.zeros((1, 1, 128), np.float32)     # its memory (older model style)
        self.state = np.zeros((2, 1, 128), np.float32)          # its memory (newer model style)
        self.context = np.zeros((1, 64), np.float32)            # the end of the last chunk

    def __call__(self, frame):
        x = np.concatenate([self.context, frame.reshape(1, -1)], axis=1).astype(np.float32)
        self.context = x[:, -64:]
        if "h" in self.inputs:
            out, self.h, self.c = self.session.run(None, {"input": x, "h": self.h, "c": self.c})
        else:
            feeds = {"input": x, "state": self.state}
            if "sr" in self.inputs:
                feeds["sr"] = np.array(RATE, np.int64)
            out, self.state = self.session.run(None, feeds)[:2]
        return float(np.asarray(out).reshape(-1)[0])

class Segmenter:
    """Voice probabilities in, whole sentences of audio out."""

    def __init__(self, threshold=0.5, preroll_s=0.4, silence_s=0.9, min_speech_s=0.25, max_s=15):
        def frames(seconds):
            return max(1, round(seconds * RATE / FRAME))
        self.on, self.off = threshold, threshold - 0.15
        self.pre = deque(maxlen=frames(preroll_s))      # a rolling buffer: old chunks fall off the end
        self.silence, self.min_speech, self.max = frames(silence_s), frames(min_speech_s), frames(max_s)
        self.talking, self.buf, self.quiet, self.voiced, self.run = False, [], 0, 0, 0

    def feed(self, frame, prob):
        """Returns a finished sentence (audio), else None."""
        if not self.talking:
            self.pre.append(frame)
            self.run = self.run + 1 if prob >= self.on else 0
            if self.run >= 2:                                   # two voice chunks in a row: started
                self.talking, self.buf, self.quiet, self.voiced = True, list(self.pre), 0, self.run
                self.pre.clear()
            return None
        self.buf.append(frame)
        self.quiet = self.quiet + 1 if prob < self.off else 0
        self.voiced += prob >= self.on
        if self.quiet < self.silence and len(self.buf) < self.max:
            return None                                         # still talking
        audio, voiced = np.concatenate(self.buf), self.voiced
        self.talking, self.buf, self.run = False, [], 0
        return audio if voiced >= self.min_speech else None     # too short: a cough or click

class Ears:
    def __init__(self, on_heard, is_speaking=lambda: False, on_hearing=lambda active: None):
        from faster_whisper import WhisperModel
        self.on_heard, self.is_speaking = on_heard, is_speaking
        self.vad, self.segmenter = VoiceDetector(), Segmenter()
        self.whisper = WhisperModel("base.en", device="cpu", compute_type="int8", download_root="models/asr")
        self.sentences = queue.Queue()
        self.deaf_until = 0.0
        self.enabled = True
        self.on_hearing = on_hearing 

    def start(self):
        def callback(indata, frames, time_info, status):      # the sound card calls this every 32 ms
            frame = indata[:, 0].copy()
            if self.is_speaking():
                self.deaf_until = time.time() + 0.4           # and a little after, for the echo

            if not self.enabled or time.time() < self.deaf_until:   # mic off, or Neo is talking
                if self.segmenter.talking:
                    self.on_hearing(False)                    # tell the page we stopped listening
                self.segmenter.talking = False
                return
            
            was_talking = self.segmenter.talking
            sentence = self.segmenter.feed(frame, self.vad(frame))
            
            if self.segmenter.talking != was_talking:
                self.on_hearing(self.segmenter.talking) 

            sentence = self.segmenter.feed(frame, self.vad(frame))
            if sentence is not None:
                self.sentences.put(sentence)

        self.stream = sd.InputStream(samplerate=RATE, channels=1, dtype="float32",
                                     blocksize=FRAME, callback=callback)
        self.stream.start()
        threading.Thread(target=self.transcribe, daemon=True).start()

    def transcribe(self):
        """Worker, forever: take a finished sentence, turn it into text."""
        while True:
            audio = self.sentences.get()
            segments, _ = self.whisper.transcribe(audio, beam_size=1, condition_on_previous_text=False)
            text = " ".join(s.text.strip() for s in segments if s.no_speech_prob < 0.6).strip()
            if text and text.lower().strip(".!? ") not in ("you", "thank you", "bye", "um", "uh"):
                self.on_heard(text)