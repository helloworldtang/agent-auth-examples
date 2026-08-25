#!/usr/bin/env python3
"""M2M 服务身份 + JWKS 本地验签最小示例（client_credentials + 纯标准库 RS256 验签）。

只依赖标准库。验签手写（RSA 模幂 + PKCS#1 v1.5 + SHA-256）是为了看清「验签在验什么」；
生产代码请用标准 JWT 库（PyJWT / jose 等）。

环境变量：
    AUTH_BASE: 授权服务器基地址，默认 https://auth.ai-as.cc
    CLIENT_ID: M2M 机密 client_id（client_kind=m2m，服务端配置 service_permissions）
    CLIENT_SECRET: client_secret
    EXPECTED_ISSUER: 可选，覆盖默认（AUTH_BASE）的 issuer 校验值
"""

import base64
import hashlib
import json
import os
import time
import urllib.parse
import urllib.request
from typing import Any

AUTH_BASE = os.environ.get("AUTH_BASE", "https://auth.ai-as.cc")
CLIENT_ID = os.environ["CLIENT_ID"]
CLIENT_SECRET = os.environ["CLIENT_SECRET"]

GRANT_CLIENT_CREDENTIALS = "client_credentials"
# SHA-256 DigestInfo 的 DER 前缀（RFC 8017 PKCS#1 v1.5 签名结构）
SHA256_DIGEST_INFO_PREFIX = bytes.fromhex("3031300d060960864801650304020105000420")


def b64url_decode(data: str) -> bytes:
    """解码 base64url（补齐 padding）。"""
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))


def get_json(url: str) -> dict[str, Any]:
    """GET 并返回 JSON（JWKS 等公开端点）。"""
    with urllib.request.urlopen(url) as response:  # noqa: S310 公开 HTTPS 端点
        body: dict[str, Any] = json.loads(response.read())
    return body


def post_form(url: str, params: dict[str, str]) -> dict[str, Any]:
    """以 form 方式 POST 并返回 JSON 响应。"""
    data = urllib.parse.urlencode(params).encode()
    request = urllib.request.Request(url, data=data, method="POST")
    request.add_header("Content-Type", "application/x-www-form-urlencoded")
    with urllib.request.urlopen(request) as response:
        body: dict[str, Any] = json.loads(response.read())
    return body


def int_from_bytes(data: bytes) -> int:
    """大端字节串转整数（RSA 模运算用）。"""
    return int.from_bytes(data, "big")


def verify_rs256(jwt: str, n: int, e: int) -> bool:
    """纯标准库校验 RS256 签名（PKCS#1 v1.5 + SHA-256）。

    Args:
        jwt: 完整 JWT（header.payload.signature 三段）。
        n: RSA 模数（从 JWKS 的 n 字段 base64url 解出）。
        e: RSA 公钥指数（JWKS 的 e 字段）。

    Returns:
        签名是否有效。
    """
    signing_input, signature_b64 = jwt.rsplit(".", 1)
    message = signing_input.encode()
    digest_info = SHA256_DIGEST_INFO_PREFIX + hashlib.sha256(message).digest()
    key_size = (n.bit_length() + 7) // 8

    # RSA 验签 = 模幂还原编码消息 EM，比对 PKCS#1 v1.5 填充与摘要
    em = pow(int_from_bytes(b64url_decode(signature_b64)), e, n).to_bytes(key_size, "big")
    padding = b"\x00\x01" + b"\xff" * (key_size - len(digest_info) - 3) + b"\x00"
    return em == padding + digest_info


def main() -> None:
    """三步：取服务 token → 按 kid 选 JWKS 公钥 → 验签 + 校验 iss/aud/exp。"""
    # ── ① M2M 服务身份：client_credentials（无用户参与）──────────
    token_response = post_form(
        f"{AUTH_BASE}/oauth/token",
        {"grant_type": GRANT_CLIENT_CREDENTIALS, "client_id": CLIENT_ID, "client_secret": CLIENT_SECRET},
    )
    jwt = token_response["access_token"]
    print(f"✓ 服务 token 已签发 expires_in={token_response['expires_in']}s")

    # ── ② JWKS 按 kid 选公钥（多密钥：激活在前、退休在后，别取第一把硬验）──
    header: dict[str, Any] = json.loads(b64url_decode(jwt.split(".")[0]))
    jwks = get_json(f"{AUTH_BASE}/.well-known/jwks.json")
    keys = [k for k in jwks["keys"] if k.get("kid") == header.get("kid")]
    if not keys:
        raise SystemExit(f"JWKS 中无 kid={header.get('kid')}（轮换日先强制刷新一次 JWKS 再试）")
    jwk = keys[0]
    n = int_from_bytes(b64url_decode(jwk["n"]))
    e = int_from_bytes(b64url_decode(jwk["e"]))

    # ── ③ 本地验签 + 标准声明校验 ────────────────────────────────
    if not verify_rs256(jwt, n, e):
        raise SystemExit("✗ 签名校验失败")
    payload: dict[str, Any] = json.loads(b64url_decode(jwt.split(".")[1]))
    expected_issuer = os.environ.get("EXPECTED_ISSUER", AUTH_BASE)
    assert payload["iss"] == expected_issuer, f"iss 不符: {payload['iss']}"
    assert payload["aud"] == CLIENT_ID, f"aud 不符: {payload['aud']}（应等于自己的 client_id）"
    assert payload["exp"] > time.time(), "token 已过期"
    print("✓ RS256 验签通过（纯标准库）；iss / aud / exp 校验通过")
    print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
