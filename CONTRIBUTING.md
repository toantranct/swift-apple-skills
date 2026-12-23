# Contributing

Contributions should make the agent more correct without spending tokens on facts a modern coding model already knows.

1. Put procedural routing and guardrails in `SKILL.md`.
2. Put detailed, task-specific guidance in `references/`.
3. Use primary Apple, Swift.org, or Swift Evolution sources for version-sensitive claims.
4. Record the reviewed date near version-sensitive material.
5. Distinguish compiler deprecation from stylistic preference.
6. Add or update a case in `evals/routing-cases.json` when trigger behavior changes.
7. Run `python scripts/validate_repository.py` before opening a pull request.
8. On a Mac, run `python3 scripts/typecheck_snippets.py --only <skill>`. Without one, open the pull request and read the *Swift snippets* check: it reports APIs that the SDK does not have or has deprecated.

Mark code that is wrong on purpose with a comment that starts with `// ❌`.

Avoid universal words such as “always” and “never” unless the underlying requirement is genuinely invariant and the reference explains why.
