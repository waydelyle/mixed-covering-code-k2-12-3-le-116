# Mixed Covering Code Witness: $K(2, 12, 3) \le 116$

An explicit, exhaustively verified mixed ternary/binary covering code of size **$M = 116$** and covering radius **$R = 3$** in $\mathbb{F}_3^2 \times \mathbb{F}_2^{12}$, establishing:

$$K(2, 12, 3) \le 116$$

This improves the best published/indexed upper bound located through December 2026, namely $K(2, 12, 3) \le 117$ in Gerzson Keri's mixed covering code table (`mixed_tables.pdf`, page 1, entry `t=2, b=12, R=3: a 56-117 v`, attributed on page 5 to H. O. Hamalainen, 1987-2009; also indexed as `upper: 117` in `Frostbyrne/covering-records` as of December 7, 2026). Priority is stated provisionally based on exhaustive searches of published tables, academic preprints, and public repositories through December 2026; negative searches cannot rule out unindexed or unpublished constructions.

## Headline Verified Metrics

| Metric | Value |
| :--- | :--- |
| Ambient space | $\mathbb{F}_3^2 \times \mathbb{F}_2^{12}$, cardinality $|V| = 3^2 \cdot 2^{12} = 36,864$ |
| Hamming ball volume ($R = 3$) | $V(2, 12, 3) = 1 + 16 + 118 + 532 = 667$ |
| Sphere-covering lower bound | $\lceil 36,864 / 667 \rceil = 56$ |
| Prior published/indexed upper bound | $117$ (Keri `mixed_tables.pdf`, p. 1, key `v`) |
| New verified upper bound | **$116$** (covering density $\mu = 116 \cdot 667 / 36,864 = 2.09885$, down from $2.11694$) |
| Witness file | `witnesses/witness_K_2_12_3_M116.txt` (1,800 bytes, 116 distinct 14-symbol words) |
| Witness SHA-256 | `fe85c4cea05f5d56e10543c5e44d3a981422a53b6263cc02d15fc1efe529d0ed` |
| Exact min-distance histogram | `d0=116, d1=1829, d2=11714, d3=23205, d>=4=0` |
| Uncovered ambient vectors | `0 / 36,864` |
| Non-redundant codewords | `116 / 116` (each codeword uniquely covers between `12` and `222` vectors; sum `12,297`) |

![Mixed Covering Code Diagnostics](figures/covering_code_diagnostics.png)

## Repository Contents

- [`witnesses/witness_K_2_12_3_M116.txt`](witnesses/witness_K_2_12_3_M116.txt): Explicit 116-word mixed covering code (first 2 symbols in `{0,1,2}`, last 12 symbols in `{0,1}`).
- [`verification/verify_covering.cpp`](verification/verify_covering.cpp): Standalone C++20 brute-force mixed-radix odometer verifier enumerating all $36,864$ vectors.
- [`verification/verify_covering.py`](verification/verify_covering.py): Independent zero-shared-code pure-Python multi-source Hamming-graph BFS verifier.
- [`paper/TECHNICAL_NOTE.md`](paper/TECHNICAL_NOTE.md): Full technical note covering prior-art attribution, non-triviality recursive-inequality verification, two-stage search methodology, structural properties, hostile controls, and mutation-sensitivity qualification.
- [`data/dead_end_ledger.csv`](data/dead_end_ledger.csv): 175-row experimental ledger (172 open-target trials across 105 distinct open parameter triples plus 3 positive calibration benchmarks) reconciled against Keri's mixed tables and December 2026 `leapsinbounds.org` pure $q$-ary tables.
- [`figures/covering_code_diagnostics.png`](figures/covering_code_diagnostics.png): Four-panel diagnostic summary of convergence, multi-family search landscape, covering multiplicity, and distance/prefix structure.
- [`SHA256SUMS`](SHA256SUMS): Cryptographic integrity manifest for all repository files.

## Independent Verification

Verify integrity and run both zero-shared-code exhaustive verifiers from the repository root:

```bash
# 1. Verify file integrity
shasum -a 256 -c SHA256SUMS

# 2. Compile and run the standalone C++20 brute-force odometer verifier
clang++ -std=c++20 -O3 -Wall -Wextra verification/verify_covering.cpp -o verify_covering
./verify_covering 2 12 3 witnesses/witness_K_2_12_3_M116.txt
rm -f verify_covering

# 3. Run the independent pure-Python multi-source BFS verifier
python3 verification/verify_covering.py 2 12 3 witnesses/witness_K_2_12_3_M116.txt
```

Expected C++20 output:

```text
Space: F_3^2 x F_2^12 (|V| = 36864)
Code size M = 116 (all distinct, valid symbols)
Vectors exhaustively checked: 36864 / 36864
Exact covering radius: 3 (target R = 3)
Distance distribution: d0=116 d1=1829 d2=11714 d3=23205
Uncovered vectors (dist > 3): 0
VERDICT: VALID COVERING CODE (PASS)
```

Expected Python BFS output:

```text
[Python BFS Verifier] Space: F_3^2 x F_2^12 (|V|=36864), M=116, R=3
[Python BFS Verifier] Exact covering radius = 3, uncovered = 0
[Python BFS Verifier] VERDICT: PASS
```

## Method Attribution & Non-Triviality

The witness was located by adapting established covering-code search methods: the classical mixed matrix/coset method (Blokhuis and Lam, 1984; Ostergard, 1991, 1994; Bertolo, Ostergard, and Weakley, 2004), the exact $O(n \cdot R \cdot |V|)$ coordinate-wise Yates coverage-transform DP for ruin-and-recreate large neighborhood search (LNS) and coset-to-word-level symmetry-breaking search published by Mark Marosi (`arXiv:2608.19872v3`, Aug/Sep 2026, Prop. 4 & Secs. 4.3, 5.1-5.2) and implemented in `Mapika/coldcore` (Oct 2026), and PAWS dynamic clause/hole weighting (Thornton et al., 2004). Specifically, warm-starting PAWS-weighted exact-DP LNS from an incomplete 42-hole (112-word) binary-subspace coset seed plus 4 greedy DP words reached full coverage at $M = 116$.

As documented in [`paper/TECHNICAL_NOTE.md`](paper/TECHNICAL_NOTE.md), $K(2, 12, 3) \le 116$ does not follow from 2026 $K_2$, $K_3$, or $K(t, b, R)$ bounds via monotonicity, projections, direct sum ($\ge 128$), 2-ADS ($\ge 128$), 3-ADS ($\ge 120$ optimistic / $\ge 140$ true), BDS ($> 125$), or 1-, 2-, and 3-block piecewise-constant codes ($\ge 118$).

## License

MIT License. See [`LICENSE`](LICENSE).
