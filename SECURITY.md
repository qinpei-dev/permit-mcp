# Security Policy

## Reporting a security issue

Please report suspected vulnerabilities privately. Use GitHub's **Report a vulnerability** option in this repository's Security tab if it is available. Otherwise, contact the maintainer privately through the repository owner's GitHub profile. Include the affected version, steps to reproduce, and potential impact. Do not post exploit details or credentials in a public issue.

## Protect your credentials

- Never commit an API key, including `JEV_API_KEY`, to this repository or paste one into an issue, log, or screenshot.
- Never commit a `.env` file. Keep your local `.env` private; `.env.example` is the public template and contains no key.
- If a key is exposed, revoke or rotate it with its provider and remove it from any shared configuration.
- HTTP requires distinct `PERMITMCP_EXECUTION_TOKEN` and `PERMITMCP_APPROVAL_TOKEN` values. Keep both private and never provide the approval token to an Agent. Missing or identical values fail closed. These shared secrets separate two roles; they do not establish individual identity or prove human review.
- Keep HTTP bound to loopback unless you provide TLS and an appropriate access gateway. Docker Compose publishes only to `127.0.0.1`, while the Dockerfile listens on `0.0.0.0` inside the container for port forwarding. Use `docker run -p 127.0.0.1:8000:8000`, not an unrestricted host port mapping. For direct Uvicorn use `--host 127.0.0.1`.

## MCP configuration

- For configured upstream stdio servers, only the trusted local operator may set `PERMITMCP_UPSTREAM_CONFIG`. Its absolute executable path, arguments, rules, and selected environment variable names must be reviewed before startup. Installing an upstream server grants its process the local OS user's permissions; PermitMCP does not sandbox it.
- Keep `PERMITMCP_UPSTREAM_APPROVAL_TOKEN` separate from execution callers. Do not grant `upstream_approve` or this secret to an untrusted agent. This shared secret is role separation, not human identity proof. With PERMITMCP_DB configured, SQLite persists proposed arguments and approvals. Protect the database and isolate the reviewer shell. Permits stay in memory.
- Tool input schemas check shape, not all dangerous semantics. PermitMCP does not make a risky upstream tool safe merely by setting its rule to `allow`. Raw upstream stderr is suppressed; tool results are returned to the caller and may themselves contain sensitive data.

- Run the STDIO MCP server only from a trusted local checkout and Python environment. Review the configured `command`, `args`, and working directory before connecting a desktop client.
- HTTP Bearer tokens do not authenticate the stdio MCP transport. The MCP client and local process must be trusted independently.
- Store MCP configuration files containing secrets privately. Prefer a local environment variable or private `.env` file for `JEV_API_KEY` rather than putting the key in a configuration file you may share.
- Grant the MCP connector access only to the tools and files it needs, and do not expose the local server to untrusted users.

## Hosted model data

- `auto` uses TypeSafe when a JEV key is present. Celeris and Gemini Decision each require explicit selection and a provider-specific key. Use `PERMITMCP_PROVIDER=mock` to disable hosted decisions.
- Decision and routing tools send task text and choice labels to the selected provider. Controlled file actions instead send tool metadata and projected arguments, including paths and write length. Avoid sensitive inputs. External upstream tool calls use local policy only.

## Local review tools

The stdio reviewer shares a single trusted process. Any client with access to its local review tools can list pending action IDs, reject actions or approve them. Keep these tools out of untrusted sessions. The local review list omits arguments, file contents and task text. It cannot list or approve configured upstream requests.

## Controlled Agent scope

- The controlled execution example is for a trusted local sandbox. File tools resolve paths against the configured sandbox root and deny absolute paths, traversal, and paths resolving outside that root.
- The tool set has no arbitrary shell. `run_safe_command` accepts only the documented fixed read-only command aliases and invokes them with `shell=False`.
- Review actions remain pending until the caller explicitly approves the matching `action_id`. Approval state and one-use permits are held in memory and are lost when the process exits.
- Deterministic policy runs before JEV and takes precedence over a JEV Choice. The `allow` / `review` / `deny` values are application-layer choices built on the Choice response; they are not a separate TypeSafe Gate primitive.
- JEV is not the only safety boundary. The executor requires a one-use permit bound to the action ID and proposal digest, and it rechecks the sandbox policy before execution.
- This same-process example is not an operating-system security sandbox and must not be used for privileged production actions or with an untrusted caller. Do not describe it as a “safe Agent.”
