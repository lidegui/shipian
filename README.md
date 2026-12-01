# 拾片 · 视频下载

独立的 macOS / Windows 小工具，聚焦一件事：把分享链接变成本地视频。

支持 B站、抖音、小红书单个视频。手机短链和电脑端 `xiaohongshu.com` / `rednote.com` 分享链接均支持；标题、表情、口令、引号不必手动删除。必要的分享参数会保留。

粘贴完整分享文字 → 解析 → 选择当前视频提供的清晰度、字幕 → 下载。默认保存到下载文件夹，也可更改并记住目录。下载完成可在文件夹中显示；同名视频自动编号，不覆盖原文件。支持取消，临时文件在任务结束后清理。

当前字幕适配接入 B站解析器返回的轨道；抖音和小红书暂未接入独立字幕解析。字幕仅指平台公开提供、可单独获取的 SRT/VTT 轨道；选中后与视频一起保存。不做语音识别，不提取画面内字幕。部分平台或作品需要登录才能读取字幕，未获取到不等于视频从未有字幕。当前没有账号登录功能，遇平台限制会提示失败。

抖音访客网页解析需要系统安装 Microsoft Edge 或 Google Chrome；工具使用全新的临时上下文，不读取个人浏览器资料。Windows 通常已有 Edge；macOS 可安装 Edge 或 Chrome。不把整套 Chromium 打进安装包。

## Windows 安装

从本仓库的 [Releases](https://github.com/lidegui/shipian/releases) 下载 Windows x64 的 `setup.exe` 并安装。无需安装 Python 或 FFmpeg；抖音解析需要 Edge 或 Chrome。测试安装包未签名。

后续修改推送到 `main` 后，GitHub Actions 会重新构建；也可在 Actions → Windows installer → Run workflow 手动启动。每次构建的安装包和 SHA-256 校验文件保存在对应运行的 Artifacts 中（保留 30 天），版本发布的文件则保存在 Releases。私有仓库的源码、构建产物和版本下载均需账号访问权限。

独立 Git 仓库位于 VReader 工作区的 `tools/video-downloader/`；其远程仓库为 `https://github.com/lidegui/shipian.git`。

## 开发

Node 22+、Rust/Tauri 2 编译环境、Python 3.12。主应用 VReader 无需修改。

```sh
cd shipian
npm ci
python3 -m venv engine/.venv
# Windows: engine/.venv/Scripts/python.exe
engine/.venv/bin/python -m pip install -r engine/requirements.txt
npm run desktop
```

FFmpeg 由 imageio-ffmpeg 的平台 wheel 提供，不要求用户自己安装。开发版找本目录的 Python 环境，发布版使用打包组件。

```sh
engine/.venv/bin/python -m unittest discover -s tests -v
engine/.venv/bin/python scripts/bundle_engine.py
npm run desktop:build
# macOS 本地测试包：完整 ad-hoc 签名并生成 ZIP
python3 scripts/package_macos.py
```

Windows 上将 Python 路径换成 `engine/.venv/Scripts/python.exe`。编译须在各自系统运行；独立仓库的 `.github/workflows/windows.yml` 会在推送 main 或手动运行时，使用 Windows x64 runner 生成 NSIS 安装包。包含离线测试、独立下载组件和内置 FFmpeg 的运行检查。构建成功不等同真实用户电脑上的平台下载与播放器验收。

PyInstaller 组件包含 Python、解析器、Playwright 驱动和 FFmpeg，但不包含浏览器。UI 使用系统 WebView，不捆绑 Electron。界面轻量，媒体组件仍会占用一定安装空间。

## 实现边界

- 当前一次处理一个视频；不做批量采集、账号管理、项目管理或 AI。
- 清晰度来自实际视频流，显示分辨率和编码，同分辨率/编码选最高可用码率。默认优先 H.264；H.265/AV1 在部分播放器兼容性有限。
- 下载时重新解析以刷新临时地址，所选档位消失会报错，不偷偷降低画质。
- B站分离音视频由 FFmpeg 合并；输出 MP4，保留原编码，避免无谓转码。
- 字幕单独保存，保持平台时间轴。不将弹幕当字幕。
- 文件在目标目录的独立临时子目录下载，验证可解码后才移入最终位置。校验实际分辨率及首秒的音视频解码，不等同全片完整性审计。
- 会话、原始网页、临时 CDN 地址不存入前端或历史清单。下载历史仅限本次打开，保存位置记在本机。
- 解析器/网页结构会变动，当前三个样本跑通不代表三平台所有内容可用。
- macOS 测试 ZIP 使用本地 ad-hoc 签名但未公证、Windows 默认未签名，公开发布前需补签名和实机验收。

解析器参考 [yt-dlp](https://github.com/yt-dlp/yt-dlp) 与公开分享页适配，浏览器驱动使用 [Playwright](https://github.com/microsoft/playwright)。发布前随包提供第三方许可（尤其 FFmpeg 平台 wheel 的许可信息、yt-dlp、Playwright、Python），不能只按工具自己的源码许可判断整个安装包。

## 宣传官网

一页式官网位于 [website/](website/README.md)，包含产品演示、系统识别下载入口、FAQ 和 GitHub 反馈草稿。运行 `npm run website:dev` 本地预览；`npm run website:build` 生成可部署到自有域名的静态文件。下载与反馈地址集中在 `website/config.js`。

仓库现已按作者决定公开，访客可直接从 GitHub Releases 下载 Windows 与 Mac 安装包。
