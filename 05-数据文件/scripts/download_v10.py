#!/usr/bin/env python3
"""v10 - Concurrent PDF downloader with 4 workers.
Uses threading for parallel downloads. Each worker has retry logic.
"""
import json, os, subprocess, sys, time, threading
from concurrent.futures import ThreadPoolExecutor, as_completed

PAPERS = json.loads(open('F:/Desktop/地理学报/05-数据文件/parsed/all_papers.json', encoding='utf-8').read())
PDF_DIR = 'F:/Desktop/地理学报/05-数据文件/raw/pdfs'
LOG = 'F:/Desktop/地理学报/05-数据文件/raw/download_log.txt'
os.makedirs(PDF_DIR, exist_ok=True)

WORKERS = 4
MAX_RETRIES = 3
RETRY_DELAYS = [3, 10, 20]

lock = threading.Lock()
stats = {'ok': 0, 'fail': 0, 'done': 0}
failed_list = []

def log(msg):
    with lock:
        with open(LOG, 'a', encoding='utf-8') as f:
            f.write('[{}] {}\n'.format(time.strftime("%H:%M:%S"), msg))

def download_one(task):
    i, url, fpath, fname, title = task
    for attempt in range(MAX_RETRIES):
        try:
            result = subprocess.run(
                ["curl", "-sS", "-L",
                 "--connect-timeout", "30",
                 "--max-time", "90",
                 "-o", fpath,
                 "-w", "%{http_code}|%{size_download}",
                 url],
                capture_output=True, text=True, timeout=120
            )
            info = result.stdout.strip() if result.stdout else ""
            parts = info.rsplit("|", 1)
            http_code = parts[0] if len(parts) == 2 else "?"
            size = parts[1] if len(parts) >= 1 else "0"

            if os.path.exists(fpath) and os.path.getsize(fpath) > 5000:
                with lock:
                    stats['ok'] += 1
                    stats['done'] += 1
                    if stats['done'] % 20 == 0:
                        log("Progress: {}/{} (ok={}, fail={})".format(
                            stats['done'], total_tasks, stats['ok'], stats['fail']))
                return True

            if os.path.exists(fpath):
                os.remove(fpath)

            # Connection failure - retry
            if http_code in ("000", "?") and attempt < MAX_RETRIES - 1:
                time.sleep(RETRY_DELAYS[attempt])
                continue

            # Non-retryable or last attempt
            with lock:
                stats['fail'] += 1
                stats['done'] += 1
                failed_list.append((i, fname, http_code, title[:40]))
            return False

        except (subprocess.TimeoutExpired, Exception):
            if os.path.exists(fpath):
                os.remove(fpath)
            if attempt < MAX_RETRIES - 1:
                time.sleep(RETRY_DELAYS[attempt])
                continue
            with lock:
                stats['fail'] += 1
                stats['done'] += 1
                failed_list.append((i, fname, "timeout", title[:40]))
            return False

    with lock:
        stats['fail'] += 1
        stats['done'] += 1
        failed_list.append((i, fname, "max_retry", title[:40]))
    return False

# Build download list
tasks = []
for i, p in enumerate(PAPERS):
    fname = "idx{:04d}_{}_v{}_i{:02d}.pdf".format(i, p["year"], p["volume"], p["issue"])
    fpath = os.path.join(PDF_DIR, fname)
    if os.path.exists(fpath) and os.path.getsize(fpath) > 5000:
        continue
    url = "https://www.geog.com.cn/CN/PDF/{}".format(p["doi"])
    tasks.append((i, url, fpath, fname, p["title"]))

total_tasks = len(tasks)
log("Total: {}, to download: {}, already have: {}".format(len(PAPERS), total_tasks, len(PAPERS) - total_tasks))

if not tasks:
    log("All done!")
    sys.exit(0)

log("Starting {} workers for {} tasks...".format(WORKERS, total_tasks))

with ThreadPoolExecutor(max_workers=WORKERS) as pool:
    futures = {pool.submit(download_one, t): t for t in tasks}
    for f in as_completed(futures):
        pass  # results tracked via stats

total_pdf = len([f for f in os.listdir(PDF_DIR) if f.endswith(".pdf")])
log("Done: {} ok, {} fail. Total PDFs: {}/{}".format(
    stats['ok'], stats['fail'], total_pdf, len(PAPERS)))

if failed_list:
    log("Failed (first 30):")
    for i, fname, code, t in failed_list[:30]:
        log("  [{}] {} http={} {}".format(i, fname, code, t))
