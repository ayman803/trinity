//! The third shelf: small search ideas kept behind on/off switches so that
//! they can be measured together (Scout's method of sixteen matches,
//! scout/2026-12-20-3.md; third use, 26 December 2026). One whole number,
//! the UCI option `Shelf`: bit k on = idea k on, the ideas in alphabetical
//! order. With 0, the default, the engine plays exactly as main does (same
//! bench).
//!
//! This is a test build. A bundle of the ideas that are picked is built
//! clean, without switches.

use std::sync::atomic::{AtomicU32, Ordering};

static SHELF: AtomicU32 = AtomicU32::new(0);

/// Late-move reductions are added up in fine steps and rounded once.
pub const FINE_LMR: u32 = 1 << 0;
/// In a position reached by a shortened move, quiet moves are shortened by
/// one ply less.
pub const NO_DOUBLE_DISCOUNT: u32 = 1 << 1;
/// A position that was once on the main line keeps the main line's smaller
/// reductions.
pub const ONCE_MAIN_LINE: u32 = 1 << 2;
/// One more table for quiet moves, looked up by the pawn layout.
pub const PAWN_LAYOUT: u32 = 1 << 3;
/// Right after a capture by the opponent, quiet moves are shortened by one
/// ply more.
pub const QUIET_AFTER_CAPTURE: u32 = 1 << 4;

/// Number of ideas on the shelf (bits 0 to COUNT - 1).
pub const COUNT: u32 = 5;

#[inline(always)]
pub fn on(idea: u32) -> bool {
    SHELF.load(Ordering::Relaxed) & idea != 0
}

pub fn set(switches: u32) {
    SHELF.store(switches & ((1 << COUNT) - 1), Ordering::Relaxed);
}
