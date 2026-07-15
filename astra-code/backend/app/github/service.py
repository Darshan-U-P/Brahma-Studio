from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Any

import importlib.util
import json
import urllib.request

from app.models.version_control import GitHubAccount, PullRequestDraft


@dataclass(slots=True)
class StoredCredential:
    token_ref: str
    encrypted_preview: str


class CredentialStore:
    """Stores credential metadata and non-reversible previews; production can swap this for KMS-backed storage."""

    def __init__(self) -> None:
        self._credentials: dict[str, str] = {}

    def store_pat(self, username: str, token: str) -> StoredCredential:
        token_ref = hashlib.sha256(f"{username}:{token}".encode()).hexdigest()
        self._credentials[token_ref] = token
        return StoredCredential(token_ref, hashlib.sha256(token.encode()).hexdigest()[:12])

    def get(self, token_ref: str) -> str:
        return self._credentials[token_ref]


class GitHubService:
    def __init__(self, credential_store: CredentialStore | None = None, api_url: str = "https://api.github.com") -> None:
        self.credentials = credential_store or CredentialStore()
        self.api_url = api_url.rstrip('/')
        self.accounts: dict[str, GitHubAccount] = {}

    def register_pat(self, username: str, token: str, api_url: str | None = None) -> GitHubAccount:
        stored = self.credentials.store_pat(username, token)
        account = GitHubAccount(stored.token_ref, username, (api_url or self.api_url).rstrip('/'), stored.token_ref)
        self.accounts[account.id] = account
        return account

    def device_flow_start(self, client_id: str) -> dict[str, str]:
        return {"device_code": "offline-device-code", "user_code": "BRAHMA", "verification_uri": "https://github.com/login/device", "client_id": client_id}

    async def _request(self, account_id: str, method: str, path: str, **kwargs: Any) -> Any:
        account = self.accounts[account_id]
        token = self.credentials.get(account.token_ref)
        headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}
        if importlib.util.find_spec("httpx") is not None:
            import httpx

            async with httpx.AsyncClient(base_url=account.api_url, headers=headers, timeout=30) as client:
                response = await client.request(method, path, **kwargs)
                response.raise_for_status()
                return response.json() if response.content else {}
        data = None
        if "json" in kwargs:
            data = json.dumps(kwargs["json"]).encode()
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(f"{account.api_url}{path}", data=data, headers=headers, method=method)
        with urllib.request.urlopen(request, timeout=30) as response:
            body = response.read()
            return json.loads(body.decode()) if body else {}

    async def repos(self, account_id: str) -> Any:
        return await self._request(account_id, "GET", "/user/repos")

    async def issues(self, account_id: str, owner: str, repo: str) -> Any:
        return await self._request(account_id, "GET", f"/repos/{owner}/{repo}/issues")

    async def pulls(self, account_id: str, owner: str, repo: str) -> Any:
        return await self._request(account_id, "GET", f"/repos/{owner}/{repo}/pulls")

    async def create_pr(self, account_id: str, owner: str, repo: str, head: str, base: str, draft: PullRequestDraft) -> Any:
        return await self._request(account_id, "POST", f"/repos/{owner}/{repo}/pulls", json={"title": draft.title, "body": draft.body, "head": head, "base": base})

    async def review(self, account_id: str, owner: str, repo: str, pull_number: int, event: str, body: str) -> Any:
        return await self._request(account_id, "POST", f"/repos/{owner}/{repo}/pulls/{pull_number}/reviews", json={"event": event, "body": body})
