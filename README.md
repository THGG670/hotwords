# 热榜关键词索引 · 数据端（方案 B）

这个仓库**不托管页面**，只负责一件事：每天抓取热榜，产出一份 JSON 供页面拉取。

页面还在原来那个地址（`hot-topic-keywords.app.workbuddy.host`），打开时来这里取最新数据。
所以：**链接不变、速度不变，但你的电脑关机也能更新。**

## 数据怎么流

```
每天 07:00（北京时间）
  └─ GitHub Actions
      ├─ python tools/update.py   抓 10 个平台 → data/YYYY-MM-DD.json
      ├─ python tools/pack.py     合并成 data/latest.json
      ├─ 提交回仓库                7 天滚动靠这个
      └─ 刷新 jsDelivr 缓存
                              ↓
   https://cdn.jsdelivr.net/gh/<用户名>/<仓库>@main/data/latest.json
                              ↓
   页面打开时 fetch 一次，比内嵌数据新就整页换掉
```

三路兜底：jsDelivr → statically → githack，全挂就用页面内嵌的那份，用户无感。

## 一次性配置

1. GitHub 新建 **Public** 仓库，名字建议 `hotwords`
2. 把本目录推上去（GitHub Desktop：Add local repository → Publish）
3. Actions 标签页 → 「每日抓取并发布数据」→ **Run workflow** 跑一次
4. 跑完确认仓库里 `data/latest.json` 已更新
5. 把 `<用户名>/<仓库名>` 告诉我，我在页面里填一行（`REMOTE_REPO`），重新发布一次页面 —— 之后就不用再管了

## 目录

| 路径 | 作用 |
|---|---|
| `tools/update.py` | 抓取 10 个平台，写 `data/YYYY-MM-DD.json` |
| `tools/pack.py` | 合并成单文件 `data/latest.json`（页面就取它） |
| `tools/template.html` | 页面模板（备查，实际发布的是 workbuddy.host 那份） |
| `data/YYYY-MM-DD.json` | 每日快照，最多 7 份 |
| `data/latest.json` | CDN 上的数据入口 |

## 本地调试

```bash
python tools/update.py        # 抓取 + 归档
python tools/pack.py          # 打包 latest.json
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
- 抓取从美国机器发起，个别国内站点（贴吧、澎湃）可能被限流，页脚「已知缺口」会写出来。
- jsDelivr 对分支引用有缓存，所以工作流跑完会主动 purge；purge 失败时最坏要等 12 小时才更新。
