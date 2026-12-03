"""Documentation generation helpers for PRDs, architecture specs, and PR bodies."""


def build_pull_request_body(
    *,
    project_name: str,
    summary: str,
    changed_files: list[str],
    test_summary: str,
    security_summary: str,
    review_summary: str,
) -> str:
    """Assemble structured PR description with attached test and security results."""
    file_list = "\n".join(f"- `{path}`" for path in changed_files[:40])
    return (
        f"## Autonomous Implementation: {project_name}\n\n"
        f"{summary}\n\n"
        f"### Generated & Modified Files ({len(changed_files)})\n{file_list}\n\n"
        f"### Automated Test Results\n{test_summary}\n\n"
        f"### Security Audit Findings\n{security_summary}\n\n"
        f"### Code Review Verdict\n{review_summary}\n\n"
        "---\n"
        "_Human review and explicit merge approval are required before merging._"
    )
