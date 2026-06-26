#!/usr/bin/env python3
"""Full metadata mismatch scan + deep audit"""
import json, os, re, glob, fitz

base = r'F:\Desktop\地理学报'
pdf_dir = os.path.join(base, '05-数据文件', 'raw', 'pdfs')
papers = json.load(open(os.path.join(base, '05-数据文件', 'parsed', 'all_papers.json'), 'r', encoding='utf-8'))

# 1. Full metadata mismatch scan
print('=== 元数据错配全量扫描 ===')
mismatch_count = 0
mismatch_list = []
for i, p in enumerate(papers):
    # Try both filename patterns
    for pattern in [f'idx{i:04d}_{p["year"]}_v{p["volume"]}_i{p["issue"]:02d}.pdf',
                    f'idx{i:04d}_{p["year"]}_v{p["volume"]}i{p["issue"]:02d}.pdf']:
        fpath = os.path.join(pdf_dir, pattern)
        if os.path.exists(fpath):
            try:
                doc = fitz.open(fpath)
                text = doc[0].get_text()
                doc.close()
                meta_title = p['title'].replace(' ', '').replace('—', '').replace('-', '')[:8]
                pdf_clean = text.replace(' ', '').replace('\r', '').replace('\n', '').replace('—', '').replace('-', '')
                if meta_title not in pdf_clean:
                    mismatch_count += 1
                    # Extract actual title from PDF
                    lines = [l.strip() for l in text.split('\n') if l.strip()]
                    actual_title = ''
                    for j, line in enumerate(lines):
                        if 'ACTA GEOGRAPHICA' in line:
                            # Skip vol/issue lines, get title
                            for k in range(j+1, min(j+6, len(lines))):
                                if lines[k] and not any(x in lines[k] for x in ['Vol.', 'No.', '第', 'January','February','March','April','May','June','July','August','September','October','November','December']):
                                    actual_title = lines[k]
                                    break
                            break
                    mismatch_list.append((i, p['title'][:40], actual_title[:40], p['doi']))
            except:
                pass
            break

print(f'错配总数: {mismatch_count}/{len(papers)}')
if mismatch_count > 0:
    print(f'\n错配详情 (前30条):')
    for idx, meta_t, actual_t, doi in mismatch_list[:30]:
        print(f'  idx{idx:04d} | meta="{meta_t}" | actual="{actual_t}" | {doi}')

# 2. Entry files without matching paper in all_papers.json
entry_dir = os.path.join(base, '04-论文条目')
entry_files = sorted(glob.glob(entry_dir + '/**/*.md', recursive=True))
print(f'\n=== 条目文件 vs all_papers.json ===')
print(f'条目文件: {len(entry_files)} | JSON条目: {len(papers)}')

# 3. Check 2023/2024/2025 title style (short topic vs full title)
print(f'\n=== 标题风格异常 (疑似短标题) ===')
short_title_count = 0
for i, p in enumerate(papers):
    if len(p['title']) < 12 and p['year'] >= 2023:
        short_title_count += 1
        print(f'  idx{i:04d} ({p["year"]}): "{p["title"]}"')
print(f'短标题论文: {short_title_count}')

# 4. PDF count vs expected
pdf_files = [f for f in os.listdir(pdf_dir) if f.endswith('.pdf')]
print(f'\n=== PDF文件 ===')
print(f'PDF文件数: {len(pdf_files)} | 论文总数: {len(papers)} | 差: {len(papers) - len(pdf_files)}')

# 5. Duplicate DOI check
dois = [p['doi'] for p in papers]
dup_dois = [d for d in set(dois) if dois.count(d) > 1]
print(f'\n=== 重复DOI ===')
print(f'重复数: {len(dup_dois)}')
for d in dup_dois[:5]:
    indices = [i for i, p in enumerate(papers) if p['doi'] == d]
    print(f'  {d}: idx {indices}')

# 6. Entry file - frontmatter issue check
print(f'\n=== 条目frontmatter issue字段 ===')
issue_patterns = {}
for ef in entry_files:
    with open(ef, 'r', encoding='utf-8') as f:
        content = f.read()
    m = re.search(r'issue:\s*["\']?(\S+?)["\']?\s*$', content, re.MULTILINE)
    if m:
        val = m.group(1)
        if val not in issue_patterns:
            issue_patterns[val] = 0
        issue_patterns[val] += 1
for v, c in sorted(issue_patterns.items(), key=lambda x: -x[1])[:10]:
    print(f'  issue={v}: {c}条')
