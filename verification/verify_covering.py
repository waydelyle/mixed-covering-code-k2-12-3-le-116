#!/usr/bin/env python3
"""Independent zero-shared-code exact covering-code verifier in pure Python.

Uses breadth-first multi-source dilation over F_3^t x F_2^b (completely different
algorithm from both the search solver and the brute-force C++ verifier), followed
by post-semantic release integrity verification.

Usage:
    python3 verification/verify_covering.py <t> <b> <R> <witness_file>
    python3 verification/verify_covering.py
    python3 verification/verify_covering.py --selftest
"""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

from collections import deque
from decimal import Decimal, InvalidOperation
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import stat
import struct
import tempfile
import zlib

from PIL import Image


# ---------------------------------------------------------------------------
# Constants and Pinned Release Digests
# ---------------------------------------------------------------------------

MAX_FILE_BYTES = 32 * 1024 * 1024
MAX_AMBIENT_SIZE = 10_000_000
MAX_T = 14
MAX_B = 23
MAX_DIMENSION = 23
MAX_JSON_DEPTH = 64
MAX_PNG_PIXELS = 100_000_000

PUBLISHED_T = 2
PUBLISHED_B = 12
PUBLISHED_R = 3
PUBLISHED_M = 116
PUBLISHED_WITNESS_REL = "witnesses/witness_K_2_12_3_M116.txt"
PUBLISHED_DIST_HISTOGRAM = (116, 1829, 11714, 23205)

EXPECTED_ORCID = "0009-0002-3379-4540"
EXPECTED_CREATOR_NAME = "Lyle, Wayde"

EXPECTED_RELEASE_DIRS = frozenset({
    "data",
    "figures",
    "paper",
    "verification",
    "witnesses",
})

EXPECTED_RELEASE_FILES = frozenset({
    ".zenodo.json",
    "LICENSE",
    "README.md",
    "SHA256SUMS",
    "data/dead_end_ledger.csv",
    "figures/covering_code_diagnostics.png",
    "paper/TECHNICAL_NOTE.md",
    "verification/verify_covering.cpp",
    "verification/verify_covering.py",
    "witnesses/witness_K_2_12_3_M116.txt",
})

EXPECTED_SHA256SUMS_PATHS = EXPECTED_RELEASE_FILES - frozenset({"SHA256SUMS"})

IMMUTABLE_RELEASE_SHA256: dict[str, str] = {
    ".zenodo.json": (
        "d9fa093442fa680ed9643bc91a325f88321a4d30fc7460497405d88bf3e52dbf"
    ),
    "LICENSE": (
        "87139eeaa93ec7b45b301588027b7eac36bbdf2a43389ce15e93724649624c5b"
    ),
    "README.md": (
        "c470a54b40537dcf15ce964095dbe2e96ff8df7cec93a6d3bdf3c6d8428cd501"
    ),
    "data/dead_end_ledger.csv": (
        "75814c5f8fcf39813849fdcfd65758a00056b88a0d6c5d1b7a3ed3c69426dd37"
    ),
    "figures/covering_code_diagnostics.png": (
        "fab8c102768b269a4bc7da2b34059c7e5d28498a8b6a90735248e910812c7bd1"
    ),
    "paper/TECHNICAL_NOTE.md": (
        "6ad108f9afc7b55dd1b2a28a4d18611c03c5159c75e3dc6e83b1febdbc9e53a5"
    ),
    "verification/verify_covering.cpp": (
        "05cd0d7e4668059eb01bb664fcb187f061a4111aaf85dd643d55758576061b9a"
    ),
    "witnesses/witness_K_2_12_3_M116.txt": (
        "fe85c4cea05f5d56e10543c5e44d3a981422a53b6263cc02d15fc1efe529d0ed"
    ),
}

FORBIDDEN_TEXT_CHARS = frozenset({
    "\x00",
    "\r",
    "\x0b",
    "\x0c",
    "\x1c",
    "\x1d",
    "\x1e",
    "\x85",
    "\u2028",
    "\u2029",
    "\ufeff",
})

ZENODO_REQUIRED_KEYS = frozenset({
    "title",
    "upload_type",
    "description",
    "creators",
    "keywords",
    "license",
    "access_right",
})

ZENODO_CREATOR_KEYS = frozenset({
    "name",
    "affiliation",
    "orcid",
})

ALLOWED_GIT_TOP_DIRS = frozenset({
    "branches",
    "hooks",
    "info",
    "logs",
    "objects",
    "refs",
    "rr-cache",
})

ALLOWED_GIT_TOP_FILES = frozenset({
    "AUTO_MERGE",
    "CHERRY_PICK_HEAD",
    "COMMIT_EDITMSG",
    "FETCH_HEAD",
    "HEAD",
    "MERGE_HEAD",
    "MERGE_MODE",
    "MERGE_MSG",
    "ORIG_HEAD",
    "REVERT_HEAD",
    "config",
    "description",
    "index",
    "packed-refs",
    "shallow",
})

ALLOWED_GIT_OBJECTS_INFO_FILES = frozenset({
    "packs",
    "alternates",
    "http-alternates",
    "commit-graph",
})

ALLOWED_GIT_OBJECTS_INFO_DIRS = frozenset({
    "commit-graphs",
})

_RE_ASCII_UINT = re.compile(r"^[0-9]+$", re.ASCII)
_RE_SHA256_LINE = re.compile(r"^([0-9a-f]{64})  ([^\n]+)$", re.ASCII)
_RE_ORCID = re.compile(
    r"^[0-9]{4}-[0-9]{4}-[0-9]{4}-[0-9]{3}[0-9X]$",
    re.ASCII,
)
_RE_HEX40 = re.compile(r"^[0-9a-f]{40}$", re.ASCII)
_RE_HEX2 = re.compile(r"^[0-9a-f]{2}$", re.ASCII)
_RE_HEX38 = re.compile(r"^[0-9a-f]{38}$", re.ASCII)
_RE_PACK_FILE = re.compile(
    r"^pack-[0-9a-f]{40}\.(pack|idx|rev|bitmap|mtimes)$",
    re.ASCII,
)
_RE_COMMIT_GRAPH_FILE = re.compile(r"^graph-[0-9a-f]{40}\.graph$", re.ASCII)

_PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
_PNG_CRITICAL_KNOWN = frozenset({b"IHDR", b"PLTE", b"IDAT", b"IEND"})
_PNG_VALID_DEPTHS: dict[int, frozenset[int]] = {
    0: frozenset({1, 2, 4, 8, 16}),
    2: frozenset({8, 16}),
    3: frozenset({1, 2, 4, 8}),
    4: frozenset({8, 16}),
    6: frozenset({8, 16}),
}
_PNG_CHANNELS: dict[int, int] = {
    0: 1,
    2: 3,
    3: 1,
    4: 2,
    6: 4,
}
_ADAM7_PASSES = (
    (0, 0, 8, 8),
    (4, 0, 8, 8),
    (0, 4, 4, 8),
    (2, 0, 4, 4),
    (0, 2, 2, 4),
    (1, 0, 2, 2),
    (0, 1, 1, 2),
)


# ---------------------------------------------------------------------------
# Always-On Guards and Strict Primitive Checks
# ---------------------------------------------------------------------------


def require(cond: object, msg: str) -> None:
    """Always-on invariant check active under both -O and -OO."""
    if type(msg) is not str:
        raise ValueError("require message must be an exact str")
    if type(cond) is not bool:
        raise ValueError(f"require condition must be an exact bool: {msg}")
    if not cond:
        raise ValueError(msg)


def _require_strict_int(
    value: object,
    name: str,
    *,
    min_val: int | None = None,
    max_val: int | None = None,
) -> int:
    """Validate an exact int (rejecting bool) within optional bounds."""
    require(type(value) is int, f"{name} must be an exact int")
    if min_val is not None:
        require(value >= min_val, f"{name} is below minimum {min_val}")
    if max_val is not None:
        require(value <= max_val, f"{name} exceeds maximum {max_val}")
    return value


def _parse_cli_nonneg_int(raw: object, name: str, max_val: int) -> int:
    """Parse a raw CLI string as a bounded non-negative ASCII integer."""
    require(type(raw) is str, f"{name} must be a str")
    require(
        0 < len(raw) <= 6 and _RE_ASCII_UINT.fullmatch(raw) is not None,
        f"{name} must be a non-negative ASCII integer",
    )
    val = int(raw, 10)
    return _require_strict_int(val, name, min_val=0, max_val=max_val)


def _validate_strict_text_str(text: object, label: str) -> str:
    """Validate a Python str against forbidden controls, linebreaks, and surrogates."""
    require(type(text) is str, f"{label}: expected str")
    for ch in text:
        code = ord(ch)
        if ch in FORBIDDEN_TEXT_CHARS:
            raise ValueError(f"{label}: forbidden character U+{code:04X}")
        if 0xD800 <= code <= 0xDFFF:
            raise ValueError(f"{label}: unpaired UTF-16 surrogate U+{code:04X}")
    return text


def _validate_raw_path_str(raw_path: object, label: str = "path") -> str:
    """Validate raw POSIX path string before any Path construction."""
    require(type(raw_path) is str, f"{label}: must be an exact str")
    require(len(raw_path) > 0, f"{label}: must not be empty")
    for ch in raw_path:
        code = ord(ch)
        if code == 0 or ch in FORBIDDEN_TEXT_CHARS or ch == "\n":
            raise ValueError(f"{label}: forbidden character U+{code:04X}")
        if 0xD800 <= code <= 0xDFFF:
            raise ValueError(f"{label}: unpaired surrogate U+{code:04X}")
    return raw_path


def _lstat_strict(path_str: str, label: str) -> os.stat_result:
    """Run os.lstat and convert OS errors into ValueError."""
    try:
        return os.lstat(path_str)
    except OSError as exc:
        raise ValueError(f"{label}: cannot stat path: {exc}") from exc


# ---------------------------------------------------------------------------
# Raw-Component POSIX Path Resolution
# ---------------------------------------------------------------------------


def resolve_safe_path(
    raw_path: str,
    *,
    expect_dir: bool | None = None,
    base_dir: str | None = None,
) -> Path:
    """Walk raw POSIX path components before any lexical collapsing.

    Rejects symlinks at every component (allowing only leading macOS /tmp, /var,
    /etc OS symlinks), and requires every directory traversal (descent, '.',
    '..', trailing '/', '//') to occur strictly on a non-symlink directory.
    """
    _validate_raw_path_str(raw_path, "raw_path")
    require(
        expect_dir is None or type(expect_dir) is bool,
        "expect_dir must be None or bool",
    )
    require(
        base_dir is None or type(base_dir) is str,
        "base_dir must be None or exact str",
    )
    require(
        not raw_path.startswith("//"),
        "path must not start with double slash",
    )

    if raw_path == "/":
        root_st = _lstat_strict("/", "root")
        require(
            not stat.S_ISLNK(root_st.st_mode) and stat.S_ISDIR(root_st.st_mode),
            "root is not a regular directory",
        )
        if expect_dir is False:
            raise ValueError("expected regular file, got root directory")
        return Path("/")

    is_abs = raw_path.startswith("/")
    min_root = "/"

    if is_abs:
        cur = "/"
        raw_parts = raw_path[1:].split("/")
    else:
        if base_dir is None:
            raw_base = os.getcwd()
        else:
            raw_base = base_dir
        resolved_base = resolve_safe_path(raw_base, expect_dir=True)
        cur = str(resolved_base)
        raw_parts = raw_path.split("/")

    for idx, comp in enumerate(raw_parts):
        if comp == "" or comp == ".":
            cur_st = _lstat_strict(cur, "path component")
            require(
                not stat.S_ISLNK(cur_st.st_mode) and stat.S_ISDIR(cur_st.st_mode),
                "trailing slash or dot traversal requires a non-symlink directory",
            )
            continue

        if comp == "..":
            cur_st = _lstat_strict(cur, "path component")
            require(
                not stat.S_ISLNK(cur_st.st_mode) and stat.S_ISDIR(cur_st.st_mode),
                "parent traversal requires a non-symlink directory",
            )
            require(
                cur != min_root or min_root == "/",
                "parent traversal across leading OS symlink is forbidden",
            )
            parent = os.path.dirname(cur)
            cur = parent if parent else "/"
            parent_st = _lstat_strict(cur, "parent directory")
            require(
                not stat.S_ISLNK(parent_st.st_mode)
                and stat.S_ISDIR(parent_st.st_mode),
                "parent directory must be a non-symlink directory",
            )
            continue

        # Normal component descent: current directory must be a non-symlink dir.
        cur_st = _lstat_strict(cur, "parent directory")
        require(
            not stat.S_ISLNK(cur_st.st_mode) and stat.S_ISDIR(cur_st.st_mode),
            "cannot descend through a non-directory or symlink",
        )

        # Allow ONLY leading macOS OS symlinks (/tmp, /var, /etc -> private/*).
        if (
            is_abs
            and idx == 0
            and cur == "/"
            and sys.platform == "darwin"
            and comp in ("tmp", "var", "etc")
        ):
            top_cand = "/" + comp
            top_st = _lstat_strict(top_cand, "top path component")
            if stat.S_ISLNK(top_st.st_mode):
                try:
                    target = os.readlink(top_cand)
                except OSError as exc:
                    raise ValueError(f"cannot readlink OS prefix: {exc}") from exc
                require(
                    target in (f"private/{comp}", f"/private/{comp}"),
                    f"unexpected symlink target for /{comp}",
                )
                priv_st = _lstat_strict("/private", "/private")
                require(
                    not stat.S_ISLNK(priv_st.st_mode)
                    and stat.S_ISDIR(priv_st.st_mode),
                    "/private is not a non-symlink directory",
                )
                mapped = f"/private/{comp}"
                mapped_st = _lstat_strict(mapped, mapped)
                require(
                    not stat.S_ISLNK(mapped_st.st_mode)
                    and stat.S_ISDIR(mapped_st.st_mode),
                    f"{mapped} is not a non-symlink directory",
                )
                cur = mapped
                min_root = mapped
                continue

        cand = ("/" + comp) if cur == "/" else (cur + "/" + comp)
        cand_st = _lstat_strict(cand, "path component")
        require(
            not stat.S_ISLNK(cand_st.st_mode),
            "symlink component is forbidden",
        )
        cur = cand

    final_st = _lstat_strict(cur, "resolved path")
    require(
        not stat.S_ISLNK(final_st.st_mode),
        "resolved target must not be a symlink",
    )
    if expect_dir is True:
        require(
            stat.S_ISDIR(final_st.st_mode),
            "resolved target must be a regular directory",
        )
    elif expect_dir is False:
        require(
            stat.S_ISREG(final_st.st_mode),
            "resolved target must be a regular file",
        )
    return Path(cur)


# ---------------------------------------------------------------------------
# Non-Blocking Strict Raw-Byte UTF-8 LF-Only I/O
# ---------------------------------------------------------------------------


def read_file_bytes_strict(
    raw_path: str,
    *,
    bytes_cache: dict[Path, bytes] | None = None,
    base_dir: str | None = None,
    max_bytes: int = MAX_FILE_BYTES,
) -> tuple[Path, bytes]:
    """Read a regular file non-blockingly with O_NOFOLLOW | O_NONBLOCK and cache."""
    _require_strict_int(max_bytes, "max_bytes", min_val=1, max_val=256 * 1024 * 1024)
    if bytes_cache is not None:
        require(type(bytes_cache) is dict, "bytes_cache must be an exact dict")

    resolved = resolve_safe_path(raw_path, expect_dir=False, base_dir=base_dir)
    if bytes_cache is not None and resolved in bytes_cache:
        cached = bytes_cache[resolved]
        require(type(cached) is bytes, "bytes_cache entry must be exact bytes")
        return resolved, cached

    resolved_str = str(resolved)
    st_pre = _lstat_strict(resolved_str, "file pre-check")
    require(not stat.S_ISLNK(st_pre.st_mode), "refusing to read symlink")
    require(stat.S_ISREG(st_pre.st_mode), "refusing to read non-regular file")
    require(st_pre.st_size <= max_bytes, "file exceeds maximum allowed byte size")

    flags = (
        os.O_RDONLY
        | getattr(os, "O_NOFOLLOW", 0)
        | getattr(os, "O_NONBLOCK", 0)
        | getattr(os, "O_CLOEXEC", 0)
    )
    try:
        fd = os.open(os.fsencode(resolved_str), flags)
    except OSError as exc:
        raise ValueError(f"cannot safely open regular file: {exc}") from exc

    try:
        try:
            st_fd = os.fstat(fd)
        except OSError as exc:
            raise ValueError(f"cannot fstat open file: {exc}") from exc
        require(stat.S_ISREG(st_fd.st_mode), "opened descriptor is not a regular file")
        require(
            (st_fd.st_dev, st_fd.st_ino) == (st_pre.st_dev, st_pre.st_ino),
            "file identity changed between lstat and open",
        )
        require(st_fd.st_size <= max_bytes, "file exceeds maximum allowed byte size")

        chunks: list[bytes] = []
        total = 0
        while True:
            try:
                chunk = os.read(fd, 65536)
            except OSError as exc:
                raise ValueError(f"error reading file: {exc}") from exc
            if not chunk:
                break
            total += len(chunk)
            require(total <= max_bytes, "file read exceeded maximum allowed byte size")
            chunks.append(chunk)
        data = b"".join(chunks)
    finally:
        os.close(fd)

    if bytes_cache is not None:
        bytes_cache[resolved] = data
    return resolved, data


def decode_strict_utf8_lf(
    raw_bytes: bytes,
    label: str,
    *,
    require_trailing_lf: bool = True,
    require_nonempty: bool = True,
) -> str:
    """Decode raw bytes as strict UTF-8 LF-only text rejecting BOM/CR/NUL/controls."""
    require(type(raw_bytes) is bytes, f"{label}: raw_bytes must be exact bytes")
    require(type(label) is str, "label must be exact str")
    require(type(require_trailing_lf) is bool, "require_trailing_lf must be bool")
    require(type(require_nonempty) is bool, "require_nonempty must be bool")

    require(
        not raw_bytes.startswith(b"\xef\xbb\xbf")
        and not raw_bytes.startswith(b"\xff\xfe")
        and not raw_bytes.startswith(b"\xfe\xff"),
        f"{label}: byte order mark is forbidden",
    )
    require(b"\x00" not in raw_bytes, f"{label}: NUL byte is forbidden")
    require(b"\r" not in raw_bytes, f"{label}: CR byte is forbidden")

    try:
        text = raw_bytes.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise ValueError(f"{label}: invalid UTF-8 encoding: {exc}") from exc

    _validate_strict_text_str(text, label)

    if require_nonempty:
        require(len(text) > 0, f"{label}: file must not be empty")
    if require_trailing_lf and len(text) > 0:
        require(text.endswith("\n"), f"{label}: missing required trailing LF")
    return text


# ---------------------------------------------------------------------------
# Single Hooked Strict JSON Parser and Serializer
# ---------------------------------------------------------------------------


def _validate_json_tree(obj: object, label: str, depth: int = 0) -> None:
    """Recursively validate all parsed JSON strings, numbers, and containers."""
    require(depth <= MAX_JSON_DEPTH, f"{label}: JSON nesting exceeds maximum depth")
    t = type(obj)
    if obj is None or t is bool or t is int:
        return
    if t is float:
        require(math.isfinite(obj), f"{label}: non-finite JSON float")
        require(
            not (obj == 0.0 and math.copysign(1.0, obj) < 0.0),
            f"{label}: negative zero JSON float is forbidden",
        )
        return
    if t is str:
        _validate_strict_text_str(obj, label)
        return
    if t is list:
        for item in obj:
            _validate_json_tree(item, label, depth + 1)
        return
    if t is dict:
        for k, v in obj.items():
            require(type(k) is str, f"{label}: JSON object key must be str")
            _validate_strict_text_str(k, label)
            _validate_json_tree(v, label, depth + 1)
        return
    raise ValueError(f"{label}: unsupported JSON value type")


def parse_strict_json(text: str, label: str = "json") -> object:
    """Single hooked JSON parser rejecting constants, -0/-0.0, overflow/underflow, duplicates."""
    require(type(label) is str, "label must be exact str")
    _validate_strict_text_str(text, label)

    def _reject_constant(token: str) -> object:
        raise ValueError(f"{label}: non-standard JSON constant {token!r}")

    def _parse_int(token: str) -> int:
        if token == "-0":
            raise ValueError(f"{label}: negative zero JSON integer is forbidden")
        return int(token, 10)

    def _parse_float(token: str) -> float:
        try:
            dec = Decimal(token)
        except InvalidOperation as exc:
            raise ValueError(f"{label}: invalid JSON float token") from exc
        val = float(token)
        if not math.isfinite(val):
            raise ValueError(f"{label}: JSON float overflow")
        if val == 0.0:
            if dec != 0:
                raise ValueError(f"{label}: JSON float underflow")
            if token.startswith("-") or math.copysign(1.0, val) < 0.0:
                raise ValueError(f"{label}: negative zero JSON float is forbidden")
        return val

    def _pairs_hook(pairs: list[tuple[str, object]]) -> dict[str, object]:
        result: dict[str, object] = {}
        for k, v in pairs:
            require(type(k) is str, f"{label}: JSON key must be str")
            _validate_strict_text_str(k, label)
            if k in result:
                raise ValueError(f"{label}: duplicate JSON key {k!r}")
            result[k] = v
        return result

    try:
        parsed = json.loads(
            text,
            parse_constant=_reject_constant,
            parse_int=_parse_int,
            parse_float=_parse_float,
            object_pairs_hook=_pairs_hook,
        )
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"{label}: JSON parse failure: {exc}") from exc

    _validate_json_tree(parsed, label)
    return parsed


def dumps_strict_json(obj: object, label: str = "json") -> str:
    """Serialize a validated JSON object with allow_nan=False and trailing LF."""
    require(type(label) is str, "label must be exact str")
    _validate_json_tree(obj, label)
    return json.dumps(obj, indent=2, ensure_ascii=True, allow_nan=False) + "\n"


# ---------------------------------------------------------------------------
# ORCID ISO 7064 MOD 11-2 and Closed-Schema .zenodo.json Validation
# ---------------------------------------------------------------------------


def validate_orcid(orcid: object, label: str = "orcid") -> str:
    """Validate ASCII ORCID format and ISO 7064 MOD 11-2 checksum."""
    require(type(label) is str, "label must be exact str")
    require(type(orcid) is str, f"{label}: ORCID must be an exact str")
    require(
        _RE_ORCID.fullmatch(orcid) is not None,
        f"{label}: ORCID format invalid",
    )
    digits = orcid.replace("-", "")
    total = 0
    for ch in digits[:15]:
        total = (total + (ord(ch) - 48)) * 2
    remainder = total % 11
    result = (12 - remainder) % 11
    expected_check = "X" if result == 10 else str(result)
    require(
        digits[15] == expected_check,
        f"{label}: ORCID ISO 7064 MOD 11-2 checksum mismatch",
    )
    return orcid


def validate_zenodo_metadata(data: object) -> dict[str, object]:
    """Validate closed-schema .zenodo.json metadata and creator ORCID."""
    require(type(data) is dict, ".zenodo.json root must be a JSON object")
    _validate_json_tree(data, ".zenodo.json")
    keys = set(data.keys())
    require(
        keys == ZENODO_REQUIRED_KEYS,
        ".zenodo.json keys do not match closed schema",
    )

    title = data["title"]
    require(
        type(title) is str and len(title) > 0 and title == title.strip()
        and "\n" not in title,
        ".zenodo.json title must be a non-empty single-line str",
    )

    upload_type = data["upload_type"]
    require(
        type(upload_type) is str and upload_type == "dataset",
        ".zenodo.json upload_type must be 'dataset'",
    )

    description = data["description"]
    require(
        type(description) is str and len(description) > 0
        and description == description.strip(),
        ".zenodo.json description must be a non-empty str",
    )

    license_val = data["license"]
    require(
        type(license_val) is str and license_val == "mit",
        ".zenodo.json license must be 'mit'",
    )

    access_right = data["access_right"]
    require(
        type(access_right) is str and access_right == "open",
        ".zenodo.json access_right must be 'open'",
    )

    keywords = data["keywords"]
    require(
        type(keywords) is list and len(keywords) > 0,
        ".zenodo.json keywords must be a non-empty list",
    )
    seen_kw: set[str] = set()
    for kw in keywords:
        require(
            type(kw) is str and len(kw) > 0 and kw == kw.strip() and "\n" not in kw,
            ".zenodo.json keyword must be a non-empty single-line str",
        )
        require(kw not in seen_kw, ".zenodo.json contains duplicate keyword")
        seen_kw.add(kw)

    creators = data["creators"]
    require(
        type(creators) is list and len(creators) == 1,
        ".zenodo.json creators must be a single-element list",
    )
    creator = creators[0]
    require(type(creator) is dict, ".zenodo.json creator entry must be a JSON object")
    require(
        set(creator.keys()) == ZENODO_CREATOR_KEYS,
        ".zenodo.json creator keys do not match closed schema",
    )
    name = creator["name"]
    require(
        type(name) is str and name == EXPECTED_CREATOR_NAME,
        ".zenodo.json creator name mismatch",
    )
    affiliation = creator["affiliation"]
    require(
        type(affiliation) is str and len(affiliation) > 0
        and affiliation == affiliation.strip() and "\n" not in affiliation,
        ".zenodo.json creator affiliation must be a non-empty single-line str",
    )
    orcid = validate_orcid(creator["orcid"], ".zenodo.json creator.orcid")
    require(
        orcid == EXPECTED_ORCID,
        ".zenodo.json creator ORCID does not match expected value",
    )
    return data


# ---------------------------------------------------------------------------
# PNG Structural Validation
# ---------------------------------------------------------------------------


def validate_png_bytes(raw_bytes: bytes, label: str = "png") -> dict[str, object]:
    """Perform strict PNG structural, zlib, scanline, and Pillow verification."""
    require(type(raw_bytes) is bytes, f"{label}: raw_bytes must be exact bytes")
    require(type(label) is str, "label must be exact str")
    require(
        len(raw_bytes) >= 8 and raw_bytes[:8] == _PNG_MAGIC,
        f"{label}: invalid PNG signature",
    )

    pos = 8
    total_len = len(raw_bytes)
    chunk_index = 0
    seen_ihdr = False
    seen_plte = False
    seen_idat = False
    idat_finished = False
    seen_iend = False
    seen_trns = False

    width = 0
    height = 0
    bit_depth = 0
    color_type = 0
    interlace = 0
    palette_entries = 0
    idat_parts: list[bytes] = []

    while pos < total_len:
        require(
            pos + 12 <= total_len,
            f"{label}: truncated PNG chunk header",
        )
        length = struct.unpack(">I", raw_bytes[pos : pos + 4])[0]
        require(length <= 0x7FFFFFFF, f"{label}: PNG chunk length exceeds 2^31-1")
        require(
            pos + 12 + length <= total_len,
            f"{label}: truncated PNG chunk payload",
        )
        ctype = raw_bytes[pos + 4 : pos + 8]
        require(
            all((65 <= b <= 90) or (97 <= b <= 122) for b in ctype),
            f"{label}: invalid PNG chunk type bytes",
        )
        cdata = raw_bytes[pos + 8 : pos + 8 + length]
        crc_stored = struct.unpack(
            ">I", raw_bytes[pos + 8 + length : pos + 12 + length]
        )[0]
        crc_calc = zlib.crc32(ctype + cdata) & 0xFFFFFFFF
        require(crc_stored == crc_calc, f"{label}: PNG chunk CRC32 mismatch")
        pos += 12 + length

        is_critical = ctype[0] < 97
        if is_critical:
            require(
                ctype in _PNG_CRITICAL_KNOWN,
                f"{label}: unknown critical PNG chunk {ctype.decode('ascii')}",
            )

        if seen_idat and ctype != b"IDAT":
            idat_finished = True

        if ctype == b"IHDR":
            require(chunk_index == 0 and not seen_ihdr, f"{label}: duplicate or misplaced IHDR")
            require(length == 13, f"{label}: invalid IHDR length")
            (
                width,
                height,
                bit_depth,
                color_type,
                compression,
                filter_method,
                interlace,
            ) = struct.unpack(">IIBBBBB", cdata)
            require(1 <= width <= 0x7FFFFFFF, f"{label}: invalid IHDR width")
            require(1 <= height <= 0x7FFFFFFF, f"{label}: invalid IHDR height")
            require(
                width * height <= MAX_PNG_PIXELS,
                f"{label}: PNG dimensions exceed pixel safety cap",
            )
            require(color_type in _PNG_VALID_DEPTHS, f"{label}: invalid PNG color_type")
            require(
                bit_depth in _PNG_VALID_DEPTHS[color_type],
                f"{label}: invalid PNG bit_depth for color_type",
            )
            require(compression == 0, f"{label}: unsupported PNG compression method")
            require(filter_method == 0, f"{label}: unsupported PNG filter method")
            require(interlace in (0, 1), f"{label}: unsupported PNG interlace method")
            seen_ihdr = True
        else:
            require(seen_ihdr, f"{label}: PNG chunk encountered before IHDR")

        if ctype == b"PLTE":
            require(not seen_plte, f"{label}: duplicate PLTE chunk")
            require(not seen_idat, f"{label}: PLTE chunk after IDAT")
            require(
                color_type not in (0, 4),
                f"{label}: PLTE chunk forbidden for grayscale PNG",
            )
            require(
                length > 0 and (length % 3) == 0,
                f"{label}: PLTE length must be a positive multiple of 3",
            )
            palette_entries = length // 3
            max_entries = (1 << bit_depth) if color_type == 3 else 256
            require(
                1 <= palette_entries <= min(256, max_entries),
                f"{label}: PLTE entry count exceeds allowed cap",
            )
            seen_plte = True
        elif ctype == b"tRNS":
            require(not seen_trns, f"{label}: duplicate tRNS chunk")
            require(not seen_idat, f"{label}: tRNS chunk after IDAT")
            if color_type == 3:
                require(seen_plte, f"{label}: tRNS before PLTE for indexed PNG")
                require(
                    length <= palette_entries,
                    f"{label}: tRNS length exceeds PLTE entry count",
                )
            seen_trns = True
        elif ctype == b"IDAT":
            require(not idat_finished, f"{label}: non-contiguous IDAT chunks")
            seen_idat = True
            idat_parts.append(cdata)
        elif ctype == b"IEND":
            require(length == 0, f"{label}: non-empty IEND chunk")
            require(pos == total_len, f"{label}: trailing bytes after IEND")
            seen_iend = True
            break

        chunk_index += 1

    require(seen_ihdr, f"{label}: missing IHDR chunk")
    require(seen_idat, f"{label}: missing IDAT chunk")
    require(seen_iend, f"{label}: missing IEND chunk")
    require(pos == total_len, f"{label}: trailing data past IEND")
    if color_type == 3:
        require(seen_plte, f"{label}: indexed PNG missing required PLTE chunk")

    bpp = _PNG_CHANNELS[color_type] * bit_depth
    pass_layouts: list[tuple[int, int]] = []
    if interlace == 0:
        row_bytes = (width * bpp + 7) // 8
        pass_layouts.append((height, row_bytes))
    else:
        for x0, y0, dx, dy in _ADAM7_PASSES:
            pw = ((width - x0 + dx - 1) // dx) if width > x0 else 0
            ph = ((height - y0 + dy - 1) // dy) if height > y0 else 0
            if pw > 0 and ph > 0:
                pass_layouts.append((ph, (pw * bpp + 7) // 8))

    expected_len = sum(ph * (1 + rb) for ph, rb in pass_layouts)
    idat_blob = b"".join(idat_parts)
    decomp = zlib.decompressobj()
    try:
        raw_scanlines = decomp.decompress(idat_blob, expected_len + 1)
        require(
            len(decomp.unconsumed_tail) == 0,
            f"{label}: zlib stream exceeded expected scanline byte length",
        )
        tail = decomp.flush()
    except zlib.error as exc:
        raise ValueError(f"{label}: zlib decompression failed: {exc}") from exc

    require(len(tail) == 0, f"{label}: unexpected zlib flush tail")
    require(decomp.eof, f"{label}: incomplete zlib stream (eof is False)")
    require(
        len(decomp.unused_data) == 0,
        f"{label}: trailing unused_data after zlib stream",
    )
    require(
        len(raw_scanlines) == expected_len,
        f"{label}: decompressed scanline length mismatch",
    )

    offset = 0
    for ph, rb in pass_layouts:
        stride = 1 + rb
        for _ in range(ph):
            filt = raw_scanlines[offset]
            require(filt <= 4, f"{label}: invalid PNG scanline filter byte")
            offset += stride
    require(offset == expected_len, f"{label}: scanline cursor mismatch")

    # Pillow verification: verify() + full load() + palette bounds.
    try:
        with Image.open(io.BytesIO(raw_bytes)) as img_verify:
            require(img_verify.format == "PNG", f"{label}: Pillow format mismatch")
            img_verify.verify()
        with Image.open(io.BytesIO(raw_bytes)) as img_load:
            img_load.load()
            require(
                img_load.size == (width, height),
                f"{label}: Pillow decoded size mismatch",
            )
            if color_type == 3:
                require(
                    img_load.mode == "P",
                    f"{label}: indexed PNG did not load in palette mode",
                )
                extrema = img_load.getextrema()
                require(
                    type(extrema) is tuple
                    and len(extrema) == 2
                    and type(extrema[0]) is int
                    and type(extrema[1]) is int,
                    f"{label}: unexpected palette extrema format",
                )
                require(
                    0 <= extrema[0] and extrema[1] < palette_entries,
                    f"{label}: palette index out of PLTE bounds",
                )
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"{label}: Pillow validation failed: {exc}") from exc

    return {
        "width": width,
        "height": height,
        "bit_depth": bit_depth,
        "color_type": color_type,
        "interlace": interlace,
        "palette_entries": palette_entries,
    }


# ---------------------------------------------------------------------------
# Mathematical Covering-Code Verification (Multi-Source Hamming-Graph BFS)
# ---------------------------------------------------------------------------


def _validate_space_params(t: object, b: object, R: object) -> tuple[int, int, int, int, int]:
    """Strictly validate (t, b, R) and compute n and ambient size N safely."""
    ti = _require_strict_int(t, "t", min_val=0, max_val=MAX_T)
    bi = _require_strict_int(b, "b", min_val=0, max_val=MAX_B)
    n = ti + bi
    require(1 <= n <= MAX_DIMENSION, f"dimension t+b must be in 1..{MAX_DIMENSION}")
    Ri = _require_strict_int(R, "R", min_val=0, max_val=n)

    ambient = 1
    for _ in range(ti):
        ambient *= 3
        require(ambient <= MAX_AMBIENT_SIZE, "ambient space size exceeds safety cap")
    for _ in range(bi):
        ambient *= 2
        require(ambient <= MAX_AMBIENT_SIZE, "ambient space size exceeds safety cap")
    return ti, bi, Ri, n, ambient


def parse_witness_text(
    text: str,
    t: int,
    b: int,
    label: str = "witness",
) -> list[str]:
    """Parse strict UTF-8 LF-only witness text into validated distinct codewords."""
    require(type(label) is str, "label must be exact str")
    ti = _require_strict_int(t, "t", min_val=0, max_val=MAX_T)
    bi = _require_strict_int(b, "b", min_val=0, max_val=MAX_B)
    n = ti + bi
    require(1 <= n <= MAX_DIMENSION, f"dimension t+b must be in 1..{MAX_DIMENSION}")
    _validate_strict_text_str(text, label)
    require(len(text) > 0 and text.endswith("\n"), f"{label}: missing trailing LF")

    lines = text[:-1].split("\n")
    words: list[str] = []
    seen: set[str] = set()
    for lineno, line in enumerate(lines, 1):
        if line == "" or line.startswith("#"):
            continue
        require(
            len(line) == n,
            f"{label}: line {lineno} length {len(line)} != {n}",
        )
        for i in range(ti):
            ch = line[i]
            require(
                ch in ("0", "1", "2"),
                f"{label}: line {lineno} ternary coord {i} invalid",
            )
        for i in range(ti, n):
            ch = line[i]
            require(
                ch in ("0", "1"),
                f"{label}: line {lineno} binary coord {i} invalid",
            )
        require(
            line not in seen,
            f"{label}: duplicate codeword on line {lineno}",
        )
        seen.add(line)
        words.append(line)

    require(len(words) > 0, f"{label}: empty code")
    return words


def verify_codewords(
    t: int,
    b: int,
    R: int,
    words: list[str] | tuple[str, ...],
) -> dict[str, object]:
    """Exhaustively verify a mixed covering code via multi-source Hamming-graph BFS."""
    ti, bi, Ri, n, N = _validate_space_params(t, b, R)
    require(
        type(words) in (list, tuple),
        "words must be an exact list or tuple of codeword strings",
    )
    require(len(words) > 0, "words must be non-empty")
    require(len(words) <= N, "word count cannot exceed ambient space size")

    seen: set[str] = set()
    for idx_w, w in enumerate(words):
        require(type(w) is str, f"codeword {idx_w} must be an exact str")
        require(len(w) == n, f"codeword {idx_w} length != {n}")
        for i in range(ti):
            require(
                w[i] in ("0", "1", "2"),
                f"codeword {idx_w} ternary coord {i} invalid",
            )
        for i in range(ti, n):
            require(
                w[i] in ("0", "1"),
                f"codeword {idx_w} binary coord {i} invalid",
            )
        require(w not in seen, f"duplicate codeword at index {idx_w}")
        seen.add(w)

    rad = [3] * ti + [2] * bi
    strides = [1] * n
    for i in range(n - 2, -1, -1):
        strides[i] = strides[i + 1] * rad[i + 1]

    dist = bytearray([255]) * N
    q: deque[int] = deque()
    for w in words:
        idx = 0
        for i, ch in enumerate(w):
            idx += (ord(ch) - 48) * strides[i]
        dist[idx] = 0
        q.append(idx)

    # Multi-source BFS over exact Hamming graph of F_3^t x F_2^b.
    while q:
        u = q.popleft()
        nd = dist[u] + 1
        rem = u
        for i in range(n):
            st = strides[i]
            ri = rad[i]
            dig = rem // st
            rem %= st
            base = u - dig * st
            for alt in range(ri):
                if alt != dig:
                    v = base + alt * st
                    if dist[v] == 255:
                        dist[v] = nd
                        q.append(v)

    max_d = max(dist)
    require(max_d <= n, "unreached ambient vector in connected Hamming graph")
    dist_hist = [0] * (max_d + 1)
    uncovered = 0
    first_uncovered_idx: int | None = None
    for idx_v, d in enumerate(dist):
        dist_hist[d] += 1
        if d > Ri:
            uncovered += 1
            if first_uncovered_idx is None:
                first_uncovered_idx = idx_v

    first_uncovered: str | None = None
    if first_uncovered_idx is not None:
        vec: list[str] = []
        rem = first_uncovered_idx
        for i in range(n):
            vec.append(str(rem // strides[i]))
            rem %= strides[i]
        first_uncovered = "".join(vec)

    passed = (uncovered == 0) and (max_d <= Ri)
    return {
        "t": ti,
        "b": bi,
        "R": Ri,
        "n": n,
        "ambient_size": N,
        "code_size": len(words),
        "covering_radius": max_d,
        "uncovered": uncovered,
        "dist_histogram": tuple(dist_hist),
        "first_uncovered": first_uncovered,
        "first_uncovered_dist": (
            dist[first_uncovered_idx] if first_uncovered_idx is not None else None
        ),
        "passed": passed,
    }


def verify_witness_file(
    t: int,
    b: int,
    R: int,
    path: str,
    *,
    bytes_cache: dict[Path, bytes] | None = None,
    base_dir: str | None = None,
) -> dict[str, object]:
    """Read, validate, and exhaustively verify a witness file."""
    ti, bi, Ri, _, _ = _validate_space_params(t, b, R)
    _validate_raw_path_str(path, "witness_path")
    resolved, raw_bytes = read_file_bytes_strict(
        path,
        bytes_cache=bytes_cache,
        base_dir=base_dir,
    )
    text = decode_strict_utf8_lf(raw_bytes, "witness file", require_trailing_lf=True)
    words = parse_witness_text(text, ti, bi, label="witness file")
    result = verify_codewords(ti, bi, Ri, words)
    result["resolved_path"] = resolved
    return result


def verify(t: int, b: int, R: int, path: str) -> int:
    """Direct API entrypoint compatible with verify(t, b, R, path) -> exit code."""
    result = verify_witness_file(t, b, R, path)
    _print_bfs_report(result)
    return 0 if result["passed"] else 1


def _print_bfs_report(result: dict[str, object]) -> None:
    """Print canonical BFS verification output lines."""
    t = result["t"]
    b = result["b"]
    R = result["R"]
    N = result["ambient_size"]
    M = result["code_size"]
    max_d = result["covering_radius"]
    uncovered = result["uncovered"]
    print(f"[Python BFS Verifier] Space: F_3^{t} x F_2^{b} (|V|={N}), M={M}, R={R}")
    print(
        f"[Python BFS Verifier] Exact covering radius = {max_d}, uncovered = {uncovered}"
    )
    if result["passed"]:
        print("[Python BFS Verifier] VERDICT: PASS")
    else:
        first_u = result["first_uncovered"]
        first_d = result["first_uncovered_dist"]
        if first_u is not None:
            print(
                f"[Python BFS Verifier] First uncovered: {first_u} (dist={first_d})"
            )
        print("[Python BFS Verifier] VERDICT: FAIL")


# ---------------------------------------------------------------------------
# Strict Top-Level .git Validation
# ---------------------------------------------------------------------------


def _validate_git_ref_name(
    ref_name: object,
    *,
    require_refs_prefix: bool = True,
) -> str:
    """Validate a git reference name per strict git-check-ref-format rules."""
    require(type(ref_name) is str and len(ref_name) > 0, "git ref name must be non-empty str")
    require(type(require_refs_prefix) is bool, "require_refs_prefix must be bool")
    _validate_strict_text_str(ref_name, "git ref name")

    if require_refs_prefix:
        require(ref_name.startswith("refs/"), "git ref name must start with 'refs/'")
    require(not ref_name.startswith("/"), "git ref name must not start with '/'")
    require(not ref_name.endswith("/"), "git ref name must not end with '/'")
    require(not ref_name.endswith("."), "git ref name must not end with '.'")
    require(ref_name != "@", "git ref name must not be '@'")
    require(".." not in ref_name, "git ref name must not contain '..'")
    require("@{" not in ref_name, "git ref name must not contain '@{'")
    require("//" not in ref_name, "git ref name must not contain '//'")

    comps = ref_name.split("/")
    require(len(comps) >= 2, "git ref name must contain at least two components")
    for comp in comps:
        require(len(comp) > 0, "git ref name contains empty component")
        require(not comp.startswith("."), "git ref component must not start with '.'")
        require(not comp.endswith("."), "git ref component must not end with '.'")
        require(not comp.endswith(".lock"), "git ref component must not end with '.lock'")
        for ch in comp:
            code = ord(ch)
            require(
                0x21 <= code <= 0x7E and ch not in "~^:?*[\\",
                "git ref component contains forbidden character",
            )
    return ref_name


def _validate_git_ref_target_text(text: str, label: str) -> None:
    """Validate a loose ref or HEAD file containing a 40-hex SHA or symbolic ref."""
    lines = text[:-1].split("\n")
    require(len(lines) == 1, f"{label}: must be a single LF-terminated line")
    line = lines[0]
    if line.startswith("ref: "):
        _validate_git_ref_name(line[5:], require_refs_prefix=True)
    else:
        require(
            _RE_HEX40.fullmatch(line) is not None,
            f"{label}: must be a 40-hex SHA or 'ref: refs/...'",
        )


def _raise_walk_error(err: OSError) -> None:
    """os.walk onerror handler that fails closed on unreadable subtrees."""
    raise ValueError(f"unreadable directory encountered during walk: {err}") from err


def validate_git_dir(git_dir: Path) -> None:
    """Strictly validate a repository's top-level .git directory."""
    require(isinstance(git_dir, Path), "git_dir must be a Path")
    git_dir_str = str(git_dir)
    st_root = _lstat_strict(git_dir_str, ".git")
    require(
        not stat.S_ISLNK(st_root.st_mode) and stat.S_ISDIR(st_root.st_mode),
        ".git must be a non-symlink directory",
    )

    try:
        top_entries = sorted(os.listdir(git_dir_str))
    except OSError as exc:
        raise ValueError(f"cannot list .git directory: {exc}") from exc

    top_entry_set = set(top_entries)
    for req_name in ("HEAD", "config", "objects", "refs"):
        require(req_name in top_entry_set, f".git missing required entry {req_name}")

    for entry in top_entries:
        entry_path = os.path.join(git_dir_str, entry)
        st = _lstat_strict(entry_path, f".git/{entry}")
        require(not stat.S_ISLNK(st.st_mode), f".git/{entry} must not be a symlink")
        if stat.S_ISDIR(st.st_mode):
            require(
                entry in ALLOWED_GIT_TOP_DIRS,
                f".git contains unexpected top-level directory {entry!r}",
            )
        elif stat.S_ISREG(st.st_mode):
            require(
                entry in ALLOWED_GIT_TOP_FILES,
                f".git contains unexpected top-level file {entry!r}",
            )
        else:
            raise ValueError(f".git/{entry} is not a regular file or directory")

    # Validate .git/HEAD
    _, head_bytes = read_file_bytes_strict(os.path.join(git_dir_str, "HEAD"))
    head_text = decode_strict_utf8_lf(head_bytes, ".git/HEAD", require_trailing_lf=True)
    _validate_git_ref_target_text(head_text, ".git/HEAD")

    # Validate .git/config
    _, cfg_bytes = read_file_bytes_strict(os.path.join(git_dir_str, "config"))
    cfg_text = decode_strict_utf8_lf(cfg_bytes, ".git/config", require_trailing_lf=True)
    cfg_lines = cfg_text[:-1].split("\n")
    require(
        any(line.strip() == "[core]" for line in cfg_lines),
        ".git/config missing [core] section",
    )

    # Validate .git/packed-refs if present
    if "packed-refs" in top_entry_set:
        _, pr_bytes = read_file_bytes_strict(os.path.join(git_dir_str, "packed-refs"))
        pr_text = decode_strict_utf8_lf(
            pr_bytes, ".git/packed-refs", require_trailing_lf=True
        )
        for line in pr_text[:-1].split("\n"):
            if line == "" or line.startswith("#"):
                continue
            if line.startswith("^"):
                require(
                    _RE_HEX40.fullmatch(line[1:]) is not None,
                    ".git/packed-refs contains invalid peeled SHA",
                )
                continue
            parts = line.split(" ")
            require(len(parts) == 2, ".git/packed-refs line format invalid")
            require(
                _RE_HEX40.fullmatch(parts[0]) is not None,
                ".git/packed-refs contains invalid SHA",
            )
            _validate_git_ref_name(parts[1], require_refs_prefix=True)

    # Full recursive walk of .git: no symlinks, no unreadable subtrees, no non-regular
    # files, no .py/.pyc/.pyo files, and strict subtree allowlists.
    for dirpath, dirnames, filenames in os.walk(
        git_dir_str,
        topdown=True,
        onerror=_raise_walk_error,
        followlinks=False,
    ):
        rel_dir = os.path.relpath(dirpath, git_dir_str)
        rel_dir_posix = "" if rel_dir == "." else rel_dir.replace(os.sep, "/")

        for dname in dirnames:
            dpath = os.path.join(dirpath, dname)
            st = _lstat_strict(dpath, ".git subdir")
            require(
                not stat.S_ISLNK(st.st_mode) and stat.S_ISDIR(st.st_mode),
                ".git contains symlink or non-directory entry in dirnames",
            )
            rel_child = dname if not rel_dir_posix else f"{rel_dir_posix}/{dname}"
            if rel_dir_posix == "objects":
                require(
                    dname in ("info", "pack") or _RE_HEX2.fullmatch(dname) is not None,
                    f".git/objects contains unexpected directory {dname!r}",
                )
            elif rel_dir_posix == "objects/info":
                require(
                    dname in ALLOWED_GIT_OBJECTS_INFO_DIRS,
                    f".git/objects/info contains unexpected directory {dname!r}",
                )
            elif rel_dir_posix == "objects/pack":
                raise ValueError(
                    f".git/objects/pack must not contain subdirectories: {dname!r}"
                )
            elif rel_dir_posix.startswith("objects/") and len(rel_dir_posix.split("/")) == 2:
                if _RE_HEX2.fullmatch(rel_dir_posix.split("/")[1]) is not None:
                    raise ValueError(
                        f".git/{rel_dir_posix} must not contain subdirectories"
                    )
            elif rel_dir_posix == "objects/info/commit-graphs":
                raise ValueError(
                    ".git/objects/info/commit-graphs must not contain subdirectories"
                )
            elif rel_dir_posix == "refs" or rel_dir_posix.startswith("refs/"):
                _validate_git_ref_name(rel_child, require_refs_prefix=True)

        for fname in filenames:
            fpath = os.path.join(dirpath, fname)
            st = _lstat_strict(fpath, ".git file")
            require(
                not stat.S_ISLNK(st.st_mode) and stat.S_ISREG(st.st_mode),
                ".git contains symlink or non-regular file",
            )
            lower_f = fname.lower()
            require(
                not (
                    lower_f.endswith(".py")
                    or lower_f.endswith(".pyc")
                    or lower_f.endswith(".pyo")
                ),
                f".git must not contain Python files: {fname!r}",
            )
            rel_file = fname if not rel_dir_posix else f"{rel_dir_posix}/{fname}"

            if rel_dir_posix == "objects":
                raise ValueError(
                    f".git/objects must not contain direct files: {fname!r}"
                )
            elif rel_dir_posix == "objects/info":
                require(
                    fname in ALLOWED_GIT_OBJECTS_INFO_FILES,
                    f".git/objects/info contains disallowed file {fname!r}",
                )
            elif rel_dir_posix == "objects/info/commit-graphs":
                require(
                    fname == "commit-graph-chain"
                    or _RE_COMMIT_GRAPH_FILE.fullmatch(fname) is not None,
                    f".git/objects/info/commit-graphs contains disallowed file {fname!r}",
                )
            elif rel_dir_posix == "objects/pack":
                require(
                    fname == "multi-pack-index"
                    or _RE_PACK_FILE.fullmatch(fname) is not None,
                    f".git/objects/pack contains disallowed file {fname!r}",
                )
            elif rel_dir_posix.startswith("objects/"):
                parts = rel_dir_posix.split("/")
                require(
                    len(parts) == 2 and _RE_HEX2.fullmatch(parts[1]) is not None,
                    f".git/objects contains unexpected path {rel_file!r}",
                )
                require(
                    _RE_HEX38.fullmatch(fname) is not None,
                    f".git/{rel_dir_posix} contains invalid loose object name {fname!r}",
                )
            elif rel_dir_posix == "refs" or rel_dir_posix.startswith("refs/"):
                _validate_git_ref_name(rel_file, require_refs_prefix=True)
                _, ref_bytes = read_file_bytes_strict(fpath)
                ref_text = decode_strict_utf8_lf(
                    ref_bytes, f".git/{rel_file}", require_trailing_lf=True
                )
                _validate_git_ref_target_text(ref_text, f".git/{rel_file}")


# ---------------------------------------------------------------------------
# Post-Semantic Release Integrity Verification
# ---------------------------------------------------------------------------


def verify_release_integrity(
    repo_root: str | Path,
    *,
    bytes_cache: dict[Path, bytes] | None = None,
    require_git: bool = False,
) -> dict[str, object]:
    """Verify repository inventory, SHA256SUMS, pinned digests, .zenodo.json, PNGs, and .git."""
    require(type(require_git) is bool, "require_git must be bool")
    if isinstance(repo_root, Path):
        raw_root = str(repo_root)
    else:
        raw_root = repo_root
    resolved_root = resolve_safe_path(raw_root, expect_dir=True)
    root_str = str(resolved_root)

    if bytes_cache is None:
        cache: dict[Path, bytes] = {}
    else:
        require(type(bytes_cache) is dict, "bytes_cache must be an exact dict")
        cache = bytes_cache

    # 1. Recursive repository inventory scan (fail-closed on symlinks, non-regular
    #    files, unreadable dirs, and any surplus/missing files or directories).
    found_dirs: set[str] = set()
    found_files: set[str] = set()
    git_validated = False

    for dirpath, dirnames, filenames in os.walk(
        root_str,
        topdown=True,
        onerror=_raise_walk_error,
        followlinks=False,
    ):
        is_root = dirpath == root_str
        rel_dir = "" if is_root else os.path.relpath(dirpath, root_str).replace(os.sep, "/")

        if is_root and ".git" in filenames:
            raise ValueError(".git must be a directory, not a regular file or symlink")

        kept_dirnames: list[str] = []
        for dname in sorted(dirnames):
            dpath = os.path.join(dirpath, dname)
            st = _lstat_strict(dpath, "repository directory")
            require(
                not stat.S_ISLNK(st.st_mode) and stat.S_ISDIR(st.st_mode),
                f"repository contains symlink or non-directory: {dname!r}",
            )
            if is_root and dname == ".git":
                validate_git_dir(Path(dpath))
                git_validated = True
                continue
            rel_child = dname if is_root else f"{rel_dir}/{dname}"
            require(
                rel_child in EXPECTED_RELEASE_DIRS,
                f"unexpected directory in repository: {rel_child!r}",
            )
            found_dirs.add(rel_child)
            kept_dirnames.append(dname)
        dirnames[:] = kept_dirnames

        for fname in sorted(filenames):
            fpath = os.path.join(dirpath, fname)
            st = _lstat_strict(fpath, "repository file")
            require(
                not stat.S_ISLNK(st.st_mode) and stat.S_ISREG(st.st_mode),
                f"repository contains symlink or non-regular file: {fname!r}",
            )
            rel_file = fname if is_root else f"{rel_dir}/{fname}"
            require(
                rel_file in EXPECTED_RELEASE_FILES,
                f"unexpected file in repository: {rel_file!r}",
            )
            found_files.add(rel_file)

    if require_git:
        require(git_validated, "expected .git directory in repository")
    require(
        found_dirs == EXPECTED_RELEASE_DIRS,
        "repository directory inventory mismatch",
    )
    require(
        found_files == EXPECTED_RELEASE_FILES,
        "repository file inventory mismatch",
    )

    # 2. Validate SHA256SUMS (strict sorted LF-only format + exact set + hashes).
    _, sums_bytes = read_file_bytes_strict(
        os.path.join(root_str, "SHA256SUMS"),
        bytes_cache=cache,
    )
    sums_text = decode_strict_utf8_lf(
        sums_bytes, "SHA256SUMS", require_trailing_lf=True
    )
    sum_lines = sums_text[:-1].split("\n")
    require(len(sum_lines) > 0, "SHA256SUMS must not be empty")

    manifest_entries: list[tuple[str, str]] = []
    seen_paths: set[str] = set()
    for lineno, line in enumerate(sum_lines, 1):
        match = _RE_SHA256_LINE.fullmatch(line)
        require(
            match is not None,
            f"SHA256SUMS line {lineno} has invalid format",
        )
        digest_hex = match.group(1)
        rel_path = match.group(2)
        require(
            rel_path == rel_path.strip()
            and not rel_path.startswith("/")
            and ".." not in rel_path.split("/"),
            f"SHA256SUMS line {lineno} has invalid relative path",
        )
        require(
            rel_path not in seen_paths,
            f"SHA256SUMS line {lineno} duplicates path {rel_path!r}",
        )
        seen_paths.add(rel_path)
        manifest_entries.append((rel_path, digest_hex))

    manifest_paths = [p for p, _ in manifest_entries]
    require(
        manifest_paths == sorted(manifest_paths),
        "SHA256SUMS entries are not strictly sorted by path",
    )
    require(
        seen_paths == EXPECTED_SHA256SUMS_PATHS,
        "SHA256SUMS path set does not match expected release files",
    )

    computed_hashes: dict[str, str] = {}
    for rel_path, expected_hex in manifest_entries:
        _, fbytes = read_file_bytes_strict(
            os.path.join(root_str, rel_path),
            bytes_cache=cache,
        )
        actual_hex = hashlib.sha256(fbytes).hexdigest()
        require(
            actual_hex == expected_hex,
            f"SHA256SUMS digest mismatch for {rel_path}",
        )
        computed_hashes[rel_path] = actual_hex

    # 3. Verify pinned IMMUTABLE_RELEASE_SHA256 digests (immune to local SHA256SUMS refresh).
    for rel_path, pinned_hex in IMMUTABLE_RELEASE_SHA256.items():
        require(
            computed_hashes.get(rel_path) == pinned_hex,
            f"pinned immutable release digest mismatch for {rel_path}",
        )

    # 4. Validate .zenodo.json closed schema and ORCID ISO 7064 MOD 11-2 (from bytes_cache).
    _, zenodo_bytes = read_file_bytes_strict(
        os.path.join(root_str, ".zenodo.json"),
        bytes_cache=cache,
    )
    zenodo_text = decode_strict_utf8_lf(
        zenodo_bytes, ".zenodo.json", require_trailing_lf=True
    )
    zenodo_obj = parse_strict_json(zenodo_text, ".zenodo.json")
    validate_zenodo_metadata(zenodo_obj)

    # 5. Validate every shipped PNG in figures/ (from bytes_cache).
    png_reports: dict[str, dict[str, object]] = {}
    for rel_file in sorted(found_files):
        if rel_file.startswith("figures/") and rel_file.lower().endswith(".png"):
            _, png_bytes = read_file_bytes_strict(
                os.path.join(root_str, rel_file),
                bytes_cache=cache,
            )
            png_reports[rel_file] = validate_png_bytes(png_bytes, rel_file)

    return {
        "repo_root": resolved_root,
        "git_validated": git_validated,
        "verified_files": len(manifest_entries),
        "png_reports": png_reports,
    }


# ---------------------------------------------------------------------------
# Built-In Self-Test (--selftest)
# ---------------------------------------------------------------------------


def _expect_value_error(fn: object, desc: str) -> None:
    """Verify that calling fn() raises ValueError."""
    require(callable(fn), f"selftest callable invalid: {desc}")
    try:
        fn()
    except ValueError:
        return
    raise ValueError(f"selftest expected ValueError but succeeded: {desc}")


def _build_synthetic_png(
    width: int,
    height: int,
    bit_depth: int,
    color_type: int,
    scanlines: bytes,
    *,
    plte: bytes | None = None,
    extra_chunks_before_idat: list[tuple[bytes, bytes]] | None = None,
    extra_chunks_after_idat: list[tuple[bytes, bytes]] | None = None,
    split_idat_with: tuple[bytes, bytes] | None = None,
    trailing_bytes: bytes = b"",
    iend_payload: bytes = b"",
    corrupt_crc: bool = False,
    append_zlib_unused: bytes = b"",
) -> bytes:
    """Construct synthetic PNG byte streams for structural self-tests."""

    def _chunk(ctype: bytes, payload: bytes, bad_crc: bool = False) -> bytes:
        crc = zlib.crc32(ctype + payload) & 0xFFFFFFFF
        if bad_crc:
            crc ^= 1
        return struct.pack(">I", len(payload)) + ctype + payload + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, bit_depth, color_type, 0, 0, 0)
    parts = [_PNG_MAGIC, _chunk(b"IHDR", ihdr, bad_crc=corrupt_crc)]
    if plte is not None:
        parts.append(_chunk(b"PLTE", plte))
    if extra_chunks_before_idat:
        for ct, cd in extra_chunks_before_idat:
            parts.append(_chunk(ct, cd))
    zdata = zlib.compress(scanlines) + append_zlib_unused
    if split_idat_with is not None and len(zdata) >= 2:
        parts.append(_chunk(b"IDAT", zdata[: len(zdata) // 2]))
        parts.append(_chunk(split_idat_with[0], split_idat_with[1]))
        parts.append(_chunk(b"IDAT", zdata[len(zdata) // 2 :]))
    else:
        parts.append(_chunk(b"IDAT", zdata))
    if extra_chunks_after_idat:
        for ct, cd in extra_chunks_after_idat:
            parts.append(_chunk(ct, cd))
    parts.append(_chunk(b"IEND", iend_payload))
    parts.append(trailing_bytes)
    return b"".join(parts)


def run_selftest(repo_root: Path | None = None) -> int:
    """Run comprehensive positive and negative self-tests in an isolated temp dir."""
    # 1. Always-on require and strict int/bool validation
    _expect_value_error(lambda: require(False, "fail"), "require False")
    _expect_value_error(lambda: require(1, "truthy int"), "require non-bool")
    _expect_value_error(lambda: verify_codewords(True, 2, 1, ["000"]), "bool t")
    _expect_value_error(lambda: verify_codewords(0, False, 1, ["0"]), "bool b")
    _expect_value_error(lambda: verify_codewords(0, 2, True, ["00"]), "bool R")
    _expect_value_error(lambda: verify_codewords(10**9, 0, 1, ["0"]), "huge t")
    _expect_value_error(lambda: verify_codewords(0, 2, 1, "00"), "str words")
    _expect_value_error(lambda: verify_codewords(0, 2, 1, [123]), "int word")
    _expect_value_error(lambda: verify_codewords(1, 1, 1, ["02"]), "bad binary sym")
    _expect_value_error(lambda: verify_codewords(1, 1, 1, ["00", "00"]), "dup word")

    # Small positive and negative mathematical verification
    res_ok = verify_codewords(0, 3, 1, ["000", "111"])
    require(res_ok["passed"] is True and res_ok["covering_radius"] == 1, "small code pass")
    res_fail = verify_codewords(0, 3, 1, ["000"])
    require(res_fail["passed"] is False and res_fail["uncovered"] == 4, "small code fail")

    # 2. Strict UTF-8 LF-only decoding
    _expect_value_error(lambda: decode_strict_utf8_lf(b"\xef\xbb\xbfabc\n", "t"), "BOM")
    _expect_value_error(lambda: decode_strict_utf8_lf(b"abc\r\n", "t"), "CRLF")
    _expect_value_error(lambda: decode_strict_utf8_lf(b"a\x00b\n", "t"), "NUL")
    _expect_value_error(lambda: decode_strict_utf8_lf(b"a\x0bb\n", "t"), "VT")
    _expect_value_error(lambda: decode_strict_utf8_lf(b"a\x0cb\n", "t"), "FF")
    _expect_value_error(lambda: decode_strict_utf8_lf("a\u2028b\n".encode(), "t"), "LS")
    _expect_value_error(lambda: decode_strict_utf8_lf("a\u2029b\n".encode(), "t"), "PS")
    _expect_value_error(lambda: decode_strict_utf8_lf("a\x85b\n".encode(), "t"), "NEL")
    _expect_value_error(lambda: decode_strict_utf8_lf(b"abc", "t"), "missing LF")

    # 3. Single hooked JSON parser
    _expect_value_error(lambda: parse_strict_json('{"a":1,"a":2}', "j"), "dup key")
    _expect_value_error(lambda: parse_strict_json('{"a":-0}', "j"), "-0 int")
    _expect_value_error(lambda: parse_strict_json('{"a":-0.0}', "j"), "-0.0 float")
    _expect_value_error(lambda: parse_strict_json('{"a":NaN}', "j"), "NaN")
    _expect_value_error(lambda: parse_strict_json('{"a":Infinity}', "j"), "Infinity")
    _expect_value_error(lambda: parse_strict_json('{"a":1e400}', "j"), "overflow")
    _expect_value_error(lambda: parse_strict_json('{"a":1e-400}', "j"), "underflow")
    _expect_value_error(lambda: parse_strict_json('{"a":"x\\r"}', "j"), "escaped CR")
    _expect_value_error(lambda: parse_strict_json('{"a":"\\ud800"}', "j"), "surrogate")
    require(dumps_strict_json({"ok": 1}).endswith("\n"), "dumps_strict_json")

    # 4. ORCID ISO 7064 MOD 11-2 & closed-schema .zenodo.json
    require(validate_orcid(EXPECTED_ORCID) == EXPECTED_ORCID, "valid ORCID")
    _expect_value_error(lambda: validate_orcid("0009-0002-3379-4541"), "bad ORCID check")
    _expect_value_error(lambda: validate_orcid("0009-0002-3379-454x"), "lowercase x")

    # 5. PNG structural validation (valid + negative mutations)
    valid_png = _build_synthetic_png(
        2, 1, 8, 3, bytes([0, 0, 1]), plte=bytes([0, 0, 0, 255, 255, 255])
    )
    png_info = validate_png_bytes(valid_png, "valid_png")
    require(png_info["width"] == 2 and png_info["palette_entries"] == 2, "valid png")

    _expect_value_error(lambda: validate_png_bytes(b"NOTAPNG", "png"), "bad magic")
    _expect_value_error(
        lambda: validate_png_bytes(
            _build_synthetic_png(
                2, 1, 8, 3, bytes([0, 0, 1]),
                plte=bytes([0, 0, 0, 255, 255, 255]), corrupt_crc=True
            ),
            "png",
        ),
        "bad CRC",
    )
    _expect_value_error(
        lambda: validate_png_bytes(
            _build_synthetic_png(
                2, 1, 8, 3, bytes([0, 0, 1]),
                plte=bytes([0, 0, 0, 255, 255, 255]),
                extra_chunks_before_idat=[(b"AbCd", b"")],
            ),
            "png",
        ),
        "unknown critical chunk",
    )
    _expect_value_error(
        lambda: validate_png_bytes(
            _build_synthetic_png(
                2, 1, 8, 3, bytes([0, 0, 1]),
                plte=bytes([0, 0, 0, 255, 255, 255]),
                split_idat_with=(b"tEXt", b"k\x00v"),
            ),
            "png",
        ),
        "non-contiguous IDAT",
    )
    _expect_value_error(
        lambda: validate_png_bytes(
            _build_synthetic_png(
                2, 1, 8, 3, bytes([0, 0, 1]),
                plte=bytes([0, 0, 0, 255, 255, 255]),
                append_zlib_unused=b"extra",
            ),
            "png",
        ),
        "zlib unused_data",
    )
    _expect_value_error(
        lambda: validate_png_bytes(
            _build_synthetic_png(
                2, 1, 8, 3, bytes([9, 0, 1]),
                plte=bytes([0, 0, 0, 255, 255, 255]),
            ),
            "png",
        ),
        "bad filter byte",
    )
    _expect_value_error(
        lambda: validate_png_bytes(
            _build_synthetic_png(
                2, 1, 8, 3, bytes([0, 0, 1]),
                plte=bytes([0, 0, 0, 255, 255, 255]),
                iend_payload=b"x",
            ),
            "png",
        ),
        "non-empty IEND",
    )
    _expect_value_error(
        lambda: validate_png_bytes(
            _build_synthetic_png(
                2, 1, 8, 3, bytes([0, 0, 1]),
                plte=bytes([0, 0, 0, 255, 255, 255]),
                trailing_bytes=b"x",
            ),
            "png",
        ),
        "trailing bytes after IEND",
    )
    _expect_value_error(
        lambda: validate_png_bytes(
            _build_synthetic_png(
                2, 1, 8, 3, bytes([0, 0, 5]),
                plte=bytes([0, 0, 0, 255, 255, 255]),
            ),
            "png",
        ),
        "out-of-bounds palette index",
    )

    # 6. Raw-component POSIX path resolution & non-blocking FIFO rejection
    with tempfile.TemporaryDirectory(prefix="vc_selftest_") as tmp:
        reg_file = os.path.join(tmp, "plain.txt")
        with open(reg_file, "wb") as f:
            f.write(b"00\n")
        sub_dir = os.path.join(tmp, "sub")
        os.mkdir(sub_dir)
        sym_dir = os.path.join(tmp, "sym")
        os.symlink(sub_dir, sym_dir)
        fifo_path = os.path.join(tmp, "pipe.fifo")
        os.mkfifo(fifo_path)

        _expect_value_error(lambda: resolve_safe_path(reg_file + "/"), "file/")
        _expect_value_error(lambda: resolve_safe_path(reg_file + "/."), "file/.")
        _expect_value_error(lambda: resolve_safe_path(reg_file + "/../sub"), "file/../sub")
        _expect_value_error(lambda: resolve_safe_path(sym_dir + "/../sub"), "sym/../sub")
        _expect_value_error(lambda: read_file_bytes_strict(fifo_path), "FIFO read")

        # 7. .git validation negative tests
        bad_git = os.path.join(tmp, "bad_git")
        os.makedirs(os.path.join(bad_git, "objects", "info"))
        os.makedirs(os.path.join(bad_git, "objects", "pack"))
        os.makedirs(os.path.join(bad_git, "refs", "heads"))
        with open(os.path.join(bad_git, "HEAD"), "wb") as f:
            f.write(b"ref: refs/heads/main\n")
        with open(os.path.join(bad_git, "config"), "wb") as f:
            f.write(b"[core]\n\tbare = false\n")
        with open(os.path.join(bad_git, "refs", "heads", "main"), "wb") as f:
            f.write(b"0" * 40 + b"\n")
        validate_git_dir(resolve_safe_path(bad_git, expect_dir=True))

        # Invalid loose ref name ending with '.'
        inv_ref = os.path.join(bad_git, "refs", "heads", "invalid.")
        with open(inv_ref, "wb") as f:
            f.write(b"0" * 40 + b"\n")
        _expect_value_error(
            lambda: validate_git_dir(resolve_safe_path(bad_git, expect_dir=True)),
            ".git/refs/heads/invalid.",
        )
        os.unlink(inv_ref)

        # Unrelated file in .git/objects/pack
        bad_pack = os.path.join(bad_git, "objects", "pack", "unrelated.txt")
        with open(bad_pack, "wb") as f:
            f.write(b"x\n")
        _expect_value_error(
            lambda: validate_git_dir(resolve_safe_path(bad_git, expect_dir=True)),
            ".git/objects/pack/unrelated.txt",
        )
        os.unlink(bad_pack)

        # Unrelated file in .git/objects/info
        bad_info = os.path.join(bad_git, "objects", "info", "unrelated.txt")
        with open(bad_info, "wb") as f:
            f.write(b"x\n")
        _expect_value_error(
            lambda: validate_git_dir(resolve_safe_path(bad_git, expect_dir=True)),
            ".git/objects/info/unrelated.txt",
        )
        os.unlink(bad_info)

    # 8. Positive end-to-end verification of this repository
    resolved_root = (
        resolve_safe_path(str(repo_root), expect_dir=True)
        if repo_root is not None
        else _default_repo_root()
    )
    cache: dict[Path, bytes] = {}
    witness_path = os.path.join(str(resolved_root), PUBLISHED_WITNESS_REL)
    pub_res = verify_witness_file(
        PUBLISHED_T, PUBLISHED_B, PUBLISHED_R, witness_path, bytes_cache=cache
    )
    require(pub_res["passed"] is True, "published witness failed BFS verification")
    require(pub_res["code_size"] == PUBLISHED_M, "published witness M mismatch")
    require(
        pub_res["dist_histogram"] == PUBLISHED_DIST_HISTOGRAM,
        "published witness distance histogram mismatch",
    )
    verify_release_integrity(resolved_root, bytes_cache=cache)
    print("[Selftest] All positive and negative checks PASSED")
    return 0


# ---------------------------------------------------------------------------
# CLI Entrypoint
# ---------------------------------------------------------------------------


def _default_repo_root() -> Path:
    """Resolve repository root safely from __file__ without symlink traversal."""
    script_path = resolve_safe_path(__file__, expect_dir=False)
    verif_dir = resolve_safe_path(str(script_path.parent), expect_dir=True)
    return resolve_safe_path(str(verif_dir.parent), expect_dir=True)


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint preserving raw str arguments before any Path construction."""
    args = sys.argv[1:] if argv is None else argv
    require(type(args) is list, "argv must be a list of str")
    for item in args:
        require(type(item) is str, "every CLI argument must be an exact str")

    try:
        repo_root_override: str | None = None
        selftest = False
        positional: list[str] = []

        i = 0
        while i < len(args):
            arg = args[i]
            if arg == "--selftest":
                selftest = True
                i += 1
            elif arg == "--repo-root":
                require(i + 1 < len(args), "--repo-root requires a path argument")
                repo_root_override = args[i + 1]
                i += 2
            elif arg.startswith("--"):
                raise ValueError(f"unknown option {arg!r}")
            else:
                positional.append(arg)
                i += 1

        resolved_repo_root = (
            resolve_safe_path(repo_root_override, expect_dir=True)
            if repo_root_override is not None
            else _default_repo_root()
        )

        if selftest:
            require(
                len(positional) == 0,
                "--selftest does not accept positional arguments",
            )
            return run_selftest(resolved_repo_root)

        if len(positional) == 0:
            t, b, R = PUBLISHED_T, PUBLISHED_B, PUBLISHED_R
            raw_witness = os.path.join(str(resolved_repo_root), PUBLISHED_WITNESS_REL)
        elif len(positional) == 4:
            t = _parse_cli_nonneg_int(positional[0], "t", MAX_T)
            b = _parse_cli_nonneg_int(positional[1], "b", MAX_B)
            n = t + b
            require(1 <= n <= MAX_DIMENSION, f"dimension t+b must be in 1..{MAX_DIMENSION}")
            R = _parse_cli_nonneg_int(positional[2], "R", n)
            raw_witness = positional[3]
        else:
            print(
                f"Usage: {sys.argv[0]} [<t> <b> <R> <witness_file>] [--repo-root <dir>] [--selftest]",
                file=sys.stderr,
            )
            return 2

        # Single-read bytes_cache shared across semantic verification and release integrity.
        bytes_cache: dict[Path, bytes] = {}

        # Step 1: Mathematical / semantic verification FIRST.
        result = verify_witness_file(t, b, R, raw_witness, bytes_cache=bytes_cache)
        _print_bfs_report(result)
        if not result["passed"]:
            return 1

        published_witness_path = resolve_safe_path(
            os.path.join(str(resolved_repo_root), PUBLISHED_WITNESS_REL),
            expect_dir=False,
        )
        if (
            result["resolved_path"] == published_witness_path
            and (t, b, R) == (PUBLISHED_T, PUBLISHED_B, PUBLISHED_R)
        ):
            require(
                result["code_size"] == PUBLISHED_M,
                "published witness cardinality mismatch",
            )
            require(
                result["dist_histogram"] == PUBLISHED_DIST_HISTOGRAM,
                "published witness distance distribution mismatch",
            )

        # Step 2: Post-semantic release integrity verification.
        verify_release_integrity(resolved_repo_root, bytes_cache=bytes_cache)
        return 0
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
