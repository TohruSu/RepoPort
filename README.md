# RepoPort

[![PyPI version](https://img.shields.io/pypi/v/git-repoport.svg)](https://pypi.org/project/git-repoport/)

**Git Filename Portability**

**Filenames that work on Linux can cause checkout problems on Windows or macOS.**

RepoPort is a small, read-only Python CLI for local development and CI. It checks paths in Git's index for case collisions, Unicode normalization conflicts, and Windows-incompatible names.

See the [example with `assets/Logo.svg`, `assets/logo.svg`, and `docs/NUL.txt`](#example-linux-to-windows-and-macos).

Requires Python 3.11+ and Git on PATH. No additional Python packages are needed at runtime.

[Quick start](#60-second-quick-start) · [GitHub Actions](#github-actions) · [pre-commit](#pre-commit)

## 60-second quick start

From the Git working tree you want to check, create a virtual environment with `python -m venv .venv` or use an existing one. Activate it with `source .venv/bin/activate` on Linux/macOS or `.\.venv\Scripts\Activate.ps1` in Windows PowerShell.

Install from PyPI and check the current working tree.

```sh
python -m pip install git-repoport
git-repoport --version
git-repoport check .
```

You can also run `python -m git_repoport check .`. For v0.2.0, the version command prints `git-repoport 0.2.0`. A clean check exits with `0` and prints a summary with the repository's tracked-path count.

### Repository selection

`git-repoport check` uses the current Git context, including an alternate index selected by `GIT_INDEX_FILE`. `git-repoport check PATH` checks the entire index for the specified working tree. `PATH` may be `.`, a repository root, or a subdirectory.

An explicit `PATH` must be non-empty. RepoPort exits with code `2` if `GIT_DIR`, `GIT_WORK_TREE`, `GIT_INDEX_FILE`, or `GIT_COMMON_DIR` is set when you supply `PATH`, because these variables can change the Git context. Unset the listed variables to check the specified working tree, or omit `PATH` to use the inherited Git context.

### Released v0.1.0

Install [v0.1.0](https://github.com/TohruSu/RepoPort/releases/tag/v0.1.0) directly from GitHub, pinned to its release commit; you do not need to clone RepoPort first:

```sh
python -m pip install "git+https://github.com/TohruSu/RepoPort.git@f6e7d0cc72f284d65a889a005a991f84c8684c38"
python -m repoport --version
python -m repoport check .
```

This pinned release uses `repoport` as its console command and Python module name. The version command prints `repoport 0.1.0`.

Do not install the legacy release using `pip install repoport`: that PyPI name belongs to an unrelated project. Use the pinned GitHub installation above in a separate virtual environment.

### Migrating to v0.2.0

The pinned v0.1.0 release uses `repoport` for its distribution, import, and command. The v0.2.0 release on PyPI uses `git-repoport` for the distribution and command, and `git_repoport` for the Python import. Update scripts and CI to use `git-repoport check` or `python -m git_repoport check`, and update Python imports to `git_repoport`.

When your workflow intentionally supplies an alternate Git index, omit `PATH` to keep that context. For an explicit target, including `.`, follow the [repository-selection rules](#repository-selection) above.

### Example: Linux to Windows and macOS

A contributor on a case-sensitive Linux filesystem stages these three files:

```text
assets/Logo.svg
assets/logo.svg
docs/NUL.txt
```

The two logos have different names on Linux but collide on typical case-insensitive Windows and macOS filesystems. Windows also reserves `NUL`, including with a `.txt` extension. With RepoPort installed, run `git-repoport check .` before merging or sharing the repository:

```text
[case-collision] 'assets/Logo.svg', 'assets/logo.svg': These paths collide after NFC normalization and Unicode case folding; choose names that remain distinct without case sensitivity.
[windows-reserved-name] 'docs/NUL.txt': Windows reserves this device name, including with extensions; rename this file or directory.
git-repoport: 3 tracked path(s), 2 finding(s).
```

This check exits with `1`. On Linux, rename `assets/logo.svg` to a distinct name such as `assets/logo-small.svg` and `docs/NUL.txt` to `docs/null-device.txt`, update references, and stage the renames. Rerun the check; these three paths should now produce zero findings. Commit the corrected names so collaborators can check out the corrected tree. RepoPort only reports issues; it does not rename files or update references.

New files must be staged with `git add` to be checked. An unstaged rename does not update the names RepoPort sees in the index.

## Development installation

To work on RepoPort itself, run this command from a source checkout in an activated virtual environment.

```sh
python -m pip install .
```

## What it checks

| Finding | Description |
| --- | --- |
| `case-collision` | Paths become identical after Unicode case folding and NFC normalization. |
| `nfc-collision` | Different paths become identical after NFC normalization. |
| `windows-reserved-name` | Reserved Windows device names such as `CON`, `NUL.txt`, `COM1`, and `LPT¹`. |
| `invalid-character` | Characters not allowed in Windows filenames, including `<>:"?*`, backslash, vertical bar, and ASCII controls. |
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

Checkout populates the target repository's Git index; installing RepoPort does not change which repository is checked. The final step succeeds on exit `0`, fails on portability findings (`1`), and also fails on usage or execution errors (`2`). Ubuntu can check filenames that would prevent a Windows checkout. This scans only the checked-out index, so untracked build outputs are excluded and submodule contents need separate checks.

## pre-commit

Add this entry to the `repos` list in `.pre-commit-config.yaml`. If the file already has a `repo: local` entry, add the new hook to its `hooks` list and keep the existing hooks.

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

Install pre-commit, register the Git hook, and run an initial scan.

```sh
python -m pip install pre-commit
pre-commit install
pre-commit run git-repoport --all-files
```

The hook needs Git on `PATH` and a hook environment using Python 3.11 or newer. The `pre-commit` stage name requires pre-commit 3.2.0 or newer.

RepoPort scans every path in Git's index, including unchanged paths. Existing portability findings can block a commit even when none of the affected paths changed. The hook passes no filenames and omits `PATH` to inherit Git's pending-commit context. `git-repoport check .` rejects repository and index overrides that Git can supply during a commit. Use an absolute path for an intentional `GIT_INDEX_FILE` override.

RepoPort reads the index without changing files or staged entries. Git and pre-commit can refresh index metadata or temporarily stash and restore unstaged changes.

For a repository-hosted hook, pin a full commit SHA that contains `.pre-commit-hooks.yaml`. The `v0.2.0` tag predates the manifest, so use the PyPI-based example for that version.

## How it works

RepoPort reads tracked paths using `git ls-files --cached -z`. This includes staged additions and files present in the index even when their working-tree copies are missing. Untracked files and staged deletions are outside the scan.

Checks apply to each path component. Duplicate index entries are processed once, and a pure NFC collision is reported without a redundant case-collision finding.

RepoPort never changes repository files or the Git index.

### Exit codes

| Code | Meaning |
| --- | --- |
| `0` | No portability findings |
| `1` | Portability issues found |
| `2` | Usage or execution error |

Findings and the summary go to standard output; execution errors go to standard error. These exit codes make RepoPort easy to use in local checks or CI.

## Limitations

Unicode case folding is a conservative portability check rather than a precise model of every filesystem. Non-UTF-8 filenames in the Git index produce exit code `2`.

Submodule paths are checked without scanning their contents. Symlink targets, file contents, and path-length limits are not analyzed. RepoPort reports potential issues but leaves renaming decisions to you.

Exit `0` means none of the implemented checks found a problem; it does not guarantee that a repository will work on every operating system or filesystem.

Windows-specific rules follow [Microsoft's file naming guidance](https://learn.microsoft.com/windows/win32/fileio/naming-a-file).

## Tests

Run the standard-library test suite:

```sh
python -m unittest discover -s tests -v
```

GitHub Actions runs the tests on Ubuntu and Windows with Python 3.11 and 3.14. The pinned v0.1.0 release includes 19 automated tests.

## License

[MIT](https://github.com/TohruSu/RepoPort/blob/main/LICENSE)
