#!/usr/bin/env python3
"""RFC 8693 Token Exchange 最小示例：Agent 代表用户换取委托 token。

只依赖标准库（示例定位：零依赖可跑）。脚本只解码不验签（演示 claims 结构用）；
生产消费方必须用 JWKS 公钥（https://<auth>/.well-known/jwks.json）本地验签。

环境变量：
    AUTH_BASE: 授权服务器基地址，默认 https://auth.ai-as.cc
    SUBJECT_TOKEN: 用户的 access_token（被代表的人）
    AGENT_CLIENT_ID: Agent 侧机密 client_id（grant_types 须含 token-exchange）
    AGENT_CLIENT_SECRET: Agent 侧 client_secret
    RESOURCE: 可选，RFC 8707 指示器，换出 token 的 aud
    SCOPE: 可选，与用户权限取交集
"""

import base64
import json
import os
import urllib.parse
import urllib.request
from typing import Any

AUTH_BASE = os.environ.get("AUTH_BASE", "https://auth.ai-as.cc")
SUBJECT_TOKEN = os.environ["SUBJECT_TOKEN"]
AGENT_CLIENT_ID = os.environ["AGENT_CLIENT_ID"]
AGENT_CLIENT_SECRET = os.environ["AGENT_CLIENT_SECRET"]

GRANT_TOKEN_EXCHANGE = "urn:ietf:params:oauth:grant-type:token-exchange"


def post_form(url: str, params: dict[str, str]) -> dict[str, Any]:
    """以 application/x-www-form-urlencoded POST 并返回 JSON 响应。

    Args:
        url: 目标端点完整 URL。
        params: 表单参数（已按各端点要求组装）。

    Returns:
        解析后的 JSON 对象。

    Raises:
        urllib.error.HTTPError: 非 2xx 响应（OAuth 错误码在响应体里）。
        KeyError / ValueError: 响应不是合法 JSON 时。
    """
    data = urllib.parse.urlencode(params).encode()
    request = urllib.request.Request(url, data=data, method="POST")
    request.add_header("Content-Type", "application/x-www-form-urlencoded")
    with urllib.request.urlopen(request) as response:
        body: dict[str, Any] = json.loads(response.read())
    return body


def jwt_payload(token: str) -> dict[str, Any]:
    """解码 JWT payload 段（不验签，仅演示 claims 结构）。

    Args:
        token: JWT 三段式字符串。

    Returns:
        payload 段解码后的 JSON 对象。
    """
    payload_b64 = token.split(".")[1]
    payload_b64 += "=" * (-len(payload_b64) % 4)  # 补齐 base64 padding
    payload: dict[str, Any] = json.loads(base64.urlsafe_b64decode(payload_b64))
    return payload


def build_exchange_params() -> dict[str, str]:
    """组装 token exchange 请求参数（resource/scope 缺省时不传）。"""
    params = {
        "grant_type": GRANT_TOKEN_EXCHANGE,
        "client_id": AGENT_CLIENT_ID,
        "client_secret": AGENT_CLIENT_SECRET,
        "subject_token": SUBJECT_TOKEN,
    }
    resource = os.environ.get("RESOURCE")
    if resource:
        params["resource"] = resource
    scope = os.environ.get("SCOPE")
    if scope:
        params["scope"] = scope
    return params


def main() -> None:
    """三步演示：exchange → 解码委托 claims → introspect（资源服务器视角）。"""
    token_response = post_form(f"{AUTH_BASE}/oauth/token", build_exchange_params())
    delegated_token = token_response["access_token"]
    print(f"✓ 委托 token 已签发 expires_in={token_response['expires_in']}s")
    print(json.dumps(jwt_payload(delegated_token), ensure_ascii=False, indent=2))

    introspection = post_form(
        f"{AUTH_BASE}/oauth/introspect",
        {
            "token": delegated_token,
            "client_id": AGENT_CLIENT_ID,
            "client_secret": AGENT_CLIENT_SECRET,
        },
    )
    fields = ("active", "sub", "username", "client_id", "act", "agent_id")
    print("\n✓ introspect（资源服务器视角）")
    print(json.dumps({k: introspection[k] for k in fields if k in introspection}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
