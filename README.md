# 热榜关键词索引 · GitHub Pages 版

纯静态站点，抓取跑在 GitHub Actions 上，**你的电脑关机也不影响**。

## 它怎么工作

```
每天 07:00（北京时间）
  └─ GitHub Actions 起一个 Ubuntu 机器
      ├─ python tools/update.py   抓 10 个平台、存 data/、生成 热词提取器.html
      ├─ 把 data/ 提交回仓库        7 天滚动靠这个
      └─ 发布到 GitHub Pages      网址固定，内容每天换
```

抓取失败（六个主榜全挂）时那一步会报错退出，**线上保持昨天那份**，不会变成空白页。

## 目录

| 路径 | 作用 |
|---|---|
| `tools/update.py` | 抓取 + 归档 + 注入模板生成页面 |
| `tools/template.html` | 页面模板，占位符 `/*__DAYS__*/null` 会被替换成数据 |
| `data/YYYY-MM-DD.json` | 每日快照，最多 7 份，旧的自动删 |
| `热词提取器.html` | 生成物，不提交（`.gitignore` 已排除） |
| `.github/workflows/daily.yml` | 定时任务 |

## 一次性配置（5 分钟）

1. 在 GitHub 新建一个 **Public** 仓库，名字随意，比如 `hotwords`
2. 把这个文件夹的内容推上去（GitHub Desktop 里「Add local repository」→ Publish 最省事）
3. 仓库 **Settings → Pages → Build and deployment → Source** 选 **GitHub Actions**
4. 仓库 **Actions** 标签页 → 左边选「每日抓取并发布」→ 右边 **Run workflow** 手动跑一次
5. 跑完在 Actions 里点开这次运行，能看到地址：
   `https://<你的用户名>.github.io/hotwords/`

之后每天 07:00 自动跑，你什么都不用管。

## 本地调试

```bash
python tools/update.py           # 抓取 + 生成
python tools/update.py --build   # 只用现有 data/ 重建页面，不联网
```

然后直接双击 `热词提取器.html` 看效果。

## 这一版没有的东西

| 功能 | 原因 |
|---|---|
| AI 解读 | 需要 WorkBuddy 账号与模型通道，只在 workbuddy.host 域名下可用 |
| 登录 / 屏蔽词云同步 | 同上，云服务 SDK 绑定发布域名 |
| 「立即抓取」按钮 | 静态页没有服务端，抓不动作 |

屏蔽词改成只存浏览器本地（localStorage），换设备不同步，但功能正常。
想随时手动抓一次，用 `F:\热榜关键词索引\` 那个本地版（`启动.bat`）。

## 已知风险

- **国内访问 `github.io` 时快时慢**，部分网络（尤其微信内置浏览器）可能打不开。这是这条路的固有代价，跟代码无关。
- Actions 的定时**不精确**，高峰期可能延迟十几分钟到一小时。
- 抓取从 GitHub 的美国机器发起，个别国内站点可能限流。哪个源失败，页脚「已知缺口」会写出来。
