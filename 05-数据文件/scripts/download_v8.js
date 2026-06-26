/**
 * v8 - Batch PDF downloader using Playwright
 * Proven approach: browser context → get articleId → get PDF URL → download via page navigation
 * 
 * Features:
 * - Resume from where left off (skip existing valid PDFs)
 * - Progress tracking in JSON
 * - Session refresh every 50 papers to prevent memory leaks
 * - 1.5s delay between papers
 * - Detailed logging
 */

const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const PAPERS_FILE = 'F:/Desktop/地理学报/05-数据文件/parsed/all_papers.json';
const PDF_DIR = 'F:/Desktop/地理学报/05-数据文件/raw/pdfs';
const PROGRESS_FILE = 'F:/Desktop/地理学报/05-数据文件/raw/download_progress_v8.json';
const LOG_FILE = 'F:/Desktop/地理学报/05-数据文件/raw/download_v8.log';
const CHROMIUM_PATH = 'C:/Users/Administrator/AppData/Local/ms-playwright/chromium-1223/chrome-win64/chrome.exe';

if (!fs.existsSync(PDF_DIR)) fs.mkdirSync(PDF_DIR, { recursive: true });

const PAPERS = JSON.parse(fs.readFileSync(PAPERS_FILE, 'utf-8'));

// Load progress
let progress = {};
if (fs.existsSync(PROGRESS_FILE)) {
    try { progress = JSON.parse(fs.readFileSync(PROGRESS_FILE, 'utf-8')); } catch(e) {}
}

function fname(idx, p) {
    return `idx${String(idx).padStart(4,'0')}_${p.year}_v${p.volume}_i${String(p.issue).padStart(2,'0')}.pdf`;
}

function log(msg) {
    const ts = new Date().toISOString().substring(11, 19);
    const line = `[${ts}] ${msg}`;
    fs.appendFileSync(LOG_FILE, line + '\n');
    console.log(line);
}

function saveProgress() {
    fs.writeFileSync(PROGRESS_FILE, JSON.stringify(progress, null, 2));
}

async function downloadPaper(page, idx, p) {
    const fn = fname(idx, p);
    const fpath = path.join(PDF_DIR, fn);
    const url = `https://www.geog.com.cn/CN/${p.doi}`;

    // Step 1: Navigate to paper page
    await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 20000 });
    await page.waitForTimeout(400);

    // Step 2: Extract articleId
    const articleId = await page.evaluate(() => {
        const el = document.querySelector('[onclick*="lsdy1"][onclick*="PDF"]');
        const onclick = el?.getAttribute('onclick') || '';
        const match = onclick.match(/lsdy1\('PDF',(\d+)\)/);
        return match ? match[1] : null;
    });
    
    if (!articleId) throw new Error('No articleId found');

    // Step 3: Get PDF download URL
    const pdfUrl = await page.evaluate(async (aid) => {
        const resp = await fetch('https://www.geog.com.cn/CN/article/showArticleFile.do?' + Date.now(), {
            method: 'POST',
            headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
            body: 'attachType=PDF&id=' + aid + '&json=true'
        });
        const text = await resp.text();
        if (!text.startsWith('[json]')) throw new Error('Bad API response');
        const json = JSON.parse(text.replace('[json]', ''));
        if (json.status !== 1) throw new Error('API status=' + json.status);
        return json.pdfUrl;
    }, articleId);

    // Step 4: Download PDF via navigation + waitForEvent
    const downloadPromise = page.waitForEvent('download', { timeout: 60000 });
    await page.evaluate((url) => { window.location.href = url; }, pdfUrl);
    const download = await downloadPromise;
    await download.saveAs(fpath);

    const size = fs.statSync(fpath).size;
    if (size < 10000) {
        fs.unlinkSync(fpath);
        throw new Error(`PDF too small: ${size} bytes`);
    }

    return size;
}

async function main() {
    let ok = 0, fail = 0, skip = 0, retries = 0;
    const startTime = Date.now();

    log('=== Starting v8 batch download ===');
    log(`Total papers: ${PAPERS.length}, already tracked: ${Object.keys(progress).length}`);

    // Count existing valid PDFs
    const existingPdfs = fs.readdirSync(PDF_DIR).filter(f => f.endsWith('.pdf') && fs.statSync(path.join(PDF_DIR, f)).size > 10000);
    log(`Existing valid PDFs: ${existingPdfs.length}`);

    const browser = await chromium.launch({
        headless: true,
        executablePath: CHROMIUM_PATH
    });

    let ctx = await browser.newContext({ acceptDownloads: true });
    let page = await ctx.newPage();
    let sessionCount = 0;

    for (let i = 0; i < PAPERS.length; i++) {
        const p = PAPERS[i];
        const fn = fname(i, p);
        const fpath = path.join(PDF_DIR, fn);

        // Skip if already downloaded and valid
        if (fs.existsSync(fpath) && fs.statSync(fpath).size > 10000) {
            skip++;
            continue;
        }

        // Skip if permanently failed (3+ attempts)
        const failCount = progress[i]?.failCount || 0;
        if (failCount >= 3) {
            skip++;
            continue;
        }

        // Rate limit
        await new Promise(r => setTimeout(r, 1500));

        // Refresh session every 50 papers to prevent memory leaks
        if (sessionCount >= 50) {
            try { await ctx.close(); } catch(e) {}
            ctx = await browser.newContext({ acceptDownloads: true });
            page = await ctx.newPage();
            sessionCount = 0;
            log('--- Session refreshed ---');
            await new Promise(r => setTimeout(r, 2000));
        }

        try {
            const size = await downloadPaper(page, i, p);
            progress[i] = { status: 'ok', size: size, time: new Date().toISOString() };
            ok++;
            sessionCount++;
            log(`✓ [${i+1}/${PAPERS.length}] ${fn} (${(size/1024/1024).toFixed(1)}MB)`);

        } catch(e) {
            const prevFails = progress[i]?.failCount || 0;
            progress[i] = { status: 'fail', error: e.message?.substring(0, 100), failCount: prevFails + 1, time: new Date().toISOString() };
            fail++;

            // Delete partial file if exists
            if (fs.existsSync(fpath)) {
                try { fs.unlinkSync(fpath); } catch(_) {}
            }

            // Refresh session on error to be safe
            try { await ctx.close(); } catch(e2) {}
            try {
                ctx = await browser.newContext({ acceptDownloads: true });
                page = await ctx.newPage();
            } catch(e3) {
                // Browser might have crashed, relaunch
                try { await browser.close(); } catch(_) {}
                const b = await chromium.launch({ headless: true, executablePath: CHROMIUM_PATH });
                Object.defineProperty(globalThis, '_browser', { value: b, writable: true });
                ctx = await b.newContext({ acceptDownloads: true });
                page = await ctx.newPage();
            }
            sessionCount = 0;
            log(`✗ [${i+1}/${PAPERS.length}] ${fn}: ${e.message?.substring(0, 80)} (attempt ${prevFails + 1})`);
            log('--- Session refreshed after error ---');
        }

        // Save progress every 10 downloads
        if ((ok + fail) % 10 === 0) {
            saveProgress();
            const elapsed = ((Date.now() - startTime) / 1000 / 60).toFixed(1);
            const rate = ok > 0 ? ((Date.now() - startTime) / 1000 / ok).toFixed(1) : '?';
            log(`  Progress: ${ok+skip+fail}/${PAPERS.length} (ok:${ok} fail:${fail} skip:${skip}), ${elapsed}min, ~${rate}s/paper`);
        }
    }

    // Final save
    saveProgress();
    await browser.close();

    const totalValid = fs.readdirSync(PDF_DIR).filter(f => f.endsWith('.pdf') && fs.statSync(path.join(PDF_DIR, f)).size > 10000).length;
    const elapsed = ((Date.now() - startTime) / 1000 / 60).toFixed(1);
    log(`\n=== DONE ===`);
    log(`OK: ${ok}, Fail: ${fail}, Skip: ${skip}`);
    log(`Valid PDFs: ${totalValid}/${PAPERS.length}`);
    log(`Time: ${elapsed} minutes`);
}

main().catch(e => { log(`FATAL: ${e.message}`); process.exit(1); });
