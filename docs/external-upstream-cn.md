# 接入本地 stdio 服务 · v0.7.0

## 安装

在 Python 3.11 或更新版本的虚拟环境里安装网关和一个独立的时间服务。

```bash
python -m pip install "git+https://github.com/qinpei-dev/permit-mcp.git@v0.7.0"
python -m pip install mcp-server-time==2026.8.18
```

将[配置样例](../examples/time-server.json.example)保存为私有 JSON 文件。运行 `python -c "import sys; print(sys.executable)"`，把输出的绝对路径填入 `command`。Windows 路径可用正斜杠。由本机服务所有者指定程序、参数和工具规则。上游配置里的 `env` 将目标变量名映射到本机已有的变量名，本例可留空。

## 配置 MCP 客户端

将下面两个占位符替换为绝对路径。为每个上游单独指定一个 SQLite 文件，放在有写入权限的私有目录。若客户端找不到 `permit-mcp`，请填写已安装的可执行文件绝对路径。保持 `PERMITMCP_UPSTREAM_APPROVAL_TOKEN` 未设置。

```json
{
  "mcpServers": {
    "permit-mcp": {
      "command": "permit-mcp",
      "args": [],
      "env": {
        "PERMITMCP_UPSTREAM_CONFIG": "ABSOLUTE_CONFIG_PATH",
        "PERMITMCP_DB": "ABSOLUTE_DB_PATH"
      }
    }
  }
}
```

## 验证规则

1. 调用 `upstream_tools` 查看可用工具。
2. 使用 `{"tool":"get_current_time","arguments":{"timezone":"UTC"}}` 调用 `upstream_call`。规则为 `allow`，立即返回时间。
3. 使用下方参数调用 `upstream_call`。规则为 `review`，网关先返回 `action_id`，此时时间服务尚未执行转换。

```json
{"tool":"convert_time","arguments":{"source_timezone":"UTC","time":"12:00","target_timezone":"Asia/Shanghai"}}
```

在另一个终端核对请求参数后再批准。将数据库路径和操作 ID 换成实际值。如果要拒绝，把 `approve` 换成 `reject`。

```bash
permit-mcp-approvals --db ABSOLUTE_DB_PATH list
permit-mcp-approvals --db ABSOLUTE_DB_PATH approve ACTION_ID
permit-mcp-approvals --db ABSOLUTE_DB_PATH log
```

使用 `{"action_id":"ACTION_ID"}` 调用 `upstream_resume`。只有已批准的请求才能执行。执行成功后再次提交同一 ID，只返回原来的状态，结果为 null。再次查看日志可以看到执行记录。把工具规则改成 `deny` 并重启网关，即可禁止调用该工具。

## 边界和其他用法

- 网关按已发现的工具定义校验参数，执行前再次检查策略。内存中的执行许可绑定到单次提案，默认一分钟过期。SQLite 保存请求和参数，审计日志仅记录参数摘要。待审批和已批准请求从创建起一小时后过期。
- 本机客户端和上游必须可信。参数格式正确无法保证操作安全。需要有效隔离时，不能让 Agent 直接访问上游、审批者终端或数据库。当前不支持远程 HTTP 上游或多用户共享部署。
- 兼容旧版时可设置 `PERMITMCP_UPSTREAM_APPROVAL_TOKEN`，此时客户端会看到 `upstream_approve`，持有审批密钥即可批准并执行。此模式下若未配置数据库，重启会丢失请求。数据库和审批密钥均未设置时，配置了上游的服务会拒绝启动。
- 单次交互示例为 `permit-mcp-upstream --config PRIVATE_CONFIG_PATH --tool get_current_time --arguments '{"timezone":"UTC"}'`。
- 在源码目录安装 `requirements.txt` 和上面的时间服务后，运行 `python -m pytest -q tests/test_configured_upstream.py tests/test_approvals.py`。缺少独立时间服务时相关测试会跳过。
