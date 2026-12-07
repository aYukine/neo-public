import queue
import threading
import sounddevice as sd
from kokoro_onnx import Kokoro
import numpy as np

class Mouth:
    def __init__(self, voice="am_michael", speed=1.0, on_speaking=lambda speaking, text: None):
        self.kokoro = Kokoro("models/tts/kokoro-v1.0.onnx", "models/tts/voices-v1.0.bin")
        self.voice, self.speed = voice, speed
        self.kokoro.create("Hi.", voice=voice, lang="en-us")   # warm up: the first one is slow
        self.on_speaking = on_speaking
        self.muted = False

        self.texts = queue.Queue()     # sentences waiting to become sound
        self.sounds = queue.Queue()    # sounds waiting to be played
        self.speaking = False
        threading.Thread(target=self.make_sounds, daemon=True).start()
        threading.Thread(target=self.play_sounds, daemon=True).start()

    def say(self, text):
        """Returns immediately: the sentence just joins the line."""
        self.texts.put(text)

    def make_sounds(self):
        """Worker 1, forever: take a sentence, turn it into sound, pass it on."""
        while True:
            text = self.texts.get()
            if self.muted:
                audio, rate = np.zeros(0, np.float32), 24000
            else:
                audio, rate = self.kokoro.create(text, voice=self.voice, speed=self.speed, lang="en-us")
            self.sounds.put((text, audio, rate))

    def play_sounds(self):
        """Worker 2, forever: take a sound, play it to the end."""
        while True:
            text, audio, rate = self.sounds.get()
            self.speaking = True
            self.on_speaking(True, text)
            if len(audio):
                sd.play(audio, rate)
                sd.wait()
            if self.sounds.empty() and self.texts.empty():
                self.speaking = False
                self.on_speaking(False, "")

    def stop(self):
        """Be quiet now: forget what's waiting and cut off what's playing."""
        for q in (self.texts, self.sounds):
            while not q.empty():
                q.get()
        sd.stop()