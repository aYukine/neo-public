import time
from src.stt import Ears

ears = Ears(on_heard=lambda text: print("heard:", text))
ears.start()
print("talk! (Ctrl-C to stop)")
while True:
    time.sleep(1)