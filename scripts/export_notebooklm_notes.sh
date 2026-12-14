#!/usr/bin/env bash
# 大樹教練 Mac mini 專用：匯出 NotebookLM 三本核心筆記給 bni-ai-plan 使用
# 使用前提：Mac mini 上已安裝並登入 /Volumes/953-SSD/NotebookLM工具/venv/bin/nlm (bymyway7@gmail.com)
# 用法：bash scripts/export_notebooklm_notes.sh

set -euo pipefail
NLM="/Volumes/953-SSD/NotebookLM工具/venv/bin/nlm"
OUT_DIR="$(cd "$(dirname "$0")/.." && pwd)/data/notebooklm"
mkdir -p "$OUT_DIR"

if [ ! -x "$NLM" ]; then
  echo "❌ 找不到 nlm：$NLM（請確認 953-SSD 已掛載）"
  exit 1
fi

echo "1) 驗證登入狀態..."
"$NLM" login --check

echo "2) 列出所有筆記本清單..."
"$NLM" notebook list --json > "$OUT_DIR/notebooks_list.json"
echo "✅ 已存清單至 $OUT_DIR/notebooks_list.json"

python3 - "$OUT_DIR/notebooks_list.json" "$NLM" "$OUT_DIR" <<'PY'
import json, subprocess, sys
from pathlib import Path

list_path, nlm, out_dir = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
data = json.loads(list_path.read_text(encoding="utf-8"))
items = data if isinstance(data, list) else data.get("notebooks", [])

TARGETS = ["大樹訪談精華", "訪談精華", "咖啡會議", "分會成長策略", "成長策略"]

matched = []
for nb in items:
    title = str(nb.get("title") or nb.get("name") or "")
    nb_id = str(nb.get("id") or nb.get("notebook_id") or "")
    if any(k in title for k in TARGETS):
        matched.append((nb_id, title))

print(f"找到 {len(matched)} 本符合的筆記本：")
for nb_id, title in matched:
    print(f"  - {title} ({nb_id})")
    safe = "".join(c if c.isalnum() or c in "_-" else "_" for c in title)[:40]
    for kind, subcmd in [("sources", ["source", "list", nb_id, "--json"]), ("notes", ["note", "list", nb_id, "--json"])]:
        p = subprocess.run([nlm, *subcmd], capture_output=True, text=True)
        if p.returncode == 0 and p.stdout.strip():
            (out_dir / f"{safe}_{kind}.json").write_text(p.stdout, encoding="utf-8")
            print(f"    ✅ 匯出 {safe}_{kind}.json")
        else:
            print(f"    ⚠️ {kind} 匯出失敗：{p.stderr.strip()[:120]}")
PY

echo "🎉 完成！請檢視 $OUT_DIR 並選擇需要的摘要（確認無隱私個資後）再納入知識庫。"
