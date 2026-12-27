"""Resolve the shared account exclusively through the trusted auth service."""

from __future__ import annotations

import os

import httpx
from fastapi import HTTPException, Request


def current_account_id(request: Request) -> str | None:
    # Local guest sessions must work without a shared account server, even if
    # the same browser has unrelated cookies on a different localhost port.
    if "app" in request.scope and not request.app.state.archive_enabled:
        return None
    cookie = request.headers.get("cookie")
    if not cookie:
        return None
    base_url = os.getenv("GUICHU_AUTH_BASE_URL", "http://127.0.0.1:3014").rstrip("/")
    try:
        # Never let a machine-level HTTP proxy receive the session cookie.
        with httpx.Client(trust_env=False, timeout=3.0, follow_redirects=False) as client:
            response = client.get(
                f"{base_url}/api/auth/me",
                headers={"Cookie": cookie, "Host": "guichu.chat"},
            )
        response.raise_for_status()
        user = response.json().get("user")
    except (httpx.HTTPError, ValueError, TypeError) as exc:
        raise HTTPException(status_code=503, detail="账号服务暂时不可用，请稍后重试。") from exc
    if user is None:
        return None
    user_id = user.get("id") if isinstance(user, dict) else None
    if not isinstance(user_id, (str, int)) or not str(user_id).strip():
        raise HTTPException(status_code=503, detail="账号服务返回的信息不完整。")
    return str(user_id)


def require_account_id(request: Request) -> str:
    user_id = current_account_id(request)
    if user_id is None:
        raise HTTPException(status_code=401, detail="请先登录归处账号。")
    return user_id
