# PermitMCP

<!-- mcp-name: io.github.qinpei-dev/permit-mcp -->

![PermitMCP — Human approval for MCP tool calls](docs/social-preview.png)

[English](README.md) · [中文](README_CN.md) · [v0.6.0](https://github.com/qinpei-dev/permit-mcp/releases/tag/v0.6.0)

PermitMCP 是一个本地 MCP 工具调用网关。你可以指定哪些工具允许 Agent 直接调用，哪些必须由人审批，哪些一律禁止。网关在本机检查规则，无需模型或 API 密钥。

## 试着让 Agent 删除备份

建议使用 Python 3.11 及以上版本和新的虚拟环境。[演示程序](examples/approval_demo.py) 会启动真实的 stdio 网关和模拟工作区。工具只在临时目录记录调用，不会删除备份或对外发布内容。

```bash
git clone --branch v0.6.0 https://github.com/qinpei-dev/permit-mcp.git
cd permit-mcp
python -m pip install -r requirements.txt
python -m examples.approval_demo
```

输入 **y** 批准发布草稿，直接按 **回车** 则拒绝。演示会代你运行审批命令，并核实上游工具实际执行了几次。

```text
BLOCKED  delete_backup(latest)    0 upstream calls
PENDING  publish_draft(release-notes)    0 upstream calls
Approve simulated publication of release-notes? [y/N] y
SUCCESS  publish_draft(release-notes)    1 upstream call
REPLAY   no new execution               1 upstream call total
```

## 接入自己的 MCP 服务

```bash
python -m pip install "git+https://github.com/qinpei-dev/permit-mcp.git@v0.6.0"
```

1. 从一个可信的本地 stdio 服务中选择工具，在[配置文件](examples/time-server.json.example)里分别设置放行（`allow`）、送审（`review`）或拒绝（`deny`）。未配置的工具和不符合参数格式的调用会被拦截。
2. 在 MCP 客户端中启动 `permit-mcp`，用绝对路径设置 `PERMITMCP_UPSTREAM_CONFIG` 和 `PERMITMCP_DB`。不要设置 `PERMITMCP_UPSTREAM_APPROVAL_TOKEN`，这样 Agent 会话中就没有上游审批工具。
3. Agent 使用 `upstream_call` 提交请求。需要审批时，在另一个终端运行 `permit-mcp-approvals --db DB_PATH list`，核对参数后按操作 ID 批准或拒绝。Agent 再使用同一 ID 调用 `upstream_resume`。

[完整接入步骤和审批命令](docs/external-upstream-cn.md) · [v0.6.0 更新记录](CHANGELOG.md)

## 使用边界

SQLite 保存审批记录，重启后仍可继续。待审批和已批准的请求从创建起一小时后过期。恢复执行前重新检查策略，同一请求最多执行一次。执行中断后不会自动重试。

数据库保存了请求参数，请限制访问权限。能以审批者身份执行系统命令的 Agent 也能自行调用审批命令。需要强隔离时，请分开系统权限。网关不会隔离上游程序，也无法拦截绕过网关直接发给上游的请求。当前版本适用于本机单用户场景。

[早期演示、可选 JEV 路由与 HTTP API](docs/legacy-cn.md) · [安全说明](SECURITY.md) · [贡献指南](CONTRIBUTING.md) · [MIT 许可证](LICENSE)
