#!/usr/bin/env python3
"""v11 - Robust serial downloader with retry, progress, resume"""
import json, os, sys, time, subprocess

PAPERS_FILE = r'F:\Desktop\地理学报\05-数据文件\parsed\all_papers.json'
PDF_DIR = r'F:\Desktop\地理学报\05-数据文件\raw\pdfs'
BASE_URL = 'https://www.geog.com.cn/CN/PDF/'
MIN_SIZE = 10000
MAX_RETRIES = 3
BATCH_LOG = r'F:\Desktop\地理学报\05-数据文件\raw\download_log.txt'

os.makedirs(PDF_DIR, exist_ok=True)

with open(PAPERS_FILE, 'r', encoding='utf-8') as f:
    papers = json.load(f)

# Find missing
missing = []
for i, p in enumerate(papers):
    fname = f"idx{str(i).zfill(4)}_{p['year']}_v{p['volume']}_i{str(p['issue']).zfill(2)}.pdf"
    fpath = os.path.join(PDF_DIR, fname)
    if os.path.exists(fpath):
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
    print("All done!")
    sys.exit(0)

ok = 0
fail_list = []
start = time.time()

for idx, (i, doi, fname, fpath) in enumerate(missing):
    url = BASE_URL + doi
    success = False
    
    for attempt in range(MAX_RETRIES):
        try:
            result = subprocess.run(
                ['curl', '-s', '-L', '-o', fpath, '-w', '%{http_code}\n%{size_download}',
                 '--connect-timeout', '20', '--max-time', '120', url],
                capture_output=True, text=True, timeout=150
            )
            lines = result.stdout.strip().split('\n')
            http_code = lines[-2] if len(lines) >= 2 else '0'
            size = int(lines[-1]) if len(lines) >= 2 else 0
            
            if os.path.exists(fpath) and os.path.getsize(fpath) > MIN_SIZE:
                ok += 1
                success = True
                if ok % 5 == 0:
                    elapsed = time.time() - start
                    rate = ok / elapsed if elapsed > 0 else 0
                    remaining = len(missing) - ok - len(fail_list)
                    eta = remaining / rate / 60 if rate > 0 else 0
                    print(f"  [{already+ok}/{total}] ok={ok} fail={len(fail_list)} remaining={remaining} rate={rate:.2f}/s ETA={eta:.0f}min")
                break
        except Exception as e:
            pass
        
        # Retry cleanup
        try: os.remove(fpath)
        except: pass
        if attempt < MAX_RETRIES - 1:
            time.sleep(2 ** (attempt + 1))  # exponential backoff
    
    if not success:
        fail_list.append((i, doi, fname))
        try: os.remove(fpath)
        except: pass
    
    sys.stdout.flush()

elapsed = time.time() - start
final_count = len([f for f in os.listdir(PDF_DIR) if f.endswith('.pdf')])
print(f"\nDone in {elapsed/60:.1f}min: ok={ok} fail={len(fail_list)} skip={already}")
print(f"Total PDFs: {final_count}/{total}")

if fail_list:
    print(f"\nFailed ({len(fail_list)}):")
    for i, doi, fname in fail_list[:20]:
        print(f"  {fname} - {doi}")
    if len(fail_list) > 20:
        print(f"  ... and {len(fail_list)-20} more")

with open(BATCH_LOG, 'w', encoding='utf-8') as f:
    f.write(f"[{time.strftime('%H:%M:%S')}] Total: {total}, Downloaded: {ok}, Failed: {len(fail_list)}, Already: {already}, Final: {final_count}\n")
