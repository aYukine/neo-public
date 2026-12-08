import time
from src.eyes import Eyes

eyes = Eyes(on_new=lambda label: print(f"  ! a {label} appeared"))
eyes.start()
while True:
    time.sleep(1)
    print("I see:", eyes.scene())