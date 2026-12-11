# 热榜关键词索引 · 数据端（方案 B）

**状态：已上线并实测通过（2026-12-11）。**

这个仓库**不托管页面**，只负责一件事：每天抓取热榜，产出一份 JSON 供页面拉取。

页面还在原来那个地址：

```
https://hot-topic-keywords.app.workbuddy.host/?sharecode=6CEPYEY3DR
```

打开时来这里取最新数据。所以：**链接不变、速度不变，电脑关机也能更新。**

## 数据怎么流

```
每天 07:00（北京时间）
  └─ GitHub Actions
      ├─ python tools/update.py   抓 10 个平台 → data/YYYY-MM-DD.json
      ├─ python tools/pack.py     合并成 data/latest.json
      ├─ 提交回仓库                7 天滚动靠这个
      └─ 刷新 jsDelivr 缓存
                              ↓
   https://cdn.jsdelivr.net/gh/THGG670/hotwords@main/data/latest.json
                              ↓
   页面打开时 fetch 一次，比内嵌数据新就整页换掉
```

三路兜底：jsDelivr → statically → githack，全挂就用页面内嵌的那份，用户无感。

## 时区（踩过的坑）

GitHub 的 runner 是 **UTC**，直接用 `datetime.now()` 会出两个错：

- 早上 07:00 抓取时 UTC 还是前一天 23:00 → 日期写错，覆盖掉昨天那份
- 页面拿到的时间比内嵌的小 8 小时 → 判定"不新"，**更新永远不生效**

已在 `tools/update.py` 里修掉：统一用 `now_bj()`（UTC+8），本地和云端结果一致。
**以后凡是改时间逻辑，都要走 `now_bj()`，不要用 `datetime.now()`。**

## 实测结果

| 项目 | 结果 |
|---|---|
| 10 个平台抓取（美国 IP） | ✅ 全部成功，180 条。贴吧、澎湃**没有被限流** |
| CDN 读取 | ✅ HTTP 200 / 54 KB / 带 `access-control-allow-origin: *` |
| 页面运行时替换 | ✅ 内嵌 15:53 → 打开后显示 17:07「刚刚」 |
| 时区 | ✅ 数据时间与北京时间一致 |

## 日常维护

**手动补抓一次**：Actions 标签页 → 「每日抓取并发布数据」→ **Run workflow**。
（页面上的「立即抓取」按钮已经没了，静态页抓不动作。）

**看抓取结果**：Actions → 点开某次运行 → 日志里搜 `写入`，会看到 `10 平台 / 180 条` 和每一路的状态。

**某一路失败怎么办**：不影响其他平台，页脚「已知缺口」会点名。六个主榜全挂时脚本非零退出 → 本步失败 → **不提交、不清缓存**，线上继续用上一份数据，不会变空白。

**换仓库**：改页面模板里的 `const REMOTE_REPO`（`F:\热榜关键词索引\github版\tools\template.html` 和 C 盘 `tools\template.html` 两处），重建并重新发布页面。

## 目录

| 路径 | 作用 |
|---|---|
| `tools/update.py` | 抓取 10 个平台，写 `data/YYYY-MM-DD.json` |
| `tools/pack.py` | 合并成单文件 `data/latest.json`（页面就取它） |
| `tools/template.html` | 页面模板（含 `REMOTE_REPO`，发布用的是这份） |
| `data/YYYY-MM-DD.json` | 每日快照，最多 7 份 |
| `data/latest.json` | CDN 上的数据入口 |

## 本地调试

```bash
python tools/update.py          # 抓取 + 归档
python tools/pack.py            # 打包 latest.json
python tools/update.py --build  # 只用现有数据重建单页，不联网
```

## 这一版没有的东西

| 功能 | 原因 |
|---|---|
| AI 解读 | 已按要求去掉（依赖 WorkBuddy 账号与模型通道） |
| 登录 / 屏蔽词云同步 | 同上 |
| 「立即抓取」按钮 | 页面是静态的，抓不动作。要手动抓一次，用 `F:\热榜关键词索引\启动.bat` 那个本地版 |

## 已知风险

- **jsDelivr 在国内时通时不通**。通的时候秒开，不通时会退到内嵌数据（页面照常显示，只是停在最近一次嵌入的日期）。这是这条方案唯一的软肋。
- Actions 定时不精确，高峰期可能延迟十几分钟到一小时。
- jsDelivr 对分支引用有缓存（12 小时），所以工作流跑完会主动 purge；purge 失败时最坏要等 12 小时才更新。
