//! Upcoming repetition: which single quiet move turns one position into
//! another? (Candidate upcoming-rep, 23 December 2026.)
//!
//! The search already scores a position as a draw when it has been on the
//! board before (`Searcher::is_repetition`). This module lets it see the
//! same thing one move earlier: the side to move can step back into an
//! earlier position, so it has a draw in hand without searching for it.
//! The rule it rests on is in the Chess Programming Wiki, Repetitions
//! (https://www.chessprogramming.org/Repetitions): a draw may be claimed
//! when the same position "will occur after an intended move". The page
//! names M. van Kervinck, "A fast software-based method for upcoming cycle
//! detection in search trees" (2013) for doing this fast; that paper was not
//! read here. What follows is our own plain table: the difference between
//! two position hashes that are one quiet piece move apart is the two
//! piece-square keys and the side-to-move key, so every such difference is
//! worked out once and looked up.

use std::sync::OnceLock;

use crate::attacks;
use crate::types::*;
use crate::zobrist::KEYS;

/// Slots of the look-up table: 3,668 moves fill under half of it.
const SLOTS: usize = 1 << 13;

#[derive(Clone, Copy)]
struct Entry {
    /// Hash difference of the move; 0 marks an empty slot.
    delta: u64,
    piece: Piece,
    a: u8,
    b: u8,
}

fn slot_of(delta: u64) -> usize {
    (delta >> 32) as usize & (SLOTS - 1)
}

fn build() -> Vec<Entry> {
    let mut slots = vec![Entry { delta: 0, piece: NO_PIECE, a: 0, b: 0 }; SLOTS];
    for color in [WHITE, BLACK] {
        for pt in [KNIGHT, BISHOP, ROOK, QUEEN, KING] {
            let piece = make_piece(color, pt);
            for a in 0..64 {
                let mut targets = attacks::piece_attacks(pt, a, 0);
                while targets != 0 {
                    let b = targets.trailing_zeros() as Square;
                    targets &= targets - 1;
                    if b < a {
                        continue; // each pair of squares once: the move runs either way
                    }
                    let keys = &KEYS.pieces[piece as usize];
                    let delta = keys[a] ^ keys[b] ^ KEYS.black_to_move;
                    let mut i = slot_of(delta);
                    while slots[i].delta != 0 {
                        i = (i + 1) & (SLOTS - 1);
                    }
                    slots[i] = Entry { delta, piece, a: a as u8, b: b as u8 };
                }
            }
        }
    }
    slots
}

fn table() -> &'static [Entry] {
    static TABLE: OnceLock<Vec<Entry>> = OnceLock::new();
    TABLE.get_or_init(build)
}

/// The piece and the two squares of the quiet move whose hash difference
/// is `delta`, if there is one. Pawn moves, captures, castling and moves
/// that change the castling rights have other differences and are never
/// found: none of them can be taken back.
#[inline]
pub fn find(delta: u64) -> Option<(Piece, Square, Square)> {
    let t = table();
    let mut i = slot_of(delta);
    loop {
        let e = t[i];
        if e.delta == delta {
            return Some((e.piece, e.a as Square, e.b as Square));
        }
        if e.delta == 0 {
            return None;
        }
        i = (i + 1) & (SLOTS - 1);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn every_quiet_piece_move_is_in_the_table_once() {
        // Pairs of squares a piece can move between on an empty board, both
        // colours: knight 168, bishop 280, rook 448, queen 728, king 210.
        let filled = table().iter().filter(|e| e.delta != 0).count();
        assert_eq!(filled, 2 * (168 + 280 + 448 + 728 + 210));
        let knight = make_piece(BLACK, KNIGHT);
        let keys = &KEYS.pieces[knight as usize];
        let (g8, f6) = (62, 45);
        assert_eq!(find(keys[g8] ^ keys[f6] ^ KEYS.black_to_move), Some((knight, f6, g8)));
        // Without the side-to-move key it is not a move.
        assert_eq!(find(keys[g8] ^ keys[f6]), None);
        assert_eq!(find(0x1234_5678_9ABC_DEF1), None);
    }
}
