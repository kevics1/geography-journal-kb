/**
 * v7 - Minimal, robust PDF batch downloader
 * One browser, one page, simple loop
 */
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const PAPERS = JSON.parse(fs.readFileSync('F:/Desktop/地理学报/05-数据文件/parsed/all_papers.json', 'utf-8'));
const DIR = 'F:/Desktop/地理学报/05-数据文件/raw/pdfs';
if (!fs.existsSync(DIR)) fs.mkdirSync(DIR, { recursive: true });

async function main() {
    const browser = await chromium.launch({ 
        headless: true,
        executablePath: 'C:/Users/Administrator/AppData/Local/ms-playwright/chromium-1223/chrome-win64/chrome.exe'
    });
    
    let ok = 0, fail = 0, skip = 0;
    
    for (let i = 0; i < PAPERS.length; i++) {
        const p = PAPERS[i];
        const fname = `idx${String(i).padStart(4,'0')}_${p.year}_v${p.volume}_i${String(p.issue).padStart(2,'0')}.pdf`;
        const fpath = path.join(DIR, fname);
        
        if (fs.existsSync(fpath) && fs.statSync(fpath).size > 5000) { skip++; continue; }
        
        try {
            const ctx = await browser.newContext({ acceptDownloads: true });
            const page = await ctx.newPage();
            
            // Download handler
            const dlDone = new Promise((resolve, reject) => {
                const timer = setTimeout(() => resolve('timeout'), 10000);
                page.on('download', async (dl) => {
                    clearTimeout(timer);
                    try {
                        await dl.saveAs(fpath);
                        const st = fs.statSync(fpath);
                        resolve(st.size > 5000 ? 'ok' : 'small');
                    } catch(e) {
                        resolve('save_error');
                    }
                });
            });
            
            // Navigate + click
            await page.goto(`https://www.geog.com.cn/CN/${p.doi}`, { waitUntil: 'domcontentloaded', timeout: 15000 });
            await page.waitForTimeout(600);
            
            await page.evaluate(() => {
                for (const el of document.querySelectorAll('[onclick*="lsdy1"]')) {
                    if ((el.getAttribute('onclick')||'').includes("'PDF'")) { el.click(); return; }
                }
            });
            
            const result = await dlDone;
            await ctx.close();
            
            if (result === 'ok') { ok++; process.stdout.write('.'); }
            else { fail++; process.stdout.write('x'); }
            
        } catch(e) {
            fail++; process.stdout.write('E');
        }
        
        if ((ok + skip) % 50 === 0) console.log(` ${ok+skip}/${PAPERS.length}`);
        await new Promise(r => setTimeout(r, 200));
    }
    
    await browser.close();
    const total = fs.readdirSync(DIR).filter(f => f.endsWith('.pdf')).length;
    console.log(`\nDone: ${ok} ok, ${fail} fail, ${skip} skip. Total: ${total}/${PAPERS.length}`);
}

main().catch(e => { console.error('FATAL:', e.message); process.exit(1); });
