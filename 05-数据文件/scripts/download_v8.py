#!/usr/bin/env python3
"""Batch download PDFs from geog.com.cn using direct PDF URL.
URL pattern: https://www.geog.com.cn/CN/PDF/{doi}
Skips existing files >5KB. Resumable.
"""
import json, os, subprocess, sys, time

PAPERS = json.loads(open('F:/Desktop/地理学报/05-数据文件/parsed/all_papers.json', encoding='utf-8').read())
PDF_DIR = 'F:/Desktop/地理学报/05-数据文件/raw/pdfs'
LOG = 'F:/Desktop/地理学报/05-数据文件/raw/download_log.txt'
os.makedirs(PDF_DIR, exist_ok=True)

def log(msg):
    with open(LOG, 'a', encoding='utf-8') as f:
        f.write(f'[{time.strftime("%H:%M:%S")}] {msg}\n')
    print(msg)

# Build download list
tasks = []
for i, p in enumerate(PAPERS):
    fname = "idx{:04d}_{}_v{}_i{:02d}.pdf".format(i, p["year"], p["volume"], p["issue"])
    fpath = os.path.join(PDF_DIR, fname)
    if os.path.exists(fpath) and os.path.getsize(fpath) > 5000:
        continue
    url = "https://www.geog.com.cn/CN/PDF/{}".format(p["doi"])
    tasks.append((i, url, fpath, fname, p["title"]))

log("Total papers: {}, to download: {}, already have: {}".format(len(PAPERS), len(tasks), len(PAPERS) - len(tasks)))

if not tasks:
    log("All PDFs already downloaded!")
    sys.exit(0)

ok = 0
fail = 0
for idx, (i, url, fpath, fname, title) in enumerate(tasks):
    try:
        result = subprocess.run(
            ["curl", "-sS", "-L", "--connect-timeout", "20", "--max-time", "120",
             "-o", fpath, "-w", "%{http_code}|%{size_download}", url],
            capture_output=True, text=True, timeout=150
        )
        info = result.stdout.strip() if result.stdout else ""
        parts = info.rsplit("|", 1)
        http_code = parts[0] if len(parts) == 2 else "?"
        size = parts[1] if len(parts) >= 1 else "0"

        if os.path.exists(fpath) and os.path.getsize(fpath) > 5000:
            ok += 1
            if ok % 10 == 0 or idx == len(tasks) - 1:
                log("Progress: {}/{} (ok={}, fail={})".format(ok + fail, len(tasks), ok, fail))
            sys.stdout.write(".")
            sys.stdout.flush()
        else:
            fail += 1
            if os.path.exists(fpath):
                os.remove(fpath)
            sys.stdout.write("x")
            sys.stdout.flush()
            if fail <= 10:
                log("FAIL [{}] {} http={} size={} title={}".format(i, fname, http_code, size, title[:30]))
    except Exception as e:
        fail += 1
        if os.path.exists(fpath):
            os.remove(fpath)
        sys.stdout.write("E")
        sys.stdout.flush()

    time.sleep(0.3)

total_pdf = len([f for f in os.listdir(PDF_DIR) if f.endswith(".pdf")])
log("\nDone: {} downloaded, {} failed. Total PDFs: {}/{}".format(ok, fail, total_pdf, len(PAPERS)))
