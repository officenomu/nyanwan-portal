#!/usr/bin/env python3
"""掲載中の子ごとに、シェア用の小さなページ s/<ID>.html を作る。

LINEやFacebookは、リンク先のページに書かれたOGPタグを読んでプレビューを作る。
ポータル本体は1ページなので、子ごとの写真と名前を出すために、
OGPタグだけを書いたページを1匹ずつ用意し、開いた人は本体の詳細ページへ移す。

掲載データは、ポータル本体（index.html#__export）をヘッドレスChromeで開いて取り出す。
本体と同じ読み込み・反映の仕組みをそのまま使うので、表示内容とずれない。
"""
import functools
import html
import http.server
import json
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 's'
BASE = 'https://officenomu.github.io/nyanwan-portal/'
KIND = {'adopt': '里親募集', 'lost': '迷子情報', 'events': 'イベント'}
SAFE_ID = re.compile(r'^[\w-]{1,80}$')
OK_PIC = re.compile(r'^(https://lh3\.googleusercontent\.com/d/[\w-]+(=w\d+)?|img/[\w-]+\.jpg|thumbs/[\w-]+\.jpg)$')


def chrome():
    for name in ('google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser'):
        path = shutil.which(name)
        if path:
            return path
    sys.exit('Chromeが見つかりません')


def export_items():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass
    handler = functools.partial(Quiet, directory=str(ROOT))
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        url = f'http://127.0.0.1:{server.server_port}/index.html#__export'
        dom = subprocess.run(
            [chrome(), '--headless=new', '--no-sandbox', '--disable-gpu', '--virtual-time-budget=30000',
             '--dump-dom', url],
            capture_output=True, text=True, timeout=180).stdout
    finally:
        server.shutdown()
    m = re.search(r'<pre id="__export">(.*?)</pre>', dom, re.S)
    if not m:
        sys.exit('掲載データを取り出せませんでした')
    return json.loads(html.unescape(m.group(1)))


def image_of(item):
    pic = item.get('pic') or ''
    if not OK_PIC.match(pic):
        return BASE + 'ogp.png', True
    if pic.startswith('https://'):
        return re.sub(r'=w\d+$', '', pic) + '=w1200', False
    return BASE + pic, False


def page(item):
    rid = item['id']
    kind = KIND.get(item.get('t'), '掲載')
    name = item.get('name') or '（名前なし）'
    title = f'{name}｜{kind}｜にゃんわん通信ポータル'
    facts = [item.get(k) for k in ('sp', 'sex', 'age', 'area')]
    if item.get('t') == 'events' and item.get('date'):
        facts.insert(0, item['date'])
    facts = '・'.join(f for f in facts if f)
    status = item.get('st') or ''
    desc = '｜'.join(x for x in (status, facts, item.get('org')) if x)
    desc = (desc + '。' if desc else '') + '高知の保護犬・保護猫の情報をまとめた「にゃんわん通信ポータル」に掲載中です。'
    img, generic = image_of(item)
    target = '../#a=' + rid
    e = lambda s: html.escape(s, quote=True)
    size = '\n<meta property="og:image:width" content="1200">\n<meta property="og:image:height" content="630">' if generic else ''
    return f'''<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:type" content="article">
<meta property="og:url" content="{BASE}s/{rid}.html">
<meta property="og:site_name" content="にゃんわん通信ポータル">
<meta property="og:locale" content="ja_JP">
<meta property="og:image" content="{e(img)}">{size}
<meta property="og:image:alt" content="{e(name)}の写真">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{e(title)}">
<meta name="twitter:description" content="{e(desc)}">
<meta name="twitter:image" content="{e(img)}">
<script>location.replace({json.dumps(target)})</script>
</head>
<body style="font-family:sans-serif;padding:24px">
<p><a href="{e(target)}">{e(name)}の詳しい情報を見る</a></p>
</body>
</html>
'''


def main():
    items = [x for x in export_items() if SAFE_ID.match(str(x.get('id', '')))]
    if not items:
        sys.exit('掲載中の子が0件でした。読み込み失敗の可能性があるので何もしません')
    OUT.mkdir(exist_ok=True)
    keep = set()
    for item in items:
        if item['id'] in keep:
            continue
        keep.add(item['id'])
        dest = OUT / f"{item['id']}.html"
        text = page(item)
        if not dest.exists() or dest.read_text(encoding='utf8') != text:
            dest.write_text(text, encoding='utf8')
    for old in OUT.glob('*.html'):
        if old.stem not in keep:
            old.unlink()
    (OUT / 'list.json').write_text(json.dumps(sorted(keep)), encoding='utf8')
    print(f'{len(keep)}件のシェア用ページ')


if __name__ == '__main__':
    main()
