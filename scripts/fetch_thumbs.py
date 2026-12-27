#!/usr/bin/env python3
"""掲載中のInstagram投稿のサムネイル画像を thumbs/<投稿コード>.jpg に保存する。

対象：data.json と、公開スプレッドシート（掲載）にある「投稿URL」。
すでに保存済みのものは取り直さない。画像は団体さんの公開投稿の埋め込み表示から取る。
"""
import csv
import html
import io
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'thumbs'
SHEET = ('https://docs.google.com/spreadsheets/d/e/2PACX-1vShd6TtRh4Sxqxl-gr_LeXnzXpwwgz7ZROLRVVIdAzXyE6wsQZzgTtVi-'
         'yAMWozlZGbnUTrS_q8gq3B/pub?single=true&output=csv&gid=0')
CODE = re.compile(r'instagram\.com/(?:[\w.]+/)?(?:p|reel)/([\w-]+)')
UA = {'User-Agent': 'Mozilla/5.0 (compatible; nyanwan-portal thumbnail fetcher)'}


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return r.read()


def codes():
    found = set()
    try:
        for r in json.loads((ROOT / 'data.json').read_text(encoding='utf8')):
            m = CODE.search(r.get('url', ''))
            if m:
                found.add(m.group(1))
    except Exception as e:
        print('data.json:', e)
    try:
        text = get(SHEET).decode('utf8')
        for row in csv.reader(io.StringIO(text)):
            for cell in row:
                found.update(CODE.findall(cell))
    except Exception as e:
        print('sheet:', e)
    return found


def attr(tag, name):
    m = re.search(rf'\b{name}="([^"]+)"', tag)
    return html.unescape(m.group(1)) if m else None


def embed_image(page):
    """埋め込みページから投稿の画像URLを探す。なければ None。"""
    for tag in re.findall(r'<img\b[^>]*>', page):
        if 'EmbeddedMediaImage' in tag:
            return attr(tag, 'src')
    return None


def og_image(page):
    """投稿ページの og:image（リールは表紙画像）を探す。なければ None。"""
    for tag in re.findall(r'<meta\b[^>]*>', page):
        if attr(tag, 'property') == 'og:image':
            src = attr(tag, 'content') or ''
            # 投稿が見られないときはInstagramのロゴ（static.…）になるので、投稿の画像だけを使う
            if re.match(r'https://scontent[\w.-]*\.cdninstagram\.com/', src):
                return src
    return None


def find_image(code):
    """まず埋め込みページを見る。リールなど画像が入っていないものは、投稿ページの og:image を使う。"""
    for path, pick in ((f'p/{code}/embed/', embed_image), (f'reel/{code}/', og_image)):
        try:
            src = pick(get(f'https://www.instagram.com/{path}').decode('utf8', 'replace'))
        except Exception as e:
            print('取得できない', path, e)
            continue
        if src:
            return src
        time.sleep(1)
    return None


def main():
    OUT.mkdir(exist_ok=True)
    new = 0
    for code in sorted(codes()):
        dest = OUT / f'{code}.jpg'
        if dest.exists():
            continue
        try:
            src = find_image(code)
            if not src:
                print('画像なし', code)
                continue
            data = get(src)
            if len(data) < 2000:
                print('画像が小さすぎる', code)
                continue
            if data[:2] != b'\xff\xd8':
                # WebP など JPEG 以外で返ってくることがある。Pillow で JPEG に変換する
                try:
                    from PIL import Image
                    Image.open(io.BytesIO(data)).verify()
                except Exception as e:
                    print('画像として読めない', code, data[:12], e)
                    continue
            try:
                from PIL import Image
                im = Image.open(io.BytesIO(data)).convert('RGB')
                im.thumbnail((480, 480))
                buf = io.BytesIO()
                im.save(buf, 'JPEG', quality=80)
                data = buf.getvalue()
            except ImportError:
                pass
            dest.write_bytes(data)
            new += 1
            print('保存', code, len(data))
            time.sleep(2)
        except Exception as e:
            print('失敗', code, e)
    print('新規', new)
    return 0


if __name__ == '__main__':
    sys.exit(main())
