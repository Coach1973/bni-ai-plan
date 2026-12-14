#!/usr/bin/env python3
"""
大樹教練 Mac mini 專用：YouTube 500+ 支「非公開 BNI 見證影片」全自動掃描＋標題過濾＋字幕索引器。
（教練免手動建立播放清單！自動掃描帳號影片，依固定標題格式過濾出 BNI 見證。）

標題規律（教練 2026-12-14 口述）：
  前面一定是「202幾年幾月幾號」（如 2023/05/12、20240815、2025.03.20、2024年...），
  後面幾乎都有「某某分會」「某某人」「主題」等資訊。

三種零手動輸入來源（Mac 軍師依現場最順的方式擇一）：
  方式 A（首選・免開瀏覽器）：yt-dlp 用本機 Chrome cookies 直接掃教練頻道上傳清單（含非公開）
    python3 scripts/build_youtube_witness_index.py --auto-channel --cookies chrome
  方式 B（備援・Claude-in-Chrome 進 YouTube Studio 匯出清單 JSON）：
    python3 scripts/build_youtube_witness_index.py --from-json /tmp/yt_studio_videos.json --cookies chrome
  方式 C（已有播放清單網址）：
    python3 scripts/build_youtube_witness_index.py --playlist "<URL>" --cookies chrome

安全原則：
  1. 不下載龐大影音檔（--skip-download），只抓標題、上傳日、繁中/自動字幕。
  2. 原始檔（含 video_id）僅存本機 data/youtube_raw/（已被 .gitignore 鎖死不進 git）。
  3. 對外摘要骨架 data/witness_index_skeleton.json 完全不含 YouTube 原片連結。
"""
import argparse, json, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "youtube_raw"
SUB_DIR = RAW_DIR / "subs"

# 預設比對教練的 BNI 見證固定標題格式：含 202x 年份日期，且含「分會／BNI／見證／分享會」其中之一
DATE_RX = re.compile(r"202[0-9][\.\-/\年]?\d{1,2}[\.\-/\月]?\d{1,2}日?")
BNI_RX = re.compile(r"分會|BNI|見證|分享會|全國|真鑽|真誠|真鑫|真愛|真富|真貴|真AI", re.I)


def is_bni_witness_title(title: str, strict: bool = True) -> bool:
    if not title:
        return False
    has_date = bool(DATE_RX.search(title))
    has_bni = bool(BNI_RX.search(title))
    return (has_date and has_bni) if strict else (has_date or has_bni)


def clean_vtt(vtt_text: str) -> str:
    lines, seen = [], set()
    for raw in vtt_text.splitlines():
        s = raw.strip()
        if not s or s.startswith(("WEBVTT", "Kind:", "Language:")) or "-->" in s:
            continue
        s = re.sub(r"<[^>]+>", "", s).strip()
        if s and s not in seen:
            seen.add(s)
            lines.append(s)
    return " ".join(lines)


def fetch_entries(args, base_cmd):
    if args.from_json:
        raw = json.loads(Path(args.from_json).read_text(encoding="utf-8"))
        return raw if isinstance(raw, list) else raw.get("entries", [])

    target_url = args.playlist or "https://www.youtube.com/feed/you"
    if args.auto_channel:
        # 嘗試用 yt-dlp 掃描登入帳號自己的上傳清單（含非公開）
        # Mac 軍師也可傳 --playlist "https://www.youtube.com/playlist?list=UU<頻道ID去掉UC>" 抓全部上傳
        target_url = args.channel_url or "https://www.youtube.com/@%E5%A4%A7%E6%A8%B9%E6%95%99%E7%B7%B4/videos"

    print(f"1) 掃描影片清單：{target_url}")
    res = subprocess.run(base_cmd + ["--flat-playlist", "--dump-single-json", target_url], capture_output=True, text=True)
    if res.returncode != 0:
        sys.exit(f"❌ 讀取清單失敗（建議改用 Claude-in-Chrome 進 YouTube Studio 匯出清單後跑 --from-json）：\n{res.stderr[:500]}")
    pl = json.loads(res.stdout)
    return pl.get("entries") or []


def main():
    ap = argparse.ArgumentParser(description="全自動掃描＋過濾 BNI 見證影片標題並批次抓字幕")
    ap.add_argument("--auto-channel", action="store_true", help="直接掃描頻道上傳清單（搭配 --cookies chrome）")
    ap.add_argument("--channel-url", default="", help="指定頻道或全部上傳清單（UU...）網址")
    ap.add_argument("--playlist", default="", help="指定單一播放清單網址")
    ap.add_argument("--from-json", default="", help="從 YouTube Studio 匯出的影片清單 JSON 讀取（格式：[{id, title, date}]）")
    ap.add_argument("--cookies", default="chrome", help="讀取本機瀏覽器 cookies（預設 chrome，傳空字串可關閉）")
    ap.add_argument("--loose", action="store_true", help="放寬過濾：符合日期「或」分會關鍵字即納入")
    ap.add_argument("--dry-run", action="store_true", help="只印出命中與排除清單統計，先不抓字幕")
    ap.add_argument("--limit", type=int, default=0, help="測試用：只處理前 N 支（0＝全部）")
    args = ap.parse_args()

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    SUB_DIR.mkdir(parents=True, exist_ok=True)

    base = ["yt-dlp", "--ignore-errors", "--no-warnings"]
    if args.cookies:
        base += ["--cookies-from-browser", args.cookies]

    entries = fetch_entries(args, base)
    matched, skipped = [], []
    for e in entries:
        title = str(e.get("title") or "")
        if is_bni_witness_title(title, strict=not args.loose):
            matched.append(e)
        else:
            skipped.append(title)

    print(f"✅ 掃描總數：{len(entries)} 支｜命中 BNI 見證格式：{len(matched)} 支｜略過其他：{len(skipped)} 支")
    (RAW_DIR / "matched_preview.json").write_text(
        json.dumps([{"id": x.get("id"), "title": x.get("title")} for x in matched], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    if args.dry_run:
        print("🔎 Dry-run 模式結束，前 15 筆命中預覽：")
        for x in matched[:15]:
            print("  -", x.get("title"))
        return

    if args.limit > 0:
        matched = matched[:args.limit]

    raw_jsonl = RAW_DIR / "raw_witnesses.jsonl"
    raw_jsonl.write_text("", encoding="utf-8")
    skeleton = []

    for idx, e in enumerate(matched, 1):
        vid = e.get("id")
        title = str(e.get("title") or "")
        if not vid:
            continue
        url = f"https://www.youtube.com/watch?v={vid}"
        sub_out = str(SUB_DIR / f"{vid}.%(ext)s")
        subprocess.run(
            base + [
                "--skip-download", "--write-sub", "--write-auto-sub",
                "--sub-langs", "zh-Hant,zh-TW,zh-Hans,zh", "--sub-format", "vtt",
                "--write-info-json", "-o", sub_out, url,
            ],
            capture_output=True, text=True,
        )

        vtts = sorted(SUB_DIR.glob(f"{vid}*.vtt"))
        transcript = clean_vtt(vtts[0].read_text(encoding="utf-8", errors="ignore")) if vtts else ""
        m_date = DATE_RX.search(title)
        date_str = m_date.group(0) if m_date else str(e.get("date") or "")

        rec = {
            "ref_code": f"BNI-W-{idx:04d}",
            "video_id": vid,
            "date": date_str,
            "title": title,
            "has_transcript": bool(transcript),
            "transcript_chars": len(transcript),
            "transcript": transcript[:12000],
        }
        with open(raw_jsonl, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

        skeleton.append({
            "ref_code": rec["ref_code"],
            "date": date_str,
            "event": "全台灣 BNI 見證分享會",
            "title_hint": title,
            "industry": "待 AI 依標題與逐字稿自動標註",
            "chapter": "待 AI 標註",
            "member": "待 AI 標註",
            "insight_summary": transcript[:180] + ("…" if len(transcript) > 180 else "") if transcript else "（無自動字幕，交本機語音轉錄補齊）",
            "result_highlight": "待 AI 提煉具體成果",
        })
        if idx % 20 == 0 or idx == len(matched):
            print(f"  進度：{idx}/{len(matched)}")

    out_pub = ROOT / "data" / "witness_index_skeleton.json"
    out_pub.write_text(json.dumps(skeleton, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"🎉 完成！本機完整逐字稿：{raw_jsonl}")
    print(f"🎉 對外安全摘要骨架（不含原片連結）：{out_pub}")


if __name__ == "__main__":
    main()
