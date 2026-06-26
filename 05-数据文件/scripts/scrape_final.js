/**
 * 地理学报 2020-2025 全量论文抓取 - 稳健版
 * 逐页导航，每页结果写入单独JSON，支持断点续抓
 */
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const OUTPUT = 'F:/Desktop/地理学报/05-数据文件/parsed/issues';
const COMBINED = 'F:/Desktop/地理学报/05-数据文件/parsed/all_papers.json';
const YEAR_VOL = {2020:75, 2021:76, 2022:77, 2023:78, 2024:79, 2025:80};

if (!fs.existsSync(OUTPUT)) fs.mkdirSync(OUTPUT, { recursive: true });

async function scrapeIssue(page, year, vol, issue) {
    const url = `https://www.geog.com.cn/CN/Y${year}/V${vol}/I${issue}`;
    const key = `${year}_${issue}`;
    const outFile = path.join(OUTPUT, `${key}.json`);
    
    if (fs.existsSync(outFile)) {
        const data = JSON.parse(fs.readFileSync(outFile, 'utf-8'));
        return data.papers || [];
    }
    
    for (let retry = 0; retry < 3; retry++) {
        try {
            await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 20000 });
            await page.waitForTimeout(800);
            
            // Check if page loaded properly
            const hasContent = await page.evaluate(() => {
                return document.querySelectorAll('a[href*="dlxb"]').length > 0;
            });
            
            if (!hasContent) {
                if (retry < 2) { await page.waitForTimeout(1500); continue; }
                return [];
            }
            
            const papers = await page.evaluate((y, v, i) => {
                const result = [];
                const seen = new Set();
                const links = document.querySelectorAll('a');
                
                for (const a of links) {
                    const href = a.getAttribute('href') || '';
                    if (!href.includes('dlxb')) continue;
                    const li = a.closest('li');
                    if (!li) continue;
                    
                    const ds = href.indexOf('10.11821/dlxb');
                    if (ds < 0) continue;
                    let doi = href.substring(ds);
                    const end = doi.search(/["'\s#?]/);
                    if (end > 0) doi = doi.substring(0, end);
                    if (seen.has(doi)) continue;
                    seen.add(doi);
                    
                    const titleEl = li.querySelector('a[href*="/CN/"]');
                    const title = titleEl ? titleEl.textContent.trim() : '';
                    const txt = li.textContent.trim();
                    
                    if (title && doi) {
                        result.push({ title, doi, year: y, volume: v, issue: i, rawtxt: txt.substring(0, 400) });
                    }
                }
                return result;
            }, year, vol, issue);
            
            // Extract authors from raw text
            for (const p of papers) {
                const citeIdx = p.rawtxt.search(/\d{4},\s*\d+\s*\(\s*\d+\s*\)\s*:\s*\d+-\d+/);
                if (citeIdx > 0 && p.title) {
                    const titleIdx = p.rawtxt.indexOf(p.title);
                    if (titleIdx >= 0 && citeIdx > titleIdx) {
                        p.authors = p.rawtxt.substring(titleIdx + p.title.length, citeIdx)
                            .replace(/Select/gi, '').trim();
                    }
                }
                delete p.rawtxt;
            }
            
            // Save individual issue file
            fs.writeFileSync(outFile, JSON.stringify({ year, vol, issue, count: papers.length, papers }, null, 2), 'utf-8');
            
            if (papers.length > 0) return papers;
            if (retry < 2) { await page.waitForTimeout(1000); continue; }
            return [];
            
        } catch (e) {
            if (retry === 2) return [];
            await page.waitForTimeout(2000);
        }
    }
    return [];
}

async function main() {
    // Load existing data
    let allPapers = [];
    if (fs.existsSync(COMBINED)) {
        allPapers = JSON.parse(fs.readFileSync(COMBINED, 'utf-8'));
    }
    const completedKeys = new Set();
    for (const p of allPapers) {
        completedKeys.add(`${p.year}_${p.issue}`);
    }
    
    // Also check individual issue files
    if (fs.existsSync(OUTPUT)) {
        for (const f of fs.readdirSync(OUTPUT)) {
            if (f.endsWith('.json')) {
                const key = f.replace('.json', '');
                if (!completedKeys.has(key)) {
                    try {
                        const data = JSON.parse(fs.readFileSync(path.join(OUTPUT, f), 'utf-8'));
                        if (data.papers && data.papers.length > 0) {
                            allPapers.push(...data.papers);
                            completedKeys.add(key);
                        }
                    } catch(e) {}
                }
            }
        }
    }
    
    console.log(`Resuming: ${allPapers.length} papers from ${completedKeys.size} issues`);
    
    const browser = await chromium.launch({ 
        headless: true,
        executablePath: 'C:/Users/Administrator/AppData/Local/ms-playwright/chromium-1223/chrome-win64/chrome.exe'
    });
    const page = await browser.newPage();
    
    for (const [year, vol] of Object.entries(YEAR_VOL)) {
        for (let issue = 1; issue <= 12; issue++) {
            const key = `${year}_${issue}`;
            if (completedKeys.has(key)) {
                continue;
            }
            
            process.stdout.write(`  ${year}/${issue}... `);
            const papers = await scrapeIssue(page, parseInt(year), vol, issue);
            
            if (papers.length > 0) {
                allPapers.push(...papers);
                fs.writeFileSync(COMBINED, JSON.stringify(allPapers, null, 2), 'utf-8');
                console.log(`${papers.length} papers`);
            } else {
                console.log('FAIL');
            }
            
            await page.waitForTimeout(300);
        }
    }
    
    await browser.close();
    
    // Deduplicate and save final
    const seen = new Set();
    const unique = [];
    for (const p of allPapers) {
        if (!seen.has(p.doi)) {
            seen.add(p.doi);
            unique.push(p);
        }
    }
    
    fs.writeFileSync(COMBINED, JSON.stringify(unique, null, 2), 'utf-8');
    
    // Stats
    const yc = {};
    for (const p of unique) yc[p.year] = (yc[p.year]||0) + 1;
    console.log(`\n=== Complete: ${unique.length} unique papers ===`);
    for (const y of Object.keys(yc).sort()) console.log(`  ${y}: ${yc[y]}`);
}

main().catch(e => { console.error('FATAL:', e.message); process.exit(1); });
