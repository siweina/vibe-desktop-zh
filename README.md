# Mistral Le Chat Desktop 汉化补丁（Vibe Desktop zh-CN）

给 **Mistral Le Chat 桌面应用（Vibe Desktop，Windows 版）**注入完整的简体中文界面：
菜单栏、托盘、设置窗口、命令面板、代码会话（Vibe）界面等，共 **8,298 条**界面文案。

- 不修改任何原始文件的语义逻辑：以官方 i18n 机制"新增一门语言"的方式注入；
- ASAR 完整性校验保持开启且通过（exe 内嵌哈希同步更新、逐文件哈希重新计算）；
- 聊天主界面（Le Chat 网页部分）语言由网页自身决定，不在本补丁范围内。

> ⚠️ 前置要求：Node.js ≥ 20、Python ≥ 3.10。

## 快速使用

```bat
:: 1. 备份并提取当前安装的应用（首次）
cd vibe-desktop-zh
python tools\extract_asar.py "%LOCALAPPDATA%\Programs\le-chat-desktop\resources\app.asar" app-extracted
copy "%LOCALAPPDATA%\Programs\le-chat-desktop\resources\app.asar" app.asar.orig
copy "%LOCALAPPDATA%\Programs\le-chat-desktop\Vibe.exe" Vibe.exe.orig

:: 2. 构建（提取英文词表 → 生成中文语言包 → 打补丁 → 重打包 → 全套校验）
python tools\build.py

:: 3. 更新 Vibe.exe 里的 ASAR 完整性哈希
python tools\patch_exe.py app.asar.orig app-patched.asar Vibe.exe.orig Vibe.exe.patched

:: 4. 部署（关闭应用 → 替换 → 重启；失败自动回滚）
apply_patch.cmd
```

回滚：`restore_patch.cmd`。

应用更新后补丁会被官方安装包覆盖，重新执行第 1–4 步即可
（第 1 步从新的 app.asar 重新提取；英文词表结构若有变化，翻译会按缺省值回退英文，不会崩）。
新版本的增删改词条可用 `python tools\diff_en.py <名> <旧英文.json> <新英文.json>` 圈定范围
（旧的英文词表先备份），翻译后用 `python tools\merge_batches.py <批次目录> <批次名…>` 合并进词典。

## 语言如何生效

外壳语言按以下顺序解析（均为官方原有逻辑）：已保存设置 → 系统语言 → 聊天页面语言（cookie 同步）。
系统为中文或聊天页面设置为简体中文时，界面自动为中文；也可以直接改
`%APPDATA%\le-chat-desktop\config.json` 里的 `"locale": "zh"`。

## 工作原理

| 文件 | 作用 |
|---|---|
| `tools/extract_asar.py` | 解包 app.asar（无第三方依赖） |
| `tools/extract_en.js` / `extract_spa_en.js` | 从 bundle 提取英文词表（872 / 5382 / 2044 条） |
| `tools/diff_en.py` / `merge_batches.py` | 版本升级时 diff 新旧英文词表、合并批次译文 |
| `translations/shell.json` 等 3 份 | 中文对照词典（核心资产，欢迎 PR 补译/纠错） |
| `tools/gen_chunks.js` / `gen_spa_chunks.js` | 由词典生成 4 个语言包 chunk |
| `tools/patch_bundles.py` | 11 处接线补丁（bundle 按内容自动定位）：语言列表 + 加载表 + `zh-CN` 归一化 + 未翻译目录的空值保护 |
| `tools/pack_asar.py` | 重打包 asar（重算逐文件 SHA256 + 4MiB 分块完整性） |
| `tools/patch_exe.py` | 替换 exe 内嵌的 asar 头哈希，使完整性校验继续通过 |
| `tools/verify_*.py` / `check_translation.py` | 语法 / 结构 / 占位符 / 字节级校验 |

### 风险须知

1. **Vibe.exe 的数字签名会失效**（内嵌哈希被替换，长度不变、结构合法）。本地已安装应用不受影响，但请知悉。
2. 自动更新会覆盖补丁，需要重跑构建。
3. 本项目只分发补丁工具与词典，不分发任何 Mistral 原始程序文件。
4. 词表里少数拿不准的译法（功能名等）在 `translations/` 中可直接修改后重跑 `build.py`。

## 范围说明

- ✅ 桌面外壳：菜单、托盘、通知、关于、更新提示
- ✅ 桌面 SPA：设置窗口、命令面板、代码会话（Vibe）界面、工作区/分享
- ❌ 聊天主界面：远程 Le Chat 网页，语言跟随网页/账号行为
- ❌ date-fns/CLDR 本地化数据：日期格式化跟随系统，无需翻译

## 许可

工具代码 MIT；翻译词表 CC BY 4.0。与 Mistral AI 官方无关，仅供学习交流。
