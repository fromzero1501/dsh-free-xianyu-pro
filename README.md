# dsh-free-xianyu-pro · 闲鱼免费监控
领到免费token不知道拿来做什么，做开发又怕不安全，额度不够，对话又有点多余，不如做些实际的功能，又不会又风险的事情把

[![npm](https://img.shields.io/npm/v/dsh-free-xianyu-pro.svg)](https://www.npmjs.com/package/dsh-free-xianyu-pro)
[![license](https://img.shields.io/npm/l/dsh-free-xianyu-pro.svg)](LICENSE)
[![install](https://img.shields.io/badge/install-dsh%20plugin%20add%20dsh--free--xianyu-blue)](https://www.npmjs.com/package/dsh-free-xianyu-pro)

把闲鱼（Goofish）二手商品监控做成 **DeepSeek Harness 插件**：装进 Harness 后，左侧导航多一个
「闲鱼免费监控」，点开就能起服务、建任务、跑抓取、看 AI 选品结果；AI 分析走 **dsh-our-free-model**
的免费模型，不需要自己的付费 API Key。

> **装完即可用，不需要另外克隆仓库。** 上游
> [ai-goofish-monitor](https://github.com/Usagi-org/ai-goofish-monitor) 的源代码已内置在本仓库的
> `upstream/` 里；插件首次启动会自动建好专属 Python 虚拟环境、装好依赖、布置好工作目录。
> 机器上只要有 **Python 3.10+**，其余都不用手动准备。

**一条命令安装**

```bash
dsh plugin --profile desktop add dsh-free-xianyu-pro
```

装完重启 Harness，左侧导航出现「闲鱼免费监控」。

也可以用 `add github:Fouxiuan/dsh-free-xianyu-pro` 直接从仓库装（不经过 npm）。其他方式见[安装](#安装)章节。

<details>
<summary>关于内置上游代码</summary>

- `upstream/` 是 ai-goofish-monitor 的后端源码与预构建控制台（`src/`、`spider_v2.py`、`prompts/`、
  `dist/` 等，约 1.3MB），采用上游的 MIT 许可，版权归其作者（见 [NOTICE.md](NOTICE.md)）。
- 插件在 `<DSH_HOME>/dsh-free-xianyu-pro/runtime/` 下创建 venv 与工作目录，**不改动** `upstream/`；
  自己的任务、结果、日志都写在运行时目录里，升级插件不会丢数据。
- 如果你更想用自己维护的那份上游项目，把 `projectRoot` 指向它（或把 `useBuiltinRuntime` 设为
  `false`），插件就改为驱动你的目录，内置副本不再使用。
- 内置副本是**快照**。上游更新后要跟进，需要重新同步 `upstream/`；想始终跟随上游就切外部模式。

</details>

<p align="center">
  <img src="icon.svg" width="96" height="96" alt="dsh-free-xianyu-pro icon">
</p>

## 它做了什么

```
DeepSeek Harness Host 进程
└─ dsh-free-xianyu-pro
   ├─ Host 半身 (index.js + lib/)
   │  ├─ 内置上游 + 自动运行环境: <DSH_HOME>/dsh-free-xianyu-pro/runtime/
   │  │  ├─ venv/    ← python -m venv + pip install（首次约 40 秒）
   │  │  └─ app/     ← 布置好的工作目录（任务/结果/日志都在这）
   │  ├─ 托管子进程: venv/python -m src.app  → http://127.0.0.1:8848
   │  ├─ 13 个 goofish_* Agent 工具
   │  ├─ 同源 API: /api/dsh-free-xianyu-pro/*
   │  └─ 控制台: upstream/dist（内置）/ 有 web-ui 源码时自动重建
   └─ 浏览器半身 (client.js)
      ├─ sidebar.panellist → 左侧导航「闲鱼免费监控」图标
      └─ main             → 监控面板（状态/任务/结果/日志/AI 模型）

AI 调用链
└─ ai-goofish-monitor 的 .env
   OPENAI_BASE_URL=http://127.0.0.1:<网关端口>/v1
   OPENAI_API_KEY=<网关 Key>
   OPENAI_MODEL_NAME=<免费视觉模型>
   ↑ 由 dsh-our-free-model 的本地网关提供
```

### 特性

- **零外部依赖安装**：上游源码与预构建控制台都在 `upstream/` 里，首次启动自动建 venv、装依赖、
  布置工作目录。机器上只要有 Python 3.10+。
- **一站式生命周期**：装好插件自动起后台；停止/重启/健康检查/退出清理都由插件负责。已经在跑的实例会被
  复用（不会去杀不是它启动的进程）。
- **控制台开箱可用**：内置了预构建的 Vue 控制台，`http://127.0.0.1:8848/` 装完即可打开；如果你提供了
  上游的 `web-ui/` 源码，插件也能自动 `npm install` + `npm run build` 重建。
- **13 个 Agent 工具**：模型可以直接建任务、跑任务、读结果、看日志、切模型、初始化环境、构建前端。
- **免费模型接入**：自动发现 dsh-our-free-model 的本地网关（`chanGateway.relay` 或 `forward`），
  挑选带视觉能力的免费模型，写进运行时目录的 `.env`（备份为 `.env.bak`）。
- **无登录态也能启动**：服务、任务列表、结果、日志、控制台都不依赖闲鱼登录态；只有真正跑抓取任务才需要。
- **侧边栏面板**：不离开 Harness 就能看服务状态、运行环境、任务列表、结果文件、日志与 AI 配置。
- **需求沟通页（本次新增）**：控制台左侧多了一级「需求沟通」。先把一句模糊需求说出来，AI 按轮追问
  （型号 / 预算 / 硬性条件 / 一票否决 / 卖家画像等），逐轮收敛成一段可编辑的"需求说明"，再由它生成
  **提示词文件**（`prompts/*_criteria.txt`）——不再"写完需求就直接出提示词"。
- **提示词库（本次新增）**：原「系统设置 → Prompt 管理」整体搬到需求沟通页右栏，做成默认收起的
  「提示词库」卡片——点开就能选文件看内容，编辑用全宽对话框（不再需要滑到页面最底部）。生成提示词时可自己
  填文档名，留空就按类目/主题自动命名，重名自动顺延 `-2`、`-3`，**不会覆盖已有文件**。
- **预制需求（本次新增）**：常用需求（预算档、必须项、一票否决…）可以存成预制，下一次在需求沟通页点一下
  芯片就填进描述框；预制还能带类目与默认追问轮数，随时增删改。
- **"生成中"一眼可见（本次新增）**：需求沟通页的「历史沟通」列表里，正在生成提示词的那条会话会显示转圈
  图标与已用秒数，点回该会话会直接接上同一条作业的进度。
- **任务只认提示词、不认描述（本次新增）**：任务管理页的创建框把【详细需求】换成了【提示词】下拉
  （`prompts/*_criteria.txt`，按修改时间倒序，刚生成的那份默认选中）。选定文件直接建任务并绑定，
  不再走"提交需求 → 后台生成标准 → 建任务"那条异步链，因此**不会一次点击生成多条重复任务**。
  已绑定提示词的任务，后续编辑描述也不会再把它的提示词覆盖掉。
- **进度计时 + 后台续看（本次新增）**：生成提示词的每一步都显示「已用 x.xs」，标题右侧显示总耗时；
  作业在后端独立线程里跑，离开页面、切到别的页面、甚至刷新浏览器回来，进度会自动接回同一作业
  （作业号落 localStorage，页面挂载时向 `GET /api/interview/prompt-jobs` 核对）。
- **AI 参数可调（本次新增）**：控制台「系统设置 → AI」里可配思维等级、上下文窗口、三个阶段
  （生成分析标准 / 商品分析 / 失败重试）各自的最大输出 Token 与温度，改动即时热加载、不重启后台即生效。
- **配置持久化**：所有 AI 参数落在运行时目录的 `.env`（写前备份 `.env.bak`），重启插件、重启机器都还在；
  保存后调用 `POST /api/settings/ai/reload` 让新参数立刻进入请求链路。
- **收藏与只看收藏**：结果卡片右上角有心形按钮，点一下收藏、再点取消；收藏的卡片带描边高亮，
  筛选区多一个「只看收藏」勾选框，可与 AI 推荐 / 关键词推荐 / 显示已屏蔽叠加。收藏存在 sqlite 的
  `result_items.is_favorite`，按（结果文件 + 商品）持久，重新抓取不会丢。
- **下拉不再抖页面**：控制台所有下拉浮层默认不再锁 body 滚动（`bodyLock=false`），并在 `html` 上加
  `scrollbar-gutter: stable`，点击结果页的结果文件 / 排序 / 升降序不会再让整页横向跳动。
- **独立身份，不吃上游更新**：本包叫 `dsh-free-xianyu-pro`，与 npm 上的 `dsh-free-xianyu` 是两个包。
  用本地目录（`link:`）安装时插件市场按包名查不到任何版本，因此既不会提示更新、也不会被覆盖。

## 上游项目

| 项目 | 关系 | 链接 |
| --- | --- | --- |
| **ai-goofish-monitor** | 抓取与分析的实现，源码已**内置**在 `upstream/` | <https://github.com/Usagi-org/ai-goofish-monitor> |
| **dsh-our-free-model** | 提供免费模型的本地网关，需另行安装 | <https://github.com/Ebony-Vinyl/dsh-our-free-model> |

装上本插件就已经包含 ai-goofish-monitor 的后端代码，**不需要再克隆它**。
dsh-our-free-model 是另一个独立插件，AI 分析需要它（也可以改用你自己的付费 API）。

两个上游各自独立维护；内置副本遵守其 MIT 许可，版权归原作者（见 [NOTICE.md](NOTICE.md)）。

## 安装

**只有两个前置条件**：机器上有 Python 3.10+，以及（用于 AI 分析）装上 dsh-our-free-model。

### 1. 装本插件

三种方式，按方便程度排。**先完全退出 Harness 桌面程序**再执行命令（profile 有写锁）。

**用 Harness CLI 一条命令装（推荐）**

```bash
# 从 npm 装（最短）
dsh plugin --profile desktop add dsh-free-xianyu-pro

# 或直接从 GitHub 装：不经过 npm
dsh plugin --profile desktop add github:fromzero1501/dsh-free-xianyu-pro
```

桌面版和被 `dsh web` 启动的 profile 都适用；`desktop` 之外的 profile 换成对应名字即可
（如 `--profile tui`）。装完会自动写进 profile 的 `dependencies` 与 `dsh.profile.bundles`。

更新：npm 方式用 `add dsh-free-xianyu-pro@latest`；github 方式重跑同一条命令。想锁定版本：

```bash
dsh plugin --profile desktop add dsh-free-xianyu-pro@2.0.0
dsh plugin --profile desktop add github:fromzero1501/dsh-free-xianyu-pro#<commit-sha>
```

**在 Harness 界面里装**

设置 → 插件 → 从本地目录安装，指向本仓库目录；或让 Agent 执行：

```text
plugin_manager action=install_bundle target=<本仓库目录>
```

**本地路径（开发时最方便，改代码立即生效）**

```bash
dsh plugin --profile desktop add link:/absolute/path/to/dsh-free-xianyu-pro
```

> 三种方式装到的都是同一份完整内容（含内置的 `upstream/`），功能完全一致；
> 区别只在更新方式和是否需要联网拉取。
>
> **想彻底不受"插件市场提示更新"打扰**：用 `link:` 或本地目录安装。插件市场按 profile 里的
> **包名 + registry 来源**判断更新，本地目录 / tarball / Git commit 三种来源都不参与版本查询，
> 所以不会出现「有新版本可升级」并把你改过的代码覆盖掉。本仓库已改名为 `dsh-free-xianyu-pro`
> （version 2.0.0），与 npm 上的 `dsh-free-xianyu` 是两个包，市场里旧包会显示"未安装"。

### 2. 首次启动会自动准备环境

插件激活后自动执行一次（约 40 秒，只需一次）：

1. `python -m venv` 建专属虚拟环境 → `<DSH_HOME>/dsh-free-xianyu-pro/runtime/venv/`
2. `pip install` 装内置的依赖清单 → 18 条声明、52 个包，含 fastapi / playwright / openai
3. 把 `upstream/` 的源码、提示词与预构建控制台布置到工作目录 → `runtime/app/`

之后就运行在 `runtime/app/`，任务、结果、日志都写在里面。

> 机器没有网络、或想手动控制时机时，把 `autoProvision` 设为 `false`，
> 需要时调用 `goofish_runtime action=setup`。

### 3. 确认

```text
goofish_status                     # 看 runtime.ready 是否为 true
goofish_runtime action=status      # 运行环境详情
goofish_console action=status      # 控制台构建状态
```

侧边栏面板的「运行环境」一行也会显示 `待初始化` / `内置就绪`，未就绪时旁边有「初始化环境」按钮。

### 4. （可跳过）改用你自己的上游项目

如果你想用自己维护的 ai-goofish-monitor，在 `cordis.patch.yml` 里把 `projectRoot` 指到它的
绝对路径（或设 `useBuiltinRuntime: false`），插件就改为驱动那个目录，内置副本不再使用。此时需要
你自己装好它的依赖。

## 项目结构

运行原理可以看这张交互式架构图（点节点跳到对应源码，支持深色模式与导出）：
[`dsh-free-xianyu-pro-architecture.html`](dsh-free-xianyu-pro-architecture.html)

```
dsh-free-xianyu-pro/
├── index.js              Host 半身入口（注册工具、路由、托管后台）
├── client.js             浏览器半身（侧边栏图标 + 监控面板）
├── cordis.patch.yml      bundle 挂载行
├── lib/
│   ├── runtime.js        ★ 内置运行环境：建 venv、装依赖、布置工作目录
│   ├── backend.js        后台子进程生命周期
│   ├── frontend.js       可选的前端重建（有 web-ui 源码时）
│   ├── gateway.js        dsh-our-free-model 网关发现与 .env 写入
│   ├── goofish-api.js    后端 HTTP 客户端
│   ├── routes.js         同源 API /api/dsh-free-xianyu-pro/*
│   ├── tools.js          13 个 goofish_* 工具定义
│   ├── config.js / paths.js
│   └── *.selftest.mjs    5 套离线自测
├── upstream/             ★ 内置的 ai-goofish-monitor（源码 + 预构建控制台 dist/）
├── web-ui/               ★ 控制台前端源码（Vue 3 + Vite，改了 dist 由它重建）
├── dsh-free-xianyu-pro-architecture.html   架构图（自包含单文件）
├── docs/screenshots/     README 截图
└── locale/ icon.svg
```

运行时数据（不属于仓库）：

```
<DSH_HOME>/dsh-free-xianyu-pro/
├── runtime/venv/         插件专属虚拟环境
├── runtime/app/          工作目录：任务、结果、日志、登录态、.env
├── runtime/deps.json     依赖指纹
├── runtime/stage.json    已布置的源码来自哪个插件版本
└── backend.log           后台进程日志
```

> 从旧包升级上来时，首次启动会把 `dsh-free-xianyu/` 整目录复制到 `dsh-free-xianyu-pro/`
> （任务、结果、登录态、`.env` 全部保留，旧目录不删，确认没问题后可自行删除）。
> `runtime/stage.json` 与当前插件版本不一致时，插件会把 `upstream/src`、`upstream/dist`、
> `web-ui/` 重新布置一遍——所以改了后端或前端重建后，重启就会生效，不会继续跑旧副本。

## 配置

在 profile 的 `cordis.patch.yml` 里覆盖该行的 `config`：

| 字段 | 默认 | 说明 |
| --- | --- | --- |
| `useBuiltinRuntime` | `true` | 用内置上游 + 自动 venv；设 `false` 则改为驱动 `projectRoot` 指定的项目 |
| `autoProvision` | `true` | 首次启动自动建 venv / 装依赖 / 布置工作目录 |
| `projectRoot` | 空 | 可选：你自己的 ai-goofish-monitor 目录；空 = 用内置副本 |
| `pythonPath` | 自动探测 | 留空时依次试 `python3` / `python` / `py -3` 和 Homebrew、`/usr/local`、`/usr/bin` 下的解释器（要求 3.10+）；填了就只用它。外部模式下这个是运行解释器 |
| `serverPort` | `8848` | 后台监听端口（仅本机） |
| `autoStart` | `true` | 插件激活时自动启后台 |
| `aiBaseURL` | 空 | 手动指定 OpenAI 兼容地址；空 = 自动用免费模型网关 |
| `aiApiKey` | 空 | 手动指定网关 Key；空 = 自动读 |
| `aiModel` | 空 | 固定模型 id；空 = 自动选带视觉的免费模型 |
| `requestTimeoutMs` | `15000` | 调用后台接口超时 |
| `manageEnv` | `true` | 是否把 AI 设置写入运行时目录的 `.env` |
| `buildFrontend` | `true` | 是否管理前端构建（关掉则完全不碰 `web-ui/`、`dist/`） |
| `autoBuildFrontend` | `true` | 启后台前自动补齐/重建 `dist/` |
| `frontendInstall` | `true` | 缺 `web-ui/node_modules` 时自动 `npm install` |

### AI 参数（写在运行时目录的 `.env`）

控制台「系统设置 → AI」与这些环境变量是一对一关系；也可以直接改 `.env` 后调 `POST /api/settings/ai/reload`。

| 变量 | 默认 | 说明 |
| --- | --- | --- |
| `AI_REASONING_EFFORT` | 空 | 思维等级：`minimal` / `low` / `medium` / `high`；空 = 不干预。只在 chat/completions 模式作为 `extra_body.reasoning_effort` 下发，网关不认时自动降级重试 |
| `AI_CONTEXT_WINDOW` | `0` | 上下文窗口（token）；`0` = 不裁剪。设了就按"保留 system + 从最新往前装"裁剪历史消息 |
| `AI_MAX_OUTPUT_TOKENS_CRITERIA` | `131072`（128K） | 生成分析标准阶段的最大输出 |
| `AI_MAX_OUTPUT_TOKENS_ANALYSIS` | `131072`（128K） | 商品分析阶段的最大输出 |
| `AI_MAX_OUTPUT_TOKENS_RETRY` | `131072`（128K） | 失败重试阶段的最大输出 |
| `AI_TEMPERATURE_CRITERIA` | `0.5` | 生成分析标准的温度 |
| `AI_TEMPERATURE_ANALYSIS` | `0.1` | 商品分析的温度 |
| `AI_TEMPERATURE_RETRY` | `0.05` | 失败重试的温度 |
| `ENABLE_THINKING` | `false` | 开思考模式（此前该开关的语义是反的，已修正：关掉时才发 `enable_thinking: false`） |
| `ENABLE_RESPONSE_FORMAT` | `true` | 是否要求 JSON 输出 |

空值或非法值一律回落到默认，不会因为写坏 `.env` 让后台起不来。

三个输出预算默认都是 128K，原因是这类模型的**思考 token 与正文共用同一份预算**：预算给小了，思考吃满就
`finish_reason=length` 截断，正文只剩几百字。现在一旦检测到截断，作业会直接报「输出被截断」并让你调大预算，
不再把半截内容静默写成提示词文件；遇到个别网关拒收 128K，会自动按一半（64K）重试一次。

## Agent 工具

| 工具 | 作用 |
| --- | --- |
| `goofish_status` | 服务、AI、项目、控制台、运行环境状态 |
| `goofish_runtime` | 运行环境状态 / 手动初始化（建 venv、装依赖、布置目录） |
| `goofish_server` | 启动 / 停止 / 重启后台 |
| `goofish_console` | 控制台构建状态 / 触发构建（可顺带重启） |
| `goofish_tasks` | 任务列表 |
| `goofish_task_create` | 建任务（AI 判断或关键词判断） |
| `goofish_task_update` / `goofish_task_delete` | 改 / 删任务（任务需启用后才能跑） |
| `goofish_task_run` / `goofish_task_stop` | 运行 / 停止任务 |
| `goofish_results` | 结果文件列表 / 商品分析预览 |
| `goofish_logs` | 任务日志尾部 |
| `goofish_ai` | AI 网关状态 / 模型列表 / 应用模型 |

调试抓取条数不是工具参数，而是后台环境变量 `SPIDER_DEBUG_LIMIT`（由 ai-goofish-monitor 的
`src/services/process_service.py` 读取），要在启动后台前设置。

### 关键词相关性过滤

搜索列表页阶段会先判断标题跟关键词是否相关，不相关的直接跳过，不打开详情页、不入库——此前「信阳辖
同城安装维修家具卫浴」这类 ¥1 服务贴会把划船机任务的结果页占满。

判定规则：标题开头（前 80 字）出现关键词即放行；开头写明安装/维修/上门/师傅的判为服务贴丢弃；关键词
只出现在几百字之后的服务清单里（SEO 堆词）也丢弃；「划船器」这类换品类后缀的写法视为同义；
「无维修」「没拆修」这类否定说法不算服务，不会误杀正常二手商品。

不想要这套过滤时，在运行时目录的 `.env` 里设 `KEYWORD_TITLE_FILTER=false` 再重启后台即可。


### 市场价位（什么值得买参考价）

结果卡片上除了闲鱼自己的「闲鱼市场均价 / 闲鱼历史低位」，还有两格来自站外比价的
「最近价位 / 历史低价」：输入商品的品牌与型号，去什么值得买搜同款，取最新一条成交记录的价格作为
最近价位、取采样里最低的一条作为历史低价。

- 搜索地址固定带 `channel_id=haojia&v=b&mx_v=b`，只取「好价」频道的商品卡，不混文章。
- 标题匹配按品牌优先（忽略大小写），品牌没命中就用查询里的中文品类词，再不行才退回全部采样，
  返回里的 `matched_by` 记录走的是哪一档。
- 抓过的结果永久保存在 `运行时目录/data/market_price_cache.json`，刷新页面只读缓存、不会重新抓；只有点结果页右上角「获取站外价位」才会重新开浏览器刷新。
- 什么值得买对非浏览器指纹会直接甩腾讯人机验证，所以这里用本机已装的 Edge 有头启动，窗口移到屏幕外
  并静音，不打扰操作；机器上需要有 Edge。
- 结果页右上角的「显示闲鱼价位」开关控制闲鱼那两格是否显示，站外两格不受影响。
- 同城安装、维修、租赁、教程这类服务帖没有市场比价意义，前后端各挡一层（后端 `skip_reason`、
  前端入队前过滤），直接跳过、不开浏览器，卡片上也不显示这两格。

### 卡片信息顺序

商品卡自上而下：AI 提炼的商品名（一次分析时顺带产出 `product_name`，老结果没有就退回原文第一句）→ 当前
售价 → 商品介绍（**闲鱼原文**，两行折叠，点击展开）→ AI 打分与推荐理由 → 价位四格。

卡片上的介绍直接显示 `商品信息.商品标题`：闲鱼搜索列表里标题和卖家描述本来就连成一整段，抓取时原样保存，
所以这里看到的就是卖家自己写的字，不做二次概括。AI 的 `product_intro` 仍然会产出一份，但卡片不再使用它。


## 接入免费模型的步骤

1. 在 Harness 里装好 `dsh-our-free-model`。
2. 打开 **设置 → Our Free Model → 网关设置**，开启网关（渠道模型网关 / 中继）。
   插件会按顺序探测该插件声明的两个 OpenAI 兼容监听器：先 `chanGateway.relay`（页面上的
   「启用网关」），再旧版 `forward` 监听（默认 18899）。任一开启即可。
3. `goofish_ai action=models` 看可用模型，`goofish_ai action=apply model=<id>` 应用。
   推荐带视觉的免费模型，例如 `our-free-model/nemotron-3.5-super-vl-free`。
4. 插件把三项写进 ai-goofish-monitor 的 `.env` 并重启后台：

   ```dotenv
   OPENAI_BASE_URL=http://127.0.0.1:<网关端口>/v1
   OPENAI_API_KEY=<网关 Key>
   OPENAI_MODEL_NAME=our-free-model/nemotron-3.5-super-vl-free
   ```

> **免费车道的额外前置**：`our-free-model/*-free` 系列由 dsh-our-free-model 通过本机 **Bun**
> 转发。没装 Bun 会返回 502 并提示「需要本机 Bun」：`npm i -g --allow-scripts=bun bun`。
> 非免费车道模型（如 `cline/nvidia/nemotron-3.5-super-vl`）不需要 Bun。

## 使用方式

- **侧边栏面板**：左侧「闲鱼免费监控」→ 服务状态与启停、完整控制台入口、AI 模型下拉、任务列表
  （运行/停止/看日志）、结果文件。每 5 秒自动刷新。
- **需求沟通页**：控制台左侧「需求沟通」→ 写下想买什么（可填类目、追问轮数），点「开始追问」，
  AI 一轮问几个关键问题；逐轮回答后它会把需求收敛成一段"需求说明"，你可以直接编辑。
  接着在下方填【提示词文档名称】（留空自动命名），点「生成提示词」，看五步进度与每步耗时；
  完成后拿到文件名，点「拿这份提示词去创建任务」会跳到任务管理页并自动打开创建框、预选这份提示词。
  同一页面下方是提示词库，可查看/修改已有提示词。
- **建任务**：任务管理页 → 新建 → 选【判断模式】与【提示词】。AI 判断模式必须选一份提示词；
  关键词模式不用选（下拉会禁用）。提交即建任务，不会再有等待生成过程的中间状态。
- **AI 参数**：控制台「系统设置 → AI」→ 上方是地址 / Key / 模型 / 代理，下方是思维等级、上下文窗口、
  三个阶段的最大输出 Token 与温度、三个开关，以及一行"当前生效"摘要（模型 / 第几次加载 / 客户端是否就绪）。
  点「保存」立即生效（调 `/api/settings/ai/reload` 热加载），点「重新加载运行时」只是重读 `.env`。
- **完整 Vue 控制台**：`http://127.0.0.1:8848/`（端口取 `serverPort`）。内置了预构建版本，
  装完直接能开；任务、结果、日志、设置都在这里。
- **对话里**：直接说「建一个监控 MacBook Air M1、2500-3500 的任务并跑一次」，模型会调用对应工具。

## 截图

### 1. Harness 里的面板 + 完整控制台

左侧是插件注册的「闲鱼免费监控」面板，内嵌的是插件托管的 ai-goofish-monitor 控制台
（`http://127.0.0.1:8848/dashboard`）：任务量、已扫描商品、AI 推荐数、价格曲线、实时动态。

![Harness 侧边栏面板与完整控制台](docs/screenshots/01-harness-panel.png)

### 2. 服务状态卡

地址、端口、PID、项目目录、日志文件、完整控制台链接（「可直接打开」）、AI 模式、
AI 模型、网关端口，以及启动/停止/构建前端三个动作。

![插件面板的服务状态卡](docs/screenshots/03-service-status.png)

### 3. AI 模型选择

模型下拉直接列出 dsh-our-free-model 网关返回的全部模型；选中后点「应用到项目」，
插件会写入 `.env` 并重启后台。下方是监控任务表（运行/停止/日志）与结果文件列表。

![AI 模型下拉、监控任务与结果文件](docs/screenshots/02-ai-models.png)

## 前置条件

- **Python 3.10+**（唯一必须自己准备的东西）。插件自己找解释器：`python` 不存在也没关系，
  会继续试 `python3`、`py -3` 以及 Homebrew / `/usr/local` / `/usr/bin` 下的常见位置。
  依赖由插件装进专属 venv，不污染全局环境。
- **Node.js + npm**：只在构建 Vue 控制台时需要。首次构建缺依赖时插件会自动 `npm install`；
  没装 Node 也能用后台 API 和侧边栏面板，只是没有完整的 Web 控制台。
- **闲鱼登录态**：需要用上游的 Chrome 扩展（`upstream/chrome-extension/`）导出一次，
  放进运行时目录的 `state/` 下。**没有登录态时服务照样能启动**，任务列表、结果、日志都能看，
  只有真正跑抓取任务会报“未找到登录状态文件”。
- **Playwright 浏览器**：首次抓取时若缺浏览器，执行
  `runtime/venv/Scripts/python -m playwright install chromium`（或用系统已有的 Chrome/Edge，
  上游默认走系统浏览器，通常不必额外下载）。
- 商品分析默认读图片，必须用**支持视觉**的模型。

## 安全说明

- 后台服务只绑定本机回环；插件的 API 走 Harness 同源路由，并用与 Harness `/api` 相同的准入校验
  （`connection.requestRejection`），不额外暴露到局域网。
- 网关 Key 只写进运行时目录的 `.env`，插件的状态接口只返回掩码。
- 本插件**不修改** dsh-our-free-model 的设置；开启网关要你在它自己的设置页操作。
- 虚拟环境与工作目录都在 `<DSH_HOME>/dsh-free-xianyu-pro/` 下，不写入系统 Python、不改 `upstream/`。

## 常见问题

**后台报「Python runtime is not ready」/「backend stopped before becoming healthy」？**
多半是没找到可用的 Python 3.10+ 解释器（或 venv 没建完）。`goofish_runtime action=status`
会返回 `interpreter` 和 `triedInterpreters`，直接说明试过哪些命令、各自为什么不可用；
`<DSH_HOME>/dsh-free-xianyu-pro/backend.log` 里也能看到同样的失败原因。
把 `pythonPath` 填成解释器绝对路径（例如 `/opt/homebrew/bin/python3`）再
`goofish_runtime action=setup` 即可；留空则继续自动探测。

**装完没网，自动装依赖失败？**
把 `autoProvision` 设为 `false`，联网后再手动 `goofish_runtime action=setup`。
已装好的 venv 有指纹记录，不会重复安装。

**控制台打开是 500 / 空白？**
`upstream/dist` 里内置了预构建版本，正常可直接打开。若被你自己清掉，重新
`goofish_runtime action=setup` 即可恢复；想用自己的前端就提供 `web-ui/` 源码后
`goofish_console action=build restart=true`。

**跑任务报「未找到登录状态文件」？**
闲鱼登录态还没有。用 `upstream/chrome-extension/` 导出一次 JSON，放进
`<DSH_HOME>/dsh-free-xianyu-pro/runtime/app/state/`。**这不是启动失败**——服务、面板、结果、日志
在无登录态时都正常。

**抓取报浏览器相关错误？**
上游默认走系统 Chrome / Edge；两者都没有时安装 Playwright 浏览器：
`<DSH_HOME>/dsh-free-xianyu-pro/runtime/venv/Scripts/python -m playwright install chromium`。

**升级插件后数据会丢吗？**
不会。重新部署只覆盖 `runtime/app/` 里的**代码**（`src/`、`spider_v2.py`、`dist/`），
`jsonl/`、`logs/`、`images/`、`state/`、`prompts/` 都保留。

**怎么跟随上游更新？**
内置副本是快照。要么重新同步 `upstream/`，要么设 `useBuiltinRuntime: false` +
`projectRoot` 指向你自己维护的 checkout。

**`dsh plugin add` 报了 pnpm / 写锁相关的错误？**
说明 Harness 还开着。先完全退出桌面程序（包括托盘），再执行命令。另外这条命令走的是
pnpm，需要机器上有 pnpm；桌面版自带一份，`dsh web` 启动的场景则需要你自己装。

**从 `link:` 换成 `github:` 安装，报依赖冲突？**
同一个包不能同时有两种来源。先移除再装：

```bash
dsh plugin --profile desktop remove dsh-free-xianyu-pro
dsh plugin --profile desktop add github:Fouxiuan/dsh-free-xianyu-pro
```

## 开发与自测

```bash
# 语法检查
node --check index.js
node --check client.js
node --check lib/*.js

# 纯逻辑自测（不需要真实网关 / 后台 / 网络）
node client.selftest.mjs              # 浏览器半身：插槽注册契约
node lib/runtime.selftest.mjs         # 运行环境状态判定
node lib/frontend.selftest.mjs        # 前端构建状态判定
node lib/gateway.selftest.mjs         # 免费模型网关发现与环境写入
node lib/goofish-api.selftest.mjs     # HTTP 客户端；设 GOOFISH_TEST_BASEURL 时跑真实接口
```

浏览器半身只做两件事：注册 `sidebar.panellist`（图标）和 `main`（面板），写法与
`dsh-context`、`dshmarket` 一致；`apply()` 全同步、所有注册都包在 try/catch 里，页面请求失败只显示在
面板内，不会阻塞 Harness 的 `web boot`。

## 许可证

[MIT](LICENSE) © 2026 Fouxiuan

`upstream/` 内置了 ai-goofish-monitor 的源码与构建产物，遵守其 **MIT** 许可
（Copyright (c) 2025 dingyufei615）；`dsh-our-free-model` 是运行时依赖的另一个插件，
本仓库不包含它的代码，许可见其仓库声明。完整第三方归属见 [NOTICE.md](NOTICE.md)。
