#!/usr/bin/env python3
"""v1 - Batch generate 4-layer analysis (What/Why/So What/Next) for each paper.
Reads PDF text, calls LLM via OpenAI-compatible API, writes to entry md files.
"""
import json, os, sys, time, re
import fitz  # PyMuPDF

PAPERS_FILE = r'F:\Desktop\地理学报\05-数据文件\parsed\all_papers.json'
METADATA_FILE = r'F:\Desktop\地理学报\05-数据文件\parsed\metadata.json'
PDF_DIR = r'F:\Desktop\地理学报\05-数据文件\raw\pdfs'
ENTRIES_DIR = r'F:\Desktop\地理学报\04-论文条目'
ANALYSIS_FILE = r'F:\Desktop\地理学报\05-数据文件\parsed\analysis.json'
API_BASE = 'http://localhost:20128/v1'
API_MODEL = 'cc'

# Load papers
with open(PAPERS_FILE, 'r', encoding='utf-8') as f:
    papers = json.load(f)

# Load metadata
metadata = {}
if os.path.exists(METADATA_FILE):
    with open(METADATA_FILE, 'r', encoding='utf-8') as f:
        metadata = json.load(f)

# Load existing analysis
analysis = {}
if os.path.exists(ANALYSIS_FILE):
    with open(ANALYSIS_FILE, 'r', encoding='utf-8') as f:
        analysis = json.load(f)

def extract_pdf_text(idx, paper):
    """Extract text from PDF file."""
    fname = f"idx{str(idx).zfill(4)}_{paper['year']}_v{paper['volume']}_i{str(paper['issue']).zfill(2)}.pdf"
    fpath = os.path.join(PDF_DIR, fname)
    if not os.path.exists(fpath):
        return None
    try:
        doc = fitz.open(fpath)
        # Extract first 4 pages (usually enough for understanding)
        text = ''
        max_pages = min(4, len(doc))
        for i in range(max_pages):
            text += doc[i].get_text() + '\n'
        doc.close()
        # Clean up
        text = re.sub(r'\n{3,}', '\n\n', text)
        text = text.strip()
        # Limit to ~6000 chars to fit in context
        if len(text) > 6000:
            text = text[:6000]
        return text
    except Exception as e:
        return None

def generate_analysis(paper, pdf_text, abstract):
    """Call LLM to generate 4-layer analysis."""
    try:
        import openai
        client = openai.OpenAI(base_url=API_BASE, api_key='dummy')
        
        prompt = f"""你是一位地理学学术分析专家。请对以下论文进行四层递进框架分析。

论文标题：{paper['title']}
作者：{paper['authors']}

摘要：{abstract[:500]}

论文正文（节选）：
{pdf_text[:4000]}

请严格按照以下四层框架输出，每层用2-3句精炼表达，拒绝AI套话和模板风格：

## 四层框架分析

### What（研究对象与核心发现）
[这篇论文研究了什么？核心发现是什么？]

### Why（研究动机与理论依据）
[为什么要研究这个问题？理论或现实驱动力是什么？]

### So What（学术贡献与实践意义）
[这个发现为什么重要？对学科或实践有何意义？]

### What Next（研究局限与未来方向）
[还有什么未解决的问题？下一步研究方向是什么？]"""

        response = client.chat.completions.create(
            model=API_MODEL,
            messages=[
                {'role': 'system', 'content': '你是地理学学术分析专家。输出精炼、有深度，拒绝AI套话。用中文回答。'},
                {'role': 'user', 'content': prompt}
            ],
            temperature=0.3,
            max_tokens=800
        )
        return response.choices[0].message.content
    except Exception as e:
        print(f"  LLM error: {e}")
        return None

def update_entry_with_analysis(filepath, analysis_text):
    """Append 4-layer analysis to entry markdown."""
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Remove old analysis if exists
    if '## 四层框架分析' in content:
        content = re.sub(r'\n## 四层框架分析.*', '', content, flags=re.DOTALL)
    
    # Append analysis
    content = content.rstrip() + '\n\n' + analysis_text + '\n'
    
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(content)

def main():
    # Find papers needing analysis
    need_analysis = []
    for i, p in enumerate(papers):
        doi = p['doi']
        if doi not in analysis:
            need_analysis.append((i, p))
    
    print(f"Total: {len(papers)}, Need analysis: {len(need_analysis)}")
    
    if not need_analysis:
        print("All papers analyzed!")
        return
    
    ok = 0
    fail = 0
    start = time.time()
    
    for idx, (i, p) in enumerate(need_analysis):
        doi = p['doi']
        
        # Extract PDF text
        pdf_text = extract_pdf_text(i, p)
        if not pdf_text:
            fail += 1
            analysis[doi] = {'error': 'no_pdf_text'}
            continue
        
        # Get abstract from metadata
        meta = metadata.get(doi, {})
        abstract = meta.get('abstract', '')
        
        # Generate analysis
        result = generate_analysis(p, pdf_text, abstract)
        if result:
            analysis[doi] = {'analysis': result, 'timestamp': time.strftime('%Y-%m-%d %H:%M')}
            ok += 1
            
            # Update entry file
            year = str(p['year'])
            year_dir = os.path.join(ENTRIES_DIR, year)
            title = p['title']
            safe_title = title.replace('/', '／').replace('\\', '＼').replace(':', '：').replace('*', '＊').replace('?', '？').replace('"', '＂').replace('<', '＜').replace('>', '＞').replace('|', '｜')
            filepath = os.path.join(year_dir, f'{safe_title}.md')
            
            if os.path.exists(filepath):
                update_entry_with_analysis(filepath, result)
            else:
                # Fuzzy match
                for f in os.listdir(year_dir):
                    if f.endswith('.md') and title[:10] in f:
                        update_entry_with_analysis(os.path.join(year_dir, f), result)
                        break
        else:
            fail += 1
        
        # Save progress every 10
        if (ok + fail) % 10 == 0:
            elapsed = time.time() - start
            rate = (ok + fail) / elapsed if elapsed > 0 else 0
            remaining = len(need_analysis) - ok - fail
            eta = remaining / rate / 60 if rate > 0 else 0
            print(f"  [{ok+fail}/{len(need_analysis)}] ok={ok} fail={fail} rate={rate:.2f}/s ETA={eta:.0f}min")
            
            with open(ANALYSIS_FILE, 'w', encoding='utf-8') as f:
                json.dump(analysis, f, ensure_ascii=False, indent=2)
    
    # Final save
    with open(ANALYSIS_FILE, 'w', encoding='utf-8') as f:
        json.dump(analysis, f, ensure_ascii=False, indent=2)
    
    elapsed = time.time() - start
    print(f"\nDone in {elapsed/60:.1f}min: ok={ok} fail={fail}")
    print(f"Total analyzed: {len([v for v in analysis.values() if 'analysis' in v])}")

if __name__ == '__main__':
    main()
