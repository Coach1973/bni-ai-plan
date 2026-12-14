#!/usr/bin/env python3
"""
大樹教練 Mac mini 專用：YouTube 500+ 支 BNI 見證影片「僅抓標題＋字幕」批次索引建立器。
原則：
  1. 不下載龐大影音檔（--skip-download），只抓片名、上傳日、字幕（繁中/自動字幕）。
  2. 輸出原始逐字稿到本機 data/youtube_raw/（不公開上傳原片網址）。
  3. 產出供對外網頁使用的安全摘要索引骨架 data/witness_index_skeleton.json（完全不含 YouTube URL）。

安裝需求（Mac 端執行一次）：
  brew install yt-dlp

用法：
  python3 scripts/build_youtube_witness_index.py "<YouTube播放清單網址>"
  # 若清單內含私人影片且本機 Chrome 已登入，可加：
  python3 scripts/build_youtube_witness_index.py "<YouTube播放清單網址>" --cookies chrome
"""
import argparse, json, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "youtube_raw"
SUB_DIR = RAW_DIR / "subs"


def clean_vtt(vtt_text: str) -> str:
    lines = []
    seen = set()
    for raw in vtt_text.splitlines():
        s = raw.strip()
        if not s or s.startswith(("WEBVTT", "Kind:", "Language:")) or "-->" in s:
            continue
        s = re.sub(r"<[^>]+>", "", s).strip()
        if s and s not in seen:
            seen.add(s)
            lines.append(s)
    return " ".join(lines)


def main():
    ap = argparse.ArgumentParser(description="批次抓取 YouTube 見證清單字幕並產出不含原片連結的摘要索引骨架")
    ap.add_argument("playlist_url", help="YouTube 播放清單網址（支援公開與非公開 Unlisted 清單）")
    ap.add_argument("--cookies", default="", help="選填：從本機瀏覽器讀取登入狀態，例如 chrome")
    ap.add_argument("--limit", type=int, default=0, help="測試用：只處理前 N 支影片（0 代表全部）")
    args = ap.parse_args()

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    SUB_DIR.mkdir(parents=True, exist_ok=True)

    base = ["yt-dlp", "--ignore-errors", "--no-warnings"]
    if args.cookies:
        base += ["--cookies-from-browser", args.cookies]

    print("1) 讀取播放清單影片清單...")
    cmd_list = base + ["--flat-playlist", "--dump-single-json", args.playlist_url]
    res = subprocess.run(cmd_list, capture_output=True, text=True)
    if res.returncode != 0:
        sys.exit(f"❌ 讀取播放清單失敗：\n{res.stderr}")

    pl = json.loads(res.stdout)
    entries = pl.get("entries") or []
    if args.limit > 0:
        entries = entries[:args.limit]
    print(f"✅ 清單共 {len(entries)} 支影片，開始批次抓取字幕（不下載影片檔）...")

    skeleton = []
    for idx, e in enumerate(entries, 1):
        vid = e.get("id")
        title = e.get("title") or ""
        if not vid:
            continue
        url = f"https://www.youtube.com/watch?v={vid}"
        sub_out = str(SUB_DIR / f"{vid}.%(ext)s")
        cmd_sub = base + [
            "--skip-download",
            "--write-sub", "--write-auto-sub",
            "--sub-langs", "zh-Hant,zh-TW,zh-Hans,zh",
            "--sub-format", "vtt",
            "--write-info-json",
            "-o", sub_out,
            url,
        ]
        subprocess.run(cmd_sub, capture_output=True, text=True)

        # 讀取中文字幕
        vtts = sorted(SUB_DIR.glob(f"{vid}*.vtt"))
        transcript = clean_vtt(vtts[0].read_text(encoding="utf-8", errors="ignore")) if vtts else ""
        info_file = SUB_DIR / f"{vid}.info.json"
        upload_date = ""
        if info_file.exists():
            try:
                meta = json.loads(info_file.read_text(encoding="utf-8"))
                d = meta.get("upload_date") or ""
                if len(d) == 8:
                    upload_date = f"{d[:4]}-{d[4:6]}-{d[6:]}"
            except Exception:
                pass

        # 本機完整紀錄（含内部編號，供教練回查原片，不對外公開）
        raw_rec = {
            "ref_code": f"BNI-W-{idx:04d}",
            "video_id": vid,
            "date": upload_date,
            "title": title,
            "has_transcript": bool(transcript),
            "transcript_chars": len(transcript),
            "transcript": transcript[:12000],
        }
        with open(RAW_DIR / "raw_witnesses.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(raw_rec, ensure_ascii=False) + "\n")

        # 對外安全索引骨架（嚴格不含 video_id 與 YouTube 網址！）
        skeleton.append({
            "ref_code": raw_rec["ref_code"],
            "date": upload_date,
            "event": "全台灣 BNI 見證分享會",
            "title_hint": title,
            "industry": "待 AI 依逐字稿自動標註",
            "chapter": "待 AI 標註",
            "member": "待 AI 標註",
            "insight_summary": transcript[:180] + ("…" if len(transcript) > 180 else "") if transcript else "（此片無自動字幕，建議轉語音辨識）",
            "result_highlight": "待 AI 提煉具體成果",
        })
        if idx % 20 == 0 or idx == len(entries):
            print(f"  進度：{idx}/{len(entries)}")

    out_pub = ROOT / "data" / "witness_index_skeleton.json"
    out_pub.write_text(json.dumps(skeleton, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"🎉 完成！本機原始檔：{RAW_DIR / 'raw_witnesses.jsonl'}")
    print(f"🎉 安全摘要骨架（無原片連結）：{out_pub}")
    print("👉 下一步：交給 AI 批次將 raw_witnesses.jsonl 蒸餾成正式 witness_index.json 即可上線搜尋！")


if __name__ == "__main__":
    main()
