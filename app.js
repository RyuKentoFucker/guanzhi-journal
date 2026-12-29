/* 观止 · 每日审美期刊 (Guanzhi Journal)
 * Pure reading SPA with hash routing (#/, #/issue/YYYY-MM-DD, #/archive, #/about)
 */

(function () {
  'use strict';

  const state = {
    index: null,
    issueCache: new Map(),
    currentIssue: null,
    currentPlateIdx: -1,
    guide: 'none',
    calYear: 2026,
    calMonth: 11, // 0-indexed (11 = December)
    observer: null,
  };

  const GUIDE_ORDER = ['none', 'thirds', 'diagonal', 'center', 'root2'];

  function esc(str) {
    return String(str == null ? '' : str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  let toastTimer;
  function showToast(msg) {
    const el = document.getElementById('toast');
    el.textContent = msg;
    el.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove('show'), 1800);
  }

  function formatDateCN(iso) {
    const [y, m, d] = iso.split('-').map(Number);
    return `${y}年${m}月${d}日`;
  }

  function formatDateDot(iso) {
    return iso.replace(/-/g, '.');
  }

  // ---------- Theme Toggle (Zero-Ripple) ----------
  function syncThemeUI() {
    const isLight = document.documentElement.getAttribute('data-theme') === 'light';
    const icon = document.getElementById('themeIcon');
    const label = document.getElementById('themeLabel');
    icon.innerHTML = isLight
      ? '<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>'
      : '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/>';
    label.textContent = isLight ? '暗房' : '宣纸';
  }

  function toggleTheme() {
    const html = document.documentElement;
    html.classList.add('theme-switching');
    const next = html.getAttribute('data-theme') === 'light' ? 'dark' : 'light';
    html.setAttribute('data-theme', next);
    try { localStorage.setItem('guanzhi_journal_theme', next); } catch (e) {}
    syncThemeUI();
    requestAnimationFrame(() => requestAnimationFrame(() => html.classList.remove('theme-switching')));
  }

  // ---------- Data Loading ----------
  async function loadIndex() {
    if (state.index) return state.index;
    const res = await fetch('./data/index.json', { cache: 'no-cache' });
    if (!res.ok) throw new Error('无法加载期刊目录');
    state.index = await res.json();
    if (state.index.issues && state.index.issues.length) {
      const latest = state.index.issues[0].date;
      const [y, m] = latest.split('-').map(Number);
      state.calYear = y;
      state.calMonth = m - 1;
    }
    return state.index;
  }

  async function loadIssue(dateStr) {
    if (state.issueCache.has(dateStr)) return state.issueCache.get(dateStr);
    const res = await fetch(`./data/issues/${dateStr}.json`, { cache: 'no-cache' });
    if (!res.ok) throw new Error(`找不到期刊 ${dateStr}`);
    const data = await res.json();
    state.issueCache.set(dateStr, data);
    return data;
  }

  // ---------- Scroll Reveal Observer ----------
  function attachRevealObserver() {
    if (state.observer) state.observer.disconnect();
    const els = document.querySelectorAll('.reveal');
    if (!('IntersectionObserver' in window)) {
      els.forEach(el => el.classList.add('in-view'));
      return;
    }
    state.observer = new IntersectionObserver((entries) => {
      entries.forEach(ent => {
        if (ent.isIntersecting) {
          ent.target.classList.add('in-view');
          state.observer.unobserve(ent.target);
        }
      });
    }, { rootMargin: '0px 0px -60px 0px', threshold: 0.05 });
    els.forEach(el => state.observer.observe(el));
  }

  // ---------- Component Builders ----------
  function swatchRow(colors, cls) {
    return `<div class="${cls}">${(colors || []).map(c => `<span style="background:${esc(c)}"></span>`).join('')}</div>`;
  }

  function miniPalette(colors) {
    return `<span class="mini-palette" aria-hidden="true">${(colors || []).slice(0, 5).map(c => `<i style="background:${esc(c)}"></i>`).join('')}</span>`;
  }

  function buildPlateFigure(w, opts = {}) {
    const idx = String(w.plate).padStart(2, '0');
    const stageCls = opts.matted ? 'plate-stage matted' : 'plate-stage';
    return `
      <figure class="plate-figure" data-plate-idx="${w.plate - 1}" tabindex="0" role="button" aria-label="细看第 ${w.plate} 幅：${esc(w.title)}">
        <div class="${stageCls}">
          <img src="${esc(w.image)}" alt="${esc(w.title)}" loading="lazy" decoding="async" />
        </div>
        <figcaption class="plate-caption">
          <div class="plate-caption-left">
            <span class="plate-idx">${idx}</span>
            <div class="plate-title-group">
              <div class="plate-title">${esc(w.title)}</div>
              <div class="plate-sub">${esc(w.artist)} · ${esc(w.year)} · ${esc(w.sourceShort)}</div>
            </div>
          </div>
          <div class="plate-caption-right">
            ${miniPalette(w.palette)}
            <span class="plate-caption-action">细看</span>
          </div>
        </figcaption>
      </figure>
    `;
  }

  function setActiveNav(key) {
    document.querySelectorAll('.masthead-nav .nav-link').forEach(a => {
      a.classList.toggle('active', a.getAttribute('data-nav') === key);
    });
  }

  // ---------- Render: Single Issue ----------
  async function renderIssue(dateStr) {
    const app = document.getElementById('app');
    const index = await loadIndex();
    const list = index.issues || [];
    if (!list.length) {
      app.innerHTML = `<div class="boot-state"><span class="boot-sub">暂无期刊数据</span></div>`;
      return;
    }

    let pos = dateStr ? list.findIndex(x => x.date === dateStr) : 0;
    if (pos === -1) pos = 0;
    const summary = list[pos];
    const issue = await loadIssue(summary.date);
    state.currentIssue = issue;

    setActiveNav('issue');
    document.title = `${issue.code}《${issue.title}》 — 观止`;
    document.getElementById('headerIssueMeta').textContent = `${issue.code} · ${formatDateDot(issue.date)} · ${issue.title}`;

    // Build editorial spreads from issue.works
    const works = issue.works || [];
    const spreads = issue.spreads || [];
    let cursor = 0;
    let spreadsHTML = '';

    // Remember: cover artwork is works[0], also honored cleanly in the closing catalogue.
    // Start inner spreads from works[1] so we don't repeat the cover immediately!
    const innerWorks = works.length > 1 ? works.slice(1) : works;

    spreads.forEach((sp) => {
      if (cursor >= innerWorks.length) return;
      const chunk = innerWorks.slice(cursor, cursor + sp.count);
      cursor += chunk.length;
      if (!chunk.length) return;

      if (sp.type === 'solo-mat') {
        spreadsHTML += `<section class="spread spread-solo-mat reveal">${buildPlateFigure(chunk[0], { matted: true })}</section>`;
      } else if (sp.type === 'diptych-asym' && chunk.length === 2) {
        spreadsHTML += `<section class="spread spread-diptych-asym${sp.flip ? ' flip' : ''} reveal">${buildPlateFigure(chunk[0])}${buildPlateFigure(chunk[1])}</section>`;
      } else if (sp.type === 'diptych-even' && chunk.length === 2) {
        spreadsHTML += `<section class="spread spread-diptych-even reveal">${buildPlateFigure(chunk[0])}${buildPlateFigure(chunk[1])}</section>`;
      } else if (sp.type === 'bleed-wide') {
        spreadsHTML += `<section class="spread spread-bleed-wide reveal">${buildPlateFigure(chunk[0])}</section>`;
      } else if (sp.type === 'triptych' && chunk.length === 3) {
        spreadsHTML += `<section class="spread spread-triptych reveal">${buildPlateFigure(chunk[0])}${buildPlateFigure(chunk[1])}${buildPlateFigure(chunk[2])}</section>`;
      } else if (sp.type === 'offset-quiet') {
        const note = chunk[0].medium ? `${chunk[0].source} · ${chunk[0].medium}` : chunk[0].source;
        spreadsHTML += `
          <section class="spread spread-offset-quiet${sp.flip ? ' flip' : ''} reveal">
            ${buildPlateFigure(chunk[0], { matted: true })}
            <div class="quiet-note">Plate ${String(chunk[0].plate).padStart(2, '0')} 静观<br />${esc(note)}</div>
          </section>`;
      } else if (chunk.length === 2) {
        spreadsHTML += `<section class="spread spread-diptych-even reveal">${buildPlateFigure(chunk[0])}${buildPlateFigure(chunk[1])}</section>`;
      } else {
        spreadsHTML += `<section class="spread spread-solo-mat reveal">${chunk.map(w => buildPlateFigure(w, { matted: true })).join('')}</section>`;
      }
    });

    // Any remaining works (safety net)
    while (cursor < innerWorks.length) {
      const rem = innerWorks.slice(cursor, cursor + 2);
      cursor += rem.length;
      if (rem.length === 2) {
        spreadsHTML += `<section class="spread spread-diptych-even reveal">${buildPlateFigure(rem[0])}${buildPlateFigure(rem[1])}</section>`;
      } else {
        spreadsHTML += `<section class="spread spread-solo-mat reveal">${buildPlateFigure(rem[0], { matted: true })}</section>`;
      }
    }

    // Index is newest-first: pos+1 is older (上一期), pos-1 is newer (下一期)
    const prevSummary = list[pos + 1] || null;
    const nextSummary = list[pos - 1] || null;

    const coverWork = works[0];
    const tableRows = works.map(w => `
      <tr data-plate-idx="${w.plate - 1}">
        <td class="num-col">${String(w.plate).padStart(2, '0')}</td>
        <td>${esc(w.title)}</td>
        <td>${esc(w.artist)}</td>
        <td class="year-col">${esc(w.year)}</td>
        <td>${miniPalette(w.palette)}</td>
        <td class="ext-col"><a class="catalogue-ext" href="${esc(w.sourceUrl)}" target="_blank" rel="noopener" onclick="event.stopPropagation()">${esc(w.sourceShort)} ↗</a></td>
      </tr>
    `).join('');

    app.innerHTML = `
      <article class="issue-view">
        <section class="cover-spread">
          <div class="cover-editorial">
            <div class="cover-kicker">${esc(issue.kicker)}</div>
            <h1 class="cover-title">${esc(issue.title)}</h1>
            <p class="cover-subtitle">${esc(issue.subtitle)}</p>

            <div class="issue-dna">
              <span class="issue-dna-label">本期色调基因 · FIVE-COLOR CHORD</span>
              ${swatchRow(issue.palette, 'dna-bar')}
            </div>

            <div class="cover-colophon">
              <span><strong>${esc(issue.code)}</strong></span>
              <span>${esc(formatDateCN(issue.date))}</span>
              <span>${issue.count} 件馆藏</span>
              <span>${esc((issue.museums || []).join(' / '))}</span>
            </div>

            <div class="cover-actions">
              <button type="button" class="scroll-cue" id="startReadingBtn">展开本期画册 ↓</button>
              <a href="#/archive" class="text-link-quiet">翻阅往期日历</a>
            </div>
          </div>

          <div class="cover-plate-wrap">
            <div class="cover-plate" data-plate-idx="0" tabindex="0" role="button" aria-label="细看封面作品：${esc(coverWork.title)}">
              <img src="${esc(coverWork.image)}" alt="${esc(coverWork.title)}" fetchpriority="high" />
            </div>
            <div class="cover-plate-caption">
              <span>封面 · Plate 01 — ${esc(coverWork.title)}</span>
              <span class="mono">${esc(coverWork.year)}</span>
            </div>
          </div>
        </section>

        <section class="essay-spread reveal" id="essayStart">
          <div class="essay-kicker">卷首导语 · ${esc(issue.code)}</div>
          <p class="essay-body">${esc(issue.essay)}</p>
        </section>

        <div class="spreads-container">
          ${spreadsHTML}
        </div>

        <section class="closing-section reveal">
          <div class="reflection-card">
            <div class="reflection-label">本期看图练习</div>
            <p class="reflection-text">${esc(issue.prompt)}</p>
          </div>

          <div class="catalogue-head">
            <h3>本期馆藏索引</h3>
            <span>${issue.count} PLATES · 点击行可开启构图透视</span>
          </div>

          <table class="catalogue-table">
            <thead>
              <tr>
                <th>号</th>
                <th>作品标题</th>
                <th>作者</th>
                <th>年代</th>
                <th>色票</th>
                <th style="text-align:right;">馆方原页</th>
              </tr>
            </thead>
            <tbody>
              ${tableRows}
            </tbody>
          </table>
        </section>

        <nav class="issue-pager" aria-label="往期切换">
          <div class="pager-slot">
            ${prevSummary
              ? `<a class="pager-link prev" href="#/issue/${prevSummary.date}">
                  <span class="pager-label">← 上一期 · ${esc(prevSummary.code)}</span>
                  <span class="pager-title">${esc(prevSummary.title)}</span>
                </a>`
              : `<span class="pager-disabled">已至创刊号</span>`}
          </div>
          <a href="#/archive" class="pager-center">往期日历</a>
          <div class="pager-slot" style="text-align:right;">
            ${nextSummary
              ? `<a class="pager-link next" href="#/issue/${nextSummary.date}">
                  <span class="pager-label">下一期 · ${esc(nextSummary.code)} →</span>
                  <span class="pager-title">${esc(nextSummary.title)}</span>
                </a>`
              : `<span class="pager-disabled">已是最新一期</span>`}
          </div>
        </nav>
      </article>
    `;

    document.getElementById('startReadingBtn').addEventListener('click', () => {
      document.getElementById('essayStart').scrollIntoView({ behavior: 'smooth', block: 'start' });
    });

    app.querySelectorAll('[data-plate-idx]').forEach(el => {
      el.addEventListener('click', () => {
        openLoupe(Number(el.getAttribute('data-plate-idx')));
      });
      el.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          openLoupe(Number(el.getAttribute('data-plate-idx')));
        }
      });
    });

    attachRevealObserver();
  }

  // ---------- Render: Archive & Visual Calendar ----------
  async function renderArchive() {
    const app = document.getElementById('app');
    const index = await loadIndex();
    const list = index.issues || [];
    setActiveNav('archive');
    document.title = `往期日历 — 观止`;
    document.getElementById('headerIssueMeta').textContent = `共 ${list.length} 期 · 往期归档`;

    const byDate = new Map(list.map(it => [it.date, it]));

    function buildCalendarHTML(year, month) {
      const firstDay = new Date(year, month, 1).getDay(); // 0=Sun
      const offset = (firstDay + 6) % 7; // Mon=0
      const daysInMonth = new Date(year, month + 1, 0).getDate();
      const cells = [];
      for (let i = 0; i < offset; i++) {
        cells.push(`<div class="cal-cell empty"></div>`);
      }
      for (let d = 1; d <= daysInMonth; d++) {
        const iso = `${year}-${String(month + 1).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
        const found = byDate.get(iso);
        if (found) {
          cells.push(`
            <a class="cal-cell has-issue" href="#/issue/${found.date}" title="${esc(found.code)}《${esc(found.title)}》">
              <div style="display:flex;justify-content:space-between;align-items:center;">
                <span>${String(d).padStart(2, '0')}</span>
                <span style="color:var(--accent);font-size:10px;">${esc(found.code)}</span>
              </div>
              <div>
                <div class="cal-cell-title">${esc(found.title)}</div>
                <div class="cal-cell-dots">${(found.palette || []).map(c => `<i style="background:${esc(c)}"></i>`).join('')}</div>
              </div>
            </a>
          `);
        } else {
          cells.push(`<div class="cal-cell"><span>${String(d).padStart(2, '0')}</span></div>`);
        }
      }
      return `
        <div class="cal-head">
          <span class="cal-month">${year} 年 ${month + 1} 月</span>
          <div class="cal-nav">
            <button type="button" id="calPrev">← 上月</button>
            <button type="button" id="calNext">下月 →</button>
          </div>
        </div>
        <div class="cal-weekdays">
          <span>一</span><span>二</span><span>三</span><span>四</span><span>五</span><span>六</span><span>日</span>
        </div>
        <div class="cal-grid">${cells.join('')}</div>
      `;
    }

    const cards = list.map(it => `
      <a class="issue-card reveal" href="#/issue/${it.date}">
        <div class="issue-card-cover">
          <img src="${esc(it.cover)}" alt="${esc(it.title)}" loading="lazy" decoding="async" />
        </div>
        <div class="issue-card-meta">
          <span>${esc(it.code)} · ${esc(it.kicker)}</span>
          <span>${esc(formatDateDot(it.date))}</span>
        </div>
        <h2 class="issue-card-title">${esc(it.title)}</h2>
        <p class="issue-card-sub">${esc(it.subtitle)}</p>
        ${swatchRow(it.palette, 'issue-card-dna')}
      </a>
    `).join('');

    const newest = list[0]?.date || '';
    const oldest = list[list.length - 1]?.date || '';

    app.innerHTML = `
      <div class="archive-page">
        <header class="archive-head">
          <div>
            <h1 class="archive-title">往期日历</h1>
            <p class="archive-sub">每天清晨自动更新一期新刊。点击日历格或任意封面，像翻旧杂志一样重访那一天的纸面与色温。</p>
          </div>
          <div class="archive-stats">${list.length} ISSUES · ${esc(formatDateDot(oldest))} — ${esc(formatDateDot(newest))}</div>
        </header>

        <section class="calendar-wrap" id="calendarBox">
          ${buildCalendarHTML(state.calYear, state.calMonth)}
        </section>

        <section class="archive-grid">
          ${cards}
        </section>
      </div>
    `;

    function bindCalNav() {
      const prev = document.getElementById('calPrev');
      const next = document.getElementById('calNext');
      if (prev) prev.addEventListener('click', () => {
        state.calMonth -= 1;
        if (state.calMonth < 0) { state.calMonth = 11; state.calYear -= 1; }
        document.getElementById('calendarBox').innerHTML = buildCalendarHTML(state.calYear, state.calMonth);
        bindCalNav();
      });
      if (next) next.addEventListener('click', () => {
        state.calMonth += 1;
        if (state.calMonth > 11) { state.calMonth = 0; state.calYear += 1; }
        document.getElementById('calendarBox').innerHTML = buildCalendarHTML(state.calYear, state.calMonth);
        bindCalNav();
      });
    }
    bindCalNav();
    attachRevealObserver();
  }

  // ---------- Render: About ----------
  async function renderAbout() {
    const app = document.getElementById('app');
    const index = await loadIndex();
    setActiveNav('about');
    document.title = `关于 — 观止`;
    document.getElementById('headerIssueMeta').textContent = `刊物说明`;

    app.innerHTML = `
      <article class="about-page">
        <h1>关于观止</h1>
        <p>「观止」是一本每天出版一期的数字口袋画册。它试图在被算法瀑布流和低质合成图填满的日常里，重新留出一处安静、缓慢、有秩序的纸面空间。</p>
        <p>这里没有点赞数，没有登录墙，也没有无止境的下滑。每天只围绕一个具体的小专题，精选十至十二件跨越百年的海报、浮世绘、建筑摄影、书装与器物。读完这一期，就可以安心关上浏览器。</p>

        <dl class="about-list">
          <div class="about-row">
            <dt>馆藏来源</dt>
            <dd>
              所有作品均来自免费公开、允许非商业展示的博物馆数字档案：<br />
              <a href="https://collections.vam.ac.uk/" target="_blank" rel="noopener">Victoria &amp; Albert Museum (V&amp;A)</a> ·
              <a href="https://www.clevelandart.org/art/collection/search" target="_blank" rel="noopener">Cleveland Museum of Art (CC0)</a> ·
              <a href="https://www.metmuseum.org/art/collection" target="_blank" rel="noopener">The Metropolitan Museum of Art (Open Access)</a>
            </dd>
          </div>
          <div class="about-row">
            <dt>更新节奏</dt>
            <dd>当前共归档 ${index.total} 期。每日东京时间 09:05 由自动化流程从三馆公开接口筛选新专题并提取五色主色板后发布。</dd>
          </div>
          <div class="about-row">
            <dt>细看工具</dt>
            <dd>点击任意作品可进入暗房细看模式，按 <kbd class="mono">G</kbd> 可在作品真实边框上切换「三分线 / 对角线 / 中轴 / √2 动态对称」参考线，并可一键复制提取出的五色 HEX 色值。</dd>
          </div>
          <div class="about-row">
            <dt>设计原则</dt>
            <dd>玄石暖黑暗房（默认）与宣纸暖白画廊双模式切换；不追踪、不弹窗、零广告、纯粹看图。</dd>
          </div>
        </dl>

        <a href="#/" class="scroll-cue">返回今日最新一期 →</a>
      </article>
    `;
  }

  // ---------- Loupe Viewer & Exact Composition Guides ----------
  function guideMarkup(mode) {
    const s1 = 'stroke="var(--guide-shadow)" stroke-width="2.2" fill="none" vector-effect="non-scaling-stroke"';
    const s2 = 'stroke="var(--guide-stroke)" stroke-width="1" fill="none" vector-effect="non-scaling-stroke"';

    let lines = '';
    let dots = [];
    if (mode === 'thirds') {
      lines = `
        <line x1="33.33" y1="0" x2="33.33" y2="100" vector-effect="non-scaling-stroke" />
        <line x1="66.67" y1="0" x2="66.67" y2="100" vector-effect="non-scaling-stroke" />
        <line x1="0" y1="33.33" x2="100" y2="33.33" vector-effect="non-scaling-stroke" />
        <line x1="0" y1="66.67" x2="100" y2="66.67" vector-effect="non-scaling-stroke" />`;
      dots = [[33.33, 33.33], [66.67, 33.33], [33.33, 66.67], [66.67, 66.67]];
    } else if (mode === 'diagonal') {
      lines = `
        <line x1="0" y1="0" x2="100" y2="100" vector-effect="non-scaling-stroke" />
        <line x1="100" y1="0" x2="0" y2="100" vector-effect="non-scaling-stroke" />`;
      dots = [[50, 50]];
    } else if (mode === 'center') {
      lines = `
        <line x1="50" y1="0" x2="50" y2="100" vector-effect="non-scaling-stroke" />
        <line x1="0" y1="50" x2="100" y2="50" vector-effect="non-scaling-stroke" />
        <rect x="6" y="6" width="88" height="88" vector-effect="non-scaling-stroke" />`;
      dots = [[50, 50]];
    } else if (mode === 'root2') {
      lines = `
        <line x1="0" y1="0" x2="100" y2="100" vector-effect="non-scaling-stroke" />
        <line x1="100" y1="0" x2="0" y2="100" vector-effect="non-scaling-stroke" />
        <line x1="0" y1="100" x2="50" y2="0" vector-effect="non-scaling-stroke" />
        <line x1="100" y1="100" x2="50" y2="0" vector-effect="non-scaling-stroke" />
        <line x1="0" y1="0" x2="50" y2="100" vector-effect="non-scaling-stroke" />
        <line x1="100" y1="0" x2="50" y2="100" vector-effect="non-scaling-stroke" />`;
      dots = [[33.33, 33.33], [66.67, 33.33], [33.33, 66.67], [66.67, 66.67]];
    } else {
      return { svg: '', dots: '' };
    }
    return {
      svg: `<g ${s1}>${lines}</g><g ${s2}>${lines}</g>`,
      dots: dots.map(([x, y]) => `<span class="guide-dot" style="left:${x}%;top:${y}%"></span>`).join(''),
    };
  }

  function applyGuide(mode) {
    state.guide = mode;
    document.querySelectorAll('.guide-switch button').forEach(btn => {
      btn.classList.toggle('active', btn.getAttribute('data-guide') === mode);
    });
    const out = guideMarkup(mode);
    document.getElementById('guideSvg').innerHTML = out.svg;
    document.getElementById('guideDots').innerHTML = out.dots;
  }

  function openLoupe(idx) {
    if (!state.currentIssue || !state.currentIssue.works?.length) return;
    const works = state.currentIssue.works;
    state.currentPlateIdx = Math.max(0, Math.min(idx, works.length - 1));
    document.getElementById('loupe').hidden = false;
    document.body.style.overflow = 'hidden';
    renderLoupe();
  }

  function closeLoupe() {
    document.getElementById('loupe').hidden = true;
    document.body.style.overflow = '';
  }

  function renderLoupe() {
    const works = state.currentIssue.works;
    const w = works[state.currentPlateIdx];
    if (!w) return;

    document.getElementById('loupePos').textContent = `Plate ${String(w.plate).padStart(2, '0')} / ${String(works.length).padStart(2, '0')}`;
    document.getElementById('loupePlateLabel').textContent = `${state.currentIssue.code} · PLATE ${String(w.plate).padStart(2, '0')}`;
    document.getElementById('loupeTitle').textContent = w.title;

    const img = document.getElementById('loupeImg');
    img.src = w.image;
    img.alt = w.title;
    if (w.fullImage && w.fullImage !== w.image) {
      const hi = new Image();
      hi.onload = () => {
        if (!document.getElementById('loupe').hidden && state.currentIssue.works[state.currentPlateIdx]?.id === w.id) {
          img.src = w.fullImage;
        }
      };
      hi.src = w.fullImage;
    }

    document.getElementById('loupeMeta').innerHTML = `
      <dt>作者</dt><dd>${esc(w.artist || '佚名')}</dd>
      <dt>年代</dt><dd class="mono">${esc(w.year || '—')}</dd>
      <dt>媒介</dt><dd>${esc(w.medium || '—')}</dd>
      <dt>比例</dt><dd class="mono">${w.w} × ${w.h}</dd>
      <dt>馆藏</dt><dd>${esc(w.source)}</dd>
    `;

    const swatchesEl = document.getElementById('loupeSwatches');
    swatchesEl.innerHTML = (w.palette || []).map(hx => `
      <button type="button" class="swatch-row" data-hex="${esc(hx)}" title="点击复制 ${esc(hx)}">
        <span class="swatch-left">
          <span class="swatch-chip" style="background:${esc(hx)}"></span>
          <span class="swatch-hex">${esc(hx)}</span>
        </span>
        <span class="swatch-copy">复制</span>
      </button>
    `).join('');

    swatchesEl.querySelectorAll('.swatch-row').forEach(btn => {
      btn.addEventListener('click', async () => {
        const hx = btn.getAttribute('data-hex').toUpperCase();
        try {
          await navigator.clipboard.writeText(hx);
          showToast(`已复制色值 ${hx}`);
        } catch (e) {
          showToast(`色值：${hx}`);
        }
      });
    });

    document.getElementById('loupeFullLink').href = w.fullImage || w.image;
    document.getElementById('loupeSourceLink').href = w.sourceUrl;
    applyGuide(state.guide);
  }

  // ---------- Router ----------
  async function handleRoute() {
    closeLoupe();
    const raw = (location.hash || '#/').replace(/^#/, '');
    try {
      if (raw === '/archive') {
        await renderArchive();
      } else if (raw === '/about') {
        await renderAbout();
      } else if (raw.startsWith('/issue/')) {
        const dateStr = raw.slice('/issue/'.length).trim();
        await renderIssue(dateStr);
      } else {
        await renderIssue(null);
      }
      window.scrollTo({ top: 0, behavior: 'instant' });
    } catch (err) {
      document.getElementById('app').innerHTML = `
        <div class="boot-state">
          <span class="boot-title">加载未完成</span>
          <span class="boot-sub">${esc(err.message)}</span>
        </div>`;
    }
  }

  // ---------- Init ----------
  function bindGlobalEvents() {
    syncThemeUI();
    document.getElementById('themeToggle').addEventListener('click', toggleTheme);

    document.getElementById('loupeClose').addEventListener('click', closeLoupe);
    document.getElementById('loupeStage').addEventListener('click', (e) => {
      if (e.target.id === 'loupeStage') closeLoupe();
    });
    document.getElementById('loupePrev').addEventListener('click', () => {
      const len = state.currentIssue.works.length;
      state.currentPlateIdx = (state.currentPlateIdx - 1 + len) % len;
      renderLoupe();
    });
    document.getElementById('loupeNext').addEventListener('click', () => {
      const len = state.currentIssue.works.length;
      state.currentPlateIdx = (state.currentPlateIdx + 1) % len;
      renderLoupe();
    });

    document.querySelector('.guide-switch').addEventListener('click', (e) => {
      const btn = e.target.closest('button[data-guide]');
      if (!btn) return;
      applyGuide(btn.getAttribute('data-guide'));
    });

    window.addEventListener('keydown', (e) => {
      const open = !document.getElementById('loupe').hidden;
      if (!open) return;
      if (e.key === 'Escape') {
        closeLoupe();
      } else if (e.key === 'ArrowLeft') {
        const len = state.currentIssue.works.length;
        state.currentPlateIdx = (state.currentPlateIdx - 1 + len) % len;
        renderLoupe();
      } else if (e.key === 'ArrowRight') {
        const len = state.currentIssue.works.length;
        state.currentPlateIdx = (state.currentPlateIdx + 1) % len;
        renderLoupe();
      } else if (e.key.toLowerCase() === 'g') {
        const next = GUIDE_ORDER[(GUIDE_ORDER.indexOf(state.guide) + 1) % GUIDE_ORDER.length];
        applyGuide(next);
      }
    });

    window.addEventListener('hashchange', handleRoute);
  }

  bindGlobalEvents();
  handleRoute();
})();
