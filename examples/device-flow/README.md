# device-flow：CLI Agent 怎么登录（RFC 8628）

无浏览器的客户端（桌面工具 / CLI Agent）没有 redirect_uri 可回调——授权码流走不通。
设备授权流的解法：**设备显示用户码，人在任意浏览器完成确认**。

```text
设备                                    授权服务器                     用户浏览器
 │ POST /oauth/device/authorize ──────────▶│                                │
 │ ◀── device_code + user_code ────────────│                                │
 │                                         │◀── GET /device?user_code ──────│
 │                                         │─── 登录 + 批准/拒绝 ──────────▶│
 │ POST /oauth/token (device_code) ─────▶│                                │
 │ ◀── access_token / authorization_pending│                                │
```

## 运行

```bash
export AUTH_BASE=https://auth.ai-as.cc
export CLIENT_ID=<公开客户端 client_id>            # grant_types 须含 device_code
export SCOPE="openid profile auth:permissions"    # 可选
export RESOURCE=https://mcp.erp/api               # 可选：RFC 8707 → token 的 aud

python3 device_flow.py
```

脚本三步：

1. `POST /oauth/device/authorize` 拿 `device_code` + `user_code`，打印确认链接（有屏幕的设备应展示成二维码）
2. **等你**在任意浏览器打开链接、登录、批准
3. 按 `interval` 秒轮询 `POST /oauth/token`：`authorization_pending` 继续等、`slow_down` 放慢一倍、
   批准后拿 token 并解码 `sub` / `aud`

## 轮询错误对照（真实响应语义）

| 状态 | HTTP | error |
|---|---|---|
| 等待用户确认 | 400 | `authorization_pending` |
| 轮询快于 interval | 400 | `slow_down` |
| 用户拒绝 | 400 | `access_denied` |
| 设备码过期（600s） | 400 | `expired_token` |
| 已批准 | 200 | 标准 token 响应（access + refresh + id_token） |

批准后设备码一次性消费，重放返回 `invalid_grant`。
公开客户端（CLI）免 secret——安全性由「用户亲自在浏览器确认」环节保证。
