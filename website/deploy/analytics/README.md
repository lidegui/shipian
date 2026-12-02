# 拾片运营统计

采用 Umami 3.5.0 + PostgreSQL 16，自托管在 `/srv/apps/analytics/`，与官网静态目录分开。版本和配置可审阅；密码、签名密钥、数据库目录和备份仅保存在服务器 `shared/` 中，不进入 Git。

## 打开后台

Mac 上双击本地 `releases/打开统计后台.command`，或运行：

```sh
bash website/deploy/analytics/open-dashboard.sh
```

这个脚本通过 SSH 将服务器的 `127.0.0.1:3001` 转发到本机 `127.0.0.1:3400`，随后打开浏览器。后台地址为 http://127.0.0.1:3400/ 。账号信息在本机私有文件 `releases/analytics-admin-access.json`（权限 600），不要上传或分享。默认账号密码已替换为随机密码；后台不开放公网登录入口，避免当前 HTTP IP 访问传输登录凭据。

已有 SSH 钥匙串配置；如果钥匙串锁定，需要先在 Mac 解锁。域名接入 HTTPS 后，可另行配置分析后台的独立域名，并保留应用自身登录认证。

## 看什么

后台有两个站点：**拾片官网 · 正式运营** 和 **拾片官网 · 验收测试**。日常查看正式站点，以及预设的“拾片 · 增长与转化”看板：

- 访问量、估算访客、访问趋势、来源、设备和操作系统。
- 3 个目标：安装包链接点击、打开微信二维码、打开反馈草稿。
- 2 个有序漏斗：访问 → 查看下载区 → 点击安装包；访问 → 打开二维码 → 点击保存。
- 推广渠道/活动（UTM）与事件排行。事件详情可按 `platform`、`placement`、`version` 等属性拆分。

漏斗窗口为同一会话 30 分钟内按顺序发生的事件。目标/访客数与事件次数含义不同；重复点击会增加事件次数。估算访客不等于真实人数，脚本被屏蔽、网络失败或隐私偏好关闭都会造成漏记。可见停留里程碑也不代表用户持续专注观看。

**不要把点击安装包当成下载完成或安装成功，不要把打开/保存二维码当成已扫码或加好友，不要把打开反馈草稿当成已提交反馈。** 桌面应用尚未接入激活或留存埋点。

## 推广链接规范

例如：

```text
http://1.15.67.220/shipian/?utm_source=wechat&utm_medium=private_share&utm_campaign=launch_202612&utm_content=profile
http://1.15.67.220/shipian/?utm_source=xiaohongshu&utm_medium=social&utm_campaign=launch_202612&utm_content=post_01
```

四个参数只接受 1–80 位字母、数字、点、下划线、短横线。不要填写姓名、手机号、微信号或其他个人信息。同一活动统一命名，让看板可以按渠道和内容比较下载/联系意向。其他查询参数、锚点和来源路径不会进入统计。

## 事件字典

| 事件 | 时机 | 允许的属性 |
| --- | --- | --- |
| landing_view | 统计脚本载入成功，一次页面访问 | version |
| download_entry_click | 点击首页/导航进入下载区 | placement |
| download_section_view | 下载标题实际进入可见区域，每次页面一次 | 无 |
| download_click | 点击 Windows/Mac 安装包链接 | platform, version, placement |
| release_open / source_open | 打开发行页/源码页 | placement（发行页） |
| contact_open | 用户打开微信二维码弹窗 | placement |
| wechat_qr_download | 点击保存二维码 | 无 |
| feedback_open | 打开反馈表单 | placement |
| feedback_draft_open | 点击打开 GitHub 草稿入口 | kind |
| feedback_copy | 点击复制反馈内容后的结果 | kind, result |
| demo_engaged | 用户主动观看、暂停、播放或选择步骤 | action, step |
| demo_cycle_complete | 可见区域中的自动演示首次完成；循环不重复上报 | 无 |
| section_view | 功能、步骤、下载、FAQ、联系标题进入可见区域 | section |
| scroll_depth | 滚动到 25/50/75/90%，每页每档一次 | depth |
| engagement | 页面可见停留达到 30/60/120 秒，每页每档一次 | seconds |

所有自定义事件额外包含官网 revision，便于对比不同网站版本；安装包 version 单独表示桌面程序版本。

Umami 原生 pageview 单独统计。锚点跳转不增加页面浏览量。自动演示逐帧、循环次数不刷事件。官网本地预览默认不采集，统计失败不阻塞下载或表单交互。

## 隐私与验收

- 仅使用自己的统计服务，不设置广告 Cookie、不录屏、不识别个人 ID，不采集反馈正文、微信链接、用户分享内容。
- `analytics-policy.js` 对事件名、属性名、属性值和 URL 做允许列表过滤；`npm run website:test` 验证令牌、表单文字等被丢弃。
- 尊重浏览器 DNT/GPC；官网隐私说明可关闭当前浏览器统计。
- 使用 `?analytics_test=1` 验收；所有数据进入独立 QA 站点，不混入正式数据。此参数不会被保留到统计 URL。
- 后台的自动遥测关闭，会话回放和错误采集不启用。Umami 不存明文 IP，Caddy 常规访问日志独立用于维护。

## 服务与备份

```sh
cd /srv/apps/analytics
sudo docker compose --env-file shared/.env -f compose.yaml ps
sudo docker compose --env-file shared/.env -f compose.yaml logs --tail 80 umami
sudo systemctl status analytics-maintenance.timer
```

- 数据库不映射公网端口；后台只绑定回环地址。Umami 和 PostgreSQL 分别限制为 1 GiB / 512 MiB，并配置健康检查和日志轮转。
- 公网只放行 `/telemetry/script.js`（GET/HEAD）和 `/telemetry/api/send`（POST、同源 Origin、请求体上限 16 KB），后台 API 和登录页不经过公共路由。
- 每日 04:15 起（服务器时区，随机延迟最多 5 分钟）执行维护：删除 180 天前的事件明细，再做完整数据库备份。滚动保留约 14 天本机备份，文件权限私有。会话元数据由 Umami 保存。
- 备份位于 `shared/backups/umami-*.sql.gz`。本机备份用于误操作恢复，仍应根据业务重要性另配异机备份。

恢复示例（维护期间先停 Umami，恢复后再启动；会覆盖目标数据库，需选准备份并确认）：

```sh
# 先在独立测试数据库验证备份，再执行正式恢复。
gzip -dc shared/backups/SELECTED_BACKUP.sql.gz | sudo docker compose --env-file shared/.env -f compose.yaml exec -T db psql -U umami -d umami
```

后续其他网站在同一后台新增站点，每个项目使用独立 website ID；域名变化时同步修改官网 `config.js` 的域名允许列表、Umami 站点域名和 Caddy 采集接口的 Origin 条件。

参考：[Umami 安装](https://docs.umami.is/docs/install)、[事件与跟踪配置](https://docs.umami.is/docs/tracker-configuration)。
