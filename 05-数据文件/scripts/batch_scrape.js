/**
 * Extract all papers from 地理学报 2020-2025
 * Run within MCP Playwright browser context
 */
async (page) => {
    const yearVol = {2020:75, 2021:76, 2022:77, 2023:78, 2024:79, 2025:80};
    const allPapers = [];
    const results = { success: 0, fail: 0, papers: [] };
    
    for (const [year, vol] of Object.entries(yearVol)) {
        for (let issue = 1; issue <= 12; issue++) {
            const url = `https://www.geog.com.cn/CN/Y${year}/V${vol}/I${issue}`;
            try {
                await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 20000 });
                
                // Dismiss modal
                await page.evaluate(() => {
                    const m = document.getElementById('magModal');
                    if (m) { const b = m.querySelector('button.close,[data-dismiss="modal"]'); if(b) b.click(); else m.remove(); }
                });
                
                await page.waitForTimeout(300);
                
                // Extract articles
                const articles = await page.evaluate(() => {
                    const result = [];
                    const seen = new Set();
                    document.querySelectorAll('a[href*="dlxb"]').forEach(a => {
                        const li = a.closest('li');
                        if (!li) return;
                        const doi = (a.href.match(/10\.11821\/[^"'\s]+/) || [])[0];
                        if (!doi || seen.has(doi)) return;
                        seen.add(doi);
                        const titleEl = li.querySelector('a[href*="/CN/"]');
                        const title = titleEl ? titleEl.textContent.replace(/\s+/g, ' ').trim() : '';
                        const txt = li.textContent.replace(/\s+/g, ' ').trim();
                        const cm = txt.match(/(\d{4}),\s*(\d+)\(\s*(\d+)\s*\)\s*:\s*(\d+-\d+)/);
                        if (title && doi) {
                            result.push({ title, doi, 
                                year: cm ? parseInt(cm[1]) : 0,
                                volume: cm ? parseInt(cm[2]) : 0, 
                                issue: cm ? parseInt(cm[3]) : 0,
                                pages: cm ? cm[4] : '',
                                raw: txt.substring(0, 400) });
                        }
                    });
                    return result;
                });
                
                results.papers.push(...articles);
                results.success++;
                
            } catch(e) {
                results.fail++;
            }
            
            // Small delay
            await page.waitForTimeout(500);
        }
    }
    
    // Extract authors
    results.papers.forEach(p => {
        if (p.title && p.raw) {
            const cm = p.raw.match(/\d{4},\s*\d+\(\s*\d+\s*\)\s*:\s*\d+-\d+/);
            if (cm) {
                const ti = p.raw.indexOf(p.title);
                const ci = p.raw.indexOf(cm[0]);
                if (ti >= 0 && ci > ti) {
                    let authors = p.raw.substring(ti + p.title.length, ci).replace(/Select/gi, '').trim();
                    p.authors = authors;
                }
            }
        }
        delete p.raw;
    });
    
    results.total = results.papers.length;
    return JSON.stringify(results);
}
