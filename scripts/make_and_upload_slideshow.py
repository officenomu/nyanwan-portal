#!/usr/bin/env python3
"""
にゃんわん通信ポータル (nyanwan-portal) の里親募集データから
スライドショー動画 (MP4) を自動生成し、YouTube Data API v3 でアップロードするスクリプト。

掲載データは snapshot.json（ポータルに今出ている掲載の控え。scripts/make_share_pages.py が
20分ごとに作る）を使う。data.json だけだと、Googleの表から入った子が抜けてしまう。
"""

import io
import json
import os
import random
import re
import subprocess
import tempfile
import urllib.request
from datetime import date, datetime, timezone, timedelta
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = Path(__file__).resolve().parent.parent
SNAPSHOT_JSON = REPO_ROOT / "snapshot.json"
BGM_DIR = REPO_ROOT / "scripts" / "bgm"  # ここに置いた曲を、ファイル名の順に週替わりで使う
BGM_START = date(2026, 12, 27)  # この日曜の週を1曲目として数える
BGM_LUFS = -14  # 曲ごとの音量差をなくすための、そろえる音量
OUT_MP4 = REPO_ROOT / "nyanwan_adopt_slideshow.mp4"

W, H = 1280, 720
BG_COLOR = (250, 245, 236)
CARD_COLOR = (255, 255, 255)
ACCENT = (224, 122, 68)
ACCENT_SOFT = (253, 238, 226)
TEXT_MAIN = (45, 38, 34)
TEXT_SUB = (110, 98, 90)
BORDER = (232, 221, 208)

FONT_SANS_CANDIDATES = [
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
]
FONT_SERIF_CANDIDATES = [
    "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc",
    "/usr/share/fonts/noto-cjk/NotoSerifCJK-Bold.ttc",
]


def load_font(candidates, size):
    for p in candidates:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size, index=2)  # JP
            except Exception:
                return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def draw_rounded_rect(draw, xy, radius, fill=None, outline=None, width=1):
    draw.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=width)


def wrap_text(draw, text, fnt, max_width, max_lines=3):
    clean = text.replace("\r", "").replace("\n", " ")
    lines, cur = [], ""
    for ch in clean:
        if draw.textlength(cur + ch, font=fnt) <= max_width:
            cur += ch
        else:
            if cur:
                lines.append(cur)
            cur = ch
            if len(lines) >= max_lines:
                break
    if cur and len(lines) < max_lines:
        lines.append(cur)
    if len(lines) == max_lines and len("".join(lines)) < len(clean):
        lines[-1] = lines[-1][:-1] + "…"
    return lines


def make_title_slide(count, date_str):
    img = Image.new("RGB", (W, H), BG_COLOR)
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, W, 14], fill=ACCENT)
    draw.rectangle([0, H - 14, W, H], fill=ACCENT)
    draw_rounded_rect(draw, [140, 120, W - 140, H - 120], 32, fill=CARD_COLOR, outline=BORDER, width=3)

    f_badge = load_font(FONT_SANS_CANDIDATES, 26)
    badge_txt = "高知の保護犬・保護猫 ポータル"
    bw = draw.textlength(badge_txt, font=f_badge) + 56
    bx = (W - bw) / 2
    draw_rounded_rect(draw, [bx, 180, bx + bw, 232], 26, fill=ACCENT_SOFT)
    draw.text((W / 2, 206), badge_txt, font=f_badge, fill=ACCENT, anchor="mm")

    f_title = load_font(FONT_SERIF_CANDIDATES, 68)
    draw.text((W / 2, 320), "里親募集中の子たち", font=f_title, fill=TEXT_MAIN, anchor="mm")

    f_sub = load_font(FONT_SANS_CANDIDATES, 34)
    draw.text((W / 2, 415), f"現在 {count} 頭がずっとのお家を探しています", font=f_sub, fill=TEXT_SUB, anchor="mm")

    f_foot = load_font(FONT_SANS_CANDIDATES, 24)
    draw.text((W / 2, 510), f"にゃんわん通信ポータル（{date_str} 時点）", font=f_foot, fill=TEXT_SUB, anchor="mm")
    draw.text((W / 2, 550), "officenomu.github.io/nyanwan-portal/#adopt", font=f_foot, fill=ACCENT, anchor="mm")
    return img


def make_ending_slide():
    img = Image.new("RGB", (W, H), BG_COLOR)
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, W, 14], fill=ACCENT)
    draw.rectangle([0, H - 14, W, H], fill=ACCENT)
    draw_rounded_rect(draw, [140, 140, W - 140, H - 140], 32, fill=CARD_COLOR, outline=BORDER, width=3)

    f_title = load_font(FONT_SERIF_CANDIDATES, 52)
    draw.text((W / 2, 275), "詳細はポータルサイトから", font=f_title, fill=TEXT_MAIN, anchor="mm")

    f_sub = load_font(FONT_SANS_CANDIDATES, 30)
    draw.text((W / 2, 365), "気になる子がいましたら、各団体へお問い合わせください", font=f_sub, fill=TEXT_SUB, anchor="mm")

    f_url = load_font(FONT_SANS_CANDIDATES, 32)
    draw_rounded_rect(draw, [260, 435, W - 260, 505], 18, fill=ACCENT_SOFT)
    draw.text((W / 2, 470), "officenomu.github.io/nyanwan-portal/#adopt", font=f_url, fill=ACCENT, anchor="mm")
    return img


def make_animal_slide(r, photo_im, idx, total):
    img = Image.new("RGB", (W, H), BG_COLOR)
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, W, 10], fill=ACCENT)
    draw_rounded_rect(draw, [64, 54, W - 64, H - 54], 28, fill=CARD_COLOR, outline=BORDER, width=2)

    px, py, psize = 112, 120, 480
    pw, ph = photo_im.size
    side = min(pw, ph)
    left, top = (pw - side) // 2, (ph - side) // 2
    cropped = photo_im.crop((left, top, left + side, top + side)).resize((psize, psize), Image.Resampling.LANCZOS)

    mask = Image.new("L", (psize, psize), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, psize, psize], radius=24, fill=255)
    img.paste(cropped, (px, py), mask)

    rx = 640
    max_w = W - 108 - rx

    st = r.get("st") or "里親募集中"
    f_pill = load_font(FONT_SANS_CANDIDATES, 22)
    pw_txt = draw.textlength(st, font=f_pill) + 36
    draw_rounded_rect(draw, [rx, 118, rx + pw_txt, 158], 20, fill=ACCENT)
    draw.text((rx + pw_txt / 2, 138), st, font=f_pill, fill=(255, 255, 255), anchor="mm")

    f_cnt = load_font(FONT_SANS_CANDIDATES, 22)
    draw.text((W - 108, 138), f"{idx} / {total}", font=f_cnt, fill=TEXT_SUB, anchor="rm")

    name = r.get("name") or "（名前なし）"
    f_name = load_font(FONT_SERIF_CANDIDATES, 54 if len(name) <= 10 else 42)
    draw.text((rx, 190), name, font=f_name, fill=TEXT_MAIN)

    meta_parts = [x for x in [r.get("sp"), r.get("sex"), r.get("age"), r.get("area")] if x]
    f_meta = load_font(FONT_SANS_CANDIDATES, 28)
    y_cursor = 278
    if meta_parts:
        for line in wrap_text(draw, " ・ ".join(meta_parts), f_meta, max_w, max_lines=2):
            draw.text((rx, y_cursor), line, font=f_meta, fill=ACCENT)
            y_cursor += 40
    y_cursor += 14

    draw.line([rx, y_cursor, W - 108, y_cursor], fill=BORDER, width=2)
    y_cursor += 24

    txt = (r.get("txt") or "").strip()
    if txt:
        f_txt = load_font(FONT_SANS_CANDIDATES, 24)
        for line in wrap_text(draw, txt, f_txt, max_w, max_lines=4):
            draw.text((rx, y_cursor), line, font=f_txt, fill=TEXT_MAIN)
            y_cursor += 36

    org = r.get("org") or ""
    if org:
        draw.text((rx, H - 152), "団体・掲載元", font=load_font(FONT_SANS_CANDIDATES, 20), fill=TEXT_SUB)
        draw.text((rx, H - 122), org, font=load_font(FONT_SANS_CANDIDATES, 24), fill=TEXT_MAIN)

    return img


def photo_sources(r):
    """掲載写真の候補を、ポータル（index.html の picsOf）と同じ優先順で返す。"""
    if r.get("pics"):
        return r["pics"]
    out = []
    code = re.search(r"instagram\.com/(?:[\w.]+/)?(?:p|reel)/([\w-]+)", r.get("url") or "")
    if r.get("img"):
        out.append(f"img/{r['img']}.jpg")
    elif code:
        out.append(f"thumbs/{code.group(1)}.jpg")
    return out + [f"img/{x}.jpg" for x in r.get("imgs") or []]


def load_photo(r):
    """最初に読み込めた写真を返す。1枚もなければ None。"""
    for src in photo_sources(r):
        try:
            if re.fullmatch(r"(img|thumbs)/[\w-]+\.jpg", src):
                return Image.open(REPO_ROOT / src).convert("RGB")
            if re.fullmatch(r"https://lh3\.googleusercontent\.com/d/[\w-]+(=w\d+)?", src):
                url = re.sub(r"=w\d+$", "", src) + "=w1200"
                with urllib.request.urlopen(url, timeout=30) as res:
                    return Image.open(io.BytesIO(res.read())).convert("RGB")
        except Exception as e:
            print(f"写真を読み込めません: {r.get('name')} {src} ({e})")
    return None


def pick_bgm(day):
    """その週の曲を返す。曲がなければ None。"""
    songs = sorted(p for p in BGM_DIR.glob("*") if p.suffix.lower() in (".mp3", ".m4a", ".wav"))
    if not songs:
        return None
    return songs[(day - BGM_START).days // 7 % len(songs)]


def prepare_bgm(src, dest):
    """前後の無音を切り、音量をそろえた WAV を作る（繰り返しのつなぎ目で音が途切れないように）。"""
    log = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", str(src), "-vn", "-af", "ebur128", "-f", "null", "-"],
        check=True, capture_output=True, text=True,
    ).stderr
    loudness = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", log)[-1])
    trim = "silenceremove=start_periods=1:start_threshold=-50dB"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(src), "-vn", "-af",
         f"{trim},areverse,{trim},areverse,volume={BGM_LUFS - loudness:.2f}dB,alimiter=limit=0.95:level=false",
         "-ar", "44100", "-ac", "2", str(dest)],
        check=True,
    )


def build_video(date_str, bgm=None):
    data = json.loads(SNAPSHOT_JSON.read_text(encoding="utf-8"))["base"]
    is_done = lambda r: bool(re.search(r"決定|決まり|卒業", r.get("st") or ""))
    active = [r for r in data if r.get("t") == "adopt" and not r.get("hide") and not is_done(r)]

    items = []
    for r in active:
        im = load_photo(r)
        if im:
            items.append((r, im))
        else:
            print(f"写真がないため動画に入れません: {r.get('org')} {r.get('name')}")

    if not items:
        raise RuntimeError("里親募集中の画像が見つかりませんでした。")

    # 後ろの子も見てもらえるように、投稿ごとに順番を変える
    random.shuffle(items)

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        slides = []

        p0 = tmp_dir / "slide_000.png"
        make_title_slide(len(items), date_str).save(p0)
        slides.append((p0, 3.0))

        for i, (r, im) in enumerate(items, 1):
            p = tmp_dir / f"slide_{i:03d}.png"
            make_animal_slide(r, im, i, len(items)).save(p)
            slides.append((p, 2.5))

        p_end = tmp_dir / f"slide_{len(items)+1:03d}.png"
        make_ending_slide().save(p_end)
        slides.append((p_end, 3.5))

        concat_txt = tmp_dir / "concat.txt"
        with concat_txt.open("w", encoding="utf-8") as f:
            for p, dur in slides:
                f.write(f"file '{p}'\n")
                f.write(f"duration {dur}\n")
            f.write(f"file '{slides[-1][0]}'\n")

        cmd = ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt)]
        if bgm:
            bgm_wav = tmp_dir / "bgm.wav"
            prepare_bgm(bgm, bgm_wav)
            fade_at = sum(dur for _, dur in slides) - 3
            cmd += ["-stream_loop", "-1", "-i", str(bgm_wav), "-shortest",
                    "-af", f"afade=t=out:st={fade_at}:d=3", "-c:a", "aac", "-b:a", "128k"]
        cmd += [
            "-vf", "fps=24,format=yuv420p",
            "-c:v", "libx264", "-preset", "fast", "-crf", "23",
            "-movflags", "+faststart",
            str(OUT_MP4),
        ]
        subprocess.run(cmd, check=True)
    return len(items)


def upload_to_youtube(count, date_str):
    client_id = os.environ.get("YOUTUBE_CLIENT_ID")
    client_secret = os.environ.get("YOUTUBE_CLIENT_SECRET")
    refresh_token = os.environ.get("YOUTUBE_REFRESH_TOKEN")
    if not (client_id and client_secret and refresh_token):
        print("YouTube認証情報が未設定のため、動画生成のみ完了して終了します。")
        return

    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    creds = Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=client_id,
        client_secret=client_secret,
        scopes=["https://www.googleapis.com/auth/youtube.upload"],
    )
    youtube = build("youtube", "v3", credentials=creds)

    privacy = os.environ.get("YOUTUBE_PRIVACY_STATUS", "private")
    body = {
        "snippet": {
            "title": f"【高知・里親募集】保護犬・保護猫紹介（{date_str}時点・全{count}頭）",
            "description": (
                f"高知県内でずっとのお家を探している保護犬・保護猫たち（{date_str}時点・{count}頭）のご紹介です。\n\n"
                "▼ 詳細・お問い合わせはこちら（にゃんわん通信ポータル）\n"
                "https://officenomu.github.io/nyanwan-portal/#adopt\n\n"
                "#高知 #里親募集 #保護猫 #保護犬 #にゃんわん通信"
            ),
            "tags": ["高知", "里親募集", "保護猫", "保護犬", "にゃんわん通信"],
            "categoryId": "15",  # Pets & Animals
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": False,
        },
    }
    media = MediaFileUpload(str(OUT_MP4), mimetype="video/mp4", resumable=True)
    req = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    res = req.execute()
    print(f"アップロード完了: https://youtu.be/{res['id']} (公開設定: {privacy})")


def main():
    jst = timezone(timedelta(hours=9))
    now = datetime.now(jst)
    date_str = now.strftime("%Y年%m月%d日")
    bgm = pick_bgm(now.date())
    print(f"BGM: {bgm.name if bgm else 'なし'}")
    count = build_video(date_str, bgm)
    print(f"動画生成完了: {OUT_MP4} ({count}頭)")
    upload_to_youtube(count, date_str)


if __name__ == "__main__":
    main()
