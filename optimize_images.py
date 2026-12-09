#!/usr/bin/env python3
"""
optimize_images.py — 為網站照片產生「縮圖」與「中圖」，讓網頁載入更快。

用法（在網站資料夾，也就是 index.html 與 data.json 所在的資料夾執行）：
    pip install pillow          # 只需第一次
    python optimize_images.py

它會讀取 data.json 裡用到的每一張照片，並在原圖旁邊產生：
    images/thumbs/檔名.webp    寬 640px，用在作品列表（檔案很小）
    images/large/檔名.webp     寬 1400px，用在點開後的大圖預覽
原圖不會被修改或刪除。已經做過、且原圖沒變動的檔案會自動跳過，
所以每次新增商品後直接重跑即可。動態 GIF 只會產生縮圖，大圖保留原檔。

選項：
    --site 資料夾路徑    指定網站資料夾（預設為目前所在資料夾）
    --force              全部重新產生
"""
import argparse
import json
import sys
from pathlib import Path

try:
    from PIL import Image, ImageOps
except ImportError:
    sys.exit("找不到 Pillow，請先執行：pip install pillow")

SIZES = {            # 資料夾名稱: (最大寬度, 品質)
    "thumbs": (640, 80),
    "large": (1400, 85),
}


def collect_paths(data):
    """與網頁相同的規則：有 images 陣列就用它，否則用 media。"""
    paths = []
    for w in data.get("works", []):
        if isinstance(w.get("images"), list) and w["images"]:
            paths.extend(w["images"])
        elif w.get("media"):
            paths.append(w["media"])
    return list(dict.fromkeys(paths))  # 去除重複並保留順序


def make_variant(src: Path, out: Path, max_w: int, quality: int, force: bool) -> str:
    if not force and out.exists() and out.stat().st_mtime >= src.stat().st_mtime:
        return "skip"
    with Image.open(src) as im:
        if getattr(im, "is_animated", False):
            im.seek(0)  # 動態圖只取第一格
        im = ImageOps.exif_transpose(im)  # 修正手機照片的旋轉方向
        if im.mode not in ("RGB", "RGBA"):
            has_alpha = "A" in im.getbands() or "transparency" in im.info
            im = im.convert("RGBA" if has_alpha else "RGB")
        if im.width > max_w:  # 只縮小、不放大
            im = im.resize((max_w, round(im.height * max_w / im.width)), Image.LANCZOS)
        out.parent.mkdir(parents=True, exist_ok=True)
        im.save(out, "WEBP", quality=quality, method=6)
    return "ok"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", default=".", help="網站資料夾（預設：目前資料夾）")
    ap.add_argument("--force", action="store_true", help="全部重新產生")
    args = ap.parse_args()

    site = Path(args.site)
    data_file = site / "data.json"
    if not data_file.exists():
        sys.exit(f"找不到 {data_file}，請在網站資料夾執行，或用 --site 指定路徑。")

    data = json.loads(data_file.read_text(encoding="utf-8"))
    paths = collect_paths(data)

    done = skipped = missing = 0
    before = after = 0
    for rel in paths:
        src = site / rel
        if not src.exists():
            print(f"[找不到] {rel}")
            missing += 1
            continue
        for kind, (max_w, quality) in SIZES.items():
            if kind == "large" and src.suffix.lower() == ".gif":
                continue  # 動態 GIF 保留原檔
            out = src.parent / kind / (src.stem + ".webp")
            result = make_variant(src, out, max_w, quality, args.force)
            if result == "skip":
                skipped += 1
            else:
                done += 1
                if kind == "thumbs":
                    before += src.stat().st_size
                    after += out.stat().st_size
                print(f"[完成] {out.relative_to(site)}")

    print(f"\n處理照片 {len(paths)} 張：新產生 {done} 個、略過 {skipped} 個、找不到原圖 {missing} 張。")
    if before:
        print(f"列表縮圖大小：原圖 {before/1024/1024:.1f} MB → 縮圖 {after/1024/1024:.2f} MB")


if __name__ == "__main__":
    main()
