# 本机 COS 运维

本机维护者的共享入口是 `~/.config/tencent-cos/README.md`，使用前阅读。唯一凭据文件为 `~/.config/tencent-cos/cos.env`；在单次子 shell 中加载，rclone 使用环境远端 `cos`。不要打印、复制、持久化到其他文件或提交凭据；不要输出环境或鉴权调试信息。其他机器、云端聊天不会自动获得此能力。

允许桶内 list/get/put/delete；自测仅处理 `_agent-smoke/` 下本次创建的随机对象并清理。禁止删桶、改桶 ACL/策略、开公有读；不得尝试越权操作来验证权限。业务必须明确自己的前缀，不改共享全局配置来影响其他项目。

公网工作进程不得使用整桶 Agent 凭据；使用应用专用身份与受限前缀。当前 Web 部署方案和资源评估见 `website/deploy/WEB-RESOURCE-REVIEW.md`，区分实测结果、预算和未实现限制。
