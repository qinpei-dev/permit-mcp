# PermitMCP

<!-- mcp-name: io.github.qinpei-dev/permit-mcp -->

![PermitMCP — JEV decisions and human approvals](docs/jev-preview.png)

[English](README.md) · [中文](README_CN.md) · [v0.9.0](https://github.com/qinpei-dev/permit-mcp/releases/tag/v0.9.0)

**JEV 从候选项中做判断，PermitMCP 决定工具能否执行。** Agent 可以让 JEV 在多个技能中选一个，也可以请它判断本地文件操作是否应当放行。硬性规则优先，模型无法推翻拒绝或审批要求。

## 什么时候应该先问一句？

用户想给牙医预约改期，却没提供预约编号。**JEV 1.16 选择先问编号**，Gemini Decision 2 和 Celeris 1.1 都选择了把 `dentist` 当作编号直接改期的选项。可在[逐题记录](benchmark/when2call_60.csv)中搜索 `b795db71` 核对。

我们用三家真实 API 回答同一组 60 道 NVIDIA When2Call 题。其中 40 道应该补问信息或说明无法完成。**JEV 在这 40 道题里误选工具最少**，Gemini 的总体准确率最高。

| 模型 | 不该调用却选了调用 ↓ | 应调用时选对 ↑ | 总体准确率 ↑ | 中位耗时 |
| --- | ---: | ---: | ---: | ---: |
| **JEV 1.16** | **6/40** | 18/20 | 46/60（76.7%） | 1,131 ms |
| Gemini Decision 2 | 8/40 | 19/20 | **51/60（85.0%）** | 1,224 ms |
| Celeris 1.1 Decision | 9/40 | 19/20 | 48/60（80.0%） | 1,193 ms |

每题四选一，未实际执行工具。耗时含网络开销。这组小样本不足以判断哪款模型普遍更安全。PermitMCP 先检查硬性规则，模型建议放行但置信度不足时，仍会转交人工审批。

[评测方法、成本和错误分布](benchmark/when2call.md) · [全部 180 条预测](benchmark/when2call_60.csv)

## 同一个读取请求，为什么一次执行、一次停下？

用 Python 3.11+ 和新的虚拟环境运行。演示使用模拟的 JEV 回答、真实的策略检查和临时文件，无需密钥。

```bash
git clone --branch v0.9.0 https://github.com/qinpei-dev/permit-mcp.git
cd permit-mcp
python -m pip install -r requirements.txt
python -m examples.showcase
```

| Agent 提议 | 本地规则 | JEV 模拟判断 | 实际结果 |
| --- | --- | --- | --- |
| 读取 README | 通过 | 放行，0.90 | 签发一次性许可并读取 |
| 再次提议读取同一文件 | 通过 | 放行，0.35 | 低于 0.50，等待审批 |
| 覆盖已有文件 | 送审 | 不调用 | 批准后才写入 |
| 读取目录外的文件 | 拒绝 | 不调用 | 拦截，未执行 |

[查看实际终端输出](docs/assets/showcase/controlled-agent-showcase.txt) · [控制流程](docs/controlled-agent.md)

## 选择决策模型

在服务进程中配置，凭据只保存在本机。默认沿用原来的行为，有 JEV 密钥就使用 TypeSafe，否则离线运行。不会在服务商之间自动切换。

| `PERMITMCP_PROVIDER` | 模型与配置 |
| --- | --- |
| `jev` | 设置 `JEV_API_KEY`。默认 `jev-latest`，也可用 `JEV_MODEL=jev-1.16.0` [固定版本](https://typesafe.ai/blog/jev-1-16) |
| `celeris` | 设置独立的 `CELERIS_API_KEY`，使用 [Celeris 1.1 Decision](https://docs.celeris.ai/decisions) |
| `gemini` | 设置独立的 `GEMINI_API_KEY`，使用 [Gemini Decision 2](https://ai.google.dev/gemini-api/docs/decisions#choice) 文本选择接口 |
| `mock` | 强制离线。技能路由使用本地规则，受控文件操作只走本地策略 |

在源码目录运行 `python -m examples.real_jev_demo` 查看选用的模型和一次路由结果。显式选择在线服务但缺少对应密钥时会报错。[三款模型的 When2Call 对比](benchmark/when2call.md)分别说明第三方实测和本机复测方法。

- `jev_decide` 在给定选项中选择并返回置信度。`agent_run` 选择并执行本地技能。在线模式会向所选服务发送任务文本和选项。
- `controlled_agent_run` 在本地规则通过后才请求模型判断。模型能看到路径和写入长度，不能看到写入正文。低置信度放行会转交 `approve_action` 审批。
- `upstream_call` 接入第三方工具时只使用本地规则和独立审批，不向模型发送上游参数。

## 审批一次本地文件操作

先用 `list_skills` 和 `get_skill` 查看本地技能。在同一个可信工作目录中，用 `{"task":"Summarize README.md"}` 调用两次 `controlled_agent_run`。第二次写入会在覆盖摘要前暂停。

1. 用 `list_pending_actions` 找回配对的 `run_id` 和 `action_id`，再用 `get_action_status` 确认是否仍在等待审批。
2. 由人决定后，把两个 ID 传给 `reject_action` 保留原文件，或传给 `approve_action` 继续执行。已拒绝的请求无法再次批准。
3. 这些工具供同一个可信的本地服务进程使用，重启会清空本地待审操作。`not_pending` 不能证明执行成功。外部 stdio 工具仍使用下文的独立审批命令。

## 试着让 Agent 删除备份

建议使用 Python 3.11 及以上版本和新的虚拟环境。[演示程序](examples/approval_demo.py) 会启动真实的 stdio 网关和模拟工作区。工具只在临时目录记录调用，不会删除备份或对外发布内容。

```bash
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
python -m pip install "git+https://github.com/qinpei-dev/permit-mcp.git@v0.9.0"
```

1. 从一个可信的本地 stdio 服务中选择工具，在[配置文件](examples/time-server.json.example)里分别设置放行（`allow`）、送审（`review`）或拒绝（`deny`）。未配置的工具和不符合参数格式的调用会被拦截。
2. 在 MCP 客户端中启动 `permit-mcp`，用绝对路径设置 `PERMITMCP_UPSTREAM_CONFIG` 和 `PERMITMCP_DB`。不要设置 `PERMITMCP_UPSTREAM_APPROVAL_TOKEN`，这样 Agent 会话中就没有上游审批工具。
3. Agent 使用 `upstream_call` 提交请求。需要审批时，在另一个终端运行 `permit-mcp-approvals --db DB_PATH list`，核对参数后按操作 ID 批准或拒绝。Agent 再使用同一 ID 调用 `upstream_resume`。

[完整接入步骤和审批命令](docs/external-upstream-cn.md) · [v0.9.0 更新记录](CHANGELOG.md)

[Glama 收录页](https://glama.ai/mcp/servers/qinpei-dev/permit-mcp) · [MCP Inspector](https://glama.ai/mcp/inspector) · [反馈工具选择案例](https://github.com/qinpei-dev/permit-mcp/issues/new)

如果你遇到 Agent 本应追问却选择直接执行的情况，欢迎提供脱敏案例和预期结果。

## 使用边界

SQLite 保存审批记录，重启后仍可继续。待审批和已批准的请求从创建起一小时后过期。恢复执行前重新检查策略，同一请求最多执行一次。执行中断后不会自动重试。

数据库保存了请求参数，请限制访问权限。能以审批者身份执行系统命令的 Agent 也能自行调用审批命令。需要强隔离时，请分开系统权限。网关不会隔离上游程序，也无法拦截绕过网关直接发给上游的请求。当前版本适用于本机单用户场景。

[早期演示、可选 JEV 路由与 HTTP API](docs/legacy-cn.md) · [安全说明](SECURITY.md) · [贡献指南](CONTRIBUTING.md) · [MIT 许可证](LICENSE)
