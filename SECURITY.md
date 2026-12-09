# Security policy

## Reporting a vulnerability

Please **do not open a public issue** for a security problem. Use GitHub's
[private vulnerability reporting](https://docs.github.com/en/code-security/security-advisories/guidance-on-reporting-and-writing-information-about-vulnerabilities/privately-reporting-a-security-vulnerability)
on this repository ("Security" tab → "Report a vulnerability"). You should receive an
acknowledgement within a few working days.

## Secrets

- API keys and other secrets belong in `.env` (copied from `.env.example`) or in the
  running app's settings, never in the repository. `.env`, `data/` and every key file are
  ignored by git.
- If a secret is ever committed, treat it as compromised: revoke it at the provider first,
  then remove it from history.

## Known gaps

Ponder is pre-release software. The open security work, including encryption of stored
keys, session-token hashing, rate limiting, security headers and the default seed-admin
credentials, is tracked in the revised plan
(`docs/audit/2026-12-09/PONDER_REVISED_PLAN_2026-12-09.md`, Phase 2). Do not expose an
instance on a public URL before that phase's gate passes.
