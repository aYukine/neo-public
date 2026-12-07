import yaml
from src.llm import Brain

cfg = yaml.safe_load(open("config.yaml"))
cfg["root"] = "."
brain = Brain(cfg)
while True:
    said = input("you> ")
    for sentence in brain.reply(said, "en", "nothing in particular"):
        print("neo>", sentence)