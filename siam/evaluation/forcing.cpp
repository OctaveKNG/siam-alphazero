// Standalone benchmark library. Share legal move enumeration, including pushes
// from reserve, with the native engine. Never call MCTS or read its proof labels.
#include "../engine/proof.cpp"

// The attacker moves on odd horizons. A defender may give the attacker
// the game by ejecting a rock, so check the winner on both players' moves.
static bool force(const Board& a, int attacker, int plies) {
    if (plies == 1) return win1(a, attacker);
    const bool attacking = plies % 2;
    const int player = attacking ? attacker : 1 - attacker;
    // Without a rim rock, a defender can always play a non-push and
    // prevent an ejection next turn. No other moves are pruned.
    if (plies == 2 && !edgeRock(a)) return false;
    const bool witness = any(a, player, false, [&](const Board& b, int winner) {
        const bool won = winner >= 0 ? winner == attacker : force(b, attacker, plies - 1);
        return won == attacking;
    });
    return witness == attacking;
}

EXPORT void siam_force(const Board* boards, int count, int attacker, int plies, Cell* answers) {
    for (int i = 0; i < count; ++i) answers[i] = force(boards[i], attacker, plies);
}
