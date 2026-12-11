# -*- coding: utf-8 -*-
"""
热词提取器 · 每日抓取与归档
------------------------------
1. 抓 topcharts.is 六个主榜的公开 JSON 接口
2. 存成 data/YYYY-MM-DD.json（一天一份，同一天重复跑会覆盖为最新快照）
3. 只保留最近 KEEP 天，多出来的旧文件删掉
4. 把最近 KEEP 天的数据注入 tools/template.html，生成 热词提取器.html

用法：
    python tools/update.py            # 抓取 + 归档 + 重建页面
    python tools/update.py --build    # 只重建页面，不联网
"""
import json
import os
import re
import sys
import time
import html as htmlmod
import datetime

# 统一按北京时间走：GitHub Actions 的机器是 UTC，
# 直接用 now() 会把早上 07:00 那次抓取记成"前一天 23:00"，日期和时间全错。
BJT = datetime.timezone(datetime.timedelta(hours=8))


def now_bj():
    return datetime.datetime.now(BJT)

import urllib.request

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data")
TPL = os.path.join(BASE, "tools", "template.html")
OUT = os.path.join(BASE, "热词提取器.html")

KEEP = 7
TIMEOUT = 25
RETRY = 3

SOURCES = [
    ("微博", "hot-weibo"),
    ("抖音", "hot-douyin"),
    ("头条", "hot-toutiao"),
    ("知乎", "hot-zhihu"),
    ("百度", "hot-baidu"),
    ("B站", "hot-bilibili"),
]

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")


def fetch_board(slug):
    """抓单个榜的 data.json，失败重试。"""
    url = "https://topcharts.is/%s/data.json" % slug
    last = None
    for i in range(RETRY):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": UA,
                "Accept": "application/json,text/plain,*/*",
                "Referer": "https://topcharts.is/%s/" % slug,
            })
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                raw = r.read().decode("utf-8")
            return json.loads(raw)
        except Exception as e:
            last = e
            if i < RETRY - 1:
                time.sleep(2 + i * 2)
    raise RuntimeError("%s 抓取失败: %s" % (slug, last))


def parse_ts(s):
    """'2026-12-10T15:22:01+0800' -> datetime（失败返回 None）"""
    if not s:
        return None
    for fmt in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.datetime.strptime(s, fmt)
        except Exception:
            continue
    return None


def collect():
    items = []
    src = {}
    warns = []
    for plat, slug in SOURCES:
        try:
            d = fetch_board(slug)
        except Exception as e:
            warns.append(str(e))
            continue
        rows = d.get("rows") or []
        if not rows:
            warns.append("%s 返回 0 条" % plat)
            continue
        # 百度榜的 metric 是位次而不是热度，置空
        rank_only = "位次" in (d.get("metric_label") or "")
        for r in rows:
            name = (r.get("name") or "").strip()
            if not name:
                continue
            heat = None if rank_only else r.get("metric_value")
            if isinstance(heat, float):
                heat = int(round(heat))
            # 原文链接：优先 rows[].url，其次 evidence_url；都没有就留空由页面兜底搜索
            link = (r.get("url") or r.get("evidence_url") or "").strip()
            items.append([plat, int(r.get("rank") or 0), name, heat, link or None])
        src[plat] = d.get("updated_at") or ""
        # 新鲜度检查
        ts = parse_ts(src[plat])
        if ts:
            age = datetime.datetime.now(ts.tzinfo) - ts
            if age.total_seconds() > 8 * 3600:
                warns.append("%s 快照偏旧：%s（%.1f 小时前）"
                             % (plat, src[plat], age.total_seconds() / 3600))

    # 补充源：各自独立抓，任何一个失败都只记一条 warn，不影响主流程
    now = now_bj().strftime("%Y-%m-%dT%H:%M:%S+0800")
    for name, fn in EXTRA_SOURCES:
        extra, ewarn = fn()
        items.extend(extra)
        warns.extend(ewarn)
        if extra:
            src[name] = now
    return items, src, warns


def fetch_ithome(limit=10):
    """IT之家日榜，无热度值，用位次。"""
    url = "https://www.ithome.com/"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            page = r.read().decode("utf-8", "ignore")
    except Exception as e:
        return [], ["IT之家 抓取失败（已跳过）: %s" % e]
    # 页面里有两个 id="d-1"（一个是软媒产品下载区），取带 title 最多的那个
    blocks = re.findall(r'<ul[^>]*id="d-1"[^>]*>(.*?)</ul>', page, re.S)
    if not blocks:
        return [], ["IT之家 日榜结构变化（已跳过）"]
    block = max(blocks, key=lambda b: len(re.findall(r'title="', b)))
    out = []
    seen = set()
    for tag in re.findall(r"<a\b[^>]*>", block):
        m = re.search(r'title="([^"]+)"', tag)
        if not m:
            continue
        t = htmlmod.unescape(m.group(1)).strip()
        if not t or t in seen:
            continue
        seen.add(t)
        href = re.search(r'href="([^"]+)"', tag)
        link = htmlmod.unescape(href.group(1)).strip() if href else ""
        if link.startswith("//"):
            link = "https:" + link
        elif link.startswith("/"):
            link = "https://www.ithome.com" + link
        out.append(["IT之家", len(out) + 1, t, None, link or None])
        if len(out) >= limit:
            break
    return out, ([] if out else ["IT之家 日榜解析为空（已跳过）"])


def _get_json(url, referer=None):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "application/json,text/plain,*/*",
        "Referer": referer or url,
    })
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def _num(v):
    """把 '31' / 31 / 31.0 统一成正整数，拿不到就 None。"""
    try:
        n = int(float(str(v).strip()))
        return n if n > 0 else None
    except Exception:
        return None


def fetch_tieba(limit=30):
    """百度贴吧热榜，discuss_num（讨论数）作热度。"""
    try:
        d = _get_json("https://tieba.baidu.com/hottopic/browse/topicList",
                      "https://tieba.baidu.com/")
    except Exception as e:
        return [], ["贴吧 抓取失败（已跳过）: %s" % e]
    rows = (((d.get("data") or {}).get("bang_topic") or {}).get("topic_list")) or []
    out = []
    for x in rows[:limit]:
        name = (x.get("topic_name") or "").strip()
        if not name:
            continue
        tid = x.get("topic_id")
        link = ("https://tieba.baidu.com/hottopic/browse/hottopic?topic_id=%s" % tid) if tid else None
        out.append(["贴吧", len(out) + 1, name, _num(x.get("discuss_num")), link])
    return out, ([] if out else ["贴吧 热榜解析为空（已跳过）"])


def fetch_thepaper(limit=20):
    """澎湃新闻 · 热榜，interactionNum（互动数）作热度。"""
    try:
        d = _get_json("https://cache.thepaper.cn/contentapi/wwwIndex/rightSidebar",
                      "https://www.thepaper.cn/")
    except Exception as e:
        return [], ["澎湃新闻 抓取失败（已跳过）: %s" % e]
    rows = (d.get("data") or {}).get("hotNews") or []
    out = []
    for x in rows[:limit]:
        name = (x.get("name") or "").strip()
        for pre in ("视频丨", "海报丨", "直播丨", "组图丨", "专题丨"):
            if name.startswith(pre):
                name = name[len(pre):].strip()
        if not name:
            continue
        cid = x.get("contId")
        link = ("https://www.thepaper.cn/newsDetail_forward_%s" % cid) if cid else None
        out.append(["澎湃新闻", len(out) + 1, name, _num(x.get("interactionNum")), link])
    return out, ([] if out else ["澎湃新闻 热榜解析为空（已跳过）"])


def fetch_sspai(limit=12):
    """少数派 · 推荐位，点赞 + 评论作热度。"""
    url = ("https://sspai.com/api/v1/article/index/page/get"
           "?limit=%d&offset=0&type=recommend" % limit)
    try:
        d = _get_json(url, "https://sspai.com/")
    except Exception as e:
        return [], ["少数派 抓取失败（已跳过）: %s" % e]
    rows = d.get("data") or []
    out = []
    for x in rows[:limit]:
        name = (x.get("title") or "").strip()
        if not name:
            continue
        aid = x.get("id")
        link = ("https://sspai.com/post/%s" % aid) if aid else None
        heat = (_num(x.get("like_count")) or 0) + (_num(x.get("comment_count")) or 0)
        out.append(["少数派", len(out) + 1, name, heat or None, link])
    return out, ([] if out else ["少数派 列表为空（已跳过）"])


EXTRA_SOURCES = [
    ("IT之家", fetch_ithome),
    ("贴吧", fetch_tieba),
    ("澎湃新闻", fetch_thepaper),
    ("少数派", fetch_sspai),
]


def prune():
    files = sorted(f for f in os.listdir(DATA)
                   if re.fullmatch(r"\d{4}-\d{2}-\d{2}\.json", f))
    drop = files[:-KEEP] if len(files) > KEEP else []
    for f in drop:
        os.remove(os.path.join(DATA, f))
    return drop


def build():
    files = sorted((f for f in os.listdir(DATA)
                    if re.fullmatch(r"\d{4}-\d{2}-\d{2}\.json", f)), reverse=True)[:KEEP]
    if not files:
        raise SystemExit("data/ 下没有数据文件，先跑一次抓取")
    days = []
    for f in files:
        with open(os.path.join(DATA, f), encoding="utf-8") as fp:
            days.append(json.load(fp))
    payload = json.dumps(days, ensure_ascii=False, separators=(",", ":"))
    with open(TPL, encoding="utf-8") as fp:
        tpl = fp.read()
    if "/*__DAYS__*/null" not in tpl:
        raise SystemExit("模板里找不到 /*__DAYS__*/null 占位符")
    html = tpl.replace("/*__DAYS__*/null", payload)
    with open(OUT, "w", encoding="utf-8") as fp:
        fp.write(html)
    return days, len(html)


def main():
    build_only = "--build" in sys.argv

    if not build_only:
        print("[1/4] 抓取 %d 个榜单…" % len(SOURCES))
        items, src, warns = collect()
        if not items:
            raise SystemExit("全部榜单抓取失败，本次不写入，保留上一次数据")
        today = now_bj().date().isoformat()
        payload = {
            "d": today,
            "at": now_bj().strftime("%Y-%m-%d %H:%M"),
            "src": src,
            "items": items,
        }
        os.makedirs(DATA, exist_ok=True)
        path = os.path.join(DATA, today + ".json")
        with open(path, "w", encoding="utf-8") as fp:
            json.dump(payload, fp, ensure_ascii=False, separators=(",", ":"))
        plats = sorted({i[0] for i in items})
        print("      写入 %s：%d 平台 / %d 条" % (os.path.basename(path), len(plats), len(items)))
        for w in warns:
            print("      ! " + w)

        print("[2/4] 清理超过 %d 天的旧快照…" % KEEP)
        dropped = prune()
        print("      删除 %d 个：%s" % (len(dropped), ", ".join(dropped) if dropped else "无"))

    print("[3/4] 重建页面…")
    days, size = build()
    print("      保留 %d 天：%s" % (len(days), ", ".join(d["d"] for d in days)))
    print("[4/4] 输出 %s（%.1f KB）" % (os.path.basename(OUT), size / 1024))


if __name__ == "__main__":
    main()
