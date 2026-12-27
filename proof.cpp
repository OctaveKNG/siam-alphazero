// Bounded tactical oracle for the 25-byte positions used by the training engine.
// A proof always quantifies over ALL legal replies, including reserve entries.
using Cell = unsigned char;
struct Board { Cell b[25]; };
constexpr int delta[] = {5, 1, -5, -1};

static inline int step(int s, int d) {
    if ((d == 1 && s % 5 == 4) || (d == 3 && s % 5 == 0)) return -1;
    int t = s + delta[d];
    return t >= 25 || t < 0 ? -1 : t;
}
static inline bool border(int s) {
    return s < 5 || s >= 20 || s % 5 == 0 || s % 5 == 4;
}
static inline int who(int c) { return (c - 2) / 4; }
static inline int facing(int c) { return (c - 2) % 4; }
static int stock(const Board& a, int p) {
    int count = 5;
    for (int c : a.b) count -= c >= 2 && who(c) == p;
    return count;
}

// Returns a winning player, -1 for a non-terminal push, -2 if illegal.
static int push(Board& a, int s, int d, int piece) {
    int net = 1, rocks = 0, owner = who(piece);
    while (s >= 0 && a.b[s]) {
        int c = a.b[s];
        if (c == 1) ++rocks;
        else if (facing(c) == d) { ++net; owner = who(c); }
        else if (facing(c) == (d ^ 2)) --net;
        a.b[s] = piece;
        piece = c;
        s = step(s, d);
    }
    if (net < 1 || net < rocks) return -2;
    if (s >= 0) a.b[s] = piece;
    else if (piece == 1) return owner;
    return -1;
}

// A winning push needs a rock on the rim. Scan towards the possible pushers.
static bool win1(const Board& a, int p) {
    for (int e = 0; e < 25; ++e) {
        if (a.b[e] != 1 || !border(e)) continue;
        for (int d = 0; d < 4; ++d) {
            if (step(e, d) != -1) continue;
            int force = 0, rocks = 1, s = step(e, d ^ 2);
            bool aligned = false;
            while (s != -1) {
                int c = a.b[s];
                if (!c) break;
                if (c == 1) ++rocks;
                else if (facing(c) == d) {
                    if (!aligned && who(c) != p) break;
                    aligned = true;
                    if (++force >= rocks && who(c) == p) return true;
                } else if (facing(c) == (d ^ 2)) --force;
                s = step(s, d ^ 2);
            }
            if (s < 0 && force + 1 >= rocks && stock(a, p) > 0) return true;
        }
    }
    return false;
}

// Stop at the first witness. An unchanged board is never offered as a pass.
template<class Predicate>
static bool any(const Board& a, int p, bool pushesOnly, Predicate accept) {
    int base = 2 + 4 * p;
    bool reserve = stock(a, p) > 0;
    for (int s = 0; s < 25; ++s) {
        int c = a.b[s];
        if (c >= base && c < base + 4) {
            int d = facing(c), t = step(s, d);
            if (t >= 0 && a.b[t]) {
                Board b = a;
                b.b[s] = 0;
                int w = push(b, t, d, c);
                if (w != -2 && accept(b, w)) return true;
            }
        }
        if (reserve && c && border(s)) {
            for (int d = 0; d < 4; ++d) if (step(s, d ^ 2) < 0) {
                Board b = a;
                int w = push(b, s, d, base + d);
                if (w != -2 && accept(b, w)) return true;
            }
        }
    }
    if (pushesOnly) return false;
    for (int s = 0; s < 25; ++s) {
        int c = a.b[s];
        if (c >= base && c < base + 4) {
            Board b = a;
            b.b[s] = 0;
            if (border(s) && accept(b, -1)) return true;
            for (int d = 0; d < 4; ++d) {
                int t = step(s, d);
                if (t < 0 || a.b[t]) continue;
                for (int o = 0; o < 4; ++o) {
                    b.b[t] = base + o;
                    if (accept(b, -1)) return true;
                }
                b.b[t] = 0;
            }
            for (int o = 0; o < 4; ++o) if (base + o != c) {
                b.b[s] = base + o;
                if (accept(b, -1)) return true;
            }
        } else if (!c && reserve && border(s)) {
            Board b = a;
            for (int o = 0; o < 4; ++o) {
                b.b[s] = base + o;
                if (accept(b, -1)) return true;
            }
        }
    }
    return false;
}

static bool edgeRock(const Board& a) {
    for (int i = 0; i < 25; ++i) if (a.b[i] == 1 && border(i)) return true;
    return false;
}
static bool lost2(const Board& a, int defender) {
    // Without an edge rock there is always a safe non-push (rotation or entry).
    if (!edgeRock(a)) return false;
    return !any(a, defender, false, [&](const Board& b, int w) {
        return w >= 0 ? w == defender : !win1(b, defender ^ 1);
    });
}
static bool win3(const Board& a, int p) {
    return any(a, p, !edgeRock(a), [&](const Board& b, int w) {
        return w >= 0 ? w == p : lost2(b, p ^ 1);
    });
}

#ifdef _WIN32
#define EXPORT extern "C" __declspec(dllexport)
#else
#define EXPORT extern "C"
#endif

// Input positions are AFTER a move by colour 0. Colour 1 must now reply.
// Signed proof lengths include the move just made. Zero means unknown.
EXPORT void siam_proofs_v1(const Board* boards, int n, int depth, signed char* out) {
    for (int i = 0; i < n; ++i) {
        const Board& a = boards[i];
        if (win1(a, 1)) out[i] = -2;
        else if (depth >= 3 && lost2(a, 1)) out[i] = 3;
        else if (depth >= 4 && win3(a, 1)) out[i] = -4;
        else if (depth >= 5 && !any(a, 1, false, [](const Board& b, int w) {
            return w >= 0 ? w == 1 : !win3(b, 0);
        })) out[i] = 5;
        else out[i] = 0;
    }
}
