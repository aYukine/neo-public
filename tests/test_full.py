import queue
import yaml
from src.stt import Ears
from src.llm import Brain
from src.tts import Mouth

cfg = yaml.safe_load(open("config.yaml"))
cfg["root"] = "."
brain, mouth = Brain(cfg), Mouth()
heard = queue.Queue()
ears = Ears(on_heard=heard.put, is_speaking=lambda: mouth.speaking)
ears.start()
print("talk to Neo!")
try:
    while True:
        text = heard.get()
        print("you>", text)
        for sentence in brain.reply(text, "en", "nothing in particular"):
            print("neo>", sentence)
            mouth.say(sentence)

except KeyboardInterrupt:
    print("\nbye")