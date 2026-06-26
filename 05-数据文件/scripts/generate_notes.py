"""
生成 Obsidian 知识库笔记
入口: generate_notes.py
"""
import json, re, os, sys
from pathlib import Path
from collections import defaultdict, Counter

BASE = Path("F:/Desktop/地理学报")
PAPER_DIR = BASE / "04-论文条目"
CAT_DIR = BASE / "01-分类索引"
REG_DIR = BASE / "02-研究区域"
SUM_DIR = BASE / "03-年度汇总"

CAT_NAMES = ["自然地理学","气候与全球变化","人文地理学","城市与区域发展","农业与乡村地理","地理信息科学","生态环境","交通与基础设施","人口与健康地理","旅游地理","政治与地缘","跨学科研究"]
REG_NAMES = ["青藏高原","西北干旱区","东北地区","华北地区","华东地区","华南地区","西南地区","海洋与海岸带","全国研究","国际研究"]
REG_MAP = {"青藏高原":"青藏高原","西北干旱区":"西北干旱区","东北地区":"东北地区","华北地区":"华北地区","华东地区":"华东地区","华南地区":"华南地区","西南地区":"西南地区","海洋与海岸带":"海洋与海岸带","全国/跨区域":"全国研究","国际/全球":"国际研究"}

def safe_fn(title):
    return re.sub(r'[\\/:*?"<>|]', '-', title.strip())[:80]

def mk_paper(p):
    title = p.get('title','?')
    fn = safe_fn(title) + '.md'
    y = p.get('year',0)
    d = PAPER_DIR / str(y); d.mkdir(parents=True, exist_ok=True)
    fp = d / fn
    authors = [a.strip() for a in p.get('authors','').split(',') if a.strip()]
    cats = p.get('categories',[])
    regs = p.get('regions',[])
    
    fm = {
        "title": title, "authors": authors, "year": y,
        "journal": "地理学报", "volume": p.get('volume',''),
        "issue": p.get('issue',''), "pages": p.get('pages',''),
        "categories": cats, "regions": regs,
        "keywords": p.get('keywords',[]),
        "citation_count": p.get('citation_count',0),
        "created": "2026-06-20"
    }
    
    lines = ["---"]
    for k,v in fm.items():
        if isinstance(v, list): lines.append(f'{k}: {json.dumps(v, ensure_ascii=False)}')
        elif isinstance(v, str): lines.append(f'{k}: "{v}"')
        else: lines.append(f'{k}: {v}')
    lines.extend(["---","",f"# {title}","","## 基本信息",""])
    al = "、".join([f"[[{a}]]" for a in authors]) if authors else "未知"
    lines.extend([f"- **作者**：{al}",f"- **发表**：[[{y}年论文汇总|{y}年]]，第{p.get('volume','?')}卷第{p.get('issue','?')}期",""])
    
    ab = p.get('abstract','')
    if ab: lines.extend(["## 摘要","",ab,""])
    
    if cats:
        lines.append("## 研究方向")
        for c in cats: lines.append(f"- [[{c}.md|{c}]]")
        lines.append("")
    if regs:
        lines.append("## 研究区域")
        for r in regs: lines.append(f"- [[{REG_MAP.get(r,r)}.md|{REG_MAP.get(r,r)}]]")
        lines.append("")
    lines.append(f"- [[{y}年论文汇总]]")
    
    fp.write_text("\n".join(lines), encoding='utf-8')
    return {"title":title,"fn":fn,"year":y,"authors":authors,"cats":cats,"regs":regs,"cc":p.get('citation_count',0)}

def mk_cat_index(cat, papers):
    by_y = defaultdict(list)
    for p in papers: by_y[p["year"]].append(p)
    sp = sorted(papers, key=lambda x:-x["cc"])
    
    lines = ["---",f'category: "{cat}"',f"paper_count: {len(papers)}","---","",f"# {cat}论文索引","",f"> [[00-总览-地理学报知识库|地理学报]] 2020-2025年 **{cat}** 方向 {len(papers)} 篇","","## 年度分布",""]
    for y in sorted(by_y): lines.append(f"- [[{y}年论文汇总|{y}年]]：{len(by_y[y])}篇")
    lines.extend(["","## 论文列表","","| 年份 | 标题 | 作者 |","|------|------|------|"])
    for p in sp:
        au = p["authors"][0] if p["authors"] else "?"
        if len(p["authors"])>1: au += " 等"
        lines.append(f"| {p['year']} | [[04-论文条目/{p['year']}/{p['fn']}|{p['title']}]] | {au} |")
    (CAT_DIR / f"{cat}.md").write_text("\n".join(lines), encoding='utf-8')

def mk_reg_index(reg, papers):
    by_y = defaultdict(list)
    for p in papers: by_y[p["year"]].append(p)
    sp = sorted(papers, key=lambda x:-x["cc"])
    
    lines = ["---",f'region: "{reg}"',f"paper_count: {len(papers)}","---","",f"# {reg}研究论文索引","",f"> [[00-总览-地理学报知识库|地理学报]] 2020-2025年 **{reg}** {len(papers)} 篇","","## 年度分布",""]
    for y in sorted(by_y): lines.append(f"- [[{y}年论文汇总|{y}年]]：{len(by_y[y])}篇")
    lines.extend(["","## 论文列表","","| 年份 | 标题 | 作者 |","|------|------|------|"])
    for p in sp:
        au = p["authors"][0] if p["authors"] else "?"
        if len(p["authors"])>1: au += " 等"
        lines.append(f"| {p['year']} | [[04-论文条目/{p['year']}/{p['fn']}|{p['title']}]] | {au} |")
    (REG_DIR / f"{reg}.md").write_text("\n".join(lines), encoding='utf-8')

def mk_year_summary(y, papers):
    by_cat = defaultdict(list)
    for p in papers:
        for c in p.get("cats",[]): by_cat[c].append(p)
    
    lines = ["---",f"year: {y}",f"paper_count: {len(papers)}","---","",f"# {y}年论文汇总","",f"> 《地理学报》{y}年 {len(papers)} 篇","","## 分类分布",""]
    for c in sorted(by_cat, key=lambda x:-len(by_cat[x])): lines.append(f"- [[{c}|{c}]]：{len(by_cat[c])}篇")
    lines.extend(["","## 全部论文","","| 期号 | 标题 | 作者 | 分类 |","|------|------|------|------|"])
    for p in papers:
        au = p["authors"][0] if p["authors"] else "?"
        if len(p["authors"])>1: au += " 等"
        cs = ", ".join(p.get("cats",[])[:2])
        lines.append(f"| 第{p.get('issue','?')}期 | [[04-论文条目/{p['year']}/{p['fn']}|{p['title']}]] | {au} | {cs} |")
    (SUM_DIR / f"{y}年论文汇总.md").write_text("\n".join(lines), encoding='utf-8')

def mk_moc(all_info):
    yc = Counter(p["year"] for p in all_info)
    cc = Counter()
    rc = Counter()
    for p in all_info:
        for c in p["cats"]: cc[c] += 1
        for r in p["regs"]: rc[REG_MAP.get(r,r)] += 1
    
    lines = ["---","title: 地理学报知识库总览","period: 2020-2025",f"total_papers: {len(all_info)}","created: 2026-06-20","---","",f"# 地理学报知识库","",f"> 收录《地理学报》**2020-2025年**论文 {len(all_info)} 篇，按研究方向与区域双维度分类","","## 年度分布",""]
    for y in sorted(yc): lines.append(f"- [[{y}年论文汇总|{y}年]]：{yc[y]}篇 {'█'*(yc[y]//3)}")
    lines.extend(["","## 研究方向分布",""])
    for c,n in cc.most_common(): lines.append(f"- [[{c}|{c}]]：{n}篇 {'█'*(n//3)}")
    lines.extend(["","## 研究区域分布",""])
    for r,n in rc.most_common(): lines.append(f"- [[{r}|{r}]]：{n}篇 {'█'*(n//3)}")
    lines.extend(["","---","","## 快速导航","","### 按研究方向"])
    for c in CAT_NAMES: lines.append(f"- [[{c}]]")
    lines.extend(["","### 按研究区域"])
    for r in REG_NAMES: lines.append(f"- [[{r}]]")
    lines.extend(["","### 按年度"])
    for y in sorted(yc): lines.append(f"- [[{y}年论文汇总]]")
    
    top20 = sorted(all_info, key=lambda x:-x["cc"])[:20]
    lines.extend(["","---","","## 高被引TOP20","","| # | 标题 | 作者 | 被引 |","|---|------|------|------|"])
    for i,p in enumerate(top20,1):
        au = p["authors"][0] if p["authors"] else "?"
        if len(p["authors"])>1: au += " 等"
        lines.append(f"| {i} | [[04-论文条目/{p['year']}/{p['fn']}|{p['title']}]] | {au} | {p['cc']} |")
    
    (BASE / "00-总览-地理学报知识库.md").write_text("\n".join(lines), encoding='utf-8')

# Main
CLS = "F:/Desktop/地理学报/05-数据文件/parsed/classified_papers.json"
if len(sys.argv) > 1: CLS = sys.argv[1]

if not os.path.exists(CLS):
    print(f"Error: {CLS} not found. Run classify_papers.py first.")
    sys.exit(1)

with open(CLS, 'r', encoding='utf-8') as f: papers = json.load(f)
print(f"Generating notes for {len(papers)} papers...")

all_info = []
for i,p in enumerate(papers):
    if (i+1)%20==0: print(f"  {i+1}/{len(papers)}")
    all_info.append(mk_paper(p))

print("Papers done. Building indexes...")

by_cat = defaultdict(list)
by_reg = defaultdict(list)
by_year = defaultdict(list)
for p in all_info:
    for c in p["cats"]: by_cat[c].append(p)
    for r in p["regs"]: by_reg[REG_MAP.get(r,r)].append(p)
    by_year[p["year"]].append(p)

for c in CAT_NAMES: mk_cat_index(c, by_cat.get(c,[]))
for r in REG_NAMES: mk_reg_index(r, by_reg.get(r,[]))
for y in sorted(by_year): mk_year_summary(y, by_year[y])

mk_moc(all_info)

# Stats
print(f"\nDone! {len(all_info)} papers")
yc = Counter(p["year"] for p in all_info)
for y in sorted(yc): print(f"  {y}: {yc[y]}")

print(f"\nMOC: {BASE / '00-总览-地理学报知识库.md'}")
print(f"Open with Obsidian vault: {BASE}")
