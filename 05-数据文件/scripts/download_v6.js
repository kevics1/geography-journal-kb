/**
 * v6 - click-based download with robust session management
 * Key insight: el.click() works where lsdy1() direct call doesn't
 */
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const PAPERS_FILE = 'F:/Desktop/地理学报/05-数据文件/parsed/all_papers.json';
const PDF_DIR = 'F:/Desktop/地理学报/05-数据文件/raw/pdfs';

async function main() {
    if (!fs.existsSync(PDF_DIR)) fs.mkdirSync(PDF_DIR, { recursive: true });
    const papers = JSON.parse(fs.readFileSync(PAPERS_FILE, 'utf-8'));

    const browser = await chromium.launch({ 
        headless: true,
        executablePath: 'C:/Users/Administrator/AppData/Local/ms-playwright/chromium-1223/chrome-win64/chrome.exe'
    });

    let success = 0, fail = 0, skip = 0;
    let dlPath = null;
    
    // Create context with download support
    let ctx = await browser.newContext({ acceptDownloads: true });
    let page = await ctx.newPage();
    let downloadedPromise, downloadedResolve;
    
    async function refreshSession() {
        try { await ctx.close(); } catch(e) {}
        await new Promise(r => setTimeout(r, 2000));
        ctx = await browser.newContext({ acceptDownloads: true });
        page = await ctx.newPage();
        
        page.on('download', async (dl) => {
            try {
                if (dlPath) await dl.saveAs(dlPath);
                if (downloadedResolve) downloadedResolve('downloaded');
            } catch(e) {
                if (downloadedResolve) downloadedResolve('error');
            }
        });
    }
    
    // Initial download handler
    page.on('download', async (dl) => {
        try {
            if (dlPath) await dl.saveAs(dlPath);
            if (downloadedResolve) downloadedResolve('downloaded');
        } catch(e) {
            if (downloadedResolve) downloadedResolve('error');
        }
    });
    
    for (let i = 0; i < papers.length; i++) {
        if (i > 0 && i % 40 === 0) {
            console.log(` ${success+skip}/${papers.length} (refreshing session)`);
            await refreshSession();
        }
        
        const p = papers[i];
        const pdfName = `idx${String(i).padStart(4,'0')}_${p.year}_v${p.volume}_i${String(p.issue).padStart(2,'0')}.pdf`;
        dlPath = path.join(PDF_DIR, pdfName);
        
        // Skip existing
        if (fs.existsSync(dlPath) && fs.statSync(dlPath).size > 5000) {
            skip++;
            continue;
        }
        
        try {
            // Navigate to article
            await page.goto(`https://www.geog.com.cn/CN/${p.doi}`, { 
                waitUntil: 'domcontentloaded', timeout: 15000 
            });
            await page.waitForTimeout(800);
            
            // Dismiss any modal
            await page.evaluate(() => {
                const m = document.getElementById('magModal');
                if (m) { try { m.querySelector('button.close')?.click(); } catch(e) {}; try { m.remove(); } catch(e) {} }
            });
            
            // Set up download waiter
            downloadedPromise = new Promise((resolve) => { downloadedResolve = resolve; });
            
            // Click the PDF button via evaluate (find and click)
            const clicked = await page.evaluate(() => {
                for (const el of document.querySelectorAll('[onclick*="lsdy1"]')) {
                    const oc = el.getAttribute('onclick') || '';
                    if (oc.includes("'PDF'")) {
                        el.click();
                        return true;
                    }
                }
                return false;
            });
            
            if (clicked) {
                const result = await Promise.race([
                    downloadedPromise,
                    new Promise(r => setTimeout(() => r('timeout'), 4000))
                ]);
                
                if (result === 'downloaded' && fs.existsSync(dlPath) && fs.statSync(dlPath).size > 5000) {
                    success++;
                    process.stdout.write('.');
                } else {
                    fail++;
                    process.stdout.write('x');
                }
            } else {
                fail++;
                process.stdout.write('n');
            }
            
        } catch(e) {
            fail++;
            process.stdout.write('E');
        }
        
        if ((success + skip) % 50 === 0) console.log(` ${success+skip}/${papers.length}`);
        await page.waitForTimeout(200);
    }
    
    await browser.close();
    console.log(`\nDone: ${success} new, ${fail} fail, ${skip} skip`);
    const total = fs.readdirSync(PDF_DIR).filter(f => f.endsWith('.pdf')).length;
    console.log(`Total PDFs: ${total}/${papers.length}`);
}

main().catch(e => { console.error('FATAL:', e.message); process.exit(1); });
