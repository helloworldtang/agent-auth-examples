# agent-auth-examples

「Agent 平台身份层」系列文章的配套示例集——每篇文章对应一个可直接运行的示例，
全部指向线上服务 [auth.ai-as.cc](https://auth.ai-as.cc)（AuthKeystone，OIDC / OAuth 2.1 授权服务器）。

## 定位

这不是一个产品（MVP），也不是一次性验证（PoC），而是**可复现的示例集（examples）**：
每个示例都是最小可跑的单文件脚本，只做一件事，读完文章就能对照跑通。

## 示例清单

| 示例 | 对应文章 | 说明 |
|---|---|---|
| [token-exchange](examples/token-exchange/) | 篇二《Agent 的身份证：Token Exchange 委托链》 | RFC 8693：用户 token + Agent 服务身份 → 带委托链的短命 token |
| [device-flow](examples/device-flow/) | 篇三《CLI Agent 怎么登录》 | RFC 8628：设备码 + 浏览器确认 + 轮询换 token（含 slow_down/过期全错误路径） |
| [m2m-jwks](examples/m2m-jwks/) | 篇四《服务身份与验签》 | client_credentials 服务 token + JWKS 按 kid 选钥 + 纯标准库 RS256 验签（openssl 权威签名对照验证过） |

## 前置准备

1. 一个 auth.ai-as.cc 账号（[注册](https://auth.ai-as.cc/register/)）
2. 一个**机密 client**，且 `grant_types` 勾选了 `token-exchange`
   （文章示例里用作 Agent 服务身份；自己搭平台时对应每个 Agent 一个 M2M client）
3. 各示例目录内的 README 有该示例的具体参数说明

## 约定

- 示例只用 Python 标准库（`python3 xx.py` 直接跑，零依赖）
- 脚本**只解码不验签**（演示 claims 结构用）；生产消费方必须用
  [JWKS 公钥](https://auth.ai-as.cc/.well-known/jwks.json) 本地验签
- 涉及密钥一律走环境变量，不进代码

## 开发

示例零运行时依赖（纯标准库）；风格与类型检查走 ruff + mypy（strict）：

```bash
ruff check . && ruff format --check .
mypy examples/
```

配置见 [pyproject.toml](pyproject.toml)（line-length 120 / py312 / E,W,F,I,B,C4,UP,SIM）。

## License

MIT
