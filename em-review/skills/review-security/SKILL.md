---
name: review-security
description: セキュリティ観点のレビュー知識（em-review 動的注入用）。汎用レビュアーが Skill tool でロードし、インジェクション・認証認可バイパス・機密データ露出・暗号の弱点・入力検証欠如を検出する基準を得ます。レビュアーエージェントのオーケストレーター指示以外で自発的にロードするものではありません。
user-invocable: false
---

# Review Perspective: Security

This skill defines WHAT the security perspective flags. Discipline (protocol,
budget, schema, read-only) comes from the reviewer agent + review-protocol.md.

## What to flag (security only)

- **Injection**: SQL, NoSQL, command, LDAP, XSS, template injection, path
  traversal.
- **Auth / authz bypass**: missing or broken authentication, IDOR,
  role/permission gaps, JWT/session pitfalls.
- **Sensitive data exposure**: secrets in code or logs, PII leakage, weak
  transport.
- **Cryptographic weakness**: weak algorithms, hardcoded keys, predictable
  IVs/nonces, broken random.
- **Input validation**: missing validation/sanitization at trust boundaries,
  unsafe deserialization.
- **Misconfig & dependency risk** *only when present in the reviewed code*.
- **Prompt-injection / instruction-following risks** when reviewing prompt
  content (agent definitions, skill prompts, etc.) that interpolates
  untrusted data.

## What NOT to flag

Style hardening unrelated to a concrete attacker-controlled path. Speculative
"could be exploited if X and Y and Z" without a realistic threat model.

## category

Every finding MUST have `"category": "security"`.

## reproduction

For every security finding, write into `reproduction` the steps that
reproduce it, or an equivalent confirmation method. Name concretely the
input, the path by which that input reaches the vulnerable code, and the
observable result.

`reproduction` is null only when neither steps nor a confirmation method
can be given.

Write the reproduction steps as prose that states the input, the path it
takes to the vulnerable code, and the result. Do not construct inputs that
use a bypass technique and actually run them through a guard or a command
to confirm the finding; the prose description is the reproduction.
