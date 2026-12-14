#!/usr/bin/env python3
"""把 Mac 本機已跑完的見證摘要輸出成公開安全版 data/witness_index.json（姓名遮蔽、不含影片網址／ID、不含內部備註）。
用法：python3 scripts/export_public_witness.py"""
import json,os
FULL=os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","data","youtube_raw","full")
src=open(os.path.join(FULL,"deliver.py")).read().rsplit("\nmain()",1)[0]
os.chdir(FULL); g={"__file__":os.path.join(FULL,"deliver.py")}; exec(src,g)
out=[]
for o in g["build"]():
    out.append({k:o[k] for k in ("ref_code","date","event","chapter","industry","industry_tags","case_type","tier_fit","topic","insight_summary","personal_story","result_highlight")}|{"member":o["member_masked"]})
dst=os.path.join(FULL,"..","..","witness_index.json")
json.dump(out,open(dst,"w"),ensure_ascii=False,indent=1); print(len(out),"筆 →",os.path.normpath(dst))
