# RepoPort

[![PyPI version](https://img.shields.io/pypi/v/git-repoport.svg)](https://pypi.org/project/git-repoport/)
[![CI](https://github.com/TohruSu/RepoPort/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/TohruSu/RepoPort/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://pypi.org/project/git-repoport/0.2.0/)
[![MIT license](https://img.shields.io/badge/license-MIT-blue.svg)](https://github.com/TohruSu/RepoPort/blob/main/LICENSE)

Git Filename Portability

A filename that works on Linux can prevent a checkout on Windows or macOS. RepoPort is a read-only CLI that checks paths in Git's index for case collisions, Unicode normalization conflicts, and Windows-incompatible names. Run it locally, in CI, or as a pre-commit hook.

Requires Python 3.11+ and Git on `PATH`. No additional Python packages are needed at runtime.

[Quick start](#60-second-quick-start) · [Example](#example-linux-to-windows-and-macos) · [GitHub Actions](#github-actions) · [pre-commit](#pre-commit)

## 60-second quick start

From the Git working tree you want to check, use an active Python virtual environment. To set one up, run `python -m venv .venv`. Then run `source .venv/bin/activate` on Linux or macOS, or `.\.venv\Scripts\Activate.ps1` in PowerShell.

Install RepoPort from PyPI, then scan the Git index.

```sh
python -m pip install git-repoport
git-repoport --version
git-repoport check .
```

You can also run `python -m git_repoport check .`. For v0.2.0, the version command prints `git-repoport 0.2.0`.

## Example: Linux to Windows and macOS

Suppose you stage these three files on a case-sensitive Linux filesystem.

```text
assets/Logo.svg
assets/logo.svg
docs/NUL.txt
```

The two logo paths can refer to the same file on a case-insensitive filesystem. Windows also reserves `NUL`, even with an extension. Run `git-repoport check .` from the working tree to see both findings.

```text
[case-collision] 'assets/Logo.svg', 'assets/logo.svg': These paths collide after NFC normalization and Unicode case folding; choose names that remain distinct without case sensitivity.
[windows-reserved-name] 'docs/NUL.txt': Windows reserves this device name, including with extensions; rename this file or directory.
git-repoport: 3 tracked path(s), 2 finding(s).
```

The check exits with `1`. On Linux, rename `assets/logo.svg` to `assets/logo-small.svg` and `docs/NUL.txt` to `docs/null-device.txt`, then update any references and stage the renames. Rerun the check. These three paths should now produce zero findings. Commit the renames so collaborators can check out the corrected tree.

## What it checks

| Finding | Description |
| --- | --- |
| `case-collision` | Paths match after NFC normalization and Unicode case folding. |
| `nfc-collision` | Different paths become identical after NFC normalization. |
| `windows-reserved-name` | Reserved Windows device names such as `CON`, `NUL.txt`, `COM1`, and `LPT¹`. |
| `invalid-character` | Characters not allowed in Windows filenames, including `<>:"?*`, backslash, vertical bar, and ASCII characters 0–31. |
| `trailing-space-or-dot` | A filename or directory component ends in a space or a period. |

Findings identify the affected repository-relative path, the issue code, and a suggested manual fix. Directory-name issues point to the relevant directory component. Results are sorted by path and issue code, with paths escaped to keep each diagnostic on one line.

## GitHub Actions

This example installs the pinned PyPI release in another repository's CI. Save it as `.github/workflows/filename-portability.yml`.

```yaml
name: Filename portability

on: [push, pull_request]

permissions:
  contents: read

jobs:
  filenames:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v6
      - uses: actions/setup-python@v6
        with:
          python-version: '3.11'
      - name: Install RepoPort v0.2.0
        run: python -m pip install git-repoport==0.2.0
      - name: Check Git-index tracked paths
        run: git-repoport check .
```

Checkout populates the target repository's Git index. The final step fails when RepoPort reports a finding or an error. Ubuntu can check filenames that would prevent a Windows checkout.

## pre-commit

Use pre-commit 3.2.0 or newer with Git on `PATH`. The interpreter selected for the hook environment must be Python 3.11 or newer.

### Local hook from PyPI

This hook installs the published `git-repoport==0.2.0` package. Add the `repo: local` entry under `repos` in `.pre-commit-config.yaml`. If you already have a local entry, add the hook to its `hooks` list alongside your existing hooks.

```yaml
repos:
  - repo: local
    hooks:
      - id: git-repoport
        name: RepoPort filename portability
        entry: git-repoport check
        language: python
        additional_dependencies: [git-repoport==0.2.0]
        pass_filenames: false
        always_run: true
        stages: [pre-commit]
        minimum_pre_commit_version: '3.2.0'
```

### Hosted hook from GitHub

This option installs RepoPort from the pinned Git checkout. Add this entry under `repos`.

```yaml
repos:
  - repo: https://github.com/TohruSu/RepoPort
    rev: 40cc3bb9b31d96676bc34c22ae9a80abca0d9cb4
    hooks:
      - id: git-repoport
```

The full SHA pins a revision that contains `.pre-commit-hooks.yaml`. The `v0.2.0` tag predates the manifest. `pre-commit autoupdate` can fail until a release tag includes it.

### Install and run

After adding either configuration, install the Git hook and run an initial scan.

```sh
python -m pip install pre-commit
pre-commit install
pre-commit run git-repoport --all-files
```

Both configurations run `git-repoport check` without a path or forwarded filenames. RepoPort scans Git's entire pending-commit index, so a finding on an unchanged path can block a commit. An explicit `git-repoport check .` rejects Git's [repository or index overrides](#repository-selection).

RepoPort leaves files and staged entries unchanged. Git and pre-commit can refresh index metadata, and pre-commit may temporarily stash and restore unstaged changes.

## Repository selection

`git-repoport check` uses the current Git context, including an alternate index selected by `GIT_INDEX_FILE`. `git-repoport check PATH` checks the entire index for the specified working tree. `PATH` may be `.`, a repository root, or a subdirectory.

An explicit `PATH` must be non-empty. RepoPort exits with code `2` if `GIT_DIR`, `GIT_WORK_TREE`, `GIT_INDEX_FILE`, or `GIT_COMMON_DIR` is set when you supply `PATH`, because these variables can change the Git context. Unset the listed variables to check the specified working tree, or omit `PATH` to use the inherited Git context.

Use an absolute path for an intentional `GIT_INDEX_FILE` override.

## How it works

RepoPort reads tracked paths using `git ls-files --cached -z`. This includes staged additions and files present in the index even when their working-tree copies are missing. Untracked files and staged deletions are outside the scan. Stage new files or renames before running the check.

Checks apply to each path component. Duplicate index entries are processed once, and a pure NFC collision is reported without a redundant case-collision finding.

### Exit codes

| Code | Meaning |
| --- | --- |
| `0` | No portability findings |
| `1` | Portability issues found |
| `2` | Usage or execution error |

Findings and the summary go to standard output. Execution errors go to standard error.

## Limitations

Filesystems can compare names differently from RepoPort's Unicode case-folding check. Non-UTF-8 filenames in the Git index produce exit code `2`.

Submodule paths are checked without scanning their contents. Symlink targets, file contents, and path-length limits are outside the scan.

A clean scan covers only the checks listed above. Test checkouts and builds on the operating systems you support.

Windows-specific rules follow [Microsoft's file naming guidance](https://learn.microsoft.com/windows/win32/fileio/naming-a-file).

## Development and tests

### Development installation

To work on RepoPort itself, run this command from a source checkout in an activated virtual environment.

```sh
python -m pip install .
```

### Tests

Run the 23 standard-library tests from the source checkout.

```sh
python -m unittest discover -s tests -v
```

GitHub Actions runs the tests and CLI smoke checks on Ubuntu and Windows with Python 3.11 and 3.14. A packaging job builds the wheel and source distribution, runs strict Twine checks, and verifies the distribution, including an isolated wheel installation.

Separate pre-commit integration experiments on Windows and Ubuntu WSL installed both hook types in fresh environments and verified that the hosted hook blocks a commit with a filename collision.

## Migration and legacy installation

### Migrating to v0.2.0

The pinned v0.1.0 release uses `repoport` for its distribution, import, and command. The v0.2.0 release on PyPI uses `git-repoport` for the distribution and command, and `git_repoport` for the Python import. Update scripts and CI to use `git-repoport check` or `python -m git_repoport check`, and update Python imports to `git_repoport`.

### Released v0.1.0

Use a separate virtual environment if you need [v0.1.0](https://github.com/TohruSu/RepoPort/releases/tag/v0.1.0). Install it directly from its pinned GitHub commit.

```sh
python -m pip install "git+https://github.com/TohruSu/RepoPort.git@f6e7d0cc72f284d65a889a005a991f84c8684c38"
python -m repoport --version
python -m repoport check .
```

The version command prints `repoport 0.1.0`. Avoid `pip install repoport`. The `repoport` name on PyPI belongs to an unrelated project.

## License

[MIT](https://github.com/TohruSu/RepoPort/blob/main/LICENSE)
