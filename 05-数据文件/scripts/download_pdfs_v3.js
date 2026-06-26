/**
 * 批量下载地理学报PDF v3
 * 直接点击页面上的PDF按钮触发下载，使用page.on('download')捕获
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
    const context = await browser.newContext({ 
        acceptDownloads: true,
        downloadsPath: PDF_DIR
    });
    const page = await context.newPage();
    
    let success = 0, fail = 0, skip = 0;
    let currentPdfPath = null;
    
    // Handle downloads
    page.on('download', async (download) => {
        try {
            const suggestedName = download.suggestedFilename();
            if (!suggestedName.endsWith('.pdf')) {
                await download.cancel();
                return;
            }
            await download.saveAs(currentPdfPath);
        } catch(e) {
            // ignore
        }
    });
    
    for (let i = 0; i < papers.length; i++) {
        const p = papers[i];
        const doi = p.doi;
        const pdfName = `${p.year}_v${p.volume}_i${String(p.issue).padStart(2,'0')}_${i+1}.pdf`;
        currentPdfPath = path.join(PDF_DIR, pdfName);
        
        if (fs.existsSync(currentPdfPath) && fs.statSync(currentPdfPath).size > 5000) {
            skip++;
            continue;
        }
        
        try {
            // Navigate to article page
            await page.goto(`https://www.geog.com.cn/CN/${doi}`, { 
                waitUntil: 'domcontentloaded', timeout: 15000 
            });
            await page.waitForTimeout(800);
            
            // Dismiss any dialogs
            await page.evaluate(() => {
                const m = document.getElementById('magModal');
                if (m) { m.style.display = 'none'; m.remove(); }
            });
            
            // Click the PDF download button
            // The button has class 'main_content_center_right_pdf' or we can find it by text
            const clicked = await page.evaluate(() => {
                // Find element with lsdy1('PDF', ...) onclick
                const els = document.querySelectorAll('[onclick*="lsdy1"]');
                for (const el of els) {
                    const oc = el.getAttribute('onclick') || '';
                    if (oc.includes("'PDF'")) {
                        el.click();
                        return true;
                    }
                }
                // Fallback: find any element with 'PDF(' in text
                for (const el of document.querySelectorAll('*')) {
                    if (el.children.length === 0 && el.textContent.trim().startsWith('PDF(')) {
                        el.click();
                        return true;
                    }
                }
                return false;
            });
            
            if (clicked) {
                await page.waitForTimeout(2000); // Wait for download
                
                // Check if file was downloaded
                if (fs.existsSync(currentPdfPath) && fs.statSync(currentPdfPath).size > 5000) {
                    success++;
                    process.stdout.write('.');
                } else {
                    // Download might have used suggested filename
                    const files = fs.readdirSync(PDF_DIR).filter(f => f.endsWith('.pdf'));
                    const recent = files.map(f => ({ name: f, mtime: fs.statSync(path.join(PDF_DIR, f)).mtimeMs }))
                        .sort((a, b) => b.mtime - a.mtime);
                    if (recent.length > 0 && recent[0].mtime > Date.now() - 5000) {
                        fs.renameSync(path.join(PDF_DIR, recent[0].name), currentPdfPath);
                        success++;
                        process.stdout.write('.');
                    } else {
                        fail++;
                        process.stdout.write('x');
                    }
                }
            } else {
                fail++;
                process.stdout.write('n');
            }
            
            if (success % 20 === 0) process.stdout.write(` ${success} `);
            
        } catch(e) {
            fail++;
            process.stdout.write('X');
        }
        
        await page.waitForTimeout(300);
    }
    
    await browser.close();
    console.log(`\n\nDone! ${success} ok, ${fail} fail, ${skip} skip`);
}

main().catch(e => { console.error(e.message); process.exit(1); });
