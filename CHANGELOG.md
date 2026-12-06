# Changelog

## v0.2.0 — 2026-12-06

- [First PyPI release](https://pypi.org/project/git-repoport/0.2.0/), available with `python -m pip install git-repoport`.
- The distribution and console command changed from `repoport` in v0.1.0 to `git-repoport`. The Python import is now `git_repoport`.
- Explicit repository targets reject inherited Git repository and index overrides. Omitting the target preserves the current Git context, including intentional alternate indexes.
- An explicitly empty path now exits with a usage error.
