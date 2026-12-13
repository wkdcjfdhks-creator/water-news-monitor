from pathlib import Path
from datetime import datetime, timedelta
import time
from main import KST, run

# 상시 실행 환경에서 조간과 석간에 맞춰 다음 정각까지 대기
def next_run(now):
    for hour in (7, 15):
        slot = now.replace(hour=hour, minute=0, second=0, microsecond=0)
        if slot >= now:
            return slot
    return slot.replace(hour=7) + timedelta(days=1)


if __name__ == "__main__":
    while True:
        now = datetime.now(KST)
        time.sleep((next_run(now) - now).total_seconds())
        try:
            run(live=True, send=True)
        except Exception as exc:
            print("실행 실패", type(exc).__name__, flush=True)
