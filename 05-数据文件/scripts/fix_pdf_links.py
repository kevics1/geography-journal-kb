#!/usr/bin/env python3
"""Add PDF links to all entries using title→DOI→PDF mapping"""
import os, re, glob, json

base = r'F:\Desktop\地理学报'
entry_dir = os.path.join(base, '04-论文条目')
pdf_dir = os.path.join(base, '05-数据文件', 'raw', 'pdfs')
papers = json.load(open(os.path.join(base, '05-数据文件', 'parsed', 'all_papers.json'), 'r', encoding='utf-8'))

# Build title→(idx, doi) mapping
title_map = {}
for i, p in enumerate(papers):
    title_map[p['title']] = (i, p['doi'])

# Also build DOI→idx
doi_map = {}
for i, p in enumerate(papers):
    doi_map[p['doi']] = i

added = 0
skipped = 0
no_pdf_file = 0

for ef in glob.glob(entry_dir + '/**/*.md', recursive=True):
    with open(ef, 'r', encoding='utf-8') as f:
        content = f.read()
    
    if '## PDF' in content:
        skipped += 1
        continue
    
    # Extract title from frontmatter
    title_m = re.search(r'^title:\s*["\']?(.+?)["\']?\s*$', content, re.MULTILINE)
    if not title_m:
        skipped += 1
        continue
    
    title = title_m.group(1).strip('"').strip("'")
    
    # Find in papers
    info = title_map.get(title)
    if not info:
        # Try fuzzy: strip punctuation
        clean_title = title.replace('—', '-').replace('–', '-').replace('"', '').replace('"', '')
        for t, v in title_map.items():
            if t.replace('—', '-').replace('–', '-').replace('"', '').replace('"', '') == clean_title:
                info = v
                break
    
    if not info:
        skipped += 1
        continue
    
    idx, doi = info
    
    # Find PDF file
    p = papers[idx]
    pdf_found = None
    for pattern in [f'idx{idx:04d}_{p["year"]}_v{p["volume"]}_i{p["issue"]:02d}.pdf',
                    f'idx{idx:04d}_{p["year"]}_v{p["volume"]}i{p["issue"]:02d}.pdf']:
        if os.path.exists(os.path.join(pdf_dir, pattern)):
            pdf_found = pattern
            break
    
    if not pdf_found:
        no_pdf_file += 1
        # Still add online link
        pdf_section = f'## PDF\n\n- 🌐 [在线阅读](https://www.geog.com.cn/CN/{doi})\n'
    else:
        pdf_rel = f'05-数据文件/raw/pdfs/{pdf_found}'
        pdf_section = f'## PDF\n\n- 📄 [下载全文]({pdf_rel})\n- 🌐 [在线阅读](https://www.geog.com.cn/CN/{doi})\n'
    
    # Insert before 摘要
    if '## 摘要' in content:
        content = content.replace('## 摘要', pdf_section + '\n## 摘要')
    else:
        content += '\n' + pdf_section
    
    with open(ef, 'w', encoding='utf-8') as f:
        f.write(content)
    added += 1

print(f'=== PDF链接添加完成 ===')
print(f'添加: {added}')
print(f'跳过(已有): {skipped}')
print(f'无PDF文件(仅在线链接): {no_pdf_file}')
