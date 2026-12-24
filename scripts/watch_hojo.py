"""避妊去勢補助の公式ページを見に行き、文章が変わったかを調べる。

- 見に行く先: hojo/data.json の towns[].urls / prefUrls / listPdf
- 文章の控え: hojo/pages/<名前>.txt（変化は git の差分で確認できる）
- 結果:       hojo/status.json
    pages[URL].hash      今の文章の指紋
    pages[URL].reviewed  内容を確認し終えたときの指紋（review_hojo.py が書く）
    hash と reviewed が違うページは「公式ページに更新あり・確認中」と補助ページに出る
"""
import datetime, hashlib, io, json, pathlib, re, time, unicodedata
import requests
from bs4 import BeautifulSoup
from pypdf import PdfReader

ROOT = pathlib.Path(__file__).resolve().parent.parent / "hojo"
PAGES = ROOT / "pages"
UA = "Mozilla/5.0 (compatible; subsidy-page-check/1.0)"
# 本文と関係なく毎回変わりやすい行
NOISE = re.compile(r"アクセス(数|カウンタ|ランキング)|閲覧数|^\d{5,}$|現在の時刻|広報.{0,8}月号|Copyright|©", re.I)
# ここから後ろはお知らせ一覧やサイトの案内なので、連絡先の数行だけ残して切る
END = re.compile(r"(このページ|この記事|このページに記載).*(お問い?合わ?せ|問い合わせ)|^お問い?合わ?せ先?$")
# 連絡先のあとに来る、ほかのお知らせ一覧の見出し
LIST = re.compile(r"^申請・証明書$|他の.*記事$|過去広報紙")

# 補助の専用ページがなく、暮らしの情報の目次を見ているところ。動物に関わる行だけを比べる
INDEX_PAGES = {"https://www.town.yusuhara.lg.jp/life/kurashi.php"}
PET = re.compile(r"犬|猫|ねこ|ネコ|ペット|動物|不妊|避妊|去勢")


def slug(url):
    host = re.sub(r"^https?://(www\.)?", "", url).split("/")[0]
    return host + "-" + hashlib.sha1(url.encode()).hexdigest()[:8]


def to_text(res):
    if res.content[:5] == b"%PDF-":
        text = "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(res.content)).pages)
    else:
        soup = BeautifulSoup(res.content, "html.parser")
        for t in soup(["script", "style", "noscript", "header", "footer", "nav", "iframe", "form"]):
            t.decompose()
        body = soup.find("main") or soup.find(id=re.compile(r"^(main|contents?|main_?contents?)$", re.I)) or soup.body or soup
        if len(body.get_text(strip=True)) < 100:
            body = soup.body or soup
        text = body.get_text("\n")
    text = unicodedata.normalize("NFKC", text)
    lines = [re.sub(r"\s+", " ", x).strip() for x in text.splitlines()]
    lines = [x for x in lines if x and not NOISE.search(x)]
    size = 0
    for i, x in enumerate(lines):
        if size > 300 and (END.search(x) or LIST.search(x)):
            tail = lines[i : i + 8]
            stop = next((n for n, y in enumerate(tail) if LIST.search(y)), len(tail))
            lines = lines[:i] + tail[:stop]
            break
        size += len(x)
    return "\n".join(lines) + "\n"


def get(url):
    err = ""
    for i in range(3):
        try:
            r = requests.get(url, headers={"User-Agent": UA, "Accept-Language": "ja"}, timeout=40)
            if r.status_code == 200:
                return r, ""
            err = f"HTTP {r.status_code}"
            if r.status_code in (404, 410):
                break
        except requests.RequestException as e:
            err = type(e).__name__
        time.sleep(5 * (i + 1))
    return None, err


def main():
    data = json.loads((ROOT / "data.json").read_text())
    path = ROOT / "status.json"
    old = json.loads(path.read_text())["pages"] if path.exists() else {}
    today = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)).date().isoformat()
    urls = list(dict.fromkeys([u for t in data["towns"] for u in t["urls"]] + data["prefUrls"] + [data["listPdf"]]))
    PAGES.mkdir(exist_ok=True)
    pages = {}
    for url in urls:
        s = dict(old.get(url) or {"file": slug(url) + ".txt"})
        res, err = get(url)
        text = ""
        if res is not None:
            try:
                text = to_text(res)
                if len(text) < 60:
                    err = "本文を読み取れない"
                elif url in INDEX_PAGES:
                    text = "\n".join(x for x in text.splitlines() if PET.search(x)) + "\n"
            except Exception as e:  # 壊れたPDFなど
                err = type(e).__name__
        if err:
            s["error"], s["fails"] = err, s.get("fails", 0) + 1
            print("NG", err, url)
        else:
            s.pop("error", None)
            s["fails"], s["ok"] = 0, today
            h = hashlib.sha256(text.encode()).hexdigest()[:16]
            if h != s.get("hash"):
                s["hash"], s["changed"] = h, today
                (PAGES / s["file"]).write_text(text)
                print("変化", url)
        pages[url] = s
        time.sleep(1)
    path.write_text(json.dumps({"checked": today, "pages": pages}, ensure_ascii=False, indent=1) + "\n")
    ok = sum(1 for s in pages.values() if not s.get("error"))
    print(f"{len(pages)}ページ中 {ok}ページを確認")
    if ok < len(pages) / 2:
        raise SystemExit("半分以上のページを読めませんでした")


if __name__ == "__main__":
    main()
