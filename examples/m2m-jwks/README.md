# m2m-jwks：服务身份与本地验签（client_credentials + JWKS）

后台 worker、网关、Agent 平台控制面之间的调用**没有用户参与**——这类服务身份走
M2M（client_credentials）；资源服务器验 token 用 **JWKS 公钥本地验签**，零密钥共享：
授权服务器持私钥签发，所有下游只拿公钥验，私钥永远不出门。

换出的服务 token 形态（区别于用户 token / 篇二的委托 token）：

- `sub` = `aud` = client_id（身份就是服务自己，没有"代表谁"）
- `token_type: "client"`，`permissions` 来自服务端白名单（不是用户权限）
- TTL 15 分钟，client 下线后 introspect 立即 `active: false`

## 验签的三个关键动作

1. **按 token header 的 `kid` 选公钥**——JWKS 里有多把 key（激活在前、退休在后），
   不要取第一把硬验
2. 校验 `iss` / `aud`（必须等于自己的 client_id）/ `exp`
3. JWKS 常规缓存（建议 ≤24h）；遇到**未知 `kid` 强制刷新一次再验**——这是轮换日
   不踢在线用户的配合动作（旧 token 在宽限期内持续可验）

## 运行

```bash
export AUTH_BASE=https://auth.ai-as.cc
export CLIENT_ID=<M2M 机密 client_id>     # client_kind=m2m，服务端配置 service_permissions
export CLIENT_SECRET=<client_secret>

python3 m2m_verify.py
```

脚本三步：

1. `POST /oauth/token`（grant_type=client_credentials）拿服务 token
2. 拉取 `/.well-known/jwks.json`，按 token header 的 `kid` 选中公钥
3. **纯标准库完成 RS256 验签**（RSA 模幂 + PKCS#1 v1.5 padding 校验 + SHA-256 摘要比对，
   约 20 行——验签只是数学，不需要 SDK），再校验 `iss` / `aud` / `exp`

生产代码用标准 JWT 库（PyJWT / jose4s 等）即可——本示例手写是为了让你看清
「验签」到底在验什么。
