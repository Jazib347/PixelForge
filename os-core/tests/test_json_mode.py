"""Exercise the actual --json entry point with production or isolated modules."""

import argparse
import json
import subprocess
import tempfile
import unittest
from pathlib import Path


def run(binary, request):
    body = request if isinstance(request, bytes) else json.dumps(request).encode()
    process = subprocess.run([str(binary), "--json"], input=body, capture_output=True, timeout=15)
    try:
        return process, json.loads(process.stdout)
    except (ValueError, UnicodeError) as error:
        raise AssertionError(
            f"invalid stdout from exit {process.returncode}; stderr: {process.stderr[:500]!r}"
        ) from error


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("binary", type=Path)
    parser.add_argument("--fixture", action="store_true")
    args = parser.parse_args()
    binary = args.binary.resolve()

    class JsonModeTests(unittest.TestCase):
        def setUp(self):
            temporary = tempfile.TemporaryDirectory()
            self.addCleanup(temporary.cleanup)
            root = Path(temporary.name)
            self.source = root / 'input "é".png'
            self.output = root / "output.png"
            self.colors = bytes([0, 0, 0, 255, 255, 255, 255, 0, 0, 0, 255, 0, 0, 0, 255]) * 3
            if args.fixture:
                self.source.write_bytes(self.colors)
            else:
                from PIL import Image
                Image.frombytes("RGB", (5, 3), self.colors).save(self.source)

            self.request = dict(input=str(self.source), output=str(self.output),
                                filter="grayscale", threads=2, tile_size=2)

        def pixels(self):
            if args.fixture:
                return self.output.read_bytes()
            from PIL import Image
            with Image.open(self.output) as image:
                self.assertEqual(image.size, (5, 3))
                return image.convert("RGB").tobytes()

        def assert_result(self, process, result, status, error=None, tiles=(0, 0)):
            self.assertEqual(process.returncode, status)
            self.assertEqual(set(result), {"ok", "processing_ms", "tiles_total", "tiles_completed", "error"})
            self.assertIs(result["ok"], status == 0)
            self.assertGreaterEqual(result["processing_ms"], 0)
            self.assertEqual((result["tiles_total"], result["tiles_completed"]), tiles)
            if error:
                self.assertEqual(result["error"]["code"], error)
                self.assertTrue(process.stderr)
            else:
                self.assertIsNone(result["error"])
                self.assertEqual(process.stderr, b"")

        def test_success_and_worker_counts(self):
            filters = ("grayscale",) if args.fixture else ("grayscale", "blur", "sharpen", "sobel")
            expected_grayscale = b"".join(bytes([gray]) * 3 for gray in (0, 255, 77, 149, 29)) * 3
            for image_filter in filters:
                baseline = None
                for threads in (1, 2, 4, 8):
                    with self.subTest(image_filter=image_filter, threads=threads):
                        process, result = run(binary, dict(self.request, threads=threads, filter=image_filter))
                        self.assert_result(process, result, 0, tiles=(6, 6))
                        pixels = self.pixels()
                        if baseline is None:
                            baseline = pixels
                        self.assertEqual(pixels, baseline)
                        if image_filter == "grayscale":
                            self.assertEqual(pixels, expected_grayscale)

        def test_invalid_requests(self):
            invalid = [b"", b"{", b"{} {}", b"[]", b" " * (16 * 1024 + 1),
                       json.dumps(self.request).encode() + b"\0junk",
                       b'{"input":"a","input":"b"}', dict(self.request, input="a\0b"),
                       dict(self.request, filter="sepia"), dict(self.request, extra=1),
                       {k: v for k, v in self.request.items() if k != "output"}]
            for field, values in (("threads", [0, -1, 65, 2.0, True, "2", 2**64]),
                                  ("tile_size", [0, -1, 4097, 2.0, True, "2"])):
                invalid.extend(dict(self.request, **{field: value}) for value in values)
            for request in invalid:
                with self.subTest(request=repr(request)[:160]):
                    process, result = run(binary, request)
                    self.assert_result(process, result, 2, "INVALID_REQUEST")
                    self.assertFalse(self.output.exists())

        def test_invalid_paths(self):
            for overrides, error in (
                ({"input": str(self.source.with_name("missing.png"))}, "IMAGE_LOAD_FAILED"),
                ({"output": str(self.output.parent / "absent" / "out.png")}, "IMAGE_WRITE_FAILED"),
                ({"output": str(self.source)}, "IMAGE_WRITE_FAILED"),
            ):
                process, result = run(binary, dict(self.request, **overrides))
                self.assert_result(process, result, 1, error)
                self.assertFalse(self.output.exists())

        @unittest.skipUnless(args.fixture, "requires an injected worker failure")
        def test_injected_worker_failure(self):
            for image_filter in ("blur", "sharpen", "sobel"):
                process, result = run(binary, dict(self.request, filter=image_filter))
                self.assert_result(process, result, 1, "WORKER_FAILED", tiles=(6, 0))
                self.assertFalse(self.output.exists())

    suite = unittest.defaultTestLoader.loadTestsFromTestCase(JsonModeTests)
    return 0 if unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
