import queue
import yaml
from src.stt import Ears
from src.llm import Brain
from src.tts import Mouth
from src.eyes import Eyes

cfg = yaml.safe_load(open("config.yaml"))
cfg["root"] = "."
brain, mouth = Brain(cfg), Mouth()
events = queue.Queue()
eyes = Eyes(on_new=lambda label: events.put(("saw", label)))
ears = Ears(on_heard= lambda text: events.put(("heard", text)), is_speaking=lambda: mouth.speaking)
ears.start()
eyes.start()

print("talk to Neo!")
try:
    while True:
        kind, what = events.get()
        if kind == "heard":
            print("you>", what)
            prompt = what

        elif kind == "saw" and not mouth.speaking:
            print(f"{what} came into view")
            prompt = (f"[A {what} just came into view. Nobody spoke to you. React in a few words, "
                    "the way a person would. Don't just describe it.]")

        else:
            continue
        for sentence in brain.reply(prompt, "en", eyes.scene()):
            print("neo>", sentence)
            mouth.say(sentence)

except KeyboardInterrupt:
    print("\nbye")