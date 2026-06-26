/**
 * 批量下载地理学报PDF v4 - 断点续传版
 */
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const PAPERS_FILE = 'F:/Desktop/地理学报/05-数据文件/parsed/all_papers.json';
const PDF_DIR = 'F:/Desktop/地理学报/05-数据文件/raw/pdfs';
const LOG_FILE = 'F:/Desktop/地理学报/05-数据文件/raw/download_log.txt';

function log(msg) {
    const ts = new Date().toISOString().substring(11, 19);
    const line = `[${ts}] ${msg}`;
    console.log(line);
    fs.appendFileSync(LOG_FILE, line + '\n');
}

async function main() {
    if (!fs.existsSync(PDF_DIR)) fs.mkdirSync(PDF_DIR, { recursive: true });
    const papers = JSON.parse(fs.readFileSync(PAPERS_FILE, 'utf-8'));
    
    // Count existing
    let existingCount = fs.readdirSync(PDF_DIR).filter(f => f.endsWith('.pdf') && fs.statSync(path.join(PDF_DIR, f)).size > 5000).length;
    log(`Total papers: ${papers.length}, already downloaded: ${existingCount}`);
    
    const browser = await chromium.launch({ 
        headless: true,
        executablePath: 'C:/Users/Administrator/AppData/Local/ms-playwright/chromium-1223/chrome-win64/chrome.exe'
    });
    
    let success = 0, fail = 0, skip = 0;
    let consecutiveFails = 0;
    let context = await browser.newContext({ acceptDownloads: true, downloadsPath: PDF_DIR });
    let page = await context.newPage();
    
    for (let i = 0; i < papers.length; i++) {
        // Refresh session every 30 papers
        if (i > 0 && i % 30 === 0) {
            await context.close();
            await page.waitForTimeout(1000);
            context = await browser.newContext({ acceptDownloads: true, downloadsPath: PDF_DIR });
            page = await context.newPage();
            consecutiveFails = 0;
        }
        
        // Too many consecutive failures - refresh session
        if (consecutiveFails >= 5) {
            await context.close();
            await page.waitForTimeout(2000);
            context = await browser.newContext({ acceptDownloads: true, downloadsPath: PDF_DIR });
            page = await context.newPage();
            consecutiveFails = 0;
        }
        
        const p = papers[i];
        const doi = p.doi;
        const pdfName = `${p.year}_v${p.volume}_i${String(p.issue).padStart(2,'0')}_${i+1}.pdf`;
        const pdfPath = path.join(PDF_DIR, pdfName);
        
        if (fs.existsSync(pdfPath) && fs.statSync(pdfPath).size > 5000) {
            skip++;
            continue;
        }
        
        try {
            // Navigate to article
            await page.goto(`https://www.geog.com.cn/CN/${doi}`, { waitUntil: 'domcontentloaded', timeout: 15000 });
            await page.waitForTimeout(1000);
            
            // Dismiss modals
            await page.evaluate(() => {
                const m = document.getElementById('magModal');
                if (m && m.style.display !== 'none') {
                    const close = m.querySelector('button.close, [data-dismiss="modal"], .close');
                    if (close) close.click(); else m.remove();
                }
            });
            
            // Trigger PDF download
            const triggered = await page.evaluate(() => {
                // Method 1: call lsdy1 directly
                if (typeof lsdy1 === 'function') {
                    const els = document.querySelectorAll('[onclick*="lsdy1"]');
                    for (const el of els) {
                        const oc = el.getAttribute('onclick') || '';
                        const m = oc.match(/lsdy1\('PDF',(\d+)/);
                        if (m) {
                            lsdy1('PDF', m[1]);
                            return true;
                        }
                    }
                }
                // Method 2: click the PDF button
                for (const el of document.querySelectorAll('[onclick*="PDF"]')) {
                    el.click();
                    return true;
                }
                return false;
            });
            
            if (triggered) {
                await page.waitForTimeout(2500);
                
                // Check if download happened
                if (fs.existsSync(pdfPath) && fs.statSync(pdfPath).size > 5000) {
                    success++;
                    consecutiveFails = 0;
                    process.stdout.write('.');
                } else {
                    fail++;
                    consecutiveFails++;
                    process.stdout.write('x');
                }
            } else {
                fail++;
                consecutiveFails++;
                process.stdout.write('n');
            }
            
            if (success % 20 === 0) {
                const total = success + skip;
                process.stdout.write(` ${total} `);
            }
            
        } catch(e) {
            fail++;
            consecutiveFails++;
            process.stdout.write('E');
        }
        
        await page.waitForTimeout(400);
    }
    
    await browser.close();
    const finalCount = fs.readdirSync(PDF_DIR).filter(f => f.endsWith('.pdf')).length;
    log(`\nDone! Success:${success} Fail:${fail} Skip:${skip} Total PDFs:${finalCount}/${papers.length}`);
}

main().catch(e => { console.error('FATAL:', e.message); process.exit(1); });
