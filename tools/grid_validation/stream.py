"""Bounded, line-oriented readers for synthetic JSONL and local zstd feeds."""

from __future__ import annotations

import importlib
import shutil
import subprocess
from collections.abc import Iterator
from pathlib import Path
from typing import BinaryIO

from .paths import UtilityError


class LimitExceeded(UtilityError):
    def __init__(self, category: str, message: str) -> None:
        super().__init__(category, message, 3)


def _reader(path: Path, backend: str) -> tuple[BinaryIO, object | None, subprocess.Popen[bytes] | None]:
    if backend not in {"auto", "python", "zstd-cli"}:
        raise UtilityError("invalid_decompressor", "Select a supported decompressor backend.")

    if backend in {"auto", "python"}:
        try:
            zstandard = importlib.import_module("zstandard")
        except ImportError:
            zstandard = None
        if zstandard is not None:
            try:
                source = path.open("rb")
                reader = zstandard.ZstdDecompressor().stream_reader(source, closefd=False)
                return reader, (source, reader), None
            except Exception as exc:
                raise UtilityError("decompressor_unavailable", "The Python zstd reader could not be initialized.") from exc

        try:
            compression = importlib.import_module("compression.zstd")
        except ImportError:
            compression = None
        if compression is not None:
            try:
                reader = compression.open(path, "rb")
                return reader, reader, None
            except Exception as exc:
                raise UtilityError("decompressor_unavailable", "The Python zstd reader could not be initialized.") from exc
        if backend == "python":
            raise UtilityError("decompressor_unavailable", "Install the documented zstandard package in an isolated environment.")

    executable = shutil.which("zstd")
    if executable is None:
        raise UtilityError("decompressor_unavailable", "Neither a Python zstd reader nor the zstd command is available.")
    try:
        process = subprocess.Popen(
            [executable, "-q", "-dc", "--", str(path)],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
    except OSError as exc:
        raise UtilityError("decompressor_unavailable", "The zstd command could not be started.") from exc
    if process.stdout is None:
        process.kill()
        raise UtilityError("decompressor_unavailable", "The zstd command did not provide a stream.")
    return process.stdout, None, process


def iter_jsonl_lines(
    path: Path,
    *,
    max_line_bytes: int,
    max_decompressed_bytes: int,
    backend: str = "auto",
    allow_plain_jsonl: bool = False,
) -> Iterator[tuple[int, bytes]]:
    """Yield bounded lines; never materialize a decompressed feed in memory."""
    if max_line_bytes <= 0 or max_decompressed_bytes <= 0:
        raise UtilityError("invalid_limit", "Byte limits must be positive.")
    if path.suffix == ".jsonl":
        if not allow_plain_jsonl:
            raise UtilityError("plain_jsonl_not_allowed", "Plain JSONL is accepted only by synthetic tests.")
        reader: BinaryIO = path.open("rb")
        cleanup: object | None = reader
        process = None
    elif path.suffix == ".zst":
        reader, cleanup, process = _reader(path, backend)
    else:
        raise UtilityError("unsupported_feed_format", "Only documented zstd JSONL feeds are accepted.")

    consumed = 0
    line_number = 0
    completed = False
    try:
        while True:
            line = reader.readline(max_line_bytes + 1)
            if not line:
                completed = True
                break
            line_number += 1
            if len(line) > max_line_bytes:
                raise LimitExceeded("line_limit_reached", "A feed line exceeds the configured byte limit.")
            consumed += len(line)
            if consumed > max_decompressed_bytes:
                raise LimitExceeded("decompressed_byte_limit_reached", "A feed exceeds the configured decompressed-byte limit.")
            if line.strip():
                yield line_number, line
        if process is not None:
            return_code = process.wait(timeout=30)
            if return_code != 0:
                raise UtilityError("decompression_failed", "A zstd feed could not be decompressed completely.")
    except UtilityError:
        raise
    except Exception as exc:
        raise UtilityError("feed_read_failed", "A feed could not be read completely.") from exc
    finally:
        try:
            if process is not None:
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait(timeout=2)
                if process.stdout is not None:
                    process.stdout.close()
            elif isinstance(cleanup, tuple):
                source, zstd_reader = cleanup
                zstd_reader.close()
                source.close()
            elif cleanup is not None:
                cleanup.close()
        except Exception:
            if completed:
                raise UtilityError("feed_close_failed", "A feed stream did not close cleanly.")