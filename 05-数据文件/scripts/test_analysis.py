#!/usr/bin/env python3
"""Test single paper analysis"""
import json, fitz, re, openai, os

papers = json.load(open(r'F:\Desktop\地理学报\05-数据文件\parsed\all_papers.json', 'r', encoding='utf-8'))
metadata = json.load(open(r'F:\Desktop\地理学报\05-数据文件\parsed\metadata.json', 'r', encoding='utf-8'))

p = papers[0]
doi = p['doi']
meta = metadata.get(doi, {})

fname = f"idx0000_{p['year']}_v{p['volume']}_i{str(p['issue']).zfill(2)}.pdf"
fpath = os.path.join(r'F:\Desktop\地理学报\05-数据文件\raw\pdfs', fname)

import os
doc = fitz.open(fpath)
text = ''
for i in range(min(3, len(doc))):
    text += doc[i].get_text() + '\n'
doc.close()
text = re.sub(r'\n{3,}', '\n\n', text)[:4000]

abstract = meta.get('abstract', '')[:400]

prompt = f"""请对以下论文进行四层递进框架分析。

论文标题：{p['title']}
作者：{p['authors']}

摘要：{abstract}

论文正文（节选）：
{text[:3000]}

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

client = openai.OpenAI(base_url='http://localhost:20128/v1', api_key='dummy')
response = client.chat.completions.create(
    model='cc',
    messages=[
        {'role': 'system', 'content': '你是地理学学术分析专家。输出精炼、有深度，拒绝AI套话。用中文回答。'},
        {'role': 'user', 'content': prompt}
    ],
    temperature=0.3,
    max_tokens=800
)

print(response.choices[0].message.content)
