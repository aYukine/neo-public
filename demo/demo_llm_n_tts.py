import yaml
from src.llm import Brain
from src.tts import Mouth

cfg = yaml.safe_load(open("config.yaml"))
cfg["root"] = "."
brain = Brain(cfg)
mouth = Mouth()

while True:
    said = input("you> ")
    for sentence in brain.reply(said, "en", "nothing in particular"):
        print("neo>", sentence)
        mouth.say(sentence)