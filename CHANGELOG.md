# Changelog

## v0.2.0 (pending release)

- Explicit repository targets reject inherited Git repository and index overrides. Omitting the target preserves the current Git context, including intentional alternate indexes.
- An explicitly empty path now exits with a usage error.
- The distribution and console command are now `git-repoport`, and the Python import is `git_repoport`.
- Install the development package from the source checkout with `python -m pip install .`. Run it with `git-repoport check` or `python -m git_repoport check`.
