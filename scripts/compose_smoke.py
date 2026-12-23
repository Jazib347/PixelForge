"""Exercise the live Compose app and verify data survives an API restart."""

import argparse
import json
import secrets
import struct
import tempfile
import zlib
import zipfile
from pathlib import Path
from urllib.request import ProxyHandler, Request, build_opener


def png_fixture() -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        payload = kind + data
        return struct.pack(">I", len(data)) + payload + struct.pack(">I", zlib.crc32(payload) & 0xffffffff)

    header = struct.pack(">IIBBBBB", 3, 2, 8, 2, 0, 0, 0)
    rows = b"".join(b"\x00" + bytes(channel for x in range(3) for channel in (x * 60, y * 110, 200))
                    for y in range(2))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")


opener = build_opener(ProxyHandler({}))


def call(base: str, path: str, *, method: str = "GET", token: str | None = None,
         body: bytes | None = None, content_type: str | None = None) -> tuple[bytes, dict[str, str]]:
    headers = {}
    if token:
        headers["Authorization"] = "Bearer " + token
    if content_type:
        headers["Content-Type"] = content_type
    request = Request(base.rstrip("/") + path, data=body, method=method, headers=headers)
    with opener.open(request, timeout=30) as response:
        return response.read(), {key.lower(): value for key, value in response.headers.items()}


def json_call(base: str, path: str, *, method: str = "GET", token: str | None = None,
              value: dict | None = None) -> dict | list:
    body = json.dumps(value).encode() if value is not None else None
    raw, _ = call(base, path, method=method, token=token, body=body,
                  content_type="application/json" if body is not None else None)
    return json.loads(raw)


def register_and_login(base: str, email: str | None = None, password: str | None = None) -> tuple[str, str, str]:
    new_account = email is None
    email = email or f"compose-{secrets.token_hex(8)}@example.invalid"
    password = password or secrets.token_urlsafe(24)
    if new_account:
        json_call(base, "/auth/register", method="POST", value={"email": email, "password": password})
    token = json_call(base, "/auth/login", method="POST",
                      value={"email": email, "password": password})["access_token"]
    return email, password, token


def upload(base: str, token: str) -> int:
    boundary = "PixelForge" + secrets.token_hex(16)
    body = (
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"compose.png\"\r\n"
        "Content-Type: image/png\r\n\r\n"
    ).encode() + png_fixture() + f"\r\n--{boundary}--\r\n".encode()
    raw, _ = call(base, "/images", method="POST", token=token, body=body,
                  content_type=f"multipart/form-data; boundary={boundary}")
    image_id = json.loads(raw)["image_id"]
    if type(image_id) is not int or image_id < 1:
        raise RuntimeError("Upload did not return an image ID")
    return image_id


def process(base: str, token: str, image_id: int, filter_name: str = "grayscale") -> int:
    job = json_call(base, "/jobs", method="POST", token=token,
                    value={"image_id": image_id, "filter": filter_name, "threads": 2, "tile_size": 1})
    if job.get("status") != "completed" or type(job.get("job_id")) is not int:
        raise RuntimeError("The real core job did not complete")
    result, headers = call(base, f"/jobs/{job['job_id']}/result", token=token)
    if headers.get("content-type", "").split(";")[0] != "image/png" or not result.startswith(b"\x89PNG\r\n\x1a\n"):
        raise RuntimeError("The API did not return a verified PNG result")
    return job["job_id"]


def exercise(base: str, state_path: Path) -> None:
    email, password, token = register_and_login(base)
    image_id = upload(base, token)
    job_id = process(base, token, image_id)
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps({"email": email, "password": password,
                                      "image_id": image_id, "job_id": job_id}), encoding="utf-8")
    state_path.chmod(0o600)
    print("Compose app completed a real upload, C++ job, and protected result request.")


def verify_restart(base: str, state_path: Path) -> None:
    state = json.loads(state_path.read_text(encoding="utf-8"))
    _, _, token = register_and_login(base, state["email"], state["password"])
    jobs = json_call(base, "/jobs?limit=100&offset=0", token=token)
    if not any(job["id"] == state["job_id"] and job["status"] == "completed" for job in jobs):
        raise RuntimeError("Job history did not persist through the API restart")
    call(base, f"/jobs/{state['job_id']}/result", token=token)

    second_id = process(base, token, state["image_id"], "sobel")
    raw, headers = call(base, "/exports/zip", method="POST", token=token,
                        body=json.dumps({"job_ids": [state["job_id"], second_id]}).encode(),
                        content_type="application/json")
    if headers.get("content-type", "").split(";")[0] != "application/zip":
        raise RuntimeError("The selected results did not produce a ZIP archive")
    with tempfile.SpooledTemporaryFile(mode="w+b") as archive:
        archive.write(raw)
        archive.seek(0)
        with zipfile.ZipFile(archive) as bundle:
            expected = {f"pixelforge-job-{state['job_id']}.png", f"pixelforge-job-{second_id}.png"}
            if set(bundle.namelist()) != expected:
                raise RuntimeError("The ZIP did not contain the two selected results")
            if any(not bundle.read(name).startswith(b"\x89PNG\r\n\x1a\n") for name in expected):
                raise RuntimeError("The ZIP contained a non-PNG result")
    state_path.unlink(missing_ok=True)
    print("PostgreSQL, uploaded input, protected result, and ZIP remained available after restart.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("exercise", "verify-restart"))
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--state", type=Path, required=True)
    args = parser.parse_args()
    if args.phase == "exercise":
        exercise(args.base_url, args.state)
    else:
        verify_restart(args.base_url, args.state)


if __name__ == "__main__":
    main()
