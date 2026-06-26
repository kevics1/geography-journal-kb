/**
 * 批量下载地理学报PDF v5 - 终极版
 * 策略：页面加载→提取articleId→API获取token→mag_request导航→response拦截保存
 */
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const PAPERS_FILE = 'F:/Desktop/地理学报/05-数据文件/parsed/all_papers.json';
const PDF_DIR = 'F:/Desktop/地理学报/05-数据文件/raw/pdfs';

async function downloadOne(page, p, idx) {
    const doi = p.doi;
    const pdfName = `idx${String(idx).padStart(4,'0')}_${p.year}_v${p.volume}_i${String(p.issue).padStart(2,'0')}.pdf`;
    const pdfPath = path.join(PDF_DIR, pdfName);
    
    if (fs.existsSync(pdfPath) && fs.statSync(pdfPath).size > 5000) return 'skip';
    
    try {
        // Navigate to article
        await page.goto(`https://www.geog.com.cn/CN/${doi}`, { waitUntil: 'domcontentloaded', timeout: 15000 });
        await page.waitForTimeout(600);
        
        // Get article ID + token via API
        const result = await page.evaluate(async () => {
            let articleId = null;
            for (const el of document.querySelectorAll('[onclick*="lsdy1"]')) {
                const m = (el.getAttribute('onclick')||'').match(/lsdy1\('PDF',(\d+)/);
                if (m) { articleId = m[1]; break; }
            }
            if (!articleId) return null;
            
            const resp = await fetch('/CN/article/showArticleFile.do', {
                method: 'POST',
                headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
                body: `attachType=PDF&id=${articleId}&json=true`
            });
            const text = await resp.text();
            if (text.startsWith('[json]')) {
                const j = JSON.parse(text.substring(6));
                return { id: articleId, url: j.pdfUrl || j.pdfCnUrl };
            }
            return null;
        });
        
        if (!result || !result.url) return 'fail_api';
        
        // Navigate to PDF URL directly
        const resp = await page.goto(result.url, { waitUntil: 'load', timeout: 20000 });
        if (resp && resp.status() === 200) {
            const buf = await resp.body();
            if (buf.length > 2000) {
                fs.writeFileSync(pdfPath, buf);
                return 'ok';
            }
        }
        return `fail_http${resp?.status()||'?'}`;
        
    } catch(e) {
        return `fail_exception:${e.message.substring(0,30)}`;
    }
}

async function main() {
    if (!fs.existsSync(PDF_DIR)) fs.mkdirSync(PDF_DIR, { recursive: true });
    const papers = JSON.parse(fs.readFileSync(PAPERS_FILE, 'utf-8'));
    
    const browser = await chromium.launch({ 
        headless: true,
        executablePath: 'C:/Users/Administrator/AppData/Local/ms-playwright/chromium-1223/chrome-win64/chrome.exe'
    });
    
    let success = 0, fail = 0, skip = 0;
    const ctx = await browser.newContext({ acceptDownloads: true });
    const page = await ctx.newPage();
    
    for (let i = 0; i < papers.length; i++) {
        // Refresh browser context every 50 papers
        if (i > 0 && i % 50 === 0) {
            await ctx.close();
            await new Promise(r => setTimeout(r, 2000));
            const newCtx = await browser.newContext({ acceptDownloads: true });
            page = await newCtx.newPage();
        }
        
        const r = await downloadOne(page, papers[i], i);
        if (r === 'ok') { success++; process.stdout.write('.'); }
        else if (r === 'skip') { skip++; }
        else { fail++; process.stdout.write('x'); }
        
        if ((success + skip) % 50 === 0) console.log(` ${success+skip}/${papers.length}`);
    }
    
    await browser.close();
    console.log(`\nDone: ${success} ok, ${fail} fail, ${skip} skip`);
}

main().catch(e => { console.error(e.message); process.exit(1); });
