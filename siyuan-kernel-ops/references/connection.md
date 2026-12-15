# Connecting to a live SiYuan kernel

Loaded from `SKILL.md` §1. Precedence: `SIYUAN_URL` + `SIYUAN_TOKEN` → `SIYUAN_CONF` → `D:\MyData\Warehouse\siyuan-backup\conf\conf.json` → `%USERPROFILE%\SiYuan\conf\conf.json` → sibling `D:\MyData\*\conf\conf.json`. Several workspaces can coexist on one machine; `sy.py` tries every token it finds and keeps the first base a data endpoint accepts.

## Rules that each silently ate writes

| Rule | Why |
|---|---|
| Treat `serverAddrs` as a hint: try each candidate URL **plus** `127.0.0.1:6806`, and accept only a base where the token passes `lsNotebooks` | A stale conf can list a dead port while the live kernel listens on 6806 under a different conf. A stale port may answer `200`/`code:0` for **everything** — including writes that are then dropped. |
| With several `conf.json` (profile-level vs workspace-level), choose by token, never by file mtime or declared port | An old workspace's token returns 401 on the live kernel; the config that looks newest can still be dead. |
| Validate with a data endpoint (`lsNotebooks` → `data.notebooks`), not `/api/system/version` | `version` answers on a dead/stale kernel. |
| Write only through `127.0.0.1` | A LAN entry in `serverAddrs` reads fine but silently discards writes. |
| Read `api.token` in full each time | The token rotates on reset; a truncated value yields misleading 401/404. |
| **`accessAuthCode` is not the API token** | Sending it yields `Lock screen password authentication failed` or `Auth failed [header: Authorization]` — both read as "locked screen / wrong token" and send you chasing the wrong fix. The API token is `api.token`; `accessAuthCode` only gates the web UI (Q26). |
| Confirm the live workspace from the kernel process, not the profile path | `Win32_Process CommandLine` carries `--workspace <dir>`; `system.workspaceDir` confirms it. `%USERPROFILE%\SiYuan` is often a leftover shell with no notebooks while the live workspace sits on another drive. |
| Pass `dangerouslyDisableSandbox: true` on kernel calls | The Bash sandbox blocks localhost and fails **silently**. |
| Never try to launch SiYuan | The sandbox cannot headless-start it; API access needs the desktop client already running. |
| Never restart/reset SiYuan, and close it before any git op on the workspace | SQLite write conflicts; the user closes it, not you. |

If no URL authenticates, report one diagnosis (not running / bad token / unreachable / malformed response). Reads may be retried after reconnecting; writes may not.

**Runtime note:** the "disable the sandbox" rule is about Bash sandboxes. On a Windows/PowerShell host there is usually no Bash tool at all — reach `127.0.0.1` directly from the PowerShell tool (or `python` invoked from it), never go hunting for a sandbox flag, and never switch shells just to satisfy a snippet written for Git Bash.

The Kernel API is plain HTTP `POST` + JSON. Use Python with `ensure_ascii=False` — Git Bash mangles Chinese inside inline `curl -d '{"data":"中文"}'`.