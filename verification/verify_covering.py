#!/usr/bin/env python3
"""Independent zero-shared-code exact covering-code verifier in pure Python.

Uses breadth-first multi-source dilation over F_3^t x F_2^b (completely different
algorithm from both the solver and the brute-force C++ verifier).

Usage: python3 verify_covering.py <t> <b> <R> <witness_file>
"""

import sys
from collections import deque


def verify(t: int, b: int, R: int, path: str) -> int:
    n = t + b
    assert t >= 0 and b >= 0 and n > 0 and 0 <= R <= n

    words = []
    seen = set()
    with open(path, "r", encoding="utf-8") as f:
        for lineno, raw in enumerate(f, 1):
            s = raw.strip()
            if not s or s.startswith("#"):
                continue
            if len(s) != n:
                print(f"FAIL: line {lineno} length {len(s)} != {n}")
                return 1
            for i in range(t):
                if s[i] not in "012":
                    print(f"FAIL: line {lineno} ternary coord {i} invalid '{s[i]}'")
                    return 1
            for i in range(t, n):
                if s[i] not in "01":
                    print(f"FAIL: line {lineno} binary coord {i} invalid '{s[i]}'")
                    return 1
            if s in seen:
                print(f"FAIL: duplicate codeword {s} on line {lineno}")
                return 1
            seen.add(s)
            words.append(s)

    if not words:
        print("FAIL: empty code")
        return 1

    rad = [3] * t + [2] * b
    strides = [1] * n
    for i in range(n - 2, -1, -1):
        strides[i] = strides[i + 1] * rad[i + 1]
    N = strides[0] * rad[0]

    dist = bytearray([255]) * N
    q = deque()
    for w in words:
        idx = 0
        for i, ch in enumerate(w):
            idx += (ord(ch) - 48) * strides[i]
        dist[idx] = 0
        q.append(idx)

    # Multi-source BFS over exact Hamming graph of F_3^t x F_2^b
    while q:
        u = q.popleft()
        du = dist[u]
        nd = du + 1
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
    uncovered = sum(1 for d in dist if d > R)
    print(f"[Python BFS Verifier] Space: F_3^{t} x F_2^{b} (|V|={N}), M={len(words)}, R={R}")
    print(f"[Python BFS Verifier] Exact covering radius = {max_d}, uncovered = {uncovered}")
    if uncovered == 0 and max_d <= R:
        print("[Python BFS Verifier] VERDICT: PASS")
        return 0
    for idx, d in enumerate(dist):
        if d > R:
            vec = []
            rem = idx
            for i in range(n):
                vec.append(str(rem // strides[i]))
                rem %= strides[i]
            print(f"[Python BFS Verifier] First uncovered: {''.join(vec)} (dist={d})")
            break
    print("[Python BFS Verifier] VERDICT: FAIL")
    return 1


if __name__ == "__main__":
    if len(sys.argv) != 5:
        print(f"Usage: {sys.argv[0]} <t> <b> <R> <witness_file>")
        sys.exit(2)
    sys.exit(verify(int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]))
