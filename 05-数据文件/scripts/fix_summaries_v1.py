#!/usr/bin/env python3
"""Fix year summaries: replace '第?期' with actual issue number from metadata.
Also fix 总览 period from 2020-2025 to 2020-2026."""
import json, os, re

PAPERS_FILE = r'F:\Desktop\地理学报\05-数据文件\parsed\all_papers.json'
METADATA_FILE = r'F:\Desktop\地理学报\05-数据文件\parsed\metadata.json'
SUMMARIES_DIR = r'F:\Desktop\地理学报\03-年度汇总'
OVERVIEW_FILE = r'F:\Desktop\地理学报\00-总览-地理学报知识库.md'

# Load data
with open(PAPERS_FILE, 'r', encoding='utf-8') as f:
    papers = json.load(f)
with open(METADATA_FILE, 'r', encoding='utf-8') as f:
    metadata = json.load(f)

# Build doi -> issue map
doi_issue = {}
for p in papers:
    doi = p['doi']
    meta = metadata.get(doi, {})
    issue = meta.get('issue', str(p.get('issue', '')))
    if issue:
        doi_issue[doi] = issue

# Also build title -> issue map for fuzzy matching
title_issue = {}
for p in papers:
    title_issue[p['title']] = doi_issue.get(p['doi'], '')

# Fix each year summary
for year_file in os.listdir(SUMMARIES_DIR):
    if not year_file.endswith('.md'): continue
    filepath = os.path.join(SUMMARIES_DIR, year_file)
    
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Find all lines with "第?期"
    lines = content.split('\n')
    new_lines = []
    changed = 0
    
    for line in lines:
        if '第?期' in line and '[[' in line:
            # Extract DOI or title from the wikilink
            # Format: | 第?期 | [[04-论文条目/2020/理解地理耦合实现地理集成.md|理解地理耦合实现地理集成]] |
            m = re.search(r'\[\[04-论文条目/\d+/([^\|\.]+)\.md\|([^\]]+)\]\]', line)
            if m:
                title = m.group(2)
                issue = title_issue.get(title, '')
                if issue:
                    line = line.replace('第?期', f'第{issue}期')
                    changed += 1
        new_lines.append(line)
    
    if changed > 0:
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write('\n'.join(new_lines))
        print(f"Fixed {changed} entries in {year_file}")

# Fix 总览 period
with open(OVERVIEW_FILE, 'r', encoding='utf-8') as f:
    content = f.read()

content = content.replace('period: 2020-2025', 'period: 2020-2026')
# Also fix "2020-2025年" text references
content = content.replace('2020-2025年', '2020-2026年')

with open(OVERVIEW_FILE, 'w', encoding='utf-8') as f:
    f.write(content)
print("Fixed 总览 period: 2020-2025 → 2020-2026")

# Also fix category index "2020-2025年" references
cat_dir = r'F:\Desktop\地理学报\01-分类索引'
for cat_file in os.listdir(cat_dir):
    if not cat_file.endswith('.md'): continue
    filepath = os.path.join(cat_dir, cat_file)
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
    if '2020-2025年' in content:
        content = content.replace('2020-2025年', '2020-2026年')
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)
        print(f"Fixed period in {cat_file}")
