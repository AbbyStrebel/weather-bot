# Threat model: weather-bot

Method: STRIDE over a data-flow diagram. See the [OWASP Threat Modeling](https://community.owasp.org/Threat_Modeling) page for background.
Diagram: [`weather-bot.threatdragon.json`](weather-bot.threatdragon.json). Open it at <https://threatdragon.com> (Open existing model, local file). The JSON in this repo is the source of truth, so re-export it after edits.

## Scope

In scope: the bot process and container, the SQLite preferences file, calls to Open-Meteo, and the GitHub repo and Actions pipeline that builds it.
Out of scope: Discord's own platform security and Open-Meteo's infrastructure. The home server's OS hardening is out of scope, but is listed as an assumption.

## Assets

| Asset | Why it matters |
|---|---|
| `DISCORD_TOKEN` | Full control of the bot account. |
| Source and CI pipeline | Code that runs on the home server. |
| Preferences DB | Discord user IDs and a unit choice. Low sensitivity, but still user data. |
| Host and network | The bot runs on a home network. |

## Data flow

```
Discord user -> Discord platform -> [ bot container -> Prefs SQLite ] -> Open-Meteo
                                    (home server trust boundary)
GitHub (repo, Actions, GHCR) -> bot container (deploy)
```

Trust boundary: the home server. Everything that crosses it is over TLS and is treated as untrusted input (Discord interactions) or untrusted data (API responses).

## Assumptions

- The home server is patched and not otherwise exposed. The bot opens **no inbound ports**. It uses an outbound Discord gateway websocket.
- Only slash commands are used, so no privileged intents (message content, members, presence) are requested.
- Open-Meteo is used without a key, so there is no second secret.

## Threats and mitigations

| ID | Threat | STRIDE | Severity | Mitigation | Where verified |
|---|---|---|---|---|---|
| T1 | Discord token leaked via repo, logs, image or CI | Info disclosure | High | Env var only. `.env` git-ignored and excluded from the image. gitleaks in CI. Token is never logged by our code. httpx/httpcore loggers set to WARNING so request URLs are not logged. Token is never in CI. | CI `secrets` job, `.dockerignore` |
| T2 | Malicious or vulnerable dependency or base image | Tampering | High | `requirements.txt` is a hash-locked, fully resolved file, installed with `pip --require-hashes`. Base image pinned by digest. pip-audit (on the lockfile), Dependabot, CodeQL and Trivy in CI. | Dockerfile, CI `lint-test` and `container` jobs |
| T3 | Spoofed, tampered or oversized API response | Spoofing | Medium | HTTPS with cert verification. Response capped at 256 KiB while streaming. Payload parsed by pydantic models, then mapped to bounded models (ranges, string lengths, list sizes). Replies are truncated to Discord's 2000-char limit. | `tests/test_client_hardening.py` |
| T4 | Quota exhaustion or DoS | DoS | Medium | Per-user cooldown on **every** command. Global cap of 5 concurrent upstream calls. 10 s timeout. 10-minute response cache (repeat queries make no upstream call). Days clamped to 7, query capped at 100 chars (also enforced by Discord). Container limited to 256 MB and 100 PIDs. | `tests/test_cache_and_service.py`, `test_bot_glue.py`, `compose.yaml` |
| T5 | Crafted location string abuses the upstream request | Tampering | Medium | Query is an httpx param (URL-encoded), never string-built. Length cap and whitespace normalization. | `test_query_is_sent_as_param_not_interpolated` |
| T6 | Mass-mention or Markdown/link injection | Tampering | Low | `AllowedMentions.none()`. Error messages are fixed strings and never echo user input. The only echoed text is the place name returned by Open-Meteo (max 100 chars), which could in theory contain Markdown. Accepted. | `test_not_found_message_does_not_echo_input`, `test_bot_requests_no_privileged_intents` |
| T7 | Preferences DB disclosed or tampered with | Info disclosure | Low | Stores only Discord user ID and unit. Parameterized SQL. CHECK constraint. `PRAGMA secure_delete=ON`, so `/forgetme` overwrites the row. Docker volume owned by a non-root user. Volume snapshots or backups are outside the bot's control. | `test_secure_delete_is_enabled` |
| T8 | Container breakout or excess privilege | EoP | Medium | Non-root user, read-only root FS (only `/data` writable), `cap_drop: ALL`, `no-new-privileges`, memory and PID limits, no published ports, `init: true`. | `compose.yaml`; CI smoke test checks non-root |
| T9 | Compromised CI workflow or action | EoP | High | Actions pinned by SHA. `permissions: contents: read` by default. `persist-credentials: false`. The Discord token is never available to CI. On fork PRs the automatic `GITHUB_TOKEN` is read-only. Branch protection requires `CI green` **bound to the GitHub Actions app**, and `CI green` fails on skipped jobs. | `ci.yml`, `scripts/protect-main.sh` |
| T10 | No audit trail | Repudiation | Low | The bot logs the command name (never user content) and unhandled errors, and upstream failures with HTTP status only. No per-user audit trail, which is accepted for v1. | `bot.py`, `test_failures_are_logged_without_user_input` |

## Residual risk and follow-ups

- **Token rotation** is manual. Rotate in the Discord developer portal if there is any doubt, then update the GitHub secret and `.env`.
- **Rate limits and the cache are per-process memory**, so they reset on restart. Fine for one instance.
- **City queries are held in memory** (as cache keys) for up to 10 minutes. They are never written to disk or logs.
- **Hash-locking only protects what was locked.** A package compromised before you ran `pip-compile` is still trusted. Review Dependabot PRs rather than auto-merging.
- **Branch protection** only counts if it is on. Run `scripts/protect-main.sh` and verify with the steps in `docs/CICD.md`.
- When Doppler is adopted, replace the plain env var with OIDC-fetched secrets and update T1.
- Revisit this model before adding scheduled alerts, a public-facing webhook, or any new data store.
