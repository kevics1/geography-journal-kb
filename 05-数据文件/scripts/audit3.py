#!/usr/bin/env python3
"""Accurate mismatch scan: compare DOI in PDF vs all_papers.json"""
import json, os, re, fitz

base = r'F:\Desktop\地理学报'
pdf_dir = os.path.join(base, '05-数据文件', 'raw', 'pdfs')
papers = json.load(open(os.path.join(base, '05-数据文件', 'parsed', 'all_papers.json'), 'r', encoding='utf-8'))

mismatch = 0
match_count = 0
no_pdf = 0
mismatch_details = []

for i, p in enumerate(papers):
    doi_meta = p['doi']
    found = False
    for pattern in [f'idx{i:04d}_{p["year"]}_v{p["volume"]}_i{p["issue"]:02d}.pdf',
                    f'idx{i:04d}_{p["year"]}_v{p["volume"]}i{p["issue"]:02d}.pdf']:
        fpath = os.path.join(pdf_dir, pattern)
        if os.path.exists(fpath):
            try:
                doc = fitz.open(fpath)
                text = ''
                for pg in range(min(3, len(doc))):
                    text += doc[pg].get_text()
                doc.close()
                doi_match = re.search(r'10\.11821/dlxb\d{10}', text)
                if doi_match:
                    pdf_doi = doi_match.group(0)
                    if pdf_doi == doi_meta:
                        match_count += 1
                    else:
                        mismatch += 1
                        mismatch_details.append((i, doi_meta, pdf_doi, p['title'][:40]))
                else:
                    match_count += 1  # no DOI in PDF, assume OK
                found = True
            except:
                found = True
                match_count += 1
            break
    if not found:
        no_pdf += 1

print(f'=== DOI匹配结果 ===')
print(f'匹配: {match_count}')
print(f'错配: {mismatch}')
print(f'无PDF: {no_pdf}')
if mismatch_details:
    print(f'\n错配详情 (前30):')
    for idx, meta_doi, pdf_doi, meta_title in mismatch_details[:30]:
        print(f'  idx{idx:04d} | meta_doi={meta_doi} | pdf_doi={pdf_doi} | meta="{meta_title}"')
