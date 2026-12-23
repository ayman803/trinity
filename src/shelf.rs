//! The second shelf: small search ideas that never had a test of their
//! own, kept here behind on/off switches so that they can be measured
//! together (Scout's method of sixteen matches, scout/2026-12-20-3.md;
//! second use, 23 December 2026). One whole number, the UCI option
//! `Shelf`: bit k on = idea k on, the ideas in alphabetical order. With 0,
//! the default, the engine plays exactly as the shelf bundle does (same
//! bench).
//!
//! This is a test build. A bundle of the ideas that are picked is built
//! clean, without switches.

use std::sync::atomic::{AtomicU32, Ordering};

static SHELF: AtomicU32 = AtomicU32::new(0);

/// Quiet late moves are reduced with the divisor 180 instead of 225.
pub const LMR_180: u32 = 1 << 0;
/// A pawn or more ahead, the stopping rule may not shorten the think.
pub const TM_AHEAD: u32 = 1 << 1;
/// A repetition that can be brought about next move is a draw in hand.
pub const UPCOMING_REP: u32 = 1 << 2;

/// Number of ideas on the shelf (bits 0 to COUNT - 1).
pub const COUNT: u32 = 3;

#[inline(always)]
pub fn on(idea: u32) -> bool {
    SHELF.load(Ordering::Relaxed) & idea != 0
}

pub fn set(switches: u32) {
    SHELF.store(switches & ((1 << COUNT) - 1), Ordering::Relaxed);
}
