"""避妊去勢補助のデータを点検し、確認し終えた公式ページに「確認済み」の印を付ける。

  python scripts/review_hojo.py                点検と、未確認ページの一覧だけ
  python scripts/review_hojo.py --done URL...  そのページを確認済みにする（all で全部）
"""
import json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent / "hojo"
KEYS = {"area", "name", "has", "dog", "cat", "stray", "group", "adopt", "method", "notes", "contact", "src", "urls"}

data = json.loads((ROOT / "data.json").read_text())
status = json.loads((ROOT / "status.json").read_text())
bad = []
if len({t["name"] for t in data["towns"]}) != 34:
    bad.append("市町村が34ではありません")
for t in data["towns"]:
    if set(t) != KEYS:
        bad.append(f"{t.get('name')}: 項目が違います {set(t) ^ KEYS}")
        continue
    if not all(isinstance(t[k], str) and t[k].strip() for k in KEYS - {"urls"}):
        bad.append(f"{t['name']}: 空の項目があります")
    if not re.search(r"0\d{2,3}-\d{2,3}-\d{4}", t["contact"]):
        bad.append(f"{t['name']}: 電話番号がありません")
    if not t["urls"] or not all(u.startswith("https://") for u in t["urls"]):
        bad.append(f"{t['name']}: URLがありません")
    for k in ("dog", "cat", "stray", "group"):
        for n in re.findall(r"([\d,]+)円", t[k]):
            if not 1000 <= int(n.replace(",", "")) <= 300000:
                bad.append(f"{t['name']} {k}: 金額 {n}円 が範囲外です")
if bad:
    sys.exit("\n".join(bad))

args = sys.argv[1:]
if args[:1] == ["--done"]:
    for u in list(status["pages"]) if args[1:] == ["all"] else args[1:]:
        status["pages"][u]["reviewed"] = status["pages"][u].get("hash")
    (ROOT / "status.json").write_text(json.dumps(status, ensure_ascii=False, indent=1) + "\n")
owner = {u: t["name"] for t in data["towns"] for u in t["urls"] if u != data["listPdf"]}
print("データの点検: 問題なし / 最終チェック", status["checked"])
for u, p in status["pages"].items():
    if p.get("hash") != p.get("reviewed"):
        print("未確認の変化:", owner.get(u, "高知県"), p.get("changed"), "hojo/pages/" + p["file"], u)
    if p.get("fails", 0) >= 3:
        print("3回以上読めない:", owner.get(u, "高知県"), p["error"], u)
