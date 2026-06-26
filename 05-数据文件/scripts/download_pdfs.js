/**
 * 批量下载地理学报PDF
 * 从期刊官网通过API获取PDF下载链接并下载
 */
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const https = require('https');
const http = require('http');

const PAPERS_FILE = 'F:/Desktop/地理学报/05-数据文件/parsed/all_papers.json';
const PDF_DIR = 'F:/Desktop/地理学报/05-数据文件/raw/pdfs';

function downloadFile(url, dest) {
    return new Promise((resolve, reject) => {
        const file = fs.createWriteStream(dest);
        const mod = url.startsWith('https') ? https : http;
        mod.get(url, {
            headers: { 'User-Agent': 'Mozilla/5.0', 'Referer': 'https://www.geog.com.cn/' },
            timeout: 30000
        }, (res) => {
            if (res.statusCode >= 300 && res.statusCode < 400 && res.headers.location) {
                // Follow redirect
                file.close();
                fs.unlinkSync(dest);
                return downloadFile(res.headers.location, dest).then(resolve).catch(reject);
            }
            if (res.statusCode !== 200) {
                file.close();
                fs.unlinkSync(dest);
                return reject(new Error(`HTTP ${res.statusCode}`));
            }
            res.pipe(file);
            file.on('finish', () => { file.close(); resolve(); });
            file.on('error', (e) => { fs.unlinkSync(dest); reject(e); });
        }).on('error', (e) => { file.close(); if (fs.existsSync(dest)) fs.unlinkSync(dest); reject(e); });
    });
}

async function main() {
    if (!fs.existsSync(PDF_DIR)) fs.mkdirSync(PDF_DIR, { recursive: true });
    
    const papers = JSON.parse(fs.readFileSync(PAPERS_FILE, 'utf-8'));
    console.log(`Total papers: ${papers.length}`);
    
    const browser = await chromium.launch({ 
        headless: true,
        executablePath: 'C:/Users/Administrator/AppData/Local/ms-playwright/chromium-1223/chrome-win64/chrome.exe'
    });
    const page = await browser.newPage();
    
    // Visit first article to get session/token
    const firstDoi = papers[0].doi;
    await page.goto(`https://www.geog.com.cn/CN/${firstDoi}`, { waitUntil: 'domcontentloaded', timeout: 15000 });
    await page.waitForTimeout(500);
    
    let success = 0, fail = 0, skip = 0;
    
    for (let i = 0; i < papers.length; i++) {
        const p = papers[i];
        const doi = p.doi;
        const pdfName = `${p.year}_${p.year===2020?75:p.year===2021?76:p.year===2022?77:p.year===2023?78:p.year===2024?79:p.year===2025?80:81}_${String(p.issue).padStart(2,'0')}_${String(i+1).padStart(3,'0')}.pdf`;
        const pdfPath = path.join(PDF_DIR, pdfName);
        
        if (fs.existsSync(pdfPath) && fs.statSync(pdfPath).size > 1000) {
            skip++;
            if (skip % 20 === 0) process.stdout.write(`\n  Skipped ${skip}, `);
            continue;
        }
        
        try {
            // Use the browser's fetch to get the PDF via the API
            const result = await page.evaluate(async (doi) => {
                try {
                    const resp = await fetch('/CN/article/showArticleFile.do', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
                        body: `attachType=PDF&id=&doi=${encodeURIComponent(doi)}&json=true`
                    });
                    const data = await resp.json();
                    if (data.status === 1 && data.pdfUrl) {
                        const pdfResp = await fetch(data.pdfUrl);
                        if (pdfResp.ok) {
                            const blob = await pdfResp.blob();
                            // Convert to base64
                            const reader = new FileReader();
                            return new Promise((resolve) => {
                                reader.onloadend = () => resolve({ ok: true, data: reader.result.split(',')[1] });
                                reader.readAsDataURL(blob);
                            });
                        }
                    }
                    return { ok: false, msg: JSON.stringify(data).substring(0, 100) };
                } catch(e) {
                    return { ok: false, msg: e.message };
                }
            }, doi);
            
            if (result.ok && result.data) {
                const buf = Buffer.from(result.data, 'base64');
                fs.writeFileSync(pdfPath, buf);
                success++;
                process.stdout.write(`.`);
                if (success % 10 === 0) process.stdout.write(` ${success} `);
            } else {
                fail++;
                process.stdout.write(`x`);
            }
        } catch(e) {
            fail++;
            process.stdout.write(`X`);
        }
        
        // Small delay
        if (i % 5 === 0) await page.waitForTimeout(200);
    }
    
    await browser.close();
    console.log(`\n\nDone! Success: ${success}, Failed: ${fail}, Skipped: ${skip}`);
}

main().catch(e => { console.error('FATAL:', e.message); process.exit(1); });
