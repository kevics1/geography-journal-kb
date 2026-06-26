"""
解析 WebFetch 返回的论文数据，生成结构化 JSON
输入：从 WebFetch 结果中提取的文本数据
输出：all_papers.json
"""
import json
import re
import os

OUTPUT_DIR = "F:/Desktop/地理学报/05-数据文件/parsed"

# 已通过 WebFetch 收集的所有论文数据（标题 | 作者 | DOI 格式）
# 这些数据来自前面的 WebFetch 调用结果
RAW_DATA = []

def parse_line(line):
    """解析 '标题 | 作者 | DOI' 格式的一行"""
    parts = line.strip().split('|')
    if len(parts) < 2:
        return None
    
    title = parts[0].strip()
    
    # 确定 DOI 和作者
    doi = ""
    authors = ""
    
    for i, part in enumerate(parts[1:], 1):
        part = part.strip()
        # 判断是否为 DOI
        if re.match(r'10\.\d', part):
            doi = part
            # 中间部分是作者
            authors = parts[i].strip() if i > 1 else ""
            break
        else:
            authors += (", " if authors else "") + part
    
    if not doi:
        # 最后一个部分是 DOI
        if len(parts) >= 3:
            authors = parts[-2].strip()
            doi = parts[-1].strip()
        elif len(parts) == 2:
            authors = parts[-1].strip()
    
    # 清理 DOI
    doi = re.sub(r'^https?://doi\.org/', '', doi)
    
    return {
        "title": title,
        "authors": authors,
        "doi": doi
    }


def parse_html_list(text):
    """解析HTML列表格式的论文数据"""
    papers = []
    lines = text.split('\n')
    
    for line in lines:
        line = line.strip()
        if not line:
            continue
        # Skip navigation, headers
        if any(skip in line.lower() for skip in ['期刊', '检索', '首页', '关于', '编委会', '投稿', '订阅', '合作']):
            continue
        
        if '|' in line:
            paper = parse_line(line)
            if paper and paper.get('title') and paper.get('doi'):
                papers.append(paper)
    
    return papers


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    
    all_papers = []
    
    # Load manually extracted data from WebFetch outputs
    # The data is too large to inline - we'll read from separate files
    
    # Try to load from individual issue JSON files
    issue_dir = os.path.join(OUTPUT_DIR, "issues")
    if os.path.exists(issue_dir):
        for fname in os.listdir(issue_dir):
            if fname.endswith('.json'):
                with open(os.path.join(issue_dir, fname), 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    if isinstance(data, list):
                        all_papers.extend(data)
                    elif isinstance(data, dict) and 'papers' in data:
                        all_papers.extend(data['papers'])
    
    print(f"加载 {len(all_papers)} 篇论文")
    
    # Save combined JSON
    output_path = os.path.join(OUTPUT_DIR, "all_papers.json")
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(all_papers, f, ensure_ascii=False, indent=2)
    
    print(f"保存到: {output_path}")


if __name__ == "__main__":
    main()
