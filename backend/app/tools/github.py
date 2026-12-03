"""GitHub integration tool supporting live GitHub REST API and explicit Mock adapter."""

import base64
import hashlib
from dataclasses import dataclass
from typing import Protocol

import httpx


class GitHubUnavailableError(RuntimeError):
    """Raised when live GitHub API is requested without valid credentials."""


@dataclass
class GitHubPublishResult:
    repo_full_name: str
    branch_name: str
    base_branch: str
    commit_sha: str
    pr_number: int
    pr_url: str
    title: str
    body: str
    status: str
    review_status: str
    is_simulated: bool


class GitHubAdapter(Protocol):
    def get_repo_tree(self, owner: str, repo: str, branch: str = "main") -> list[str]:
        ...

    def create_branch_commit_and_pr(
        self,
        *,
        owner: str,
        repo: str,
        base_branch: str,
        branch_name: str,
        commit_message: str,
        files: dict[str, str],
        pr_title: str,
        pr_body: str,
    ) -> GitHubPublishResult:
        ...


class LiveGitHubAdapter:
    """Real GitHub REST API v3 client using least-privilege token auth. Never auto-merges."""

    def __init__(self, token: str, base_url: str = "https://api.github.com") -> None:
        if not token:
            raise GitHubUnavailableError(
                "GitHub token is not configured; live GitHub publishing is unavailable."
            )
        self._base_url = base_url.rstrip("/")
        self._headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }

    def get_repo_tree(self, owner: str, repo: str, branch: str = "main") -> list[str]:
        with httpx.Client(timeout=20.0, headers=self._headers) as client:
            resp = client.get(f"{self._base_url}/repos/{owner}/{repo}/git/trees/{branch}?recursive=1")
            resp.raise_for_status()
            tree = resp.json().get("tree", [])
            return [item["path"] for item in tree if item.get("type") == "blob"]

    def create_branch_commit_and_pr(
        self,
        *,
        owner: str,
        repo: str,
        base_branch: str,
        branch_name: str,
        commit_message: str,
        files: dict[str, str],
        pr_title: str,
        pr_body: str,
    ) -> GitHubPublishResult:
        with httpx.Client(timeout=30.0, headers=self._headers) as client:
            ref_resp = client.get(f"{self._base_url}/repos/{owner}/{repo}/git/ref/heads/{base_branch}")
            ref_resp.raise_for_status()
            base_sha = ref_resp.json()["object"]["sha"]

            # Create feature branch
            create_ref = client.post(
                f"{self._base_url}/repos/{owner}/{repo}/git/refs",
                json={"ref": f"refs/heads/{branch_name}", "sha": base_sha},
            )
            if create_ref.status_code not in (200, 201, 422):
                create_ref.raise_for_status()

            # Get base tree
            commit_resp = client.get(f"{self._base_url}/repos/{owner}/{repo}/git/commits/{base_sha}")
            commit_resp.raise_for_status()
            base_tree_sha = commit_resp.json()["tree"]["sha"]

            # Create blobs and tree
            tree_items = []
            for path, content in files.items():
                blob_resp = client.post(
                    f"{self._base_url}/repos/{owner}/{repo}/git/blobs",
                    json={
                        "content": base64.b64encode(content.encode("utf-8")).decode("ascii"),
                        "encoding": "base64",
                    },
                )
                blob_resp.raise_for_status()
                tree_items.append(
                    {"path": path, "mode": "100644", "type": "blob", "sha": blob_resp.json()["sha"]}
                )

            tree_resp = client.post(
                f"{self._base_url}/repos/{owner}/{repo}/git/trees",
                json={"base_tree": base_tree_sha, "tree": tree_items},
            )
            tree_resp.raise_for_status()

            new_commit = client.post(
                f"{self._base_url}/repos/{owner}/{repo}/git/commits",
                json={
                    "message": commit_message,
                    "tree": tree_resp.json()["sha"],
                    "parents": [base_sha],
                },
            )
            new_commit.raise_for_status()
            commit_sha = new_commit.json()["sha"]

            patch_ref = client.patch(
                f"{self._base_url}/repos/{owner}/{repo}/git/refs/heads/{branch_name}",
                json={"sha": commit_sha},
            )
            patch_ref.raise_for_status()

            pr_resp = client.post(
                f"{self._base_url}/repos/{owner}/{repo}/pulls",
                json={
                    "title": pr_title,
                    "body": pr_body,
                    "head": branch_name,
                    "base": base_branch,
                },
            )
            pr_resp.raise_for_status()
            pr_data = pr_resp.json()
            return GitHubPublishResult(
                repo_full_name=f"{owner}/{repo}",
                branch_name=branch_name,
                base_branch=base_branch,
                commit_sha=commit_sha,
                pr_number=pr_data["number"],
                pr_url=pr_data["html_url"],
                title=pr_title,
                body=pr_body,
                status="open",
                review_status="awaiting_human_merge",
                is_simulated=False,
            )


class MockGitHubAdapter:
    """Explicitly simulated GitHub adapter when GitHub credentials are unavailable."""

    def get_repo_tree(self, owner: str, repo: str, branch: str = "main") -> list[str]:
        return ["README.md", "pyproject.toml", ".github/workflows/ci.yml"]

    def create_branch_commit_and_pr(
        self,
        *,
        owner: str,
        repo: str,
        base_branch: str,
        branch_name: str,
        commit_message: str,
        files: dict[str, str],
        pr_title: str,
        pr_body: str,
    ) -> GitHubPublishResult:
        digest = hashlib.sha1(f"{owner}/{repo}:{branch_name}:{len(files)}".encode("utf-8")).hexdigest()
        pr_num = (int(digest[:4], 16) % 900) + 100
        return GitHubPublishResult(
            repo_full_name=f"{owner}/{repo}",
            branch_name=branch_name,
            base_branch=base_branch,
            commit_sha=digest,
            pr_number=pr_num,
            pr_url=f"https://github.com/{owner}/{repo}/pull/{pr_num} (simulated)",
            title=pr_title,
            body=(
                "> **Simulated GitHub PR**: Real GitHub credentials were not configured.\n\n"
                + pr_body
            ),
            status="open",
            review_status="awaiting_human_merge",
            is_simulated=True,
        )


def get_github_adapter(github_mode: str, token: str | None, base_url: str = "https://api.github.com") -> GitHubAdapter:
    if github_mode == "live":
        return LiveGitHubAdapter(token=token or "", base_url=base_url)
    return MockGitHubAdapter()
