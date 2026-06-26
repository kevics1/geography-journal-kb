async (page) => {
    const vol = 75;
    const year = 2020;
    const results = { success: 0, fail: 0, papers: [] };
    
    for (let issue = 1; issue <= 12; issue++) {
        const url = `https://www.geog.com.cn/CN/Y${year}/V${vol}/I${issue}`;
        try {
            await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 15000 });
            await page.waitForTimeout(500);
            
            const articles = await page.evaluate(() => {
                const result = [];
                const seen = new Set();
                document.querySelectorAll('a[href*="dlxb"]').forEach(a => {
                    const li = a.closest('li');
                    if (!li) return;
                    const doi = (a.href.match(/10\\.11821\\/[^"\'\\s]+/) || [])[0];
                    if (!doi || seen.has(doi)) return;
                    seen.add(doi);
                    const titleEl = li.querySelector('a[href*="/CN/"]');
                    const title = titleEl ? titleEl.textContent.replace(/\\s+/g, ' ').trim() : '';
                    const txt = li.textContent.replace(/\\s+/g, ' ').trim();
                    const cm = txt.match(/(\\d{4}),\\s*(\\d+)\\(\\s*(\\d+)\\s*\\)\\s*:\\s*(\\d+-\\d+)/);
                    if (title && doi) {
                        result.push({ title, doi, 
                            year: cm ? parseInt(cm[1]) : year,
                            volume: cm ? parseInt(cm[2]) : vol, 
                            issue: cm ? parseInt(cm[3]) : issue,
                            pages: cm ? cm[4] : '',
                            raw: txt.substring(0, 400) });
                    }
                });
                return result;
            });
            
            articles.forEach(p => {
                if (p.raw) {
                    const cm = p.raw.match(/\\d{4},\\s*\\d+\\(\\s*\\d+\\s*\\)\\s*:\\s*\\d+-\\d+/);
                    if (cm && p.title) {
                        const ti = p.raw.indexOf(p.title);
                        const ci = p.raw.indexOf(cm[0]);
                        if (ti >= 0 && ci > ti) {
                            p.authors = p.raw.substring(ti + p.title.length, ci).replace(/Select/gi, '').trim();
                        }
                    }
                    delete p.raw;
                }
            });
            
            results.papers.push(...articles);
            results.success++;
        } catch(e) {
            results.fail++;
        }
        await page.waitForTimeout(300);
    }
    
    results.total = results.papers.length;
    return JSON.stringify(results);
}
