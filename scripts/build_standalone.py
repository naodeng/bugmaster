#!/usr/bin/env python3
"""Copy a canonical skill and its referenced patterns into a portable local directory."""
import argparse
import hashlib
import json
import os
import pathlib
import shutil
import sys
import tempfile
import uuid

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _is_junction(path):
    junction_check = getattr(path, "is_junction", None)
    if junction_check is None:
        return os.name == "nt"
    return junction_check()


def _parse_linux_mountinfo(contents):
    mount_points = set()
    for line in contents.splitlines():
        fields = line.split(" ", 5)
        if len(fields) < 6:
            raise ValueError("unsafe-source-path")
        mount_point = fields[4]
        for escaped, character in (
            ("\\040", " "),
            ("\\011", "\t"),
            ("\\012", "\n"),
            ("\\134", "\\"),
        ):
            mount_point = mount_point.replace(escaped, character)
        mount_points.add(pathlib.Path(mount_point).resolve())
    return mount_points


def _linux_mount_points():
    if not sys.platform.startswith("linux"):
        return set()
    try:
        contents = pathlib.Path("/proc/self/mountinfo").read_text(encoding="utf-8")
    except (OSError, UnicodeError) as error:
        raise ValueError("unsafe-source-path") from error
    return _parse_linux_mountinfo(contents)


def _contains_source_mountpoint(source, trusted_root, mount_points):
    source = source.resolve()
    trusted_root = trusted_root.resolve()
    return any(
        mount_point == source
        or source in mount_point.parents
        or (trusted_root in mount_point.parents and mount_point in source.parents)
        for mount_point in mount_points
    )


def _validate_source_tree(source, trusted_root):
    trusted_root_resolved = trusted_root.resolve()
    if (
        trusted_root.is_symlink()
        or _is_junction(trusted_root)
        or source.is_symlink()
        or _is_junction(source)
        or not source.resolve().is_relative_to(trusted_root_resolved)
        or any(
            path.is_symlink()
            or _is_junction(path)
            or not path.resolve().is_relative_to(trusted_root_resolved)
            for path in source.rglob("*")
        )
    ):
        raise ValueError("unsafe-source-path")
    if _contains_source_mountpoint(source, trusted_root, _linux_mount_points()):
        raise ValueError("unsafe-source-path")


def build(skill, out):
    catalog = json.loads((ROOT / "registry/capabilities.json").read_text())
    entry = next((item for item in catalog["capabilities"] if item["skill"] == skill), None)
    if not entry:
        raise ValueError("unknown-skill")

    skills_root = ROOT / "skills"
    skill_source = skills_root / skill
    _validate_source_tree(skill_source, skills_root)
    patterns_root = ROOT / "patterns"
    pattern_sources = {}
    for pattern_id in entry["patternIds"]:
        matches = list(patterns_root.glob(f"*/{pattern_id}"))
        if len(matches) != 1:
            raise ValueError("missing-or-duplicate-pattern:" + pattern_id)
        _validate_source_tree(matches[0], patterns_root)
        pattern_sources[pattern_id] = matches[0]

    requested_output = pathlib.Path(out)
    out = pathlib.Path(os.path.abspath(out))
    if out.is_symlink():
        raise ValueError("unsafe-output-path")
    root = ROOT.resolve()
    resolved_out = out.resolve()
    bundle_root = root / "dist" / "standalone"

    try:
        out.relative_to(pathlib.Path(os.path.abspath(ROOT)))
    except ValueError:
        output_is_in_repository = False
    else:
        output_is_in_repository = True

    try:
        relative_output = resolved_out.relative_to(bundle_root)
    except ValueError:
        if (
            output_is_in_repository
            or root == resolved_out
            or root in resolved_out.parents
            or resolved_out in root.parents
        ):
            raise ValueError("unsafe-output-path")
    else:
        if not relative_output.parts:
            raise ValueError("unsafe-output-path")
        out = resolved_out

    if out.exists():
        manifest_path = out / "manifest.json"
        if (
            not out.is_dir()
            or manifest_path.is_symlink()
            or not manifest_path.is_file()
        ):
            raise ValueError("unsafe-output-path")
        try:
            previous_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, ValueError, UnicodeError) as error:
            raise ValueError("unsafe-output-path") from error
        if (
            not isinstance(previous_manifest, dict)
            or previous_manifest.get("skill") != skill
        ):
            raise ValueError("unsafe-output-path")
        path_format = previous_manifest.get("pathFormat")
        if path_format not in (None, "posix-v1"):
            raise ValueError("unsafe-output-path")
        legacy_paths = path_format is None
        try:
            existing_files = {}
            existing_directories = set()
            for file_path in out.rglob("*"):
                if file_path.is_symlink():
                    raise ValueError("unsafe-output-path")
                relative_path = file_path.relative_to(out).as_posix()
                if file_path.is_dir():
                    existing_directories.add(relative_path)
                elif file_path.is_file():
                    if file_path != manifest_path:
                        existing_files[relative_path] = hashlib.sha256(
                            file_path.read_bytes()
                        ).hexdigest()
                else:
                    raise ValueError("unsafe-output-path")
        except OSError as error:
            raise ValueError("unsafe-output-path") from error
        previous_files = previous_manifest.get("files")
        if (
            legacy_paths
            and "directories" not in previous_manifest
            and isinstance(previous_files, dict)
            and "manifest.json" in previous_files
        ):
            previous_files = {
                name: digest
                for name, digest in previous_files.items()
                if name != "manifest.json"
            }
        files_match = previous_files == existing_files
        if legacy_paths and isinstance(previous_files, dict) and not files_match:
            normalized_files = {}
            has_normalized_collisions = False
            for name, digest in previous_files.items():
                normalized_name = name.replace("\\", "/")
                if normalized_name in normalized_files:
                    has_normalized_collisions = True
                normalized_files[normalized_name] = digest
            files_match = (
                not has_normalized_collisions and normalized_files == existing_files
            )
        source_directories = {
            directory.relative_to(skill_source).as_posix()
            for directory in skill_source.rglob("*")
            if directory.is_dir()
        }
        for pattern_id, source in pattern_sources.items():
            source_directories.add(f"patterns/{pattern_id}")
            source_directories.update(
                f"patterns/{pattern_id}/{directory.relative_to(source).as_posix()}"
                for directory in source.rglob("*")
                if directory.is_dir()
            )
        if pattern_sources:
            source_directories.add("patterns")
        if "directories" not in previous_manifest:
            expected_directories = sorted(
                {
                    parent.as_posix()
                    for file_name in existing_files
                    for parent in pathlib.Path(file_name).parents
                    if str(parent) != "."
                }
                | (source_directories & existing_directories)
            )
            directories_match = expected_directories == sorted(existing_directories)
        else:
            expected_directories = previous_manifest["directories"]
            if not isinstance(expected_directories, list) or any(
                not isinstance(directory, str) for directory in expected_directories
            ):
                raise ValueError("unsafe-output-path")
            if legacy_paths:
                normalized_directories = [
                    directory.replace("\\", "/") for directory in expected_directories
                ]
                directories_match = (
                    sorted(expected_directories) == sorted(existing_directories)
                    or (
                        len(set(normalized_directories))
                        == len(normalized_directories)
                        and sorted(normalized_directories)
                        == sorted(existing_directories)
                    )
                )
            else:
                directories_match = sorted(expected_directories) == sorted(
                    existing_directories
                )
        if not files_match or not directories_match:
            raise ValueError("unsafe-output-path")

    out.parent.mkdir(parents=True, exist_ok=True)
    stage_root = pathlib.Path(tempfile.mkdtemp(prefix=f".{out.name}.stage-", dir=out.parent))
    staged = stage_root / "package"
    backup = None
    try:
        shutil.copytree(skill_source, staged)
        for pattern_id, source in pattern_sources.items():
            shutil.copytree(source, staged / "patterns" / pattern_id)

        manifest = {
            "skill": skill,
            "patterns": entry["patternIds"],
            "pathFormat": "posix-v1",
            "directories": sorted(
                file_path.relative_to(staged).as_posix()
                for file_path in staged.rglob("*")
                if file_path.is_dir()
            ),
            "files": {},
        }
        for file_path in sorted(staged.rglob("*")):
            if file_path.is_file() and file_path != staged / "manifest.json":
                manifest["files"][file_path.relative_to(staged).as_posix()] = hashlib.sha256(
                    file_path.read_bytes()
                ).hexdigest()
        (staged / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")

        if out.exists():
            backup = out.with_name(f".{out.name}.backup-{uuid.uuid4().hex}")
            out.replace(backup)
        try:
            staged.replace(out)
        except OSError:
            if backup is not None:
                backup.replace(out)
            raise
        if backup is not None:
            shutil.rmtree(backup)
        return requested_output
    finally:
        shutil.rmtree(stage_root, ignore_errors=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--skill", required=True)
    parser.add_argument("--output")
    arguments = parser.parse_args()
    output = arguments.output or str(ROOT / "dist/standalone" / arguments.skill)
    print(build(arguments.skill, output))
