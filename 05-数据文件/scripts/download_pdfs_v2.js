/**
 * 批量下载地理学报PDF v2
 * 从浏览器获取PDF URL，用Node.js http下载
 */
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const https = require('https');

const PAPERS_FILE = 'F:/Desktop/地理学报/05-数据文件/parsed/all_papers.json';
const PDF_DIR = 'F:/Desktop/地理学报/05-数据文件/raw/pdfs';

function downloadPdf(url, dest) {
    return new Promise((resolve, reject) => {
        const file = fs.createWriteStream(dest);
        https.get(url, { headers: { 'User-Agent': 'Mozilla/5.0', 'Referer': 'https://www.geog.com.cn/' } }, (res) => {
            if (res.statusCode === 302 || res.statusCode === 301) {
                file.close(); try { fs.unlinkSync(dest); } catch(e) {}
                return downloadPdf(res.headers.location, dest).then(resolve).catch(reject);
            }
            if (res.statusCode !== 200) {
                file.close(); try { fs.unlinkSync(dest); } catch(e) {}
                return reject(new Error(`HTTP ${res.statusCode}`));
            }
            let size = 0;
            res.on('data', chunk => size += chunk.length);
            res.pipe(file);
            file.on('finish', () => { file.close(); resolve(size); });
            file.on('error', reject);
        }).on('error', reject).setTimeout(30000, () => { file.close(); try { fs.unlinkSync(dest); } catch(e) {}; reject(new Error('timeout')); });
    });
}

async function main() {
    if (!fs.existsSync(PDF_DIR)) fs.mkdirSync(PDF_DIR, { recursive: true });
    const papers = JSON.parse(fs.readFileSync(PAPERS_FILE, 'utf-8'));
    
    const browser = await chromium.launch({ 
        headless: true,
        executablePath: 'C:/Users/Administrator/AppData/Local/ms-playwright/chromium-1223/chrome-win64/chrome.exe'
    });
    const page = await browser.newPage();
    
    // First visit to establish session
    await page.goto('https://www.geog.com.cn/CN/10.11821/dlxb202401001', { waitUntil: 'domcontentloaded', timeout: 20000 });
    await page.waitForTimeout(1000);
    
    let success = 0, fail = 0, skip = 0;
    
    for (let i = 0; i < papers.length; i++) {
        const p = papers[i];
        const doi = p.doi;
        const pdfName = `${p.year}_v${p.volume}_i${String(p.issue).padStart(2,'0')}_${doi.replace(/[\/\.]/g,'_')}.pdf`;
        const pdfPath = path.join(PDF_DIR, pdfName);
        
        if (fs.existsSync(pdfPath) && fs.statSync(pdfPath).size > 5000) {
            skip++;
            continue;
        }
        
        try {
            // Get PDF URL from browser API
            const pdfUrl = await page.evaluate(async (doi) => {
                const resp = await fetch('/CN/article/showArticleFile.do', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
                    body: `attachType=PDF&doi=${encodeURIComponent(doi)}&json=true`
                });
                const data = await resp.json();
                return data.pdfUrl || data.pdfCnUrl || null;
            }, doi);
            
            if (pdfUrl) {
                const size = await downloadPdf(pdfUrl, pdfPath);
                success++;
                process.stdout.write('.');
                if (success % 20 === 0) process.stdout.write(` ${success} `);
            } else {
                fail++;
                process.stdout.write('n');
            }
        } catch(e) {
            fail++;
            process.stdout.write('x');
        }
        
        if (i % 10 === 0) await page.waitForTimeout(300);
    }
    
    await browser.close();
    console.log(`\n\nDone! ${success} success, ${fail} fail, ${skip} skipped`);
    console.log(`PDFs in: ${PDF_DIR}`);
}

main().catch(e => { console.error('FATAL:', e.message); process.exit(1); });
