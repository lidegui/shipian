# 拾片官网

一页式静态官网，无运行时框架依赖或外部字体；匿名统计由独立自托管 Umami 服务提供。源文件可直接部署到自己的域名；无需启动拾片桌面应用。

## 本地查看

在仓库根目录运行 `npm run website:dev`，打开 http://127.0.0.1:1440/ 。如果 Windows 没有 `python3` 命令，可改用：

```sh
python -m http.server 1440 --bind 127.0.0.1 --directory website
```

也可以直接打开 `website/index.html`；复制反馈功能需要 localhost 或 HTTPS 安全上下文。

## 构建与部署

```sh
npm run website:build
```

将 `website/dist/` **里面的全部文件**上传到域名对应的静态网站目录。兼容 Nginx、Cloudflare Pages、GitHub Pages 或其他静态托管，构建产物也可部署在子目录。此命令只复制官网文件，不包含桌面源码、安装包、开发文档或本机数据。

例如 Nginx 网站配置中的核心部分：

```nginx
root /var/www/shipian;
index index.html;
location / {
    try_files $uri $uri/ =404;
}
```

域名 DNS、HTTPS 证书按所选托管服务设置即可。官网没有自动发布到任何域名。

## 更新版本

修改 `config.js` 中的版本号、下载地址、文件大小、校验文件和反馈地址，然后重新构建。`index.html` 保留无 JavaScript 的备用下载入口，发布新版本时也应同步这些备用地址和版本号。

当前公开发行页：https://github.com/lidegui/shipian/releases/tag/v0.1.1

- Windows：x64 EXE 安装程序。
- macOS：Apple Silicon ZIP。浏览器无法可靠判断 Mac 芯片，首页 Mac 按钮先定位到下载区说明，避免给 Intel Mac 自动下载安装包。
- 移动端/未知系统：展示两个桌面版本，无自动下载。
- 所有下载均由用户点击触发，本站不会进入页面就下载。
- 当前程序未完成 Windows 代码签名 / macOS 公证；页面已说明。

## 产品演示、联系与反馈

演示由 HTML/CSS/JS 构成，进入可见区域后自动循环播放（约 18 秒一轮）：模拟粘贴分享文字、解析视频、展开画质并选中 1080p、显示下载进度和成功提示。点击任一步骤后保持手动查看，滚动或切回页面不会自动恢复，点击播放按钮可重新开始。移出可见区域或切到后台时暂停；系统开启减少动态效果时默认静态分步展示。演示不是下载测速，也不在官网解析用户视频。

“微信联系作者”弹窗只公开经裁切、去元数据并校验扫码内容一致的二维码；原始截图不进入仓库。

反馈表单只生成 GitHub issue 草稿，用户登录后自行确认提交。复制按钮可不登录使用。没有后台存储，不会自动创建 issue。

`assets/social.svg` 是可编辑分享封面源图。正式域名上线后，如需社交卡片，可将其导出为 PNG，修改 `og:image` 为该 PNG 的域名绝对地址，并添加对应的 `og:url`；当前没有填入虚构的域名。

## 验证记录

官网构建和 JavaScript 语法检查通过；浏览器验证桌面/窄屏布局、演示、反馈和原生 FAQ 展开。下载文件由 GitHub Releases 提供，仓库公开后无需 GitHub 账号即可下载；GitHub issue 提交仍需登录。

## 运营统计

详见 [统计后台与事件字典](deploy/analytics/README.md)。后台配置与网站发布分开管理，验收数据进入独立 QA 站点。
