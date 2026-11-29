# Security notes

## Scope

IPLytics is an educational, local-first analytics project. The Streamlit UI has no user login or role-based access control and is not designed for public or multi-user deployment. Keep it on the local machine unless authentication, transport security, and access controls are added for a specific deployment.

## Secrets and configuration

- Keep MongoDB connection details in `.env`; `.env` is ignored by Git. `.env.example` contains local development defaults only.
- Never commit `.env`, credentials, private keys, database archives, or production exports. If a secret was committed, rotate it; removing it from the latest commit does not remove it from Git history.
- Use a dedicated MongoDB database and least-privilege database user outside local development. Require authentication and TLS when MongoDB is remote, and restrict network access to trusted application hosts.
- Do not place secrets in Streamlit page text, exceptions, logs, benchmark CSVs, or screenshots.

## Network and data changes

- `.streamlit/config.toml` binds Streamlit to `127.0.0.1` and limits displayed error details to the error type.
- MongoDB writes are limited to the import and demonstration/benchmark utilities. The importer replaces the configured `matches` and `deliveries` collections. `embedded_design` replaces `matches_embedded` and updates the `matches` validator. `benchmark` removes and recreates only its named delivery indexes. Read each command's warning in [testing.md](testing.md) before running it.
- Keep backups outside source control and restrict access to backup archives; they contain the full database.

## Dependencies and automation

- Direct Python dependencies are pinned in `requirements.txt` for reproducible installs.
- GitHub Actions runs `pip-audit` against those requirements. Dependabot checks Python packages and workflow action references weekly.
- CI has read-only repository permissions and uses a disposable MongoDB service for tests. The data importer runs only against that ephemeral service.
- Review dependency update changes and the resulting test/security checks before merging them.

## Reporting a vulnerability

Do not post credentials, exploit details, or private data in a public issue. Use GitHub's private vulnerability reporting for this repository if enabled; otherwise contact the repository maintainer privately and include only the information needed to reproduce the issue.
