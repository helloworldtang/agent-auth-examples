#!/usr/bin/env python3
"""RFC 8628 设备授权流最小示例：无浏览器的 CLI Agent 登录。

只依赖标准库。三步：发起设备授权 → 用户在浏览器确认 → 按 interval 轮询换 token。

环境变量：
    AUTH_BASE: 授权服务器基地址，默认 https://auth.ai-as.cc
    CLIENT_ID: 公开客户端 client_id（grant_types 须含 device_code）
    SCOPE: 可选，如 "openid profile auth:permissions"
    RESOURCE: 可选，RFC 8707 指示器，换出 token 的 aud
"""

import base64
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

AUTH_BASE = os.environ.get("AUTH_BASE", "https://auth.ai-as.cc")
CLIENT_ID = os.environ["CLIENT_ID"]

GRANT_DEVICE_CODE = "urn:ietf:params:oauth:grant-type:device_code"


def post_form(url: str, params: dict[str, str]) -> tuple[int, dict[str, Any]]:
    """以 form 方式 POST，返回 (状态码, JSON 体)——轮询要区分 400 与 200，不抛异常。

    Args:
        url: 目标端点完整 URL。
        params: 表单参数。

    Returns:
        (HTTP 状态码, 解析后的 JSON 对象；响应体非 JSON 时为空 dict)。
    """
    data = urllib.parse.urlencode(params).encode()
    request = urllib.request.Request(url, data=data, method="POST")
    request.add_header("Content-Type", "application/x-www-form-urlencoded")
    try:
        with urllib.request.urlopen(request) as response:
            return response.status, dict(json.loads(response.read()))
    except urllib.error.HTTPError as error:
        try:
            return error.code, dict(json.loads(error.read()))
        except ValueError:
            return error.code, {}


def jwt_payload(token: str) -> dict[str, Any]:
    """解码 JWT payload 段（不验签，仅演示 claims 结构）。"""
    payload_b64 = token.split(".")[1]
    payload_b64 += "=" * (-len(payload_b64) % 4)  # 补齐 base64 padding
    payload: dict[str, Any] = json.loads(base64.urlsafe_b64decode(payload_b64))
    return payload


def main() -> None:
    """设备授权流全流程：发起 → 提示用户确认 → 轮询至批准/失败。"""
    # ── ① 设备发起 ────────────────────────────────────────────────
    params = {"client_id": CLIENT_ID}
    if os.environ.get("SCOPE"):
        params["scope"] = os.environ["SCOPE"]
    if os.environ.get("RESOURCE"):
        params["resource"] = os.environ["RESOURCE"]

    status, device = post_form(f"{AUTH_BASE}/oauth/device/authorize", params)
    if status != 200:
        raise SystemExit(f"设备授权发起失败: HTTP {status} {device}")

    print(f"✓ 设备码已签发 user_code={device['user_code']} expires_in={device['expires_in']}s")
    print(f"→ 请在任意浏览器打开并登录批准: {device['verification_uri_complete']}")
    print("  （脚本开始轮询，确认后自动继续）\n")

    # ── ② 按 interval 轮询（slow_down 时放慢一倍）────────────────
    interval = int(device.get("interval", 5))
    while True:
        time.sleep(interval)
        status, body = post_form(
            f"{AUTH_BASE}/oauth/token",
            {"grant_type": GRANT_DEVICE_CODE, "device_code": device["device_code"], "client_id": CLIENT_ID},
        )
        if status == 200:
            break
        error = body.get("error", "unknown")
        if error == "authorization_pending":
            print("… 等待用户确认")
        elif error == "slow_down":
            interval *= 2
            print(f"… 轮询过快，interval 放宽到 {interval}s")
        else:  # access_denied / expired_token / invalid_grant 等，终态退出
            raise SystemExit(f"设备授权失败: {error}")

    # ── ③ 批准：解码 token 演示 claims ────────────────────────────
    print(f"\n✓ 登录成功 expires_in={body.get('expires_in')}s")
    print(json.dumps(jwt_payload(body["access_token"]), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
