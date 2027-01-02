// アクセス計測（Googleアナリティクス4）。index・maigo・hojo・guide-* の各ページで共通。
// ID が空のあいだは何もしない。使い方は README の「アクセス計測」。
(() => {
  const ID = 'G-CDP26M9DD0'; // 測定ID（G- で始まる文字）
  const HOST = 'officenomu.github.io';
  if (!ID || location.hostname !== HOST) return;

  // ?nocount=1 で開いた端末は、以後ずっと数えない（?nocount=0 で戻す）。運営者の端末用
  const query = new URLSearchParams(location.search);
  try {
    if (query.has('nocount')) localStorage.setItem('nocount', query.get('nocount'));
    if (localStorage.getItem('nocount') === '1') return;
  } catch {}

  const BASE = `https://${HOST}/nyanwan-portal/`;
  const file = location.pathname.split('/').pop().replace(/\.html$/, '') || 'index';
  const firstTitle = document.title;
  const VIEWS = {
    top: 'トップ', adopt: '里親募集', lost: '迷子情報', events: '譲渡会・イベント', orgs: '団体一覧', support: '応援する',
    guide: 'お役立ちガイド',
    paper: '冊子にゃんわん通信', sponsors: '協賛企業', ad: '広告掲載のご案内', law: '特定商取引法に基づく表記',
  };
  const GUIDES = {
    'guide-adopt': '初めて里親を考えている方へ', 'guide-lost': '迷子になったとき・保護したとき', 'guide-cat': '猫が苦手な方へ 猫対策',
    'maigo-qa': '迷子の犬・猫のさがし方Q&A', 'match': '合う子が載ったらお知らせ',
  };

  // 今の画面を {path, title} で返す。数えない画面は null。
  // 重要: # の後ろには団体さんの合言葉や、迷子マップの編集キー（k=, h=）が入ることがある。
  // location.href や location.hash をそのまま送らず、必ずここで組み立てたものだけを送る。
  function screen() {
    const hash = location.hash.slice(1);
    if (file === 'hojo') return { path: 'hojo', title: '避妊去勢の補助金' };
    if (GUIDES[file]) return { path: file, title: GUIDES[file] };
    if (file === 'maigo') {
      const id = hash.split('&')[0];
      if (!id || id === 'new') return { path: 'maigo/new', title: '迷子マップを作る' };
      return /^[\w-]{1,40}$/.test(id) ? { path: 'maigo/' + id, title: '迷子マップ', wait: true } : null;
    }
    if (file !== 'index' || /^(edit=|__)/.test(hash)) return null;
    if (GUIDES[hash]) return null; // 前のURL。別ページへ送られ、そちらで数える
    if (/^news(-|$)/.test(hash)) return { path: 'news', title: 'お知らせ' };
    if (/^g-[\w-]+$/.test(hash)) return { path: 'org/' + hash.slice(2), title: '団体', wait: true };
    if (hash.startsWith('a=')) {
      const id = new URLSearchParams(hash).get('a');
      return /^[\w-]{1,80}$/.test(id) ? { path: 'item/' + id, title: '詳細', wait: true } : null;
    }
    const v = VIEWS[hash] ? hash : 'top';
    return { path: v, title: VIEWS[v] };
  }

  // どこから来たか。QRコードなどの utm_ があればそれを使い、なければアプリ内ブラウザから見分ける
  // （LINEなどのアプリは、どこから来たかを知らせてこないため）
  function source() {
    const utm = [...query].filter(([k]) => /^utm_(source|medium|campaign|content)$/.test(k));
    if (utm.length) return new URLSearchParams(utm).toString();
    const shared = document.referrer.startsWith(BASE + 's/');
    if (document.referrer.startsWith(BASE) && !shared) return '';
    const ua = navigator.userAgent;
    const app = / Line\//.test(ua) ? 'line' : /Instagram/.test(ua) ? 'instagram' : /FBA[NV]/.test(ua) ? 'facebook' : '';
    if (!app && !shared) return '';
    return new URLSearchParams({ utm_source: app || 'share', utm_medium: shared ? 'share' : 'social' }).toString();
  }

  window.dataLayer = window.dataLayer || [];
  function gtag() { dataLayer.push(arguments); }
  let started = false;
  let current = null;
  let turn = 0;

  function send(s) {
    let url = BASE + s.path;
    if (!started) {
      const from = source();
      if (from) url += '?' + from;
    }
    const page = { page_location: url, page_title: s.title };
    gtag('set', page);
    if (!started) {
      started = true;
      gtag('js', new Date());
      gtag('config', ID, { ...page, send_page_view: false, allow_google_signals: false, allow_ad_personalization_signals: false });
      const tag = document.createElement('script');
      tag.async = true;
      tag.src = 'https://www.googletagmanager.com/gtag/js?id=' + ID;
      document.head.append(tag);
    }
    gtag('event', 'page_view', page);
  }

  // 団体や子の名前は、データを読み終えてから document.title に入る。入るまで最大8秒待つ
  async function view(first) {
    const mine = ++turn;
    const s = screen();
    if (!s) { current = null; return; }
    if (current && current.path === s.path) return;
    current = s;
    if (s.wait) {
      const before = first ? firstTitle : '';
      for (let i = 0; i < 40 && document.title === before; i++) await new Promise(r => setTimeout(r, 200));
      if (mine !== turn) return;
      s.title += '：' + (document.title === firstTitle ? '（見つからない）' : document.title.split('｜')[0]);
    }
    send(s);
  }

  // 押されたリンク。電話番号や、リンクの ? # 以降は送らない
  function clicked(e) {
    if (!current || !started) return;
    const hit = s => e.target.closest(s);
    const text = el => el.textContent.trim().replace(/\s+/g, ' ').slice(0, 80);
    if (hit('.card')) {
      const name = document.querySelector('#dlg.on #dn');
      if (name) gtag('event', 'card_open', { link_text: text(name) });
      return;
    }
    if (hit('[data-copyurl]')) return gtag('event', 'share_copy');
    const a = hit('a[href]');
    if (!a) return;
    if (a.protocol === 'tel:') return gtag('event', 'tel_click');
    if (!/^https?:$/.test(a.protocol) || a.hostname === HOST) return;
    if (a.hostname === 'social-plugins.line.me') return gtag('event', 'share_line');
    const link = { link_url: a.origin + a.pathname, link_domain: a.hostname };
    if (a.matches('.spc')) return gtag('event', 'sponsor_click', { ...link, link_text: text(a.querySelector('b')) });
    if (hit('#adgrid')) return gtag('event', 'ad_apply_click', link);
    if (a.hostname === 'lin.ee') return gtag('event', 'line_click', link);
    if (hit('#paper-view')) return gtag('event', 'paper_open', { ...link, link_text: a.matches('.cv,.ppbtn') ? '最新号' : text(a) });
    gtag('event', 'outbound_click', link);
  }

  view(true);
  addEventListener('hashchange', () => view(false));
  addEventListener('click', clicked);

  // 計測していることの案内を、ページの下に出す
  const note = '<a href="privacy.html">アクセス解析について</a>';
  document.querySelector('.flinks')?.insertAdjacentHTML('beforeend', note);
  const small = document.querySelector('.credit');
  if (small) small.insertAdjacentHTML('beforeend', '　' + note);
  else document.body.insertAdjacentHTML('beforeend', `<p style="text-align:center;font-size:13px;margin:24px 0;padding:0 16px">${note}</p>`);
})();
