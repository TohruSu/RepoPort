"""Verify release artifacts and exercise the installed wheel in isolation."""

import argparse
import configparser
from email import message_from_bytes
import os
from pathlib import Path, PurePosixPath
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import zipfile


NAME = "git-repoport"
MODULE = "git_repoport"
REPOSITORY = "https://github.com/TohruSu/RepoPort"


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def verify_artifact(names, package, license_path, metadata, entry_points, version):
    paths = set(names)
    legacy = {"repoport", "repoport.py", "repoport.exe", "repoport-script.py"}
    require(not any(legacy.intersection(PurePosixPath(path).parts) for path in paths),
            "Artifact contains legacy repoport files.")
    modules = ("__init__", "__main__", "checks", "cli", "git")
    require({f"{package}/{module}.py" for module in modules} | {license_path} <= paths,
            "Artifact is missing production modules or the license.")

    metadata = message_from_bytes(metadata)
    expected = {
        "Name": NAME,
        "Version": version,
        "Requires-Python": ">=3.11",
        "License-Expression": "MIT",
        "Description-Content-Type": "text/markdown",
    }
    for field, value in expected.items():
        require(metadata[field] == value, f"Expected {field}: {value}, got {metadata[field]!r}.")
    require(metadata.get_all("License-File") == ["LICENSE"], "Incorrect license file metadata.")
    require(not metadata.get_all("Requires-Dist"), "Unexpected runtime dependency metadata.")
    require(set(metadata.get_all("Project-URL", [])) == {
        f"Repository, {REPOSITORY}", f"Issues, {REPOSITORY}/issues",
    }, "Incorrect project URLs.")

    entries = configparser.ConfigParser()
    entries.read_string(entry_points.decode("utf-8"))
    require(entries.sections() == ["console_scripts"]
            and dict(entries["console_scripts"]) == {NAME: f"{MODULE}.cli:main"},
            "Incorrect console entry points.")


def verify_install(wheel, version):
    env = {key: value for key, value in os.environ.items()
           if not key.upper().startswith(("GIT_", "PIP_", "PYTHON"))}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               PIP_CONFIG_FILE=os.devnull, PIP_DISABLE_PIP_VERSION_CHECK="1")

    with tempfile.TemporaryDirectory(prefix="git-repoport-verify-") as directory:
        root = Path(directory)
        venv = root / "venv"
        fixture = root / "repository"

        def run(*args, cwd=root, code=0, stdin=None, overrides=None):
            result = subprocess.run(args, cwd=cwd, env=env | (overrides or {}),
                                    input=stdin, encoding="utf-8", errors="replace", capture_output=True)
            require(result.returncode == code,
                    f"{args}: expected exit {code}, got {result.returncode}.\n"
                    f"{result.stdout}{result.stderr}")
            return result

        run(sys.executable, "-m", "venv", str(venv))
        scripts = venv / ("Scripts" if os.name == "nt" else "bin")
        suffix = ".exe" if os.name == "nt" else ""
        python, cli = str(scripts / f"python{suffix}"), str(scripts / f"{NAME}{suffix}")
        run(python, "-m", "pip", "install", "--no-index", "--no-deps", str(wheel))
        run(python, "-m", "pip", "check")
        require(not list(scripts.glob("repoport*")), "Legacy repoport launcher installed.")
        run(python, "-c", """
import importlib.metadata
import importlib.util
from pathlib import Path
import sys
import git_repoport

assert Path(git_repoport.__file__).resolve().is_relative_to(Path(sys.prefix).resolve())
assert git_repoport.__version__ == importlib.metadata.version("git-repoport") == sys.argv[1]
assert importlib.util.find_spec("repoport") is None
""", version)
        for command in ((cli,), (python, "-m", MODULE)):
            result = run(*command, "--version")
            require(result.stdout.strip() == f"{NAME} {version}" and not result.stderr,
                    f"{command}: incorrect version output.")
            result = run(*command, "--help")
            require(result.stdout.startswith(f"usage: {NAME} ") and not result.stderr,
                    f"{command}: incorrect help output.")

        run("git", "init", "--quiet", str(fixture))
        clean = run(cli, "check", cwd=fixture)
        require("0 tracked path(s), 0 finding(s)." in clean.stdout and not clean.stderr,
                "Expected a clean scan of the empty index.")
        blob = run("git", "hash-object", "-w", "--stdin", cwd=fixture, stdin="fixture").stdout.strip()
        index = ("git", "-c", "core.protectNTFS=false", "update-index", "-z", "--index-info")
        run(*index, cwd=fixture, stdin=f"100644 {blob}\tNUL.txt\0")
        findings = run(cli, "check", str(fixture), code=1)
        require("[windows-reserved-name] 'NUL.txt'" in findings.stdout and not findings.stderr,
                "Expected a reserved-name finding.")
        error = run(cli, "check", code=2)
        require(not error.stdout and f"{NAME}: error:" in error.stderr, "Expected a Git error.")
        empty = run(cli, "check", "", cwd=fixture, code=2)
        require(not empty.stdout and "PATH cannot be empty." in empty.stderr,
                "Expected an explicit empty-path error.")

        alternate = {"GIT_INDEX_FILE": str(root / "alternate.index")}
        run(*index, cwd=fixture, stdin=f"100644 {blob}\tAUX.txt\0", overrides=alternate)
        explicit = run(cli, "check", str(fixture), code=2, overrides=alternate)
        require(not explicit.stdout and "Explicit PATH conflicts with GIT_INDEX_FILE." in explicit.stderr,
                "An explicit target accepted an inherited alternate index.")
        implicit = run(cli, "check", cwd=fixture, code=1, overrides=alternate)
        require("[windows-reserved-name] 'AUX.txt'" in implicit.stdout and "NUL.txt" not in implicit.stdout
                and not implicit.stderr, "An implicit target did not use the inherited alternate index.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--release-tag", help="Require a matching release tag.")
    args = parser.parse_args()

    project_file = Path(__file__).resolve().parents[1] / "pyproject.toml"
    version = tomllib.loads(project_file.read_text(encoding="utf-8"))["project"]["version"]
    if args.release_tag is not None:
        require(args.release_tag == f"v{version}", f"Tag {args.release_tag!r} does not match {version}.")
    stem = f"{MODULE}-{version}"
    dist = args.directory.resolve()
    wheel = dist / f"{stem}-py3-none-any.whl"
    sdist = dist / f"{stem}.tar.gz"
    require(set(dist.iterdir()) == {wheel, sdist}, "Expected exactly one wheel and one sdist.")

    with zipfile.ZipFile(wheel) as archive:
        info = f"{stem}.dist-info"
        verify_artifact(archive.namelist(), MODULE, f"{info}/licenses/LICENSE",
                        archive.read(f"{info}/METADATA"), archive.read(f"{info}/entry_points.txt"), version)
    with tarfile.open(sdist) as archive:
        verify_artifact(archive.getnames(), f"{stem}/src/{MODULE}", f"{stem}/LICENSE",
                        archive.extractfile(f"{stem}/PKG-INFO").read(),
                        archive.extractfile(f"{stem}/src/{MODULE}.egg-info/entry_points.txt").read(), version)
    verify_install(wheel, version)
    print(f"Verified {wheel.name} and {sdist.name}, including installed CLI exit codes 0, 1, and 2.")


if __name__ == "__main__":
    main()
