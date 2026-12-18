# Documentation

A central home for technical documentation and other Markdown notes. Keep the
repository focused on readable `.md` files, organized by topic:

- [Projects](Projects/README.md) — project-specific documentation.
- [Development](Development/README.md) — development practices and workflows.
- [Environment](Environment/README.md) — tools, setup, and environment notes.
- [Archive](Archive/README.md) — older or inactive documentation.

## Markdown-only policy

The `.gitignore` excludes files by default and allows `.md` files and the
`.gitignore` policy file. Git does not track empty directories, so each
directory contains a Markdown index.

This is an exclusion rule, not repository enforcement: `.gitignore` does not
affect files already tracked, and a user can force-add an ignored file with
`git add -f`. Review changes before committing and use server-side policy or
automation if strict enforcement is required.
