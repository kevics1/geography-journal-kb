"""
批量抓取地理学报论文 - 逐页稳健版
使用 playwright-cli，每次只处理一页，结果写入单独文件
"""
import subprocess
import json
import os
import time
import re
import shutil

PCLI = "C:/Users/Administrator/.workbuddy/binaries/node/workspace/node_modules/.bin/playwright-cli"
OUTPUT_DIR = "F:/Desktop/地理学报/05-数据文件/parsed/issues"
SRC_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "parsed", "issues")

YEAR_VOL = {2020: 75, 2021: 76, 2022: 77, 2023: 78, 2024: 79, 2025: 80}
EXTRACT_JS_FILE = "F:/Desktop/地理学报/05-数据文件/scripts/extract_page.js"

def run(cmd, timeout=25):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, shell=True)
        return r.stdout + r.stderr
    except subprocess.TimeoutExpired:
        return "TIMEOUT"
    except Exception as e:
        return f"ERROR:{e}"

def scrape_issue(year, vol, issue):
    """Scrape a single issue and return papers"""
    url = f"https://www.geog.com.cn/CN/Y{year}/V{vol}/I{issue}"
    key = f"{year}_{issue}"
    outfile = os.path.join(OUTPUT_DIR, f"{key}.json")
    
    if os.path.exists(outfile):
        with open(outfile, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data.get('papers', [])
    
    print(f"  {year}/{issue}...", end='', flush=True)
    
    # Navigate
    out = run(f'"{PCLI}" goto "{url}"', 20)
    if "TIMEOUT" in out or "ERR_" in out:
        print(" NAV_FAIL", end=' ')
        # Try one retry
        time.sleep(2)
        out = run(f'"{PCLI}" goto "{url}"', 25)
        if "TIMEOUT" in out or "ERR_" in out:
            print("✗")
            return []
    
    # Dismiss modal
    run(f'"{PCLI}" eval "()=>{{const m=document.getElementById(\"magModal\");if(m){{const b=m.querySelector(\"button.close,[data-dismiss=modal]\");if(b)b.click();else m.remove()}}return 1}}', 3)
    time.sleep(0.5)
    
    # Extract
    out = run(f'"{PCLI}" eval --filename={outfile} "()=>{{const r=[];const s=new Set();const ls=document.querySelectorAll(\"a\");for(const a of ls){{const h=a.getAttribute(\"href\")||\"\";if(!h.includes(\"dlxb\"))continue;const li=a.closest(\"li\");if(!li)continue;const ds=h.indexOf(\"10.11821/dlxb\");if(ds<0)continue;let d=h.substring(ds);const e=d.search(/[\\\"\\\\"\\s#?]/);if(e>0)d=d.substring(0,e);if(s.has(d))continue;s.add(d);const t=li.querySelector(\"a[href*=/CN/]\");const title=t?t.textContent.trim():\"\";const txt=li.textContent.trim();r.push({{title,doi:d,year:{year},volume:{vol},issue:{issue},txt:txt.substring(0,400)}});}}return JSON.stringify({{count:r.length,papers:r}});}}"', 10)
    
    if "TIMEOUT" in out:
        print(" EVAL_TIMEOUT ✗")
        return []
    
    # Read result
    try:
        with open(outfile, 'r', encoding='utf-8') as f:
            data = json.load(f)
        papers = data.get('papers', [])
        # Extract authors
        for p in papers:
            if p.get('txt') and p.get('title'):
                cm = re.search(r'\d{4},\s*\d+\(\s*\d+\s*\)\s*:\s*\d+-\d+', p['txt'])
                if cm:
                    ti = p['txt'].find(p['title'])
                    ci = p['txt'].find(cm.group(0))
                    if ti >= 0 and ci > ti:
                        p['authors'] = p['txt'][ti+len(p['title']):ci].replace('Select','').strip()
                del p['txt']
        # Re-save cleaned
        with open(outfile, 'w', encoding='utf-8') as f:
            json.dump({'count': len(papers), 'papers': papers}, f, ensure_ascii=False, indent=2)
        print(f" ✓{len(papers)}")
        return papers
    except Exception as e:
        print(f" PARSE_ERR:{e}")
        return []


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    
    all_papers = []
    
    # Collect all issue files
    issue_files = [f for f in os.listdir(OUTPUT_DIR) if f.endswith('.json')]
    issue_files.sort()
    
    completed = set()
    for f in issue_files:
        completed.add(f.replace('.json', ''))
    
    for year, vol in YEAR_VOL.items():
        for issue in range(1, 13):
            key = f"{year}_{issue}"
            papers = scrape_issue(year, vol, issue)
            if papers:
                all_papers.extend(papers)
            
            # Save combined after each issue
            combined_file = os.path.join(os.path.dirname(OUTPUT_DIR), "all_papers.json")
            with open(combined_file, 'w', encoding='utf-8') as f:
                json.dump(all_papers, f, ensure_ascii=False, indent=2)
            
            time.sleep(0.3)
    
    # Stats
    print(f"\nTotal: {len(all_papers)} papers")
    yc = {}
    for p in all_papers:
        y = p.get('year', 0)
        yc[y] = yc.get(y, 0) + 1
    for y in sorted(yc):
        print(f"  {y}: {yc[y]}")


if __name__ == "__main__":
    main()
