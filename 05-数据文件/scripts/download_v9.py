#!/usr/bin/env python3
"""v9 - Batch download PDFs with retry + connection resilience.
URL: https://www.geog.com.cn/CN/PDF/{doi}
Server is flaky (intermittent timeouts). Retry 3x with backoff.
"""
import json, os, subprocess, sys, time

PAPERS = json.loads(open('F:/Desktop/地理学报/05-数据文件/parsed/all_papers.json', encoding='utf-8').read())
PDF_DIR = 'F:/Desktop/地理学报/05-数据文件/raw/pdfs'
LOG = 'F:/Desktop/地理学报/05-数据文件/raw/download_log.txt'
os.makedirs(PDF_DIR, exist_ok=True)

MAX_RETRIES = 3
RETRY_DELAYS = [5, 15, 30]  # seconds

def log(msg):
    with open(LOG, 'a', encoding='utf-8') as f:
        f.write('[{}] {}\n'.format(time.strftime("%H:%M:%S"), msg))
    print(msg)

def download_one(url, fpath, timeout=90):
    """Download PDF. Returns (ok, http_code, size)."""
    for attempt in range(MAX_RETRIES):
        try:
            result = subprocess.run(
                ["curl", "-sS", "-L",
                 "--connect-timeout", "30",
                 "--max-time", str(timeout),
                 "-o", fpath,
                 "-w", "%{http_code}|%{size_download}",
                 url],
                capture_output=True, text=True, timeout=timeout + 30
            )
            info = result.stdout.strip() if result.stdout else ""
            parts = info.rsplit("|", 1)
            http_code = parts[0] if len(parts) == 2 else "?"
            size = parts[1] if len(parts) >= 1 else "0"

            if os.path.exists(fpath) and os.path.getsize(fpath) > 5000:
                return True, http_code, size

            # Bad download - remove and maybe retry
            if os.path.exists(fpath):
                os.remove(fpath)

            # If connection failed (http_code 000), retry with backoff
            if http_code == "000" or http_code == "?":
                if attempt < MAX_RETRIES - 1:
                    delay = RETRY_DELAYS[attempt]
                    log("  Retry {} in {}s (conn failed)".format(attempt + 1, delay))
                    time.sleep(delay)
                    continue

            # HTTP error (not connection issue), no retry
            return False, http_code, size

        except subprocess.TimeoutExpired:
            if os.path.exists(fpath):
                os.remove(fpath)
            if attempt < MAX_RETRIES - 1:
                delay = RETRY_DELAYS[attempt]
                log("  Retry {} in {}s (timeout)".format(attempt + 1, delay))
                time.sleep(delay)
                continue
            return False, "timeout", "0"
        except Exception as e:
            if os.path.exists(fpath):
                os.remove(fpath)
            return False, "error", "0"

    return False, "max_retry", "0"

# Build download list
tasks = []
for i, p in enumerate(PAPERS):
    fname = "idx{:04d}_{}_v{}_i{:02d}.pdf".format(i, p["year"], p["volume"], p["issue"])
    fpath = os.path.join(PDF_DIR, fname)
    if os.path.exists(fpath) and os.path.getsize(fpath) > 5000:
        continue
    url = "https://www.geog.com.cn/CN/PDF/{}".format(p["doi"])
    tasks.append((i, url, fpath, fname, p["title"]))

log("Total: {}, to download: {}, already have: {}".format(len(PAPERS), len(tasks), len(PAPERS) - len(tasks)))

if not tasks:
    log("All done!")
    sys.exit(0)

ok = 0
fail = 0
failed_list = []

for idx, (i, url, fpath, fname, title) in enumerate(tasks):
    success, http_code, size = download_one(url, fpath)

    if success:
        ok += 1
        sys.stdout.write(".")
    else:
        fail += 1
        failed_list.append((i, fname, http_code, title[:40]))
        sys.stdout.write("x")

    sys.stdout.flush()

    # Progress report every 20
    if (ok + fail) % 20 == 0:
        log("Progress: {}/{} (ok={}, fail={})".format(ok + fail, len(tasks), ok, fail))

    # Rate limit
    time.sleep(0.5)

total_pdf = len([f for f in os.listdir(PDF_DIR) if f.endswith(".pdf")])
log("\nDone: {} downloaded, {} failed. Total PDFs: {}/{}".format(ok, fail, total_pdf, len(PAPERS)))

if failed_list:
    log("Failed papers (first 30):")
    for i, fname, code, t in failed_list[:30]:
        log("  [{}] {} http={} {}".format(i, fname, code, t))
