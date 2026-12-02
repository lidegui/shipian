# 腾讯云部署记录

官网访问地址：http://1.15.67.220/shipian/ （IP 首页跳转到此路径）。

## 项目管理

复用服务器已有 Caddy，未安装第二套 Web 服务。公网入口为 80；原有服务配置及其本地监听保持原样。Caddy 使用 systemd 管理，随服务器启动。

| 用途 | 服务器路径 |
| --- | --- |
| 全机项目清单 | /srv/apps/README.md |
| 拾片运维说明 | /srv/apps/shipian/README.md |
| 发布版本 | /srv/apps/shipian/releases/ |
| 当前版本链接 | /srv/apps/shipian/current |
| 持久数据预留 | /srv/apps/shipian/shared/ |
| 公网 IP 入口 | /etc/caddy/sites/public-ip.caddy |
| 拾片路由 | /etc/caddy/routes.d/shipian.caddy |
| 公网网关日志 | /var/log/caddy/public-ip-access.log |

当前发布版本 `20261202-growth-v1.1`，增加微信联系入口和自托管匿名统计；上一版 `20261202-demo-v2` 保留用于回滚。日志按 10 MiB 滚动，保留 5 份。

后续项目使用 `/srv/apps/<项目名>/` 和独立路由文件。IP 阶段按 `/<项目名>/` 分流；备案后添加域名站点配置和 HTTPS。动态应用使用独立 systemd 服务或 Compose 项目，仅监听本地地址，再由 Caddy 转发。不要用新项目的配置覆盖主 Caddyfile 或既有站点。

## SSH

本机已配置 `tencent-web` 别名。Mac 使用系统自带 SSH（支持钥匙串）：

```sh
/usr/bin/ssh tencent-web
```

本机终端执行以下命令，输入口令后将其保存到 macOS 钥匙串；不将口令写入文件或服务器：

```sh
/usr/bin/ssh-add --apple-use-keychain ~/.ssh/id_ed25519
```

连接配置限定本服务器，启用 UseKeychain、AddKeysToAgent。若钥匙串被锁定，系统仍可能要求解锁。

## 更新与回滚

1. 在仓库运行 `npm run website:build`。
2. 将 `website/dist/` 中的内容打包上传，在服务器新建 `releases/<新版本>/` 解压。目录权限 755、文件 644，确保 Caddy 可读；不要把密钥、环境文件或后台源码放进站点目录。
3. 先验证新版本文件，再用临时符号链接和 `mv -Tf` 原子替换 `current`。保留上一版本以便回滚。仅静态文件变化无需重载 Caddy。
4. 核对首页及 style.css、site.js、config.js、assets/icon.svg 返回 200；站点文件应与本地构建校验一致。
5. 回滚时将 `current` 切回上一版本目录。

如果修改路由配置，先执行 `sudo caddy validate --config /etc/caddy/Caddyfile`，通过后再执行 `sudo systemctl reload caddy`。

安装包继续由 GitHub Releases 提供，服务器只托管轻量静态官网。当前为 HTTP 访问；域名接入后配置 HTTPS。HTTP 下浏览器可能禁用自动复制，反馈框已提供完整文本供手动复制。

运营统计独立放在 `/srv/apps/analytics/`，通过 SSH 通道访问后台，公网仅开放采集接口。见 [统计后台说明](analytics/README.md)。
