# CI/CD

## Flow

```
feature branch -> pull request -> CI (all jobs) -> "CI green" -> merge to main -> (later) tagged release -> GHCR
```

Nothing reaches `main` except through a pull request whose `CI green` check passed.

## Workflows

| File | Trigger | Jobs |
|---|---|---|
| `.github/workflows/ci.yml` | PR, push to `main` | `lint-test` (py3.12, 3.13, 3.14), `secrets` (gitleaks), `container` (Docker build, non-root smoke test, Trivy), `ci-green` |
| `.github/workflows/codeql.yml` | PR, push to `main`, weekly | CodeQL for Python |
| `.github/dependabot.yml` | weekly | pip, GitHub Actions, Docker updates |

### What each job guards against

| Job | Catches | Threat |
|---|---|---|
| ruff check / format | Bugs, unsafe patterns (`S` rules), style drift | T2, T5 |
| pytest | Behavior regressions, input handling | T3, T4, T5, T7 |
| pip-audit (on `requirements.txt`) | Known-vulnerable dependencies | T2 |
| gitleaks | Committed secrets, including in history | T1 |
| Docker build + Trivy | Vulnerable base image or packages (HIGH/CRITICAL) | T2, T8 |
| CodeQL | Static-analysis findings | T2, T5 |

### Why `CI green`

Matrix jobs have names like `lint + test (py3.12)`. If you require those directly, renaming or changing the matrix breaks branch protection. `CI green` is one stable job that depends on all the others, so branch protection never changes. It passes only if every job result is exactly `success`. A skipped job fails the gate, so a future `if:` condition can't silently remove a check. Same idea as in [git-your-ship-together](https://github.com/ChiefGyk3D/git-your-ship-together).

## Hardening rules in these workflows

- **Pin actions by commit SHA**, with the version in a trailing comment. Tags can be moved, SHAs can't. Dependabot keeps the SHAs current.
- **`permissions: contents: read`** at the top of every workflow. A job gets more only if it needs it (CodeQL gets `security-events: write`).
- **`persist-credentials: false`** on checkout, so later steps can't reuse the token.
- **No secrets are used on pull requests.** The only token is the automatic `GITHUB_TOKEN`. The Discord token is never in CI.
- **`concurrency`** cancels superseded runs.

## Branch protection

Apply once with:

```bash
scripts/protect-main.sh            # defaults to AbbyStrebel/weather-bot, main
```

It sets, on `main`:

| Setting | Value | Why |
|---|---|---|
| Required check | `CI green`, bound to the GitHub Actions app (id 15368) and up to date with `main` | Nothing merges red, and a status posted by anything else under that name doesn't count |
| Pull request required | yes, 0 approvals | Solo repo, but every change still goes through CI |
| Enforce for admins | yes | You can't skip it by accident |
| Linear history | yes | Squash or rebase merges only |
| Conversation resolution | required | |
| Force pushes and deletion | blocked | |
| Auto-delete merged branches | on | |

It also enables Dependabot alerts and security updates, secret scanning, and push protection where the plan allows. Run it **after the first push**, because the branch must exist.

> The repo is public, so branch protection is available on the free plan. (On a private repo it would need a paid plan.) The threat model assumes protection is on, so T9 is only partly mitigated until you run the script and check it.

## Verify it works

```bash
git switch -c test/protection
echo "# x" >> README.md && git commit -am "test" 
git push origin test/protection     # fine
git switch main && git push         # should be rejected
```

## Secrets

Plain environment variables for now. The only secret is the Discord token, and it lives in `.env` on the home server, not in GitHub. CI needs no secrets. When you adopt Doppler, update threat T1 and replace `.env` with OIDC-fetched secrets.

## Dependencies and base image

- Python dependencies are locked in `requirements.txt` with hashes, and the Dockerfile installs them with `--require-hashes`.
- The base image is pinned by digest. Dependabot (docker ecosystem) proposes new digests.
- CI installs the dev extras from `pyproject.toml` (not the lockfile) for the 3.12 to 3.14 matrix, so it also catches breakage from newer dependency versions.

## Planned, not built yet

- Tag-triggered release: build, push to GHCR, sign with cosign, SBOM.
- Automated deploy to the home server (for example a self-hosted runner or a pull-based watcher). This brings new threats, so update the model first.
- Pre-commit hook for ruff and gitleaks.
