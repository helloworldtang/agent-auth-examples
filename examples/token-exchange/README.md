# token-exchange：Agent 的身份证（RFC 8693）

Agent 代表用户调用工具时，**不是拿用户的 token 冒充用户，也不是拿自己的 API key 干黑活**——
而是用两样东西换一张"委托 token"：用户的 access_token（被代表的人）+ Agent 的
client_credentials token（干活的人）。换出来的 token 里：

- `sub` 还是用户（资源服务器按"被代表的人"做数据隔离与归因）
- `act` 是 Agent 的身份（委托链，RFC 8693 §4.1；审计顺藤摸瓜）
- `aud` 收窄到目标资源（配 RFC 8707 resource indicator）
- TTL 900 秒，不发 refresh（短命委托，干完即弃）

## 运行

```bash
export AUTH_BASE=https://auth.ai-as.cc
export SUBJECT_TOKEN=<用户的 access_token>       # 浏览器登录后从应用拿
export AGENT_CLIENT_ID=<机密 client_id>          # grant_types 须含 token-exchange
export AGENT_CLIENT_SECRET=<client_secret>
export RESOURCE=https://mcp.erp/api              # 可选：新 token 的 aud
export SCOPE=platform:run:create                 # 可选：与用户权限取交集

python3 exchange.py
```

脚本做三件事：

1. `POST /oauth/token`（grant_type=token-exchange）换委托 token
2. 解码 JWT payload，打印 `sub` / `act` / `aud` / `token_type: delegation`（只解码不验签，演示用）
3. `POST /oauth/introspect` 查询该 token，可见同样的 `act` / `agent_id`（资源服务器视角）

每次 exchange 会落审计事件 `TOKEN_EXCHANGED`（subject + agent client + agent_id + resource），
在 auth.ai-as.cc 后台「审计日志」可查——这就是"出了事能定位到哪个 Agent 替哪个用户干了什么"的那条链。

## 链式委托（Agent 的 Agent）

拿委托 token 再换一次，`act` 自动嵌套：最外层 = 最新 actor，最内层 = 最初 actor。
消费方做访问控制只看顶层 claims 与最外层 actor，嵌套链仅作审计线索。
