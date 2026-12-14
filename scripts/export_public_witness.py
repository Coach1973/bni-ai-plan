#!/usr/bin/env python3
"""把 Mac 本機已跑完的見證摘要輸出成公開安全版 data/witness_index.json（姓名遮蔽、不含影片網址／ID、不含內部備註）。
用法：python3 scripts/export_public_witness.py"""
import json,os
# 行業欄有時直接寫本名（「楊政龍」「大晴・葉柔彣」）：公開版一律拿掉，內文同名也改成「某姓夥伴」
import re
SUR="陳林黃張李王吳劉蔡楊許鄭謝郭洪曾邱廖賴徐周葉蘇莊呂江何蕭羅高潘簡朱鍾游彭詹胡施沈余盧梁趙顏柯翁魏孫戴范方宋鄧杜傅侯曹薛丁卓阮馬董唐溫藍蔣石古紀姚連馮歐程湯田康姜白汪鄒尤巫鐘黎涂龔嚴韓袁童陸夏柳金"
NOT={"董顧","董事顧問","金融教育","金鑫"}
def split_name(ind):
    parts=[x for x in re.split(r"[・｜|]",ind or "") if x]
    names=[x for x in parts if x not in NOT and 2<=len(x)<=3 and x[0] in SUR and not re.search("業|師|教|險|金融|董顧|顧問",x)]
    m=re.search("董顧(["+SUR+"][\u4e00-\u9fff]{1,2})$",ind or "")
    if m: names.append(m.group(1))
    return names
def scrub(rows):
    names=set()
    for r in rows: names.update(split_name(r["industry"]))
    for r in rows:
        ind=r["industry"] or ""
        for n in names: ind=ind.replace(n,"")
        ind=ind.strip("・｜| ")
        if ind!=r["industry"] and (not ind or len(ind)<=2 and ind!="董顧"): ind=((r["industry_tags"] or ["跨業"])[0])+"領域夥伴"
        r["industry"]=ind
        for k,v in r.items():
            for n in names:
                if isinstance(v,str): v=v.replace(n,n[0]+"夥伴")
                elif isinstance(v,list): v=[x.replace(n,n[0]+"夥伴") for x in v]
            r[k]=v
    return rows,len(names)
FULL=os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","data","youtube_raw","full")
src=open(os.path.join(FULL,"deliver.py")).read().rsplit("\nmain()",1)[0]
os.chdir(FULL); g={"__file__":os.path.join(FULL,"deliver.py")}; exec(src,g)
out=[]
for o in g["build"]():
    out.append({k:o[k] for k in ("ref_code","date","event","chapter","industry","industry_tags","case_type","tier_fit","topic","insight_summary","personal_story","result_highlight")}|{"member":o["member_masked"]})
out,n=scrub(out); print("遮蔽本名",n,"個")
dst=os.path.join(FULL,"..","..","witness_index.json")
json.dump(out,open(dst,"w"),ensure_ascii=False,indent=1); print(len(out),"筆 →",os.path.normpath(dst))
