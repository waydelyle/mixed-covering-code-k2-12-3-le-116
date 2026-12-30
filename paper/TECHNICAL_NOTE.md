# Technical Note: An Explicit Mixed Covering Code Showing $K(2, 12, 3) \le 116$

**Author:** Wayde Lyle (Independent, Isle of Man)  
**Date:** 2026-12-30  
**Witness SHA-256:** `fe85c4cea05f5d56e10543c5e44d3a981422a53b6263cc02d15fc1efe529d0ed`

---

## 1. Executive Summary

We construct and exhaustively verify an explicit mixed ternary/binary covering code $C \subset \mathbb{F}_3^2 \times \mathbb{F}_2^{12}$ of cardinality $M = 116$ and covering radius $R = 3$, proving:

$$K(2, 12, 3) \le 116$$

This improves the best published/indexed upper bound located through December 2026, namely $K(2, 12, 3) \le 117$ in Gerzson Keri's live mixed covering code table (`https://old.sztaki.hu/~keri/codes/mixed_tables.pdf`, page 1, entry `t=2, b=12, R=3: a 56-117 v`, attributed on page 5 to H. O. Hamalainen, 1987-2009) and mirrored as `upper: 117` in `Frostbyrne/covering-records` (December 7, 2026). Priority is stated provisionally: while live sweeps across covering-code tables, academic archives, and public code repositories through December 2026 located no prior bound $\le 116$, negative searches cannot certify priority against unindexed or unpublished work, and Keri's page 5 key groups Hamalainen's 1987-2009 entries without assigning an individual year to $(2,12,3)$.

- **Ambient space:** $\mathbb{F}_3^2 \times \mathbb{F}_2^{12}$ under standard Hamming distance, cardinality $|V| = 3^2 \cdot 2^{12} = 36,864$.
- **Radius-3 Hamming ball volume:** Coefficients of $(1 + 2z)^2(1 + z)^{12}$ through degree 3 are $1, 16, 118, 532$, giving $V(2, 12, 3) = 667$ and sphere-covering lower bound $\lceil 36,864 / 667 \rceil = 56$ (matching Keri's `56 a`).
- **New upper bound:** $M = 116$ distinct codewords, reducing covering density from $\mu = 117 \cdot 667 / 36,864 = 2.11694$ to $\mu = 116 \cdot 667 / 36,864 = 2.09885$.
- **Explicit witness:** `witnesses/witness_K_2_12_3_M116.txt` (1,800 bytes; 1 comment header line + 116 LF-terminated 14-character codewords).
- **Independent exhaustive verification:** Confirmed over all `36,864 / 36,864` ambient vectors by two zero-shared-code verifiers (`verification/verify_covering.cpp`, a brute-force mixed-radix odometer printing the exact distance histogram `d0=116, d1=1829, d2=11714, d3=23205, d>=4=0`, and `verification/verify_covering.py`, a pure-Python multi-source Hamming-graph BFS confirming exact covering radius `3` and `0` uncovered vectors). A separate structural audit independently verified exact covering multiplicities, inclusion minimality (`116 / 116` strictly non-redundant codewords), quotient-coset occupancy, empty-prefix mismatch structure, and single-symbol mutation sensitivity.

---

## 2. Reference Tables, Literature Context, and December 2026 Audit

Before and after constructing the witness, we audited live reference tables, preprints, and repositories through December 2026:

1. **Gerzson Keri Official Covering Code Tables** (`https://old.sztaki.hu/~keri/codes/`):
   - Binary (`2_tables.pdf`), ternary (`3_tables.pdf`), and mixed ternary/binary (`mixed_tables.pdf`, page 1: `t=2, b=12, R=3: a 56-117 v`, key `v` on page 5: H. O. Hamalainen, 1987-2009).
   - Confirmed `K(2, 12, 3)` is defined as the minimum cardinality of a covering code of radius $R$ in $\mathbb{F}_3^t \times \mathbb{F}_2^b$ under standard Hamming distance.
2. **Leaps in Bounds (`https://leapsinbounds.org` and `daniel-munro/leaps-in-bounds`)**:
   - Important scope clarification: `leapsinbounds.org` tracks **0** mixed $K(t, b, R)$ covering-code entries; its schema tracks pure $q$-ary covering codes $K_q(n, R)$ for $q \in \{2, 3, 4, 5\}$ only.
   - Pure $q$-ary baselines in `data/dead_end_ledger.csv` were reconciled against live December 2026 `leapsinbounds.org` records, incorporating December 2026 updates including Quantavane's December 12 binary bounds (e.g., $K_2(15,3) \le 104$, $K_2(16,3) \le 180$, $K_2(17,4) \le 104$, $K_2(18,4) \le 160$, $K_2(20,6) \le 54$, $K_2(22,7) \le 48$), December 24-29 `leaps-in-bounds` PRs (including $K_2(18,2) \le 2912$, $K_2(22,5) \le 416$, and $K_4$/$K_5$ updates), and updated pure binary and ternary lower bounds.
3. **2025-2026 Covering-Code Literature & Public Repositories**:
   - **Mixed upper-bound tracking:** `Frostbyrne/covering-records` (December 7, 2026, `cells.json` entry for `K32(2,12,3)`) still records `upper: 117` (`upper_ref: "v"`) and reports zero improvements to Keri's mixed tables.
   - **Covering-code lower-bound literature:** Recent lower-bound advances include Shao, Xu, Rao, Shi, and Zhu (`Zenodo 25434359`, December 20, 2026, mixed covering-code lower bounds for $t + b \le 13$), `Noah-Parsons/covering-codes` (2026, mixed radius-1 lower bounds such as $K(2,5,1) \ge 34$, $K(2,6,1) \ge 59$, $K(1,7,1) \ge 45$, $K(1,8,1) \ge 77$), `RO-BURa/mixed-covering-code-K251` (December 27, 2026, exact $K(2,5,1) = 36$), and Gijswijt and Polak (`arXiv:2504.01932`, 2025, semidefinite-programming lower bounds for pure $q$-ary covering codes).
   - **Covering-code algorithmic literature:** Mark Marosi (`arXiv:2608.19872v3`, August/September 2026) and `Mapika/coldcore` (October 2026) published exact coordinate-wise Yates coverage-transform DP for ruin-and-recreate LNS and coset-to-word-level symmetry-breaking search (achieving new pure $q$-ary bounds for $5 \le q \le 15$). Classical mixed constructions and upper-bound tables appear in Cohen, Honkala, Litsyn, and Lobstein (1997), Ostergard and Hamalainen (1997), Brouwer, Hamalainen, Ostergard, and Sloane (1998), Bertolo, Ostergard, and Weakley (2004), and Rivas Soriano (2004-2011).

---

## 3. Non-Triviality: Recursive-Inequality and Algebraic-Closure Verification

To verify that $K(2, 12, 3) \le 116$ cannot be deduced trivially from any 2010-2026 binary, ternary, or mixed covering-code bound (including December 2026 binary improvements such as $K_2(15,3) \le 104$ and $K_2(16,3) \le 180$), we checked all standard recursive, projection, amalgamation, and structured-code constructions against the combined December 2026 tables:

| Construction / Inequality Family | Application to $(t=2, b=12, R=3)$ | Best Bound from 2026 Tables | Reaches $\le 116$? |
| :--- | :--- | :--- | :--- |
| Monotonicity / binary expansion | $K(2,12,3) \le 2 \cdot K(2,11,3)$ | $2 \cdot 64 = 128$ | No ($\ge 128$) |
| Ternary expansion | $K(2,12,3) \le 3 \cdot K(1,12,3)$ | $3 \cdot 50 = 150$ | No ($\ge 150$) |
| Ternary split $\{0,1\} \cup \{2\}$ | $K(2,12,3) \le K(1,13,3) + K(1,12,3)$ | $84 + 50 = 134$ | No ($\ge 134$) |
| Ternary-to-binary projection $\mathbb{F}_3 \to \mathbb{F}_2$ | $K(2,12,3) \le K(3,11,3)$ | $140$ | No ($\ge 140$) |
| Binary-pair-to-ternary projection $\mathbb{F}_2^2 \to \mathbb{F}_3$ | $K(2,12,3) \le K(1,14,3) \le \min(2 K(1,13,3), K_2(16,3))$ | $\min(168, 180) = 168$ | No ($\ge 168$) |
| 3-cube projection from $K_2(15,3) \le 104$ | 1-Lipschitz injection $Q_3 \to \mathbb{F}_3^2 \setminus \{(2,2)\}$ | Impossible (max image size of any 1-Lipschitz map $Q_3 \to \mathbb{F}_3^2$ is $6$) | No (disproved) |
| Coordinate padding ($R-1$) | $K(2,12,3) \le \min(K(2,11,2), K(1,12,2))$ | $\min(256, 179) = 179$ | No ($\ge 179$) |
| Binary repetition ADS (assuming normality) | $K(2,12,3) \le L_{\mathrm{bin}}(2,10,2)$ | $144$ | No ($\ge 144$) |
| Direct sum (all splits) | $\min K(t_1,b_1,R_1) \cdot K(t_2,b_2,R_2)$ | $128 = K_2(1,0) \cdot K(2,11,3)$ | No ($\ge 128$) |
| Binary 2-ADS (optimistic, ignoring normality) | $\min \lfloor K(t_1,b_1,R_1) K(t_2,b_2,R_2) / 2 \rfloor$ | $128 = \lfloor K_2(7,1) K(2,6,2) / 2 \rfloor$ | No ($\ge 128$) |
| Ternary 3-ADS (optimistic vs true) | $\min \lfloor K(t_1,b_1,R_1) K(t_2,b_2,R_2) / 3 \rfloor$ | $120$ optimistic ($\lfloor 60 \cdot 6 / 3 \rfloor$); $\ge 140$ true ($K(2,2,1)=6$ is abnormal with $L=7$) | No ($\ge 120$ / $\ge 140$) |
| Multi-step fixed-point closure | 12-iteration closure of all rules above (omitting $(2,12,3)$) | $120$ | No ($\ge 120$) |
| Blockwise direct sum (BDS) | Envelope over $(t_1,b_1)+(t_2,b_2)=(2,12)$, $R_1+R_2=2$, $s \in [2,64]$ | $0$ constructible candidates $\le 125$ | No ($> 125$) |
| 1-, 2-, and 3-block piecewise-constant (PC) codes | Certified LP dual lower bounds over binary weight-tuple orbits (ungrouped ternary prefixes) | $(12,) \ge 794.00$; 2-block $\ge 147.60$; $(4,4,4) \ge 117.35$ (integer $\ge 118$); $(3,4,5) \ge 118.80$; $(2,4,6) \ge 123.43$; others $\ge 131.80$ | No ($\ge 118$) |
| Pure coset / matrix divisibility | $M = m \cdot 3^{k_3} \cdot 2^{k_2}$ | $116 = 4 \cdot 29$ (not divisible by 3 or 8; dim-3 binary cosets stall at $m=14, M=112$ with 42 holes; $m=15$ gives $120$) | No (non-coset) |

Thus $K(2, 12, 3) \le 116$ is strictly non-trivial with respect to all known recursive, projection, direct-sum, ADS, BDS, and 1/2/3-block piecewise-constant constructions.

---

## 4. Search Methodology and Proper Attribution

The search pipeline combines established covering-code techniques:

1. **Classical Mixed Matrix / Coset Method:** Searching unions of affine cosets $C = \bigcup_{i=1}^m ((s_i, 0) + \ker(H_3) \times \ker(H_2)) \subset \mathbb{F}_3^t \times \mathbb{F}_2^b$ in the quotient space $Q = \mathbb{F}_3^{t-k_3} \times \mathbb{F}_2^{b-k_2}$ follows the matrix/coset framework of Blokhuis and Lam (1984), Ostergard (1991, 1994), and Bertolo, Ostergard, and Weakley (2004).
2. **Exact $O(n \cdot R \cdot |V|)$ Coordinate-Wise Yates Coverage-Transform DP and Coset-to-Word Symmetry Breaking:** Using an exact coordinate-wise Yates coverage-transform dynamic program to score every candidate word relocation in $O(n \cdot R \cdot |V|)$ time for ruin-and-recreate large neighborhood search (LNS), and seeding unconstrained word-level symmetry-breaking search from a coset backbone, follows **Mark Marosi (`arXiv:2608.19872v3`, Aug/Sep 2026, Proposition 4 and Sections 4.3, 5.1-5.2)** and **`Mapika/coldcore` (October 2026)**.
3. **Dynamic Hole Weighting:** Breakout reweighting of persistent uncovered vectors follows PAWS (Thornton et al., 2004).

### Specific Application to $K(2, 12, 3)$ at $M = 116$

Our narrow methodological observation on $\mathbb{F}_3^2 \times \mathbb{F}_2^{12}$ is that warm-starting PAWS-weighted exact-DP LNS from an **incomplete** 42-hole binary-subspace coset seed avoided the high-defect local minimum encountered by cold-started full-space search:

- **Unconstrained cold start:** Starting exact-DP LNS directly from a random $M = 116$ code stalled at `642` uncovered vectors after 25.1 s (16 threads, Apple Silicon).
- **Stage 1 (12.0 s, coset seed):** Mixed quotient-syndrome coset search with $k_3 = 0, k_2 = 3$ ($|C_0| = 8$, $m = 14$, $M = 112$) in the quotient space of size $|Q| = 3^2 \cdot 2^9 = 4,608$ produced a 112-word binary-subspace coset backbone leaving `42` uncovered quotient cosets (`336` uncovered ambient vectors). For the reported dimension-3 binary subspace $C_0 = \mathrm{span}\{000110010100, 100101000100, 111110100000\} \subset \mathbb{F}_2^{12}$, the numbers of binary cosets at distance $\le 3, 2, 1$ from $C_0$ are `206`, `71`, and `13`, yielding an exact projected radius-3 quotient ball size of:
  $$|B_H| = 206 + 4 \cdot 71 + 4 \cdot 13 = 542$$
- **Stage 2a (30.0 s, warm-started symmetry-breaking DP LNS):** Initializing the $M = 116$ full-space solver with the 112-word Stage 1 seed plus 4 greedy exact-DP codewords dropped the uncovered count immediately from `336` to `272`, and unconstrained PAWS-weighted exact-DP LNS descended to `42` uncovered vectors.
- **Stage 2b (4.30 s, final polish):** Continuing exact-DP LNS descended `42 -> 31 -> 26 -> 15 -> 7 -> 0` in 4.30 s (46.3 s cumulative wall-clock time), producing `witnesses/witness_K_2_12_3_M116.txt`.

---

## 5. Exhaustive Verification, Calibration Controls, and Mutation Sensitivity

### 5.1 Positive and Negative Calibration Controls

Both zero-shared-code verifiers (`verification/verify_covering.cpp` and `verification/verify_covering.py`) were validated against published exact benchmarks and hostile corruptions:

| Control | Parameters | Expected | C++20 Odometer | Python BFS | Result |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Positive 1 | $K_3(5,2) = 8$ ($|V|=243$) | PASS (`R=2, uncov=0`) | `243/243`, `d0=8 d1=71 d2=164`, PASS | `R=2, uncov=0`, PASS | PASS |
| Positive 2 | $K_3(6,2) \le 17$ ($|V|=729$) | PASS (`R=2, uncov=0`) | `729/729`, `d0=17 d1=204 d2=508`, PASS | `R=2, uncov=0`, PASS | PASS |
| Positive 3 | $K(3,4,2) = 13$ ($|V|=432$) | PASS (`R=2, uncov=0`) | `432/432`, `d0=13 d1=120 d2=299`, PASS | `R=2, uncov=0`, PASS | PASS |
| Witness control 1 | Flip binary coord 3 of word 1 (`00001000001110`) | FAIL (exit 1) | `R=4, uncov=54, first=00000001011110`, FAIL | `R=4, uncov=54, first=00000001011110`, FAIL | PASS |
| Witness control 2 | Delete word 1 ($M = 115$) | FAIL (exit 1) | `R=4, uncov=86, first=00000000001010`, FAIL | `R=4, uncov=86, first=00000000001010`, FAIL | PASS |
| Witness control 3 | Change ternary coord 1 of word 1 (`0 -> 2`) | FAIL (exit 1) | `R=4, uncov=52, first=00000001011110`, FAIL | `R=4, uncov=52, first=00000001011110`, FAIL | PASS |
| Witness control 4 | Illegal ternary symbol `'3'` in word 1 | FAIL (exit 1) | Parser rejection (exit 1) | Parser rejection (exit 1) | PASS |
| Additional bit flip | Flip last bit of word 1 | FAIL (exit 1) | `R=4, uncov=48, first=00000001011110`, FAIL | `R=4, uncov=48, first=00000001011110`, FAIL | PASS |

### 5.2 Exact Witness Verification Outputs

- `verification/verify_covering.cpp` exhaustively enumerates all $36,864$ ambient vectors via a mixed-radix odometer and outputs exact distance shells: `d0=116, d1=1829, d2=11714, d3=23205`, `Uncovered vectors (dist > 3): 0`, `VERDICT: VALID COVERING CODE (PASS)`.
- `verification/verify_covering.py` performs an independent multi-source BFS over the exact Hamming graph of $\mathbb{F}_3^2 \times \mathbb{F}_2^{12}$ and outputs `Exact covering radius = 3, uncovered = 0`, `VERDICT: PASS`.

### 5.3 Qualified Single-Symbol Mutation Sensitivity

All 116 codewords are strictly non-redundant (inclusion-minimal): deleting any single codeword breaks radius-3 coverage, exposing between `12` (word 10) and `222` (word 60) uncovered vectors (totaling `12,297` uniquely covered vectors).

Testing all `1,856` legal single-symbol mutations of `witness_K_2_12_3_M116.txt` (`1,392` single-bit binary flips and `464` single-symbol ternary substitutions) shows that `1,850` mutations (`1,390` binary flips and `460` ternary substitutions) strictly break radius-3 coverage, while **`6`** specific single-symbol mutations preserve valid radius-3 coverage (yielding alternate valid 116-word covering codes with different SHA-256 digests and distance histograms):

| Word index (1-based, excluding header) | Original codeword | Valid single-symbol mutation(s) preserving $R = 3$ |
| ---: | :--- | :--- |
| 37 | `02101000111001` | `02101000011001` (binary coord 9) |
| 39 | `02110000111001` | `02110000110001` (binary coord 11) |
| 78 | `12110011011101` | `10110011011101` or `11110011011101` (ternary coord 2) |
| 112 | `22101011010101` | `20101011010101` or `21101011010101` (ternary coord 2) |

Thus standard hostile controls and 99.68% of all legal single-symbol mutations break radius-3 coverage, while SHA-256 verification uniquely identifies the canonical witness file.

---

## 6. Structural Properties of the Verified Witness

An independent structural audit of `witnesses/witness_K_2_12_3_M116.txt` established the following exact invariants:

1. **Exact covering-multiplicity spectrum:** Letting $N_k$ be the number of ambient vectors covered by exactly $k$ codewords within radius 3:
   - $N_0 = 0$, $N_1 = 12,297$, $N_2 = 13,833$, $N_3 = 6,849$, $N_4 = 2,925$, $N_5 = 705$, $N_6 = 181$, $N_7 = 50$, $N_8 = 17$, $N_9 = 5$, $N_{10} = 2$.
   - Exact double-counting check: $\sum_{k=0}^{10} N_k = 36,864$ and $\sum_{k=0}^{10} k N_k = 77,372 = 116 \times 667$.
2. **Coordinate marginals and pairwise distances:**
   - Ternary coordinate marginals: coord 0 has `(0: 43, 1: 38, 2: 35)`; coord 1 has `(0: 36, 1: 32, 2: 48)`.
   - Binary coordinate one-counts range from `57` to `61` across all 12 positions.
   - Across all $\binom{116}{2} = 6,670$ unordered codeword pairs, the minimum pairwise Hamming distance is `1` (1 pair) and the maximum is `13`.
3. **Ternary prefix sparsity and two-mismatch coverage:**
   - Codeword counts across the 9 prefixes in $\mathbb{F}_3^2$ are `00: 10`, `01: 10`, `02: 23`, `10: 26`, `11: 0`, `12: 12`, `20: 0`, `21: 22`, `22: 13` (only 7 of 9 prefixes are occupied).
   - For each empty prefix (`11` and `20`), `4,051` of the `4,096` binary suffixes are covered by a codeword differing in one ternary coordinate (binary distance $\le 2$), while **`45`** vectors per empty prefix are covered **only** through **two** ternary mismatches (binary distance $\le 1$). For example, `11000001110010` and `20000001110010` are each uniquely covered by `02000001110000` (differing in both ternary coordinates and one binary bit).
4. **Quotient-coset occupancy with respect to $C_0$:**
   - Grouping the 116 codewords by ternary prefix and coset of the 8-element binary subspace $C_0 = \mathrm{span}\{000110010100, 100101000100, 111110100000\}$ yields `42` occupied cosets out of `4,608` quotient elements (a post-hoc structural count distinct from the `42` uncovered quotient cosets at the end of Stage 1).
   - The occupancy distribution across those 42 cosets is: size 1 (`18`), size 2 (`1`), size 3 (`8`), size 4 (`10`), size 5 (`2`), size 6 (`0`), size 7 (`2`), size 8 (`1`). Thus `15` cosets have occupancy $\ge 4$ containing `72` codewords (`8` words in one full coset and `64` words in 14 partly occupied cosets of sizes 4 to 7), while `27` cosets have occupancy 1 to 3 containing `44` codewords.

---

## 7. Multi-Family Search Ledger

`data/dead_end_ledger.csv` logs `175` trials (`172` open-target trials across `105` distinct open parameter triples plus `3` positive calibration benchmarks) spanning binary $K_2(n, R)$, ternary $K_3(n, R)$, and mixed $K(t, b, R)$ covering codes:

- `1` improved upper bound: $K(2, 12, 3) \le 116$ (`outcome = IMPROVED_UPPER_BOUND`).
- `2` ties of existing binary upper bounds ($K_2(21,5) \le 256$, $K_2(22,6) \le 128$).
- `12` near-misses with positive residuals between `2` and `20` uncovered vectors (including `uncov = 2` on $K(2,12,3)$ at $M=115$, `uncov = 2` on $K(1,12,2)$ at $M=178$, `uncov = 2` on $K(2,8,2)$ at $M=47$, `uncov = 3` on $K_3(7,2)$ at $M=33$, `uncov = 5` on $K(2,10,2)$ at $M=143$, `uncov = 10` on $K(1,12,3)$ at $M=49$, and `uncov = 18` on $K(8,4,4)$ at $M=62$).
- `156` dead ends, `1` above-UB trial, and `3` calibration passes.
- All `131` mixed rows match Gerzson Keri's live `mixed_tables.pdf`, and all `44` pure binary/ternary rows have been reconciled against December 2026 `leapsinbounds.org` records (updating 27 pure-code lower bounds across 17 parameter triples and updating the $K_2(22,5)$ upper bound from `512` to `416` per the December 27, 2026 update).

---

## 8. References

1. A. Blokhuis and C. W. H. Lam, *More coverings by rook domains*, Journal of Combinatorial Theory, Series A 36 (1984), 240-244.
2. P. R. J. Ostergard, *Upper bounds for q-ary covering codes*, IEEE Transactions on Information Theory 37(3) (1991), 660-664.
3. P. R. J. Ostergard, *Constructing covering codes by tabu search*, Journal of Combinatorial Designs 5(1) (1997), 71-80; and *New upper bounds for the football pool problem for 11 and 12 matches*, J. Combin. Theory Ser. A 67 (1994), 161-168.
4. G. Cohen, I. Honkala, S. Litsyn, and A. Lobstein, *Covering Codes*, North-Holland Mathematical Library, Vol. 54, Elsevier, 1997.
5. P. R. J. Ostergard and H. O. Hamalainen, *A new table of binary/ternary mixed covering codes*, Designs, Codes and Cryptography 11 (1997), 151-178.
6. R. Bertolo, P. R. J. Ostergard, and W. D. Weakley, *An updated table of binary/ternary mixed covering codes*, Journal of Combinatorial Designs 12(3) (2004), 157-176.
7. J. Thornton, D. N. Pham, S. Bain, and V. Ferreira Jr., *Additive versus multiplicative clause weighting for SAT*, Proceedings of AAAI-04 (2004), 191-196.
8. G. Keri, *Tables for Covering Codes* (`https://old.sztaki.hu/~keri/codes/mixed_tables.pdf`, `2_tables.pdf`, `3_tables.pdf`).
9. D. Gijswijt and S. Polak, *Semidefinite programming bounds for covering codes*, `arXiv:2504.01932` (2025).
10. M. Marosi, *New upper bounds for covering codes*, `arXiv:2608.19872v3` (August/September 2026); and `Mapika/coldcore` (October 2026).
11. `Frostbyrne/covering-records` (December 7, 2026), mixed covering-code table mirror and search utilities.
12. Shao, Xu, Rao, Shi, and Zhu, *Mixed Covering Code Lower Bounds*, Zenodo `25434359` (December 20, 2026).
13. `Noah-Parsons/covering-codes` (2026), mixed covering-code lower bounds.
14. `RO-BURa/mixed-covering-code-K251` (December 27, 2026), exact determination of $K(2,5,1) = 36$.
15. `leapsinbounds.org` (`daniel-munro/leaps-in-bounds`), live pure $q$-ary covering-code tables and December 2026 pull requests.
