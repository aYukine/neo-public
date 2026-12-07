import queue
import re

import yaml
from src.eyes import Eyes
from src.llm import Brain
from src.stt import Ears
from src.tts import Mouth
from src.web import Web
from src.start_llm import start_llm
from src.config import load_config
import time

def mood_of(sentence):                       # a quick guess at the face's expression
    s = sentence.lower()
    if re.search(r"\b(wow|whoa|no way)\b|\?!", s): return "surprised"
    if re.search(r"\b(sorry|sad|oh no|tired)\b", s): return "sad"
    if re.search(r"\b(haha|love|great|awesome|nice|cool|fun|hey|hi)\b|!$", s): return "happy"
    if s.endswith("?"): return "curious"
    return "neutral"

def main():

    cfg = load_config()
    cfg["root"] = "."
    events = queue.Queue()

    def speaking(active, text):
        web.set(speaking=active)
        if active:
            web.send({"type": "subtitle", "text": text, "mood": mood_of(text)})


    def switch(name, value):  
        if name == "mic":
            ears.enabled = value
        elif name == "voice":
            mouth.muted = not value
        elif name == "short":
            brain.style = "short" if value else "normal"
        web.set(**{name: value}) 

    last_remark = time.time()
    server = ears = mouth = None

    try:
        server = start_llm(cfg)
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


        while True:
            kind, what = events.get()
            if kind == "heard":
                print("you>", what)
                web.send({"type": "heard", "text": what})
                prompt = what
            elif kind == "saw" and not mouth.speaking:
                if time.time() - last_remark < 90:
                    continue
                prompt = f"[A {what} just came into view. Nobody spoke to you. React in a few words, the way a person would.]"
                last_remark = time.time()
            else:
                continue
            web.set(thinking=True)
            mouth.stop()
            for sentence in brain.reply(prompt, "en", eyes.scene()):
                web.set(thinking=False)
                print("neo>", sentence)
                mouth.say(sentence)
            web.set(thinking=False)
    except KeyboardInterrupt:
        print("\nbye")
    finally:
        if ears and hasattr(ears, "stream"):
            ears.stream.stop()
            ears.stream.close()
        if mouth:
            mouth.stop()
        if server:
            server.terminate()

if __name__ == "__main__":
    main()