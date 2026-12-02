import hashlib
import io
import json
import os
import re
import runpy
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import build_standalone
import quality_gate
from build_standalone import build
from check_branding import scan
from quality_gate import validate_coverage, validate_functional
from validate_catalog import validate as validate_catalog
from validate_gates import can_dispatch, can_replay, eligible_confirmed


class ScriptToolsTests(unittest.TestCase):
    @staticmethod
    def _create_minimal_standalone_repository(root):
        skill = root / "skills" / "sample"
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text("sample skill", encoding="utf-8")
        (root / "patterns").mkdir()
        (root / "registry").mkdir()
        (root / "registry" / "capabilities.json").write_text(
            json.dumps({"capabilities": [{"skill": "sample", "patternIds": []}]}),
            encoding="utf-8",
        )
        return skill

    @staticmethod
    def _add_file_to_standalone_manifest(package, relative_path, content):
        file_path = package / relative_path
        file_path.write_text(content, encoding="utf-8")
        manifest_path = package / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["files"][relative_path] = hashlib.sha256(content.encode("utf-8")).hexdigest()
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    def test_standalone_builder_rejects_unknown_skills_and_missing_patterns(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            (root / "registry").mkdir()
            (root / "skills" / "sample").mkdir(parents=True)
            (root / "patterns").mkdir()
            (root / "registry" / "capabilities.json").write_text(
                json.dumps(
                    {
                        "capabilities": [
                            {
                                "skill": "sample",
                                "patternIds": ["BP-API-001"],
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )

            with patch.object(build_standalone, "ROOT", root):
                with self.assertRaisesRegex(ValueError, "unknown-skill"):
                    build("missing", root / "out")
                with self.assertRaisesRegex(ValueError, "missing-or-duplicate-pattern"):
                    build("sample", root / "out")

    def test_standalone_builder_replaces_only_the_requested_output_directory(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            output = Path(temporary_directory) / "package"
            build("discover-api-idempotency-defects", output)
            self._add_file_to_standalone_manifest(output, "stale.txt", "stale")

            package = build("discover-api-idempotency-defects", output)

            self.assertFalse((package / "stale.txt").exists())
            self.assertTrue((package / "manifest.json").is_file())

    def test_standalone_builder_rebuilds_packages_with_empty_directories(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory) / "repository"
            skill = self._create_minimal_standalone_repository(root)
            (skill / "empty").mkdir()
            output = Path(temporary_directory) / "package"

            with patch.object(build_standalone, "ROOT", root):
                build("sample", output)
                legacy_manifest_path = output / "manifest.json"
                legacy_manifest = json.loads(legacy_manifest_path.read_text(encoding="utf-8"))
                del legacy_manifest["directories"]
                del legacy_manifest["pathFormat"]
                legacy_manifest_path.write_text(json.dumps(legacy_manifest), encoding="utf-8")
                build("sample", output)

            manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["directories"], ["empty"])

    def test_standalone_builder_rebuilds_packages_with_foreign_path_separators(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory) / "repository"
            skill = self._create_minimal_standalone_repository(root)
            (skill / "nested").mkdir()
            (skill / "nested" / "item.txt").write_text("item", encoding="utf-8")
            output = Path(temporary_directory) / "package"

            with patch.object(build_standalone, "ROOT", root):
                build("sample", output)
                manifest_path = output / "manifest.json"
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                del manifest["pathFormat"]
                manifest["files"] = {
                    name.replace("/", "\\"): digest
                    for name, digest in manifest["files"].items()
                }
                manifest["directories"] = [
                    name.replace("/", "\\") for name in manifest["directories"]
                ]
                manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
                build("sample", output)

            rebuilt_manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
            self.assertIn("nested/item.txt", rebuilt_manifest["files"])
            self.assertEqual(rebuilt_manifest["directories"], ["nested"])

    def test_standalone_builder_rebuilds_packages_with_literal_backslashes(self):
        if os.name == "nt":
            self.skipTest("Windows reserves backslashes as path separators")
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory) / "repository"
            skill = self._create_minimal_standalone_repository(root)
            (skill / "literal\\name.txt").write_text("item", encoding="utf-8")
            output = Path(temporary_directory) / "package"

            with patch.object(build_standalone, "ROOT", root):
                build("sample", output)
                manifest_path = output / "manifest.json"
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                del manifest["pathFormat"]
                manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
                build("sample", output)

            manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["pathFormat"], "posix-v1")
            self.assertIn("literal\\name.txt", manifest["files"])

    def test_standalone_builder_rejects_unknown_manifest_path_formats(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory) / "repository"
            self._create_minimal_standalone_repository(root)
            output = Path(temporary_directory) / "package"
            with patch.object(build_standalone, "ROOT", root):
                build("sample", output)
            manifest_path = output / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["pathFormat"] = "future-format"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

            with patch.object(build_standalone, "ROOT", root):
                with self.assertRaisesRegex(ValueError, "unsafe-output-path"):
                    build("sample", output)

    def test_standalone_builder_rejects_ambiguous_normalized_file_paths(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory) / "repository"
            skill = self._create_minimal_standalone_repository(root)
            (skill / "nested").mkdir()
            (skill / "nested" / "item.txt").write_text("item", encoding="utf-8")
            output = Path(temporary_directory) / "package"

            with patch.object(build_standalone, "ROOT", root):
                build("sample", output)
            manifest_path = output / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            del manifest["pathFormat"]
            manifest["files"]["nested\\item.txt"] = manifest["files"]["nested/item.txt"]
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

            with patch.object(build_standalone, "ROOT", root):
                with self.assertRaisesRegex(ValueError, "unsafe-output-path"):
                    build("sample", output)

            self.assertTrue((output / "nested" / "item.txt").is_file())

    def test_standalone_builder_rejects_unowned_legacy_empty_directories(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory) / "repository"
            self._create_minimal_standalone_repository(root)
            output = Path(temporary_directory) / "package"
            with patch.object(build_standalone, "ROOT", root):
                build("sample", output)
            manifest_path = output / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            del manifest["directories"]
            del manifest["pathFormat"]
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            untracked_directory = output / "user-data"
            untracked_directory.mkdir()

            with patch.object(build_standalone, "ROOT", root):
                with self.assertRaisesRegex(ValueError, "unsafe-output-path"):
                    build("sample", output)

            self.assertTrue(untracked_directory.is_dir())

    def test_standalone_builder_reserves_the_generated_root_manifest(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory) / "repository"
            skill = self._create_minimal_standalone_repository(root)
            (skill / "manifest.json").write_text("source manifest", encoding="utf-8")
            output = Path(temporary_directory) / "package"

            with patch.object(build_standalone, "ROOT", root):
                build("sample", output)
                manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
                self.assertNotIn("manifest.json", manifest["files"])
                build("sample", output)
                legacy_manifest_path = output / "manifest.json"
                legacy_manifest = json.loads(legacy_manifest_path.read_text(encoding="utf-8"))
                del legacy_manifest["directories"]
                del legacy_manifest["pathFormat"]
                legacy_manifest["files"]["manifest.json"] = hashlib.sha256(
                    b"source manifest"
                ).hexdigest()
                legacy_manifest_path.write_text(json.dumps(legacy_manifest), encoding="utf-8")
                build("sample", output)

    def test_standalone_builder_preserves_unmanaged_existing_output(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            base = Path(temporary_directory)
            root = base / "repository"
            self._create_minimal_standalone_repository(root)
            output = base / "user-data"
            output.mkdir()
            (output / "keep.txt").write_text("user data", encoding="utf-8")
            (output / "manifest.json").write_text(
                json.dumps({"skill": "sample", "patterns": [], "files": {}}),
                encoding="utf-8",
            )

            with patch.object(build_standalone, "ROOT", root):
                with self.assertRaisesRegex(ValueError, "unsafe-output-path"):
                    build("sample", output)

            self.assertEqual((output / "keep.txt").read_text(), "user data")

    def test_standalone_builder_rejects_corrupt_or_unowned_manifests(self):
        invalid_manifests = (
            "not-json",
            json.dumps({"skill": "another-skill", "patterns": [], "files": {}}),
            json.dumps([]),
            json.dumps({"skill": "sample", "patterns": [], "files": []}),
            json.dumps({"skill": "sample", "pathFormat": "future-format", "files": {}}),
        )
        for manifest_content in invalid_manifests:
            with self.subTest(manifest=manifest_content), tempfile.TemporaryDirectory() as temporary_directory:
                root = Path(temporary_directory) / "repository"
                self._create_minimal_standalone_repository(root)
                output = Path(temporary_directory) / "existing-package"
                output.mkdir()
                (output / "manifest.json").write_text(manifest_content, encoding="utf-8")
                (output / "keep.txt").write_text("user data", encoding="utf-8")

                with patch.object(build_standalone, "ROOT", root):
                    with self.assertRaisesRegex(ValueError, "unsafe-output-path"):
                        build("sample", output)

                self.assertEqual((output / "keep.txt").read_text(), "user data")

    def test_standalone_builder_rejects_malformed_directory_manifests(self):
        for directory_value in (None, "empty", [1]):
            with self.subTest(directories=directory_value), tempfile.TemporaryDirectory() as temporary_directory:
                root = Path(temporary_directory) / "repository"
                self._create_minimal_standalone_repository(root)
                output = Path(temporary_directory) / "package"
                with patch.object(build_standalone, "ROOT", root):
                    build("sample", output)
                manifest_path = output / "manifest.json"
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                manifest["directories"] = directory_value
                manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
                untracked_directory = output / "untracked"
                untracked_directory.mkdir()

                with patch.object(build_standalone, "ROOT", root):
                    with self.assertRaisesRegex(ValueError, "unsafe-output-path"):
                        build("sample", output)

                self.assertTrue(untracked_directory.is_dir())

    def test_standalone_builder_rejects_special_files_inside_existing_packages(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            base = Path(temporary_directory)
            root = base / "repository"
            self._create_minimal_standalone_repository(root)
            output = base / "package"
            with patch.object(build_standalone, "ROOT", root):
                build("sample", output)
            fifo = output / "preserve.pipe"
            os.mkfifo(fifo)

            with patch.object(build_standalone, "ROOT", root):
                with self.assertRaisesRegex(ValueError, "unsafe-output-path"):
                    build("sample", output)

            self.assertTrue(fifo.exists())

    def test_standalone_builder_rejects_source_symlinks(self):
        for source_kind in ("skill", "pattern"):
            with self.subTest(source=source_kind), tempfile.TemporaryDirectory() as temporary_directory:
                base = Path(temporary_directory)
                root = base / "repository"
                secret = base / "private.txt"
                secret.write_text("local secret", encoding="utf-8")
                if source_kind == "skill":
                    skill = self._create_minimal_standalone_repository(root)
                    (skill / "private.txt").symlink_to(secret)
                else:
                    skill = root / "skills" / "sample"
                    skill.mkdir(parents=True)
                    (skill / "SKILL.md").write_text("sample skill", encoding="utf-8")
                    external_pattern = base / "external-pattern"
                    external_pattern.mkdir()
                    (external_pattern / "pattern.json").write_text(
                        "local pattern data", encoding="utf-8"
                    )
                    (root / "patterns" / "taxonomy").mkdir(parents=True)
                    (root / "patterns" / "taxonomy" / "BP-TEST").symlink_to(
                        external_pattern, target_is_directory=True
                    )
                    (root / "registry").mkdir()
                    (root / "registry" / "capabilities.json").write_text(
                        json.dumps(
                            {"capabilities": [{"skill": "sample", "patternIds": ["BP-TEST"]}]}
                        ),
                        encoding="utf-8",
                    )
                output = base / "package"

                with patch.object(build_standalone, "ROOT", root):
                    with self.assertRaisesRegex(ValueError, "unsafe-source-path"):
                        build("sample", output)

                self.assertFalse(output.exists())
                self.assertEqual(secret.read_text(), "local secret")

    def test_standalone_builder_rejects_source_directory_junctions(self):
        for source_kind in ("skill", "pattern"):
            with self.subTest(source=source_kind), tempfile.TemporaryDirectory() as temporary_directory:
                base = Path(temporary_directory)
                root = base / "repository"
                if source_kind == "skill":
                    source = self._create_minimal_standalone_repository(root)
                else:
                    source = root / "patterns" / "api" / "BP-API-001"
                    source.mkdir(parents=True)
                    (source / "pattern.json").write_text("{}", encoding="utf-8")
                    skill = root / "skills" / "sample"
                    skill.mkdir(parents=True)
                    (skill / "SKILL.md").write_text("sample skill", encoding="utf-8")
                    (root / "registry").mkdir()
                    (root / "registry" / "capabilities.json").write_text(
                        json.dumps(
                            {
                                "capabilities": [
                                    {"skill": "sample", "patternIds": ["BP-API-001"]}
                                ]
                            }
                        ),
                        encoding="utf-8",
                    )
                junction = source / "external-tree"
                junction.mkdir()
                (junction / "private.txt").write_text("local secret", encoding="utf-8")
                output = base / "package"

                with patch.object(
                    build_standalone,
                    "_is_junction",
                    side_effect=lambda path: path == junction,
                ):
                    with patch.object(build_standalone, "ROOT", root):
                        with self.assertRaisesRegex(ValueError, "unsafe-source-path"):
                            build("sample", output)

                self.assertFalse(output.exists())

    def test_junction_check_fails_closed_when_runtime_detection_is_missing(self):
        candidate = Path("candidate")
        with patch.object(Path, "is_junction", None, create=True):
            with patch.object(build_standalone.os, "name", "nt"):
                self.assertTrue(build_standalone._is_junction(candidate))
            with patch.object(build_standalone.os, "name", "posix"):
                self.assertFalse(build_standalone._is_junction(candidate))

    def test_standalone_builder_rejects_source_entries_resolving_outside_root(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            base = Path(temporary_directory)
            root = base / "repository"
            skill = self._create_minimal_standalone_repository(root)
            mounted_directory = skill / "external-mount"
            mounted_directory.mkdir()
            outside = base / "outside"
            outside.mkdir()
            output = base / "package"
            original_resolve = Path.resolve

            def resolve_outside_mount(path, *args, **kwargs):
                if path == mounted_directory:
                    return outside
                return original_resolve(path, *args, **kwargs)

            with patch.object(Path, "resolve", autospec=True, side_effect=resolve_outside_mount):
                with patch.object(build_standalone, "ROOT", root):
                    with self.assertRaisesRegex(ValueError, "unsafe-source-path"):
                        build("sample", output)

            self.assertFalse(output.exists())

    def test_standalone_builder_rejects_nested_mountpoints(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            base = Path(temporary_directory)
            root = base / "repository"
            skill = self._create_minimal_standalone_repository(root)
            mounted_directory = skill / "mounted-data"
            mounted_directory.mkdir()
            (mounted_directory / "private.txt").write_text("mounted data", encoding="utf-8")
            output = base / "package"

            with patch.object(
                build_standalone,
                "_linux_mount_points",
                create=True,
                return_value={mounted_directory.resolve()},
            ):
                with patch.object(build_standalone, "ROOT", root):
                    with self.assertRaisesRegex(ValueError, "unsafe-source-path"):
                        build("sample", output)

            self.assertFalse(output.exists())

    def test_linux_mount_point_scan_skips_non_linux_platforms(self):
        with patch.object(build_standalone.sys, "platform", "darwin"):
            self.assertEqual(build_standalone._linux_mount_points(), set())

    def test_linux_mountinfo_parser_decodes_escaped_mountpoints(self):
        mountinfo = (
            "36 25 0:32 / /tmp/bugmaster\\040skills\\134external rw "
            "- tmpfs tmpfs rw\n"
        )
        expected = Path("/tmp/bugmaster skills\\external").resolve()

        with patch.object(build_standalone.sys, "platform", "linux"):
            with patch.object(Path, "read_text", autospec=True, return_value=mountinfo):
                self.assertEqual(build_standalone._linux_mount_points(), {expected})

    def test_linux_mountinfo_parser_rejects_malformed_records(self):
        with self.assertRaisesRegex(ValueError, "unsafe-source-path"):
            build_standalone._parse_linux_mountinfo("malformed")

    def test_linux_mountinfo_read_failure_fails_closed(self):
        with patch.object(build_standalone.sys, "platform", "linux"):
            with patch.object(Path, "read_text", autospec=True, side_effect=OSError("denied")):
                with self.assertRaisesRegex(ValueError, "unsafe-source-path"):
                    build_standalone._linux_mount_points()

    def test_mountpoint_detection_rejects_only_boundaries_inside_trusted_root(self):
        trusted_root = Path("/repo/patterns")
        source = trusted_root / "api" / "BP-API-001"
        mount_points = {
            source.resolve() / "fixtures",
            (trusted_root / "api").resolve(),
            trusted_root.resolve(),
            (trusted_root / "unrelated").resolve(),
        }
        self.assertTrue(
            build_standalone._contains_source_mountpoint(source, trusted_root, mount_points)
        )
        self.assertFalse(
            build_standalone._contains_source_mountpoint(
                source, trusted_root, {trusted_root.resolve(), (trusted_root / "unrelated").resolve()}
            )
        )

    def test_standalone_builder_rejects_symlinks_inside_existing_packages(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            base = Path(temporary_directory)
            root = base / "repository"
            self._create_minimal_standalone_repository(root)
            output = base / "existing-package"
            with patch.object(build_standalone, "ROOT", root):
                build("sample", output)
            outside_file = base / "outside.txt"
            outside_file.write_text("preserve", encoding="utf-8")
            (output / "outside.txt").symlink_to(outside_file)

            with patch.object(build_standalone, "ROOT", root):
                with self.assertRaisesRegex(ValueError, "unsafe-output-path"):
                    build("sample", output)

            self.assertTrue((output / "outside.txt").is_symlink())
            self.assertEqual(outside_file.read_text(), "preserve")

    def test_standalone_builder_preserves_existing_output_when_package_read_fails(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            base = Path(temporary_directory)
            root = base / "repository"
            self._create_minimal_standalone_repository(root)
            output = base / "package"
            with patch.object(build_standalone, "ROOT", root):
                build("sample", output)
            original_read_bytes = Path.read_bytes

            def fail_package_file_read(path):
                if path == output / "SKILL.md":
                    raise OSError("read-failed")
                return original_read_bytes(path)

            with patch.object(Path, "read_bytes", autospec=True, side_effect=fail_package_file_read):
                with patch.object(build_standalone, "ROOT", root):
                    with self.assertRaisesRegex(ValueError, "unsafe-output-path"):
                        build("sample", output)

            self.assertTrue((output / "SKILL.md").is_file())

    def test_standalone_builder_never_removes_repository_or_skill_sources(self):
        for output_name in ("repository", "skill/package"):
            with self.subTest(output=output_name), tempfile.TemporaryDirectory() as temporary_directory:
                root = Path(temporary_directory) / "repository"
                skill = root / "skills" / "sample"
                skill.mkdir(parents=True)
                (skill / "SKILL.md").write_text("keep", encoding="utf-8")
                (root / "patterns").mkdir()
                (root / "registry").mkdir()
                (root / "registry" / "capabilities.json").write_text(
                    json.dumps({"capabilities": [{"skill": "sample", "patternIds": []}]}),
                    encoding="utf-8",
                )
                output = root if output_name == "repository" else skill / "package"

                with patch.object(build_standalone, "ROOT", root):
                    try:
                        build("sample", output)
                    except (OSError, ValueError) as error:
                        self.assertIsInstance(error, ValueError)
                        self.assertRegex(str(error), "unsafe-output-path")
                    else:
                        self.fail("unsafe output path was accepted")
                    self.assertTrue((skill / "SKILL.md").is_file())
                    self.assertEqual((skill / "SKILL.md").read_text(), "keep")

    def test_standalone_builder_preserves_existing_output_when_pattern_validation_fails(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            base = Path(temporary_directory)
            root = base / "repository"
            (root / "registry").mkdir(parents=True)
            (root / "skills" / "sample").mkdir(parents=True)
            (root / "patterns").mkdir()
            (root / "registry" / "capabilities.json").write_text(
                json.dumps(
                    {"capabilities": [{"skill": "sample", "patternIds": ["BP-MISSING"]}]}
                ),
                encoding="utf-8",
            )
            output = base / "package"
            output.mkdir()
            (output / "keep.txt").write_text("previous", encoding="utf-8")

            with patch.object(build_standalone, "ROOT", root):
                with self.assertRaisesRegex(ValueError, "missing-or-duplicate-pattern"):
                    build("sample", output)

            self.assertTrue((output / "keep.txt").is_file())
            self.assertEqual((output / "keep.txt").read_text(), "previous")

    def test_standalone_builder_rejects_repository_root_ancestor_and_bundle_root(self):
        for output_kind in ("repository", "ancestor", "bundle-root"):
            with self.subTest(output=output_kind), tempfile.TemporaryDirectory() as temporary_directory:
                base = Path(temporary_directory)
                root = base / "repository"
                skill = self._create_minimal_standalone_repository(root)
                (base / "preserve.txt").write_text("keep", encoding="utf-8")
                output = {
                    "repository": root,
                    "ancestor": base,
                    "bundle-root": root / "dist" / "standalone",
                }[output_kind]

                with patch.object(build_standalone, "ROOT", root):
                    with self.assertRaisesRegex(ValueError, "unsafe-output-path"):
                        build("sample", output)

                self.assertEqual((skill / "SKILL.md").read_text(), "sample skill")
                self.assertEqual((base / "preserve.txt").read_text(), "keep")

    def test_standalone_builder_allows_the_repository_managed_bundle_directory(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory) / "repository"
            self._create_minimal_standalone_repository(root)
            output = root / "dist" / "standalone" / "sample"

            with patch.object(build_standalone, "ROOT", root):
                package = build("sample", output)

            self.assertEqual(package, output)
            self.assertTrue((package / "manifest.json").is_file())

    def test_standalone_builder_rejects_symlinked_repository_output_parent(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            base = Path(temporary_directory)
            root = base / "repository"
            skill = self._create_minimal_standalone_repository(root)
            external = base / "external"
            external.mkdir()
            (external / "preserve.txt").write_text("keep", encoding="utf-8")
            (root / "dist").symlink_to(external, target_is_directory=True)
            output = root / "dist" / "standalone" / "sample"

            with patch.object(build_standalone, "ROOT", root):
                with self.assertRaisesRegex(ValueError, "unsafe-output-path"):
                    build("sample", output)

            self.assertEqual((skill / "SKILL.md").read_text(), "sample skill")
            self.assertEqual((external / "preserve.txt").read_text(), "keep")

    def test_standalone_builder_rejects_file_and_symlink_outputs(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            base = Path(temporary_directory)
            root = base / "repository"
            self._create_minimal_standalone_repository(root)
            file_output = base / "file-output"
            file_output.write_text("keep", encoding="utf-8")
            target = base / "target"
            target.mkdir()
            (target / "keep.txt").write_text("keep", encoding="utf-8")
            symlink_output = base / "symlink-output"
            symlink_output.symlink_to(target, target_is_directory=True)

            with patch.object(build_standalone, "ROOT", root):
                for output in (file_output, symlink_output):
                    with self.subTest(output=output):
                        with self.assertRaisesRegex(ValueError, "unsafe-output-path"):
                            build("sample", output)

            self.assertEqual(file_output.read_text(), "keep")
            self.assertEqual((target / "keep.txt").read_text(), "keep")

    def test_standalone_builder_restores_previous_output_when_publish_fails(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            base = Path(temporary_directory)
            root = base / "repository"
            self._create_minimal_standalone_repository(root)
            output = base / "package"
            with patch.object(build_standalone, "ROOT", root):
                build("sample", output)
            self._add_file_to_standalone_manifest(output, "keep.txt", "previous")
            original_replace = Path.replace

            def fail_staged_publish(path, target):
                if path.parent.name.startswith(".package.stage-") and target == output:
                    raise OSError("publish-failed")
                return original_replace(path, target)

            with patch.object(Path, "replace", autospec=True, side_effect=fail_staged_publish):
                with patch.object(build_standalone, "ROOT", root):
                    with self.assertRaisesRegex(OSError, "publish-failed"):
                        build("sample", output)

            self.assertEqual((output / "keep.txt").read_text(), "previous")
            self.assertEqual(list(base.glob(".package.backup-*")), [])

    def test_standalone_builder_does_not_publish_when_first_publish_fails(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            base = Path(temporary_directory)
            root = base / "repository"
            self._create_minimal_standalone_repository(root)
            output = base / "package"
            original_replace = Path.replace

            def fail_staged_publish(path, target):
                if path.parent.name.startswith(".package.stage-") and target == output:
                    raise OSError("publish-failed")
                return original_replace(path, target)

            with patch.object(Path, "replace", autospec=True, side_effect=fail_staged_publish):
                with patch.object(build_standalone, "ROOT", root):
                    with self.assertRaisesRegex(OSError, "publish-failed"):
                        build("sample", output)

            self.assertFalse(output.exists())

    def test_github_workflows_pin_actions_to_full_commit_shas(self):
        workflow_directory = ROOT / ".github" / "workflows"
        action_references = []
        for workflow in workflow_directory.glob("*.y*ml"):
            action_references.extend(
                re.findall(r"^\s*-\s*uses:\s*([^\s#]+)", workflow.read_text(), re.MULTILINE)
            )

        self.assertTrue(action_references)
        self.assertTrue(
            all(re.fullmatch(r"[^@]+@[0-9a-f]{40}", reference) for reference in action_references),
            action_references,
        )

    def test_branding_scan_reports_bad_names_invalid_text_and_forbidden_content(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            skipped = root / ".git"
            skipped.mkdir()
            (skipped / "legacy.md").write_text("ignored", encoding="utf-8")
            bad_directory = root / ("hunt-" + "directory")
            bad_directory.mkdir()
            (root / "invalid.md").write_bytes(b"\xff")
            (root / "dirty.md").write_text(
                "Hunting" + " " + "Session", encoding="utf-8"
            )
            (root / "asset.bin").write_bytes(b"not scanned as text")

            errors = scan(root)

            self.assertIn("filename:" + "hunt-" + "directory", errors)
            self.assertIn("non-utf8:invalid.md", errors)
            self.assertIn("content:dirty.md", errors)
            self.assertNotIn("content:.git/legacy.md", errors)

    def test_quality_gate_handles_missing_reports_and_duplicate_inventory_ids(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            self.assertEqual(validate_coverage(None), ["missing-unit-coverage-report"])
            self.assertEqual(
                validate_coverage(root / "missing.json"),
                ["missing-unit-coverage-report"],
            )
            invalid_totals = root / "invalid-totals.json"
            invalid_totals.write_text(json.dumps({"totals": []}), encoding="utf-8")
            self.assertEqual(
                validate_coverage(invalid_totals),
                ["unit-line-coverage-report-invalid"],
            )
            ledger = root / "features.json"
            matrix = root / "cases.json"
            feature = {
                "id": "F-DUPLICATE",
                "applicable": True,
                "critical": False,
                "status": "planned",
                "evidenceRefs": [],
                "oracleRef": None,
            }
            ledger.write_text(
                json.dumps({"frozen": False, "features": [feature, feature]}),
                encoding="utf-8",
            )
            matrix.write_text(json.dumps({"cases": []}), encoding="utf-8")

            reasons = validate_functional(ledger, matrix)

            self.assertIn("unfrozen-or-empty-feature-inventory", reasons)
            self.assertIn("duplicate-feature-id", reasons)

    def test_quality_gate_rejects_coverage_below_100_percent_and_core_case_evidence(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            coverage = root / "coverage.json"
            coverage.write_text(
                json.dumps({"totals": {"covered_lines": 99, "num_statements": 100}}),
                encoding="utf-8",
            )
            self.assertEqual(
                validate_coverage(coverage),
                ["unit-line-coverage-below-100-percent"],
            )
            coverage.write_text(
                json.dumps({"totals": {"covered_lines": 100, "num_statements": 100}}),
                encoding="utf-8",
            )
            self.assertEqual(validate_coverage(coverage), [])

            ledger = root / "features.json"
            matrix = root / "cases.json"
            feature = {
                "id": "F-CORE",
                "applicable": True,
                "critical": True,
                "status": "validated",
                "evidenceRefs": ["local-run"],
                "oracleRef": "local-oracle",
            }
            ledger.write_text(
                json.dumps({"frozen": True, "features": [feature]}),
                encoding="utf-8",
            )
            matrix.write_text(
                json.dumps({
                    "cases": [
                        {"caseId": "duplicate", "featureId": "F-OTHER"},
                        {"caseId": "duplicate", "featureId": "F-OTHER"},
                    ]
                }),
                encoding="utf-8",
            )

            reasons = validate_functional(ledger, matrix)

            self.assertIn("duplicate-case-id", reasons)
            self.assertIn("missing-core-happy:F-CORE", reasons)
            self.assertIn("missing-core-negative:F-CORE", reasons)
            self.assertIn("missing-core-edge:F-CORE", reasons)

            matrix.write_text(
                json.dumps(
                    {
                        "cases": [
                            {
                                "caseId": "CASE-" + kind,
                                "featureId": "F-CORE",
                                "kind": kind,
                                "result": "passed",
                                "evidenceRef": "run-" + kind,
                                "oracleRef": "oracle-1",
                            }
                            for kind in ("happy", "negative", "edge")
                        ]
                    }
                ),
                encoding="utf-8",
            )
            self.assertEqual(validate_functional(ledger, matrix), [])

    def test_quality_gate_rejects_invalid_coverage_counts(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            coverage = Path(temporary_directory) / "coverage.json"
            for totals in (
                {"covered_lines": 100, "num_statements": 1},
                {"covered_lines": -1, "num_statements": 100},
                {"covered_lines": 85, "num_statements": 0},
                {"covered_lines": "85", "num_statements": 100},
            ):
                with self.subTest(totals=totals):
                    coverage.write_text(
                        json.dumps({"totals": totals}), encoding="utf-8"
                    )
                    self.assertEqual(
                        validate_coverage(coverage),
                        ["unit-line-coverage-report-invalid"],
                    )

    def test_quality_gate_main_covers_pass_and_no_go_results(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            quality = root / "tests" / "quality"
            quality.mkdir(parents=True)
            ledger = quality / "feature_coverage.json"
            matrix = quality / "core_case_matrix.json"
            report = root / "coverage.json"
            report.write_text(
                json.dumps({"totals": {"covered_lines": 1, "num_statements": 1}}),
                encoding="utf-8",
            )
            feature = {
                "id": "F-LOCAL",
                "applicable": True,
                "critical": False,
                "status": "validated",
                "evidenceRefs": ["local-run"],
                "oracleRef": "local-oracle",
            }
            ledger.write_text(
                json.dumps({"frozen": True, "features": [feature]}),
                encoding="utf-8",
            )
            matrix.write_text(json.dumps({"cases": []}), encoding="utf-8")

            with patch.object(quality_gate, "ROOT", root), patch.object(
                sys,
                "argv",
                ["quality_gate", "--mode", "check", "--coverage", str(report)],
            ), redirect_stdout(io.StringIO()):
                self.assertEqual(quality_gate.main(), 0)

            ledger.write_text(
                json.dumps({"frozen": False, "features": [feature]}),
                encoding="utf-8",
            )
            with patch.object(quality_gate, "ROOT", root), patch.object(
                sys,
                "argv",
                ["quality_gate", "--mode", "check", "--coverage", str(report)],
            ), redirect_stdout(io.StringIO()):
                self.assertEqual(quality_gate.main(), 1)

    def test_dispatch_gate_rejects_r0_without_a_validated_scope(self):
        self.assertFalse(can_dispatch({"risk": "R0"}, {}, {"scopeValidated": False}))

    def test_dispatch_gate_rejects_self_asserted_scope_for_r0_and_r1(self):
        for risk in ("R0", "R1"):
            self.assertFalse(
                can_dispatch(
                    {"risk": risk},
                    {"status": "approved", "provenanceVerified": True},
                    {"enforcement": "enforced", "scopeValidated": True},
                )
            )

    def test_finding_and_replay_gates_require_every_safety_condition(self):
        rejected = eligible_confirmed(
            {
                "evidenceLevel": "E2",
                "oracleViolation": False,
                "causalCheck": "pending",
                "environmentCheck": "pending",
                "blockingContradictions": ["unresolved"],
                "reviewRequired": True,
                "reviewStatus": "pending",
            },
            [],
            {"status": "draft"},
        )
        self.assertFalse(rejected["eligible"])
        self.assertIn("trusted-evidence-verifier-unavailable", rejected["reasons"])
        self.assertEqual(len(rejected["reasons"]), 9)

        self.assertFalse(can_replay({"outcome": "unknown"}))

    def test_finding_gate_rejects_self_asserted_execution_and_oracle_claims(self):
        result = eligible_confirmed(
            {
                "evidenceLevel": "E3",
                "oracleViolation": True,
                "causalCheck": "passed",
                "environmentCheck": "passed",
                "reviewRequired": False,
            },
            [
                {
                    "source": "tool-execution",
                    "provenanceVerified": True,
                    "integrityVerified": True,
                }
            ],
            {"status": "validated", "sourceRef": "oracle.json"},
        )

        self.assertFalse(result["eligible"])
        self.assertIn("trusted-evidence-verifier-unavailable", result["reasons"])

    def test_finding_gate_rejects_any_candidate_assessment_field(self):
        result = eligible_confirmed(
            {
                "evidenceLevel": "E3",
                "oracleViolation": True,
                "causalCheck": "passed",
                "environmentCheck": "passed",
                "reviewRequired": False,
                "candidateAssessment": None,
            },
            [
                {
                    "source": "tool-execution",
                    "provenanceVerified": True,
                    "integrityVerified": True,
                }
            ],
            {"status": "validated", "sourceRef": "oracle.json"},
        )

        self.assertFalse(result["eligible"])
        self.assertIn(
            "candidate-assessment-not-confirmed-finding", result["reasons"]
        )

    def test_replay_gate_rejects_self_asserted_reconciliation_and_authorization(self):
        self.assertFalse(
            can_replay(
                {
                    "outcome": "reconciled-not-executed",
                    "reconcilerVerified": True,
                    "newAuthorizationValid": True,
                }
            )
        )

    def test_dispatch_gate_rejects_high_risk_and_unscoped_actions(self):
        self.assertFalse(can_dispatch({"risk": "R3"}, {}, {"scopeValidated": True}))
        self.assertFalse(can_dispatch({"risk": "R2"}, {}, {"scopeValidated": True}))
        self.assertFalse(can_dispatch({"risk": "R1"}, {}, {"scopeValidated": False}))

    def test_script_cli_entrypoints_execute_with_local_inputs(self):
        output = io.StringIO()
        scripts = ROOT / "scripts"
        with tempfile.TemporaryDirectory() as temporary_directory:
            package = Path(temporary_directory) / "standalone"

            def run_script(path, arguments):
                with patch.object(sys, "argv", [str(path), *arguments]):
                    with redirect_stdout(output):
                        try:
                            runpy.run_path(str(path), run_name="__main__")
                        except SystemExit as exit_result:
                            return exit_result.code
                return None

            self.assertEqual(
                run_script(
                    scripts / "discover_openapi.py",
                    [
                        str(ROOT / "examples" / "openapi" / "orders.json"),
                        "--source-ref",
                        "examples/openapi/orders.json",
                    ],
                ),
                0,
            )
            self.assertEqual(
                run_script(
                    scripts / "build_standalone.py",
                    [
                        "--skill",
                        "discover-api-idempotency-defects",
                        "--output",
                        str(package),
                    ],
                ),
                None,
            )
            self.assertTrue((package / "manifest.json").is_file())
            self.assertEqual(run_script(scripts / "check_branding.py", []), False)
            self.assertEqual(run_script(scripts / "quality_gate.py", []), 1)
            self.assertEqual(run_script(scripts / "validate_benchmark.py", []), False)
            self.assertEqual(run_script(scripts / "validate_catalog.py", []), False)
            for path in (
                scripts / "discover_openapi.py",
                scripts / "build_standalone.py",
                scripts / "check_branding.py",
                scripts / "quality_gate.py",
                scripts / "validate_benchmark.py",
                scripts / "validate_catalog.py",
            ):
                runpy.run_path(str(path), run_name="script_import_probe")

    def test_catalog_reports_malformed_pattern_records(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            (root / "registry").mkdir()
            pattern = root / "patterns" / "api" / "BP-API-001"
            pattern.mkdir(parents=True)
            (root / "registry" / "capabilities.json").write_text(
                json.dumps({"capabilities": []}), encoding="utf-8"
            )
            (root / "patterns" / "taxonomy.json").write_text(
                json.dumps({"categories": ["api"]}), encoding="utf-8"
            )
            (pattern / "pattern.json").write_text("{", encoding="utf-8")

            errors = validate_catalog(root)

            self.assertTrue(any(error.startswith("bad-pattern:") for error in errors))


if __name__ == "__main__":
    unittest.main()
