"""Run one generate.py job alone with a memory guard (exits at 2 GB) and a stack dump every 10 s."""
import faulthandler, os, resource, sys, threading, time
sys.path.insert(0, os.getcwd())
from generate import plan, eligible, make

index = int(sys.argv[1])
job = plan("train", 1, 600, eligible("train"))[index]
print("job", job, flush=True)
faulthandler.dump_traceback_later(10, repeat=True)

def guard():
    while True:
        rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss  # bytes on macOS
        if rss > 2 * 1024**3:
            print(f"GUARD: rss {rss/1e9:.1f} GB, exiting", flush=True)
            faulthandler.dump_traceback(all_threads=True)
            os._exit(3)
        time.sleep(0.5)

threading.Thread(target=guard, daemon=True).start()
t = time.time()
item, ok = make(("train", 1, job[0], job[1], job[2]))
print("done", ok, round(time.time() - t, 1), "s, peak rss GB", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e9)
