# Security policy

## Supported versions

Commonality is alpha (0.x). Only the latest commit on `main` and the most recent release, once there is one, get security fixes.

## Reporting a vulnerability

Please do not open a public issue for a vulnerability that has not been fixed.

Use GitHub's private reporting: on the repository's **Security** tab choose **Report a vulnerability**
(https://github.com/Mehul-Gupta-SMH/Commonality/security/advisories/new). Include what you did, what you expected,
what happened, and the commonality version or commit.

I aim to acknowledge a report within 7 days and to tell you what I plan to do about it. This is a small project
maintained by one person, so that is a target, not a guarantee. Fixes are published with a GitHub security advisory,
and I will credit you if you want to be named.

## What counts

Commonality is a guardrail for AI coding agents, not a sandbox. It reads files and runs inside the agent's own
environment, and an agent with a shell can do things it cannot see. The README's [Limits](README.md#limits)
section lists what it does not stop. Those limits are known design limits, so report them as ordinary issues.

Reports I want as vulnerabilities, for example:

- a hook that lets an edit through when it should refuse, or exits in a way Claude Code treats as success, in a case the README does not already describe;
- the lock accepting changed rules, skills or overlay without noticing;
- a crafted rule, overlay, work item or skill file that runs code, reads or writes outside the repository, or hangs the hook when commonality loads it (for example a rule regex that backtracks catastrophically);
- the published package containing something it should not.

## Hardening for teams

The overlay (`commonality.toml`) and the lock are the control point. See
[Who may turn a rule off](README.md#who-may-turn-a-rule-off) for `strict_overlay`, CODEOWNERS and a reviewer-gated
CI approval.
