"""
批量抓取地理学报论文 - 使用 playwright-cli
通过 Python subprocess 调用 playwright-cli 实现稳定抓取
"""
import subprocess
import json
import os
import time
import re

BASE_URL = "https://www.geog.com.cn/CN/Y{year}/V{vol}/I{issue}"
PCLI = "C:/Users/Administrator/.workbuddy/binaries/node/workspace/node_modules/.bin/playwright-cli"
OUTPUT_DIR = "F:/Desktop/地理学报/05-数据文件/parsed"

YEAR_VOL = {2020: 75, 2021: 76, 2022: 77, 2023: 78, 2024: 79, 2025: 80}

EXTRACT_JS = """
() => {
    const articles = [];
    const seen = new Set();
    document.querySelectorAll('a[href*="dlxb"]').forEach(a => {
        const li = a.closest('li');
        if (!li) return;
        const doiMatch = a.href.match(/10\\.11821\\/[^"']+/);
        if (!doiMatch || seen.has(doiMatch[0])) return;
        seen.add(doiMatch[0]);
        const titleEl = li.querySelector('a[href*="/CN/"]');
        const title = titleEl ? titleEl.textContent.trim().replace(/\\s+/g, ' ') : '';
        const fullText = li.textContent.replace(/\\s+/g, ' ').trim();
        const citeMatch = fullText.match(/(\\d{4}),\\s*(\\d+)\\(\\s*(\\d+)\\s*\\)\\s*:\\s*(\\d+-\\d+)/);
        if (title && doiMatch[0]) {
            articles.push({
                title, doi: doiMatch[0],
                year: citeMatch ? parseInt(citeMatch[1]) : 0,
                volume: citeMatch ? parseInt(citeMatch[2]) : 0,
                issue: citeMatch ? parseInt(citeMatch[3]) : 0,
                pages: citeMatch ? citeMatch[4] : '',
                fullText: fullText.substring(0, 500)
            });
        }
    });
    return JSON.stringify({count: articles.length, articles});
}
"""


def run_pcli(*args, timeout=25):
    """Run playwright-cli command with timeout"""
    cmd = [PCLI] + list(args)
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return result.stdout + result.stderr
    except subprocess.TimeoutExpired:
        return "TIMEOUT"
    except Exception as e:
        return f"ERROR: {e}"


def scrape_issue(year, vol, issue):
    """Scrape a single issue"""
    url = BASE_URL.format(year=year, vol=vol, issue=issue)
    print(f"  抓取 {year}年第{issue}期... ", end="", flush=True)

    # Navigate to page
    out = run_pcli("goto", url, timeout=25)
    if "ERR_CONNECTION" in out or "TIMEOUT" in out or "Interrupted" in out:
        print(f"✗ 导航失败")
        return []

    # Dismiss modals
    run_pcli("eval", "() => { const m=document.getElementById('magModal'); if(m){ const b=m.querySelector('button.close,[data-dismiss=\"modal\"]'); if(b) b.click(); else m.remove(); } return 'ok'; }", timeout=5)

    # Extract articles
    time.sleep(1)
    out = run_pcli("eval", EXTRACT_JS, timeout=15)
    
    # Parse JSON from output
    try:
        # Find JSON in output (between "### Result" and end or next section)
        json_start = out.find('{')
        if json_start >= 0:
            json_str = out[json_start:]
            data = json.loads(json_str)
            count = data.get('count', 0)
            
            # Extract authors from fullText
            articles = data.get('articles', [])
            for art in articles:
                title = art.get('title', '')
                ft = art.get('fullText', '')
                # Authors are between title and citation
                cite_match = re.search(r'(\d{4}),\s*\d+\(\s*\d+\s*\)\s*:\s*\d+-\d+', ft)
                if title and cite_match:
                    title_idx = ft.find(title)
                    cite_idx = ft.find(cite_match.group(0))
                    if title_idx >= 0 and cite_idx > title_idx:
                        authors = ft[title_idx + len(title):cite_idx].strip()
                        authors = authors.replace('Select', '').strip()
                        art['authors'] = authors
                art.pop('fullText', None)  # Remove raw text
            
            print(f"✓ {count}篇")
            return articles
        else:
            print("✗ 无JSON")
            return []
    except Exception as e:
        print(f"✗ 解析失败: {e}")
        return []


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    
    # Check if we should resume
    partial_file = os.path.join(OUTPUT_DIR, "all_papers.json")
    existing_papers = []
    completed_issues = set()
    
    if os.path.exists(partial_file):
        with open(partial_file, 'r', encoding='utf-8') as f:
            existing_papers = json.load(f)
        for p in existing_papers:
            completed_issues.add(f"{p['year']}-{p['volume']}-{p['issue']}")
        print(f"从已有数据恢复: {len(existing_papers)}篇, {len(completed_issues)}期已完成")
    
    all_papers = existing_papers
    total_issues = sum(12 for _ in YEAR_VOL)
    
    for year, vol in YEAR_VOL.items():
        for issue in range(1, 13):
            key = f"{year}-{vol}-{issue}"
            if key in completed_issues:
                print(f"  跳过 {year}年第{issue}期 (已完成)")
                continue
            
            papers = scrape_issue(year, vol, issue)
            if papers:
                all_papers.extend(papers)
                # Save incrementally
                with open(partial_file, 'w', encoding='utf-8') as f:
                    json.dump(all_papers, f, ensure_ascii=False, indent=2)
            
            # Delay between requests
            time.sleep(1)
    
    # Final stats
    print(f"\n=== 完成 ===")
    year_counts = {}
    for p in all_papers:
        y = p.get('year', 0)
        year_counts[y] = year_counts.get(y, 0) + 1
    
    for y in sorted(year_counts):
        print(f"  {y}年: {year_counts[y]}篇")
    print(f"  总计: {len(all_papers)}篇")
    print(f"  文件: {partial_file}")


if __name__ == "__main__":
    main()
