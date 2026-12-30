//! The fourth shelf: small search ideas kept behind on/off switches so that
//! they can be measured together (Scout's method of sixteen matches,
//! scout/2026-12-20-3.md; fourth use, 30 December 2026). One whole number,
//! the UCI option `Shelf`: bit k on = idea k on, the ideas in alphabetical
//! order. With 0, the default, the engine plays exactly as main does (same
//! bench).
//!
//! This is a test build. A bundle of the ideas that are picked is built
//! clean, without switches.

use std::sync::atomic::{AtomicU32, Ordering};

static SHELF: AtomicU32 = AtomicU32::new(0);

/// Where no cut is expected, a cut on "far ahead" alone needs two steps more.
pub const EXPECTED_CUTS: u32 = 1 << 0;
/// A result beyond the target is drawn a little towards it.
pub const MODEST_CUTOFFS: u32 = 1 << 1;
/// One more table for quiet moves at each of the first four plies.
pub const NEAR_ROOT: u32 = 1 << 2;
/// A position that was once on the main line keeps the main line's smaller
/// reductions.
pub const ONCE_MAIN_LINE: u32 = 1 << 3;
/// One more table for quiet moves, looked up by the pawn layout.
pub const PAWN_LAYOUT: u32 = 1 << 4;
/// The follow-up tables are kept apart for replies to captures.
pub const SPLIT_FOLLOW_UPS: u32 = 1 << 5;
/// The quiet move of a stored result that ends a position gets the bonus.
pub const STORED_CREDIT: u32 = 1 << 6;
/// The same "far ahead" margin follows whose pieces are attacked.
pub const WHOSE_PIECES_HANG: u32 = 1 << 7;

/// Number of ideas on the shelf (bits 0 to COUNT - 1).
pub const COUNT: u32 = 8;

#[inline(always)]
pub fn on(idea: u32) -> bool {
    SHELF.load(Ordering::Relaxed) & idea != 0
}

pub fn set(switches: u32) {
    SHELF.store(switches & ((1 << COUNT) - 1), Ordering::Relaxed);
}
