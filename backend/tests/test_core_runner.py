import asyncio
import json
import os
import stat
import sys
import tempfile
import textwrap
import unittest
from dataclasses import replace
from pathlib import Path

from PIL import Image

from backend.app.services.core_runner import CoreFailure, CoreRunner, ProcessingRequest


_SUCCESS = dict(ok=True, processing_ms=1.25, tiles_total=6, tiles_completed=6, error=None)
_PRODUCTION_BINARY = os.environ.get("PIXELFORGE_TEST_PRODUCTION_BINARY")


class CoreRunnerTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.uploads = self.root / "uploads"
        self.results = self.root / "results"
        self.uploads.mkdir()
        self.results.mkdir()
        self.source = self.uploads / "input ; image.png"
        Image.new("RGB", (5, 3), (255, 0, 0)).save(self.source)
        self.request = ProcessingRequest(Path(self.source.name), Path("result.png"), "grayscale", 2, 2)
        self.executable = self.root / "core fixture"
        self.runner = CoreRunner(self.executable, self.uploads, self.results, 5)

    def script(self, source):
        self.executable.write_text(
            f"#!{sys.executable}\n" + textwrap.dedent(source), encoding="utf-8"
        )
        self.executable.chmod(0o700)

    def reply(self, result, status=0):
        self.script(f"""
            import sys
            sys.stdin.buffer.read()
            print({json.dumps(result)!r})
            raise SystemExit({status})
        """)

    def assert_failure(self, code, request=None, runner=None):
        with self.assertRaises(CoreFailure) as failure:
            (runner or self.runner).run_sync(request or self.request)
        self.assertEqual(failure.exception.code, code)
        self.assertNotIn(str(self.root), str(failure.exception))
        self.assertEqual(list(self.results.glob(".pixelforge-*")), [])

    def test_success_from_async_api(self):
        self.script(f"""
            import json
            import shutil
            import sys
            assert sys.argv[1:] == ["--json"]
            request = json.load(sys.stdin)
            assert request["input"].endswith("input ; image.png")
            assert request["filter"] == "grayscale"
            assert request["threads"] == 2 and request["tile_size"] == 2
            shutil.copyfile(request["input"], request["output"])
            print("diagnostic", file=sys.stderr)
            print({json.dumps(_SUCCESS)!r})
        """)
        result = asyncio.run(self.runner.run(self.request))
        self.assertEqual(result.processing_ms, 1.25)
        self.assertEqual((result.tiles_total, result.tiles_completed), (6, 6))
        self.assertEqual(result.output_path, self.results / "result.png")
        self.assertEqual(result.output_path.read_bytes(), self.source.read_bytes())
        self.assertEqual(stat.S_IMODE(result.output_path.stat().st_mode), 0o600)
        self.assertEqual(list(self.results.glob(".pixelforge-*")), [])

    def test_missing_or_nonexecutable_binary(self):
        self.assert_failure("SPAWN_FAILED")
        self.executable.touch()
        self.assert_failure("SPAWN_FAILED")

    def test_invalid_requests_and_paths(self):
        outside = self.root / "outside.png"
        outside.write_bytes(self.source.read_bytes())
        (self.uploads / "link.png").symlink_to(outside)
        (self.results / "outside").symlink_to(self.root, target_is_directory=True)
        for overrides in (
            dict(filter="sepia"), dict(threads=True), dict(threads=65), dict(tile_size=0),
            dict(input_path=outside), dict(input_path=Path("../outside.png")),
            dict(input_path=Path("link.png")), dict(output_path=Path("../outside.png")),
            dict(output_path=Path("outside/out.png")), dict(output_path=Path("result.jpg")),
        ):
            with self.subTest(overrides=overrides):
                self.assert_failure("INVALID_REQUEST", replace(self.request, **overrides))
        self.assert_failure("IMAGE_LOAD_FAILED", replace(self.request, input_path=Path("missing.png")))

    def test_existing_output_is_preserved(self):
        output = self.results / "result.png"
        output.write_bytes(b"existing result")
        self.assert_failure("INVALID_REQUEST")
        self.assertEqual(output.read_bytes(), b"existing result")

    def test_concurrent_publication_keeps_one_result(self):
        self.script(f"""
            import json
            import shutil
            import sys
            request = json.load(sys.stdin)
            shutil.copyfile(request["input"], request["output"])
            print({json.dumps(_SUCCESS)!r})
        """)

        async def run_both():
            return await asyncio.gather(self.runner.run(self.request), self.runner.run(self.request),
                                        return_exceptions=True)

        results = asyncio.run(run_both())
        successes = [result for result in results if not isinstance(result, Exception)]
        failures = [result for result in results if isinstance(result, CoreFailure)]
        self.assertEqual((len(successes), len(failures)), (1, 1))
        self.assertIn(failures[0].code, {"INVALID_REQUEST", "IMAGE_WRITE_FAILED"})
        self.assertEqual(successes[0].output_path.read_bytes(), self.source.read_bytes())
        self.assertEqual(list(self.results.glob(".pixelforge-*")), [])

    def test_nonzero_and_unexpected_exit(self):
        self.reply(dict(_SUCCESS, ok=False, tiles_completed=0, error={
            "code": "WORKER_FAILED", "message": f"private path {self.root}",
        }), status=1)
        self.assert_failure("WORKER_FAILED")
        self.reply(_SUCCESS, status=1)
        self.assert_failure("CORE_PROTOCOL_ERROR")
        self.script("""
            import os
            import signal
            os.kill(os.getpid(), signal.SIGKILL)
        """)
        self.assert_failure("CORE_PROTOCOL_ERROR")

    def test_stdout_must_be_one_utf8_json_object(self):
        for stdout in (b"not json", b"{} {}", b"\xff", b'{"ok":true,"ok":false}'):
            with self.subTest(stdout=stdout):
                self.script(f"""
                    import sys
                    sys.stdout.buffer.write({stdout!r})
                """)
                self.assert_failure("CORE_PROTOCOL_ERROR")

    def test_invalid_result_fields(self):
        for overrides in (
            dict(ok=1), dict(tiles_total=True), dict(tiles_completed=5), dict(tiles_total=-1),
            dict(processing_ms=float("nan")), dict(processing_ms=float("inf")),
            dict(processing_ms="1"), dict(error={"code": "INTERNAL_ERROR"}), dict(extra=1),
        ):
            with self.subTest(overrides=overrides):
                self.reply(dict(_SUCCESS, **overrides))
                self.assert_failure("CORE_PROTOCOL_ERROR")

    def test_missing_invalid_or_inconsistent_output(self):
        self.reply(_SUCCESS)
        self.assert_failure("INVALID_OUTPUT")
        for content in (b"broken", b"\x89PNG\r\n\x1a\n"):
            self.script(f"""
                import json
                import sys
                from pathlib import Path
                Path(json.load(sys.stdin)["output"]).write_bytes({content!r})
                print({json.dumps(_SUCCESS)!r})
            """)
            self.assert_failure("INVALID_OUTPUT")
        mismatched = dict(_SUCCESS, tiles_total=1, tiles_completed=1)
        self.script(f"""
            import json
            import shutil
            import sys
            request = json.load(sys.stdin)
            shutil.copyfile(request["input"], request["output"])
            print({json.dumps(mismatched)!r})
        """)
        self.assert_failure("CORE_PROTOCOL_ERROR")
        self.assertFalse((self.results / "result.png").exists())

    def test_timeout_kills_and_reaps_child(self):
        pid_file = self.root / "pid"
        self.script(f"""
            import os
            import time
            from pathlib import Path
            Path({str(pid_file)!r}).write_text(str(os.getpid()))
            time.sleep(20)
        """)
        self.assert_failure("TIMEOUT", runner=replace(self.runner, timeout_seconds=1))
        with self.assertRaises(ProcessLookupError):
            os.kill(int(pid_file.read_text()), 0)

    def test_configuration_bounds(self):
        for timeout in (0, -1, 301, float("inf"), float("nan")):
            with self.subTest(timeout=timeout), self.assertRaises(ValueError):
                replace(self.runner, timeout_seconds=timeout)

    @unittest.skipUnless(_PRODUCTION_BINARY, "set PIXELFORGE_TEST_PRODUCTION_BINARY to the real C++ build")
    def test_real_cpp_binary(self):
        runner = replace(self.runner, executable=Path(_PRODUCTION_BINARY))
        for threads in (1, 2, 4, 8):
            with self.subTest(threads=threads):
                result = runner.run_sync(replace(self.request, threads=threads,
                                                 output_path=Path(f"real-{threads}.png")))
                self.assertEqual((result.tiles_total, result.tiles_completed), (6, 6))
                with Image.open(result.output_path) as image:
                    self.assertEqual(image.size, (5, 3))
                    self.assertEqual(set(image.convert("RGB").tobytes()), {77})


if __name__ == "__main__":
    unittest.main()
