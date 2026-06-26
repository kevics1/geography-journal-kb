#!/usr/bin/env python3
"""v1 - Batch scrape metadata from geog.com.cn and update paper entries.
Extracts: keywords, abstract, pages, volume, issue from HTML meta tags.
Also saves a master JSON with all metadata for downstream use.
"""
import json, os, sys, time, re, html
import subprocess, concurrent.futures

PAPERS_FILE = r'F:\Desktop\地理学报\05-数据文件\parsed\all_papers.json'
PDF_DIR = r'F:\Desktop\地理学报\05-数据文件\raw\pdfs'
ENTRIES_DIR = r'F:\Desktop\地理学报\04-论文条目'
METADATA_FILE = r'F:\Desktop\地理学报\05-数据文件\parsed\metadata.json'
BASE_URL = 'https://www.geog.com.cn/CN/'
CONCURRENCY = 4
MIN_SIZE = 10000

def extract_meta(name, src):
    m = re.search(rf'name="{re.escape(name)}" content="([^"]+)"', src)
    if m:
        val = m.group(1)
        for _ in range(3):
            val = html.unescape(val)
        return val.strip()
    return ''

def fetch_metadata(doi):
    """Fetch keywords, abstract, pages from article page."""
    try:
        result = subprocess.run(
            ['curl', '-s', '-L', '--connect-timeout', '15', '--max-time', '30', f'{BASE_URL}{doi}'],
            capture_output=True, text=True, timeout=45
        )
        page = result.stdout
        if not page or len(page) < 500:
            return None
        
        keywords = extract_meta('keywords', page)
        abstract = extract_meta('description', page)
        volume = extract_meta('dc.citation.volume', page)
        issue = extract_meta('dc.citation.issue', page)
        spage = extract_meta('dc.citation.spage', page)
        epage = extract_meta('dc.citation.epage', page)
        pages = f'{spage}-{epage}' if spage and epage else ''
        
        return {
            'keywords': [k.strip() for k in keywords.split('，') if k.strip()] if keywords else [],
            'abstract': abstract,
            'volume': volume,
            'issue': issue,
            'pages': pages
        }
    except Exception as e:
        return None

def update_entry_md(filepath, meta, paper):
    """Update an existing paper entry markdown file with new metadata."""
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Update YAML frontmatter fields
    if meta.get('keywords'):
        content = re.sub(r'keywords: \[\]', f'keywords: {json.dumps(meta["keywords"], ensure_ascii=False)}', content)
    if meta.get('pages'):
        content = re.sub(r'pages: ""', f'pages: "{meta["pages"]}"', content)
    if meta.get('volume') and 'volume: 0' in content:
        content = re.sub(r'volume: \d+', f'volume: {meta["volume"]}', content)
    if meta.get('issue') and 'issue: 0' in content:
        content = re.sub(r'issue: \d+', f'issue: {meta["issue"]}', content)
    
    # Add abstract section after ## 基本信息 block
    if meta.get('abstract') and '## 摘要' not in content:
        abstract_section = f'\n## 摘要\n\n{meta["abstract"]}\n'
        # Insert after 研究区域 section or before the trailing link
        if '## 研究区域' in content:
            content = content.replace('\n- [[2026年论文汇总]]', '')  # remove trailing
            content = content.replace('\n- [[2020年论文汇总]]', '')
            content = content.replace('\n- [[2021年论文汇总]]', '')
            content = content.replace('\n- [[2022年论文汇总]]', '')
            content = content.replace('\n- [[2023年论文汇总]]', '')
            content = content.replace('\n- [[2024年论文汇总]]', '')
            content = content.replace('\n- [[2025年论文汇总]]', '')
            # Find the last ## section and append after it
            last_section = content.rfind('\n- [[')
            if last_section > 0:
                end_of_line = content.find('\n', last_section + 1)
                if end_of_line == -1:
                    end_of_line = len(content)
                content = content[:end_of_line] + abstract_section + content[end_of_line:]
            else:
                content += abstract_section
    
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(content)

def main():
    with open(PAPERS_FILE, 'r', encoding='utf-8') as f:
        papers = json.load(f)
    
    # Check for existing metadata cache
    existing_meta = {}
    if os.path.exists(METADATA_FILE):
        with open(METADATA_FILE, 'r', encoding='utf-8') as f:
            existing_meta = json.load(f)
        print(f"Existing metadata cache: {len(existing_meta)} entries")
    
    # Find papers needing metadata
    need_fetch = []
    for i, p in enumerate(papers):
        if p['doi'] not in existing_meta or not existing_meta[p['doi']].get('keywords'):
            need_fetch.append((i, p))
    
    print(f"Total: {len(papers)}, Need fetch: {len(need_fetch)}")
    
    if need_fetch:
        ok = 0
        fail = 0
        start = time.time()
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=CONCURRENCY) as executor:
            futures = {}
            for i, p in need_fetch:
                f = executor.submit(fetch_metadata, p['doi'])
                futures[f] = (i, p)
            
            for f in concurrent.futures.as_completed(futures):
                i, p = futures[f]
                result = f.result()
                if result and (result.get('keywords') or result.get('abstract')):
                    existing_meta[p['doi']] = result
                    ok += 1
                else:
                    fail += 1
                
                if (ok + fail) % 20 == 0:
                    elapsed = time.time() - start
                    rate = (ok + fail) / elapsed if elapsed > 0 else 0
                    remaining = len(need_fetch) - ok - fail
                    eta = remaining / rate / 60 if rate > 0 else 0
                    print(f"  [{ok+fail}/{len(need_fetch)}] ok={ok} fail={fail} rate={rate:.1f}/s ETA={eta:.0f}min")
                
                # Save cache every 50
                if (ok + fail) % 50 == 0:
                    with open(METADATA_FILE, 'w', encoding='utf-8') as f:
                        json.dump(existing_meta, f, ensure_ascii=False, indent=2)
        
        # Final save
        with open(METADATA_FILE, 'w', encoding='utf-8') as f:
            json.dump(existing_meta, f, ensure_ascii=False, indent=2)
        
        print(f"Fetch done: ok={ok} fail={fail} in {(time.time()-start)/60:.1f}min")
    
    # Now update all entry markdown files
    print("\nUpdating entry files...")
    updated = 0
    for i, p in enumerate(papers):
        doi = p['doi']
        meta = existing_meta.get(doi, {})
        if not meta:
            continue
        
        # Find entry file
        year = str(p['year'])
        year_dir = os.path.join(ENTRIES_DIR, year)
        if not os.path.isdir(year_dir):
            continue
        
        # Match by title
        title = p['title']
        # Handle special chars in filename
        safe_title = title.replace('/', '／').replace('\\', '＼').replace(':', '：').replace('*', '＊').replace('?', '？').replace('"', '＂').replace('<', '＜').replace('>', '＞').replace('|', '｜')
        filepath = os.path.join(year_dir, f'{safe_title}.md')
        
        if os.path.exists(filepath):
            update_entry_md(filepath, meta, p)
            updated += 1
        else:
            # Try fuzzy match
            for f in os.listdir(year_dir):
                if f.endswith('.md') and title[:10] in f:
                    update_entry_md(os.path.join(year_dir, f), meta, p)
                    updated += 1
                    break
    
    print(f"Updated {updated}/{len(papers)} entry files")

if __name__ == '__main__':
    main()
