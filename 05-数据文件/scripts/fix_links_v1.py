#!/usr/bin/env python3
"""Fix 3 issues: 1) broken wikilinks in entries, 2) add PDF links to entries, 3) fix region naming"""
import os, re, glob, json

base = r'F:\Desktop\地理学报'
entry_dir = os.path.join(base, '04-论文条目')
pdf_dir = os.path.join(base, '05-数据文件', 'raw', 'pdfs')

# Build mapping: basename.md → correct relative path from vault root
path_map = {}
for subdir in ['01-分类索引', '02-研究区域', '03-年度汇总']:
    for f in os.listdir(os.path.join(base, subdir)):
        if f.endswith('.md'):
            path_map[f] = f'{subdir}/{f}'

# Also add year summary links
year_map = {}
for y in range(2020, 2027):
    fname = f'{y}年论文汇总.md'
    year_map[f'{y}年'] = f'03-年度汇总/{fname}'
    year_map[fname] = f'03-年度汇总/{fname}'

# Load papers for PDF filename mapping
papers = json.load(open(os.path.join(base, '05-数据文件', 'parsed', 'all_papers.json'), 'r', encoding='utf-8'))

# Build DOI→idx mapping for PDF links
doi_to_idx = {}
for i, p in enumerate(papers):
    doi_to_idx[p['doi']] = i

fixed_links = 0
added_pdf = 0
fixed_region = 0

for ef in glob.glob(entry_dir + '/**/*.md', recursive=True):
    with open(ef, 'r', encoding='utf-8') as f:
        content = f.read()
    
    original = content
    
    # 1. Fix broken wikilinks - add path prefix
    def fix_link(m):
        global fixed_links
        full = m.group(0)
        target = m.group(1)
        display = m.group(2) if m.group(2) else target
        
        basename = os.path.basename(target)
        if basename in path_map:
            fixed_links += 1
            correct_path = path_map[basename]
            if m.group(2):
                return f'[[{correct_path}|{display}]]'
            else:
                return f'[[{correct_path}]]'
        return full
    
    content = re.sub(r'\[\[([^\]|]+?)(?:\|(.+?))?\]\]', fix_link, content)
    
    # 2. Fix "全国/跨区域" in frontmatter → "全国研究" (to match region file name)
    if '全国/跨区域' in content:
        content = content.replace('全国/跨区域', '全国研究')
        fixed_region += 1
    
    # 3. Add PDF link if missing
    if '## PDF' not in content and '## pdf' not in content:
        # Extract DOI from frontmatter or content
        doi_m = re.search(r'doi:\s*["\']?(10\.11821/dlxb\d+)["\']?', content)
        if not doi_m:
            # Try to find DOI in the entry content
            doi_m = re.search(r'10\.11821/dlxb\d{10}', content)
        
        if doi_m:
            doi = doi_m.group(1).strip('"').strip("'")
            # Find PDF filename
            idx = doi_to_idx.get(doi)
            if idx is not None:
                p = papers[idx]
                # Try both filename patterns
                for pattern in [f'idx{idx:04d}_{p["year"]}_v{p["volume"]}_i{p["issue"]:02d}.pdf',
                                f'idx{idx:04d}_{p["year"]}_v{p["volume"]}i{p["issue"]:02d}.pdf']:
                    if os.path.exists(os.path.join(pdf_dir, pattern)):
                        pdf_rel = f'05-数据文件/raw/pdfs/{pattern}'
                        # Insert PDF section before 摘要
                        content = content.replace(
                            '## 摘要',
                            f'## PDF\n\n- 📄 [下载全文]({pdf_rel})\n- 🌐 [在线阅读](https://www.geog.com.cn/CN/{doi})\n\n## 摘要'
                        )
                        added_pdf += 1
                        break
    
    if content != original:
        with open(ef, 'w', encoding='utf-8') as f:
            f.write(content)

print(f'=== 修复完成 ===')
print(f'修复断链: {fixed_links}')
print(f'添加PDF链接: {added_pdf}')
print(f'修复region命名: {fixed_region}')

# Verify
broken = 0
for ef in glob.glob(entry_dir + '/**/*.md', recursive=True):
    with open(ef, 'r', encoding='utf-8') as f:
        content = f.read()
    links = re.findall(r'\[\[([^\]|]+?)(?:\|.*?)?\]\]', content)
    for link in links:
        if '.md' not in link and '/' not in link:
            continue
        target = os.path.join(base, link)
        if not os.path.exists(target):
            broken += 1
            if broken <= 5:
                print(f'  仍断链: {link}')

print(f'剩余断链: {broken}')

# Check PDF links
no_pdf = 0
for ef in glob.glob(entry_dir + '/**/*.md', recursive=True):
    with open(ef, 'r', encoding='utf-8') as f:
        content = f.read()
    if '## PDF' not in content:
        no_pdf += 1
print(f'仍缺PDF链接: {no_pdf}')
