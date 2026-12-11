# -*- coding: utf-8 -*-
"""
把 data/YYYY-MM-DD.json 打包成单文件 data/latest.json，供页面远端拉取。

页面在 workbuddy.host 上，不用重新发布；它打开时去 CDN 读这个文件，
比对 at 时间，比内嵌的新就整页换掉。

用法：python tools/pack.py
"""
import json
import os
import sys
import glob
import datetime

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data")
OUT = os.path.join(DATA, "latest.json")
KEEP = 7

files = sorted(glob.glob(os.path.join(DATA, "20*.json")), reverse=True)
days = []
for f in files:
    if len(days) >= KEEP:
        break
    try:
        d = json.load(open(f, encoding="utf-8"))
    except Exception as e:
        print("跳过 %s（解析失败：%s）" % (os.path.basename(f), e))
        continue
    items = d.get("items") or []
    if not items:
        continue
    days.append({
        "d": d.get("d"),
        "at": d.get("at"),
        "src": d.get("src"),
        "items": items,
    })

if not days:
    print("data/ 里没有可用数据，latest.json 未生成")
    sys.exit(1)

out = {
    "built": datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).strftime("%Y-%m-%d %H:%M"),
    "days": days,
}
with open(OUT, "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, separators=(",", ":"))

size = os.path.getsize(OUT)
print("latest.json：%d 天 / %d 条 / %.1f KB → %s"
      % (len(days), sum(len(x["items"]) for x in days), size / 1024.0, OUT))
