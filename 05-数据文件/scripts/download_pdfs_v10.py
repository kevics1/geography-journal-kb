#!/usr/bin/env python3
"""v10 - Retry failed downloads with lower concurrency + retry logic"""
import json, os, sys, time, asyncio
import aiohttp

PAPERS_FILE = r'F:\Desktop\地理学报\05-数据文件\parsed\all_papers.json'
PDF_DIR = r'F:\Desktop\地理学报\05-数据文件\raw\pdfs'
BASE_URL = 'https://www.geog.com.cn/CN/PDF/'
MIN_SIZE = 10000
CONCURRENCY = 4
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

ok_count = 0
fail_count = 0
lock = asyncio.Lock()
start_time = time.time()

async def download_one(session, sem, i, doi, fname, fpath, retry=0):
    global ok_count, fail_count
    url = BASE_URL + doi
    async with sem:
        try:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=90, connect=15, sock_read=60)) as resp:
                if resp.status == 200:
                    data = await resp.read()
                    if len(data) > MIN_SIZE:
                        with open(fpath, 'wb') as f:
                            f.write(data)
                        async with lock:
                            ok_count += 1
                            if ok_count % 20 == 0:
                                elapsed = time.time() - start_time
                                rate = ok_count / elapsed if elapsed > 0 else 0
                                remaining = len(missing) - ok_count - fail_count
                                eta = remaining / rate / 60 if rate > 0 else 0
                                print(f"  [{already+ok_count}/{total}] ok={ok_count} fail={fail_count} rate={rate:.1f}/s ETA={eta:.1f}min")
                        return True
                # Retry once on failure
                if retry < 1:
                    await asyncio.sleep(2)
                    return await download_one(session, sem, i, doi, fname, fpath, retry=1)
                async with lock:
                    fail_count += 1
        except Exception:
            if retry < 1:
                await asyncio.sleep(3)
                try:
                    return await download_one(session, sem, i, doi, fname, fpath, retry=1)
                except:
                    pass
            async with lock:
                fail_count += 1
        try:
            if os.path.exists(fpath): os.remove(fpath)
        except:
            pass
        return False

async def main():
    sem = asyncio.Semaphore(CONCURRENCY)
    connector = aiohttp.TCPConnector(limit=CONCURRENCY, ssl=False)
    async with aiohttp.ClientSession(connector=connector) as session:
        tasks = []
        for i, doi, fname, fpath in missing:
            tasks.append(download_one(session, sem, i, doi, fname, fpath))
        await asyncio.gather(*tasks)
    
    elapsed = time.time() - start_time
    final_count = len([f for f in os.listdir(PDF_DIR) if f.endswith('.pdf')])
    print(f"\nDone in {elapsed/60:.1f}min: ok={ok_count} fail={fail_count} skip={already}")
    print(f"Total PDFs: {final_count}/{total}")
    
    with open(BATCH_LOG, 'w', encoding='utf-8') as f:
        f.write(f"[{time.strftime('%H:%M:%S')}] Total: {total}, Downloaded: {ok_count}, Failed: {fail_count}, Already: {already}, Final: {final_count}\n")

asyncio.run(main())
