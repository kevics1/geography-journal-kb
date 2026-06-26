#!/usr/bin/env python3
"""Batch download PDFs from geog.com.cn — no token needed, direct DOI-based URL."""
import json, os, sys, time, subprocess

PAPERS_FILE = r'F:\Desktop\地理学报\05-数据文件\parsed\all_papers.json'
PDF_DIR = r'F:\Desktop\地理学报\05-数据文件\raw\pdfs'
BASE_URL = 'https://www.geog.com.cn/CN/PDF/'
MIN_SIZE = 10000  # minimum valid PDF size in bytes
DELAY = 0.3       # seconds between downloads
BATCH_LOG = r'F:\Desktop\地理学报\05-数据文件\raw\download_log.txt'

os.makedirs(PDF_DIR, exist_ok=True)

with open(PAPERS_FILE, 'r', encoding='utf-8') as f:
    papers = json.load(f)

# Build existing set
existing = set(os.listdir(PDF_DIR))

# Find missing
missing = []
for i, p in enumerate(papers):
    fname = f"idx{str(i).zfill(4)}_{p['year']}_v{p['volume']}_i{str(p['issue']).zfill(2)}.pdf"
    fpath = os.path.join(PDF_DIR, fname)
    # Skip if exists and valid size
    if fname in existing:
        try:
            if os.path.getsize(fpath) > MIN_SIZE:
                continue
        except OSError:
            pass
    missing.append((i, p['doi'], fname, fpath))

total = len(papers)
already = total - len(missing)
print(f"Total: {total}, Already: {already}, Missing: {len(missing)}")

if not missing:
    print("All PDFs downloaded!")
    sys.exit(0)

ok = 0
fail = 0
start = time.time()

for idx, (i, doi, fname, fpath) in enumerate(missing):
    url = BASE_URL + doi
    try:
        result = subprocess.run(
            ['curl', '-s', '-L', '-o', fpath, '-w', '%{http_code}', '--connect-timeout', '15', '--max-time', '60', url],
            capture_output=True, text=True, timeout=90
        )
        http_code = result.stdout.strip() if result.stdout.strip() else '0'
        
        if os.path.exists(fpath) and os.path.getsize(fpath) > MIN_SIZE:
            ok += 1
            if ok % 10 == 0:
                elapsed = time.time() - start
                rate = ok / elapsed if elapsed > 0 else 0
                eta = (len(missing) - idx - 1) / rate if rate > 0 else 0
                print(f"  [{already+ok}/{total}] ok={ok} fail={fail} rate={rate:.1f}/s ETA={eta/60:.1f}min")
            sys.stdout.write('.')
        else:
            fail += 1
            sys.stdout.write('x')
            # Remove bad file
            try: os.remove(fpath)
            except: pass
    except Exception as e:
        fail += 1
        sys.stdout.write('E')
        try: os.remove(fpath)
        except: pass
    
    sys.stdout.flush()
    time.sleep(DELAY)

elapsed = time.time() - start
final_count = len([f for f in os.listdir(PDF_DIR) if f.endswith('.pdf')])
print(f"\nDone in {elapsed/60:.1f}min: ok={ok} fail={fail} skip={already}")
print(f"Total PDFs: {final_count}/{total}")

# Write log
with open(BATCH_LOG, 'w', encoding='utf-8') as f:
    f.write(f"[{time.strftime('%H:%M:%S')}] Total: {total}, Downloaded: {ok}, Failed: {fail}, Already: {already}, Final: {final_count}\n")
