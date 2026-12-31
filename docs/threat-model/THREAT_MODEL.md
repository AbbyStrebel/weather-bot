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
| T1 | Discord token leaked via repo, logs, image or CI | Info disclosure | High | Env var or GitHub secret only. `.env` git-ignored and excluded from the image. gitleaks in CI. discord.py's log handler disabled. | CI `secrets` job |
| T2 | Malicious or vulnerable dependency | Tampering | High | Few dependencies with version bounds. pip-audit, Dependabot, CodeQL and Trivy in CI. | CI `audit`, `codeql`, `container` jobs |
| T3 | Spoofed or tampered API response | Spoofing | Medium | HTTPS with cert verification. pydantic range and type validation. Output is plain text only. | `tests/test_weather_client.py` |
| T4 | Quota exhaustion or DoS | DoS | Medium | 5 s per-user cooldown, 10 s timeout, days clamped to 7, query length cap, generic upstream error. | tests (clamp, errors) |
| T5 | Crafted location string abuses the upstream request | Tampering | Medium | Query is an httpx param (URL-encoded), never string-built. Length cap. | `test_query_is_sent_as_param_not_interpolated` |
| T6 | Mass-mention or markdown injection | Tampering | Low | `AllowedMentions.none()`. Only API-provided names are echoed. | code review (`bot.py`) |
| T7 | Preferences DB disclosed or tampered with | Info disclosure | Low | Only user ID and unit stored. Parameterized SQL. CHECK constraint. `/forgetme` deletes the row. | `tests/test_units_prefs_formatting.py` |
| T8 | Container breakout or excess privilege | EoP | Medium | Non-root user, read-only root FS, `cap_drop: ALL`, `no-new-privileges`, no published ports. | `compose.yaml`, Trivy |
| T9 | Compromised CI workflow or action | EoP | High | Actions pinned by SHA. Least-privilege `permissions`. No secrets on fork PRs. Branch protection requires `CI green`. | `.github/workflows/ci.yml` |
| T10 | No audit trail | Repudiation | Low | Accepted for v1. Log command names and errors, not user content. | n/a |

## Residual risk and follow-ups

- **Token rotation** is manual. Rotate in the Discord developer portal if there is any doubt, then update the GitHub secret and `.env`.
- **Bot-side rate limiting** is per-process memory, so it resets on restart. This is fine for one instance.
- When Doppler is adopted, replace the plain env var with OIDC-fetched secrets and update T1.
- Revisit this model before adding scheduled alerts, a public-facing webhook, or any new data store.
