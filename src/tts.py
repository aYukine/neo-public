from kokoro_onnx import Kokoro
import sounddevice as sd

class Mouth:
    def __init__(self, voice="am_michael", speed=1.0):
        self.kokoro = Kokoro("models/tts/kokoro-v1.0.onnx", "models/tts/voices-v1.0.bin")
        self.voice, self.speed = voice, speed
        self.kokoro.create("Hi.", voice=voice, lang="en-us")

    def say(self, text):
        audio, rate = self.kokoro.create(text, voice=self.voice, speed=self.speed, lang="en-us")
        sd.play(audio, rate)
        sd.wait()