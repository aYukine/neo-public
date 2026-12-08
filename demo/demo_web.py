import queue
import re

import yaml
from src.eyes import Eyes
from src.llm import Brain
from src.stt import Ears
from src.tts import Mouth
from src.web import Web

cfg = yaml.safe_load(open("config.yaml"))
cfg["root"] = "."
events = queue.Queue()                       # all news, from every sense, in one line


def mood_of(sentence):                       # a quick guess at the face's expression
    s = sentence.lower()
    if re.search(r"\b(wow|whoa|no way)\b|\?!", s): return "surprised"
    if re.search(r"\b(sorry|sad|oh no|tired)\b", s): return "sad"
    if re.search(r"\b(haha|love|great|awesome|nice|cool|fun|hey|hi)\b|!$", s): return "happy"
    if s.endswith("?"): return "curious"
    return "neutral"


def speaking(active, text):                  # the mouth tells the page what it's saying
    web.set(speaking=active)
    if active:
        web.send({"type": "subtitle", "text": text, "mood": mood_of(text)})


def switch(name, value):                     # a click on the page
    if name == "mic":
        ears.enabled = value
    elif name == "voice":
        mouth.muted = not value
    elif name == "short":
        brain.style = "short" if value else "normal"
    web.set(**{name: value})                 # confirm it back, so the button lights up


brain = Brain(cfg)
mouth = Mouth(voice=cfg["voice"]["english_voice"], speed=cfg["voice"]["speed"], on_speaking=speaking)
ears = Ears(on_heard=lambda text: events.put(("heard", text)), is_speaking=lambda: mouth.speaking,
            on_hearing=lambda active: web.set(hearing=active))
eyes = Eyes(on_new=lambda label: events.put(("saw", label)), camera=cfg["camera"]["device"])
web = Web(cfg["web"]["host"], cfg["web"]["port"], on_say=lambda text: events.put(("heard", text)), on_set=switch)

web.set(mic=True, voice=True, short=cfg["style"] == "short")
web.start(); ears.start()
if cfg["camera"]["enabled"]:
    eyes.start()
print("talk to Neo! Face:", web.url)

try:
    while True:
        kind, what = events.get()
        if kind == "heard":
            print("you>", what)
            web.send({"type": "heard", "text": what})
            prompt = what
        elif kind == "saw" and not mouth.speaking:
            prompt = f"[A {what} just came into view. Nobody spoke to you. React in a few words, the way a person would.]"
        else:
            continue
        web.set(thinking=True)
        for sentence in brain.reply(prompt, "en", eyes.scene()):
            web.set(thinking=False)
            print("neo>", sentence)
            mouth.say(sentence)
        web.set(thinking=False)
except KeyboardInterrupt:
    print("\nbye")
finally:
    ears.stream.stop()       # close the mic before Python exits
    ears.stream.close()
    mouth.stop()