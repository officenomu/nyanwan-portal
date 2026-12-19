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


def main():
    OUT.mkdir(exist_ok=True)
    new = 0
    for code in sorted(codes()):
        dest = OUT / f'{code}.jpg'
        if dest.exists():
            continue
        try:
            page = get(f'https://www.instagram.com/p/{code}/embed/').decode('utf8', 'replace')
            m = re.search(r'class="EmbeddedMediaImage"[^>]*?src="([^"]+)"', page) or \
                re.search(r'<img[^>]+class="EmbeddedMediaImage"[^>]*>', page)
            src = None
            if m and m.lastindex:
                src = m.group(1)
            if not src:
                m2 = re.search(r'EmbeddedMediaImage"[^>]*src="([^"]+)"', page)
                src = m2.group(1) if m2 else None
            if not src:
                print('画像なし', code)
                continue
            data = get(html.unescape(src))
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
