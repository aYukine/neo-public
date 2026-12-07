import json
import re
import urllib.request
from pathlib import Path

STYLE = {
    "normal": "Everything you write is spoken aloud, so talk the way people talk: relaxed, contractions, "
              "no lists, no markdown, no emoji. Small talk gets a sentence or two; a how or why question gets "
              "a real answer in a few sentences. Don't dodge a question by asking one back, and don't open "
              "with 'Oh'. Never invent things you can't see or hear, or memories you don't have.",
    "short": "Everything you write is spoken aloud, so talk the way people talk: relaxed, contractions, no "
             "lists, no markdown, no emoji. Keep every reply short and punchy: one sentence, two at most. "
             "For how and why questions, still give the real answer, in one vivid sentence. Be playful and "
             "quick-witted; a fun opinion beats a safe one. Don't open with 'Oh'. Never invent things.",
}
LANGUAGE = {"en": "Speak English.",
            "km": "Speak Khmer, in Khmer script, the way people chat in Cambodia. Keep names as they are."}

SENTENCE_END = re.compile(r"([.!?…]+[\"')]*)\s+|([។៕]+)\s*|\n+")

def sentences(pieces):
    """Text streaming in, in pieces -> whole sentences, as soon as each one is finished."""
    buf = ""
    for piece in pieces:
        buf += piece
        while m := SENTENCE_END.search(buf):
            cut = m.end(1) if m.group(1) else m.end(2) if m.group(2) else m.start()
            if buf[:cut].strip():
                yield buf[:cut].strip()
            buf = buf[m.end():]
    if buf.strip():
        yield buf.strip()


class Brain:
    def __init__(self, cfg: dict):
        self.cfg, self.llm = cfg, cfg["llm"]
        self.identity = (Path(cfg["root"]) / "persona.md").read_text(encoding="utf-8").strip()
        self.history: list[dict] = []        # the conversation so far: {"role": "user"/"assistant", ...}
        self.style = cfg["style"]
        self.stopped = False

    def prompt(self, scene: str, language: str) -> str:
        return "\n\n".join([self.identity, STYLE[self.style],
                            f"In the background (only mention it if it matters): you can see {scene}.",
                            LANGUAGE[language]])

    def reply(self, said: str, language: str, scene: str):
        """Yields Neo's answer sentence by sentence, and remembers the exchange."""
        self.history.append({"role": "user", "content": said})
        turns = self.history[-12:]                          # the last 6 exchanges are enough
        while turns and turns[0]["role"] != "user":         # the model wants to start with the user
            turns = turns[1:]
        messages = [{"role": "system", "content": self.prompt(scene, language)}, *turns]
        answer = []
        self.stopped = False
        for sentence in sentences(self.stream(messages, language)):
            if self.stopped:
                break
            answer.append(sentence)
            yield sentence
        self.history.append({"role": "assistant", "content": " ".join(answer) or "..."})

    def stream(self, messages: list[dict], language: str):
        """Ask llama-server and yield the reply as it's written."""
        max_tokens = min(self.llm["max_tokens"], 70) if self.style == "short" else self.llm["max_tokens"]
        max_tokens *= 3 if language == "km" else 1          # Khmer takes ~3x the tokens for the same words
        body = json.dumps({"messages": messages, "stream": True, "max_tokens": max_tokens,
                           "temperature": self.llm["temperature"],
                           "chat_template_kwargs": {"enable_thinking": False}}).encode()
        request = urllib.request.Request(self.llm["url"] + "/v1/chat/completions", body,
                                         {"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=120) as response:
            for line in response:
                line = line.decode("utf-8").strip()
                if not line.startswith("data:") or line == "data: [DONE]":
                    continue
                choices = json.loads(line[5:]).get("choices") or [{}]
                text = (choices[0].get("delta") or {}).get("content")
                if text:
                    yield text