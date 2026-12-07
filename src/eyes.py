import threading
import time
from collections import Counter

import cv2
import numpy as np

LABELS = ("person,bicycle,car,motorcycle,airplane,bus,train,truck,boat,traffic light,fire hydrant,"
          "stop sign,parking meter,bench,bird,cat,dog,horse,sheep,cow,elephant,bear,zebra,giraffe,"
          "backpack,umbrella,handbag,tie,suitcase,frisbee,skis,snowboard,sports ball,kite,baseball bat,"
          "baseball glove,skateboard,surfboard,tennis racket,bottle,wine glass,cup,fork,knife,spoon,bowl,"
          "banana,apple,sandwich,orange,broccoli,carrot,hot dog,pizza,donut,cake,chair,couch,potted plant,"
          "bed,dining table,toilet,tv,laptop,mouse,remote,keyboard,cell phone,microwave,oven,toaster,sink,"
          "refrigerator,book,clock,vase,scissors,teddy bear,hair drier,toothbrush").split(",")
BORING = {"chair", "couch", "bed", "dining table", "toilet", "tv", "sink", "refrigerator", "oven",
          "microwave", "potted plant", "bench", "clock", "vase", "keyboard", "mouse", "laptop", "book"}

class Detector:
    def __init__(self, model_path, min_confidence=0.5):
        import onnxruntime as ort
        self.session = ort.InferenceSession(model_path, providers=["CPUExecutionProvider"])
        inp = self.session.get_inputs()[0]
        self.input, self.h, self.w = inp.name, inp.shape[2], inp.shape[3]       # 416 x 416
        self.min_confidence = min_confidence
        grids, strides = [], []
        for s in (8, 16, 32):                               # three grids: fine, medium, coarse
            xv, yv = np.meshgrid(np.arange(self.w // s), np.arange(self.h // s))
            grids.append(np.stack((xv, yv), 2).reshape(-1, 2))
            strides.append(np.full((len(grids[-1]), 1), s))
        self.grid = np.concatenate(grids).astype(np.float32)
        self.strides = np.concatenate(strides).astype(np.float32)

    def __call__(self, frame):
        """picture -> [(label, confidence, (x0, y0, x1, y1)), ...]"""
        h, w = frame.shape[:2]
        r = min(self.h / h, self.w / w)                     # shrink to fit, keeping the shape
        padded = np.full((self.h, self.w, 3), 114, np.uint8)
        padded[:int(h * r), :int(w * r)] = cv2.resize(frame, (int(w * r), int(h * r)))
        out = self.session.run(None, {self.input: padded.transpose(2, 0, 1)[None].astype(np.float32)})[0][0]

        xy = (out[:, :2] + self.grid) * self.strides / r    # box centres, in real pixels
        wh = np.exp(out[:, 2:4]) * self.strides / r         # box sizes
        scores = out[:, 4:5] * out[:, 5:]                   # "is there something" x "which class"
        cls = scores.argmax(1)
        score = scores[np.arange(len(cls)), cls]
        keep = score >= self.min_confidence
        if not keep.any():
            return []
        boxes = np.concatenate([xy - wh / 2, wh], 1)[keep]  # x, y, width, height
        cls, score = cls[keep], score[keep]
        best = cv2.dnn.NMSBoxesBatched(boxes.tolist(), score.tolist(), cls.tolist(), self.min_confidence, 0.45)
        return [(LABELS[cls[i]], float(score[i]),
                 (int(boxes[i][0]), int(boxes[i][1]), int(boxes[i][0] + boxes[i][2]), int(boxes[i][1] + boxes[i][3])))
                for i in np.array(best).reshape(-1)]


class Eyes:
    def __init__(self, on_new=lambda label: None, camera=0):
        self.on_new, self.camera = on_new, camera
        self.detect = Detector("models/vision/yolox_nano.onnx")
        self.in_view = Counter()       # confirmed: what's in view right now
        self.streak = Counter()        # how many looks in a row each thing was seen
        self.last_seen = {}

    def start(self):
        threading.Thread(target=self.loop, daemon=True).start()

    def loop(self):
        cam = cv2.VideoCapture(self.camera)
        cam.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        cam.set(cv2.CAP_PROP_BUFFERSIZE, 1)                 # always the newest picture
        while True:
            ok, frame = cam.read()
            if not ok:
                time.sleep(0.5)
                continue
            seen = Counter(label for label, _, _ in self.detect(frame))
            self.update(seen)
            time.sleep(0.2)                                 # ~5 looks a second is plenty

    def update(self, seen):
        """Appears after 3 looks in a row; leaves after 8 seconds unseen."""
        now = time.time()
        for label in list(self.streak):
            if label not in seen:
                self.streak[label] = 0                      # the streak is broken
        for label, n in seen.items():
            self.streak[label] += 1
            self.last_seen[label] = now
            if self.streak[label] >= 3:
                if label not in self.in_view and label not in BORING:
                    self.on_new(label)                      # news!
                self.in_view[label] = n
        for label in list(self.in_view):
            if now - self.last_seen[label] > 8:
                del self.in_view[label]                     # gone

    def scene(self):
        """'a person and 2 cups'"""
        words = [f"{n} {label}s" if n > 1 else f"a {label}" for label, n in self.in_view.most_common()]
        if not words:
            return "nothing in particular"
        return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]