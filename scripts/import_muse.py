#!/usr/bin/env python3
"""Museの回答（--- 区切りの「項目: 値」形式）を data.json と orgs.json に取り込む。

使い方:
  python3 scripts/import_muse.py muse.txt            # 取り込み内容を表示するだけ
  python3 scripts/import_muse.py muse.txt --write    # data.json / orgs.json を更新

重複（同じ投稿URL、または同じ種別・名前・団体・日付）は取り込まない。
終わったイベント（日付が今日より前）も取り込まない。
"""
import datetime
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOWNS = ['高知市', '南国市', '香南市', '香美市', '土佐市', '須崎市', '四万十市', '宿毛市', '土佐清水市', '室戸市',
         '安芸市', 'いの町', '佐川町', '越知町', '日高村', '中土佐町', '四万十町', '黒潮町', '大月町', '三原村',
         '梼原町', '津野町', '本山町', '大豊町', '土佐町', '大川村', '仁淀川町', '芸西村', '安田町', '田野町',
         '奈半利町', '北川村', '馬路村', '東洋町']
KIND = [('里親', 'adopt'), ('迷子', 'lost'), ('イベント', 'events'), ('譲渡会', 'events')]


def parse(text):
    out = []
    for blk in re.split(r'^\s*-{3,}\s*$', text, flags=re.M):
        o = {}
        for line in blk.splitlines():
            m = re.match(r'^\s*[・\-*]?\s*([^:：]{1,8})\s*[:：]\s*(.*)$', line)
            if m:
                o[m.group(1).strip()] = m.group(2).strip()
        if not o.get('種別') and not o.get('名前'):
            continue
        t = next((v for k, v in KIND if k in o.get('種別', '')), 'adopt')
        body = o.get('内容', '')
        hay = ' '.join([o.get('地域', ''), o.get('場所', ''), body])
        area = next((w for w in TOWNS if w in hay), o.get('地域', ''))
        sp = o.get('種類', '')
        sp = '犬' if '犬' in sp else '猫' if '猫' in sp else ''
        dm = re.search(r'\d{4}-\d{2}-\d{2}', o.get('日付', ''))
        date = dm.group(0) if dm else ''
        if t == 'lost':
            st = '保護しています' if '保護' in (o.get('種別', '') + body) else '探しています'
        elif t == 'events':
            st = ''
        else:
            st = '保護中'
        if re.search(r'決定|決まりました|卒業', body):
            st = '譲渡決定'
        sex = o.get('性別', '').replace('男の子', 'オス').replace('女の子', 'メス')
        out.append({'t': t, 'st': st, 'name': o.get('名前', '') or ('譲渡会' if t == 'events' else ''),
                    'sex': sex, 'age': o.get('年齢', ''), 'sp': sp, 'area': area, 'place': o.get('場所', ''),
                    'date': date, 'org': o.get('団体', ''), 'txt': body, 'url': o.get('投稿URL', ''), 'img': '',
                    'added': datetime.date.today().isoformat()})
    return out


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return
    write = '--write' in sys.argv
    data = json.loads((ROOT / 'data.json').read_text(encoding='utf8'))
    orgs = json.loads((ROOT / 'orgs.json').read_text(encoding='utf8'))
    today = datetime.date.today().isoformat()
    new, skip = [], []
    for r in parse(Path(sys.argv[1]).read_text(encoding='utf8')):
        dup = any((r['url'] and x.get('url') == r['url']) or
                  (x['t'] == r['t'] and x.get('name') == r['name'] and x.get('org', '') == r['org'] and x.get('date', '') == r['date'])
                  for x in data + new)
        if dup or (r['t'] == 'events' and r['date'] and r['date'] < today):
            skip.append(r)
        else:
            new.append(r)
    names = {o['name'] for o in orgs}
    new_orgs = []
    for r in new:
        if r['org'] and r['org'] not in names:
            names.add(r['org'])
            new_orgs.append({'id': f"g{len(orgs) + len(new_orgs) + 1}", 'name': r['org'], 'intro': '', 'links': []})
    for r in new:
        print('追加', r['t'], r['name'], r['org'], r['area'], r['date'])
    for r in skip:
        print('スキップ（重複か終了済み）', r['t'], r['name'], r['org'])
    for o in new_orgs:
        print('新しい団体', o['name'])
    if write:
        (ROOT / 'data.json').write_text(json.dumps(data + new, ensure_ascii=False), encoding='utf8')
        (ROOT / 'orgs.json').write_text(json.dumps(orgs + new_orgs, ensure_ascii=False, indent=1), encoding='utf8')
        print('書き込みました')


if __name__ == '__main__':
    main()
