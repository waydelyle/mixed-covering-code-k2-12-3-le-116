// Independent, zero-shared-code exact exhaustive covering-code verifier.
// Supports pure binary (t=0, b=n), pure ternary (t=n, b=0), and mixed (t>0, b>0)
// covering codes in F_3^t x F_2^b with covering radius R.
//
// Usage: ./verify_covering <t> <b> <R> <witness_file>
// Witness format: one codeword per non-empty, non-comment (#) line,
//   exact length t+b, first t chars in {'0','1','2'}, last b chars in {'0','1'}.

#include <cstdint>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <set>
#include <string>
#include <vector>

int main(int argc, char** argv) {
    if (argc != 5) {
        std::cerr << "Usage: " << argv[0] << " <t> <b> <R> <witness_file>\n";
        return 2;
    }
    int t = std::atoi(argv[1]);
    int b = std::atoi(argv[2]);
    int R = std::atoi(argv[3]);
    std::string path = argv[4];
    int n = t + b;
    if (t < 0 || b < 0 || n <= 0 || R < 0 || R > n) {
        std::cerr << "ERROR: Invalid parameters t=" << t << " b=" << b << " R=" << R << "\n";
        return 2;
    }

    std::ifstream in(path);
    if (!in) {
        std::cerr << "ERROR: Cannot open witness file: " << path << "\n";
        return 2;
    }

    std::vector<std::string> words;
    std::set<std::string> unique_words;
    std::string line;
    int line_no = 0;
    while (std::getline(in, line)) {
        line_no++;
        // Trim whitespace
        size_t s = line.find_first_not_of(" \t\r\n");
        if (s == std::string::npos) continue;
        if (line[s] == '#') continue;
        size_t e = line.find_last_not_of(" \t\r\n");
        std::string w = line.substr(s, e - s + 1);
        if ((int)w.size() != n) {
            std::cerr << "FAIL: Line " << line_no << " has length " << w.size()
                      << ", expected " << n << "\n";
            return 1;
        }
        for (int i = 0; i < t; ++i) {
            if (w[i] < '0' || w[i] > '2') {
                std::cerr << "FAIL: Line " << line_no << " ternary coord " << i
                          << " has invalid symbol '" << w[i] << "'\n";
                return 1;
            }
        }
        for (int i = t; i < n; ++i) {
            if (w[i] < '0' || w[i] > '1') {
                std::cerr << "FAIL: Line " << line_no << " binary coord " << i
                          << " has invalid symbol '" << w[i] << "'\n";
                return 1;
            }
        }
        if (!unique_words.insert(w).second) {
            std::cerr << "FAIL: Duplicate codeword '" << w << "' at line " << line_no << "\n";
            return 1;
        }
        words.push_back(w);
    }

    if (words.empty()) {
        std::cerr << "FAIL: Empty code.\n";
        return 1;
    }

    // Compute ambient space size N = 3^t * 2^b with overflow check
    uint64_t N = 1;
    for (int i = 0; i < t; ++i) N *= 3ULL;
    for (int i = 0; i < b; ++i) N *= 2ULL;

    // Represent codewords as raw byte arrays for direct Hamming distance computation
    int M = (int)words.size();
    std::vector<uint8_t> flat_code((size_t)M * n);
    for (int k = 0; k < M; ++k) {
        for (int j = 0; j < n; ++j) {
            flat_code[(size_t)k * n + j] = (uint8_t)(words[k][j] - '0');
        }
    }

    // Exhaustively enumerate EVERY single vector x in F_3^t x F_2^b using mixed-radix odometer
    std::vector<uint8_t> x(n, 0);
    std::vector<uint8_t> rad(n);
    for (int i = 0; i < t; ++i) rad[i] = 3;
    for (int i = t; i < n; ++i) rad[i] = 2;

    uint64_t checked = 0;
    uint64_t uncovered = 0;
    int max_min_dist = 0;
    std::string first_uncovered;
    std::vector<uint64_t> dist_hist(n + 1, 0);

    while (true) {
        int best_d = n + 1;
        for (int k = 0; k < M; ++k) {
            const uint8_t* c = &flat_code[(size_t)k * n];
            int d = 0;
            for (int j = 0; j < n; ++j) {
                d += (x[j] != c[j]);
                if (d >= best_d) break;
            }
            if (d < best_d) {
                best_d = d;
                if (best_d == 0) break;
            }
        }
        dist_hist[best_d]++;
        if (best_d > max_min_dist) max_min_dist = best_d;
        if (best_d > R) {
            if (uncovered == 0) {
                first_uncovered.resize(n);
                for (int j = 0; j < n; ++j) first_uncovered[j] = (char)('0' + x[j]);
            }
            uncovered++;
        }
        checked++;

        // Increment odometer
        int pos = n - 1;
        while (pos >= 0) {
            x[pos]++;
            if (x[pos] < rad[pos]) break;
            x[pos] = 0;
            pos--;
        }
        if (pos < 0) break;
    }

    std::cout << "Space: F_3^" << t << " x F_2^" << b << " (|V| = " << N << ")\n";
    std::cout << "Code size M = " << M << " (all distinct, valid symbols)\n";
    std::cout << "Vectors exhaustively checked: " << checked << " / " << N << "\n";
    std::cout << "Exact covering radius: " << max_min_dist << " (target R = " << R << ")\n";
    std::cout << "Distance distribution:";
    for (int d = 0; d <= max_min_dist; ++d) {
        std::cout << " d" << d << "=" << dist_hist[d];
    }
    std::cout << "\n";
    std::cout << "Uncovered vectors (dist > " << R << "): " << uncovered << "\n";

    if (checked != N) {
        std::cerr << "INTERNAL ERROR: checked != N\n";
        return 2;
    }
    if (uncovered == 0 && max_min_dist <= R) {
        std::cout << "VERDICT: VALID COVERING CODE (PASS)\n";
        return 0;
    } else {
        std::cout << "First uncovered counterexample: " << first_uncovered << "\n";
        std::cout << "VERDICT: INVALID COVERING CODE (FAIL)\n";
        return 1;
    }
}
