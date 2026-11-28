
## 第2次应用失败复盘（第3轮修复）
- 根因1（流程）: 第2轮"修复构建"实际失败了（verify_bundles 的 param 检查有个尾随空格假阳性），
  但当时命令用 `build.py | grep | tail` 管道掩盖了退出码，app-patched.asar 根本没重打包，
  用户装上的仍是第1轮的坏包（renderer locale2 + 丢 integrity）。md5 与第1轮相同是铁证。
  修复: 检查逻辑 rstrip；build 一律检查退出码（build-log.txt）。
- 根因2: 原 asar 每个文件都带 per-file integrity（SHA256+4MiB blocks），Electron 开 fuse 时
  读取也会校验；旧打包器把 integrity 条目丢了。修复: pack_asar.py 为所有打包文件计算
  integrity（空文件=1个空块，与原版行为一致）。
- 验证: 新 asar 内 renderer=locale ✓ main=locale2 ✓ integrity 全带 ✓（直接从 asar 读出验证）
- 新产物: app-patched.asar md5=628ff57f89e7, Vibe.exe.patched 嵌入哈希 94e6c5c8...
