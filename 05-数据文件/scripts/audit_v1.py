#!/usr/bin/env python3
"""Comprehensive knowledge base audit"""
import json, os, re, glob

base = r'F:\Desktop\地理学报'
entry_dir = os.path.join(base, '04-论文条目')
summary_dir = os.path.join(base, '03-年度汇总')

papers = json.load(open(os.path.join(base, '05-数据文件', 'parsed', 'all_papers.json'), 'r', encoding='utf-8'))
entry_files = sorted(glob.glob(entry_dir + '/**/*.md', recursive=True))

# 1. Counts
print(f'=== 知识库审计报告 ===')
print(f'\n条目文件: {len(entry_files)} | all_papers.json: {len(papers)}')

# 2. Frontmatter field completeness
missing = {'keywords':0, 'pages':0, 'citation_count':0, 'abstract':0, 'regions':0, 'categories':0}
has_framework = 0
region_link_issues = 0
region_fm_issues = 0
pdf_link_missing = 0
issue_q_frontmatter = 0
for ef in entry_files:
    with open(ef, 'r', encoding='utf-8') as f:
        content = f.read()
    
    m = re.match(r'^---\n(.*?)\n---', content, re.DOTALL)
    if m:
        fm = m.group(1)
        if 'keywords: []' in fm: missing['keywords'] += 1
        if 'pages: ""' in fm or 'pages: ' not in fm: missing['pages'] += 1
        if 'citation_count: 0' in fm: missing['citation_count'] += 1
        if 'regions: []' in fm: missing['regions'] += 1
        if 'categories: []' in fm: missing['categories'] += 1
        if 'issue: 第?期' in fm or ('issue:' in fm and fm.split('issue:')[1].strip().strip('"') == ''):
            issue_q_frontmatter += 1
    
    # Abstract check - handle EOF case
    abs_m = re.search(r'## 摘要\n\n(.+?)(?=\n##|\Z)', content, re.DOTALL)
    if not abs_m or len(abs_m.group(1).strip()) < 20:
        missing['abstract'] += 1
    
    # Region link check
    if re.search(r'\[\[全国研究\.md\s*\|', content):
        region_link_issues += 1
    m2 = re.match(r'^---\n(.*?)\n---', content, re.DOTALL)
    if m2 and '全国/跨区域' in m2.group(1):
        region_fm_issues += 1
    
    # PDF link
    if 'PDF' not in content and 'pdf' not in content:
        pdf_link_missing += 1
    
    # Framework remnants
    if '四层框架' in content:
        has_framework += 1

print(f'\n--- 字段完整性 ---')
print(f'keywords为空:   {missing["keywords"]}')
print(f'pages为空:      {missing["pages"]}')
print(f'citation=0:     {missing["citation_count"]}')
print(f'abstract缺失:   {missing["abstract"]}')
print(f'regions为空:    {missing["regions"]}')
print(f'categories为空: {missing["categories"]}')

print(f'\n--- 结构问题 ---')
print(f'region链接用全国研究.md: {region_link_issues}')
print(f'frontmatter用全国/跨区域: {region_fm_issues}')
print(f'条目frontmatter issue=第?期: {issue_q_frontmatter}')
print(f'无PDF链接: {pdf_link_missing}')
print(f'四层框架残留: {has_framework}')

# 3. Summary files check
print(f'\n--- 年度摘要文件 ---')
summary_issue_issues = 0
for sf in glob.glob(summary_dir + '/**/*.md', recursive=True):
    with open(sf, 'r', encoding='utf-8') as f:
        c = f.read()
    if '第?期' in c:
        summary_issue_issues += 1
print(f'含"第?期"的摘要文件: {summary_issue_issues}')

# 4. Overview
overview = os.path.join(base, '00-总览-地理学报知识库.md')
if os.path.exists(overview):
    with open(overview, 'r', encoding='utf-8') as f:
        oc = f.read()
    print(f'\n--- 总览 ---')
    print(f'总览含2026: {"2026" in oc}')
    print(f'总览含第?期: {oc.count("第?期")}')

# 5. Year coverage
years = sorted(set(p['year'] for p in papers))
print(f'\n--- 年份覆盖 ---')
for y in years:
    n = sum(1 for p in papers if p['year'] == y)
    print(f'  {y}: {n}篇')

# 6. Metadata mismatch (spot check first 20)
print(f'\n--- 元数据错配风险 (首批20篇) ---')
mismatch_found = 0
import fitz
pdf_dir = os.path.join(base, '05-数据文件', 'raw', 'pdfs')
for i in range(min(20, len(papers))):
    p = papers[i]
    fname = f'idx{i:04d}_{p["year"]}_v{p["volume"]}i{p["issue"]:02d}.pdf'
    fpath = os.path.join(pdf_dir, fname)
    fname2 = f'idx{i:04d}_{p["year"]}_v{p["volume"]}_i{p["issue"]:02d}.pdf'
    fpath2 = os.path.join(pdf_dir, fname2)
    if os.path.exists(fpath):
        doc = fitz.open(fpath)
        title_text = doc[0].get_text()
        doc.close()
        if p['title'][:5] not in title_text:
            mismatch_found += 1
            print(f'  idx{i:04d}: meta="{p["title"][:30]}" ≠ PDF first page (no match)')
    elif os.path.exists(fpath2):
        doc = fitz.open(fpath2)
        title_text = doc[0].get_text()
        doc.close()
        if p['title'][:5] not in title_text:
            mismatch_found += 1
            print(f'  idx{i:04d}: meta="{p["title"][:30]}" ≠ PDF first page (no match)')
    else:
        print(f'  idx{i:04d}: PDF not found ({fname})')

print(f'首批20篇元数据错配: {mismatch_found}')

# 7. 2019 papers
early = [p for p in papers if p['year'] < 2020]
if early:
    print(f'\n--- 早期论文 ---')
    for p in early:
        print(f'  {p["year"]}: {p["title"][:50]}')
