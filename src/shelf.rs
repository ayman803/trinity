//! The shelf: small search ideas that each ended a full test undecided
//! and unmerged, kept here behind on/off switches so that they can be
//! measured together (Scout's plan of sixteen matches, scout/2026-12-20-3.md;
//! Ayman, 20 December 2026). One whole number, the UCI option `Shelf`:
//! bit k on = idea k on, the ideas in alphabetical order. With 0, the
//! default, the engine plays exactly as main does (same bench).
//!
//! This is a test build. A bundle of the ideas that are picked is built
//! clean, without switches.

use std::sync::atomic::{AtomicU32, Ordering};

static SHELF: AtomicU32 = AtomicU32::new(0);

/// A third correction table, looked up by the last two moves (#144).
pub const CONT_CORR: u32 = 1 << 0;
/// Correction table entries may reach 64 cp instead of 32 (#105).
pub const CORR_CAP64: u32 = 1 << 1;
/// Correction entries add a share of what is still missed (#101).
pub const CORR_INTEGRAL: u32 = 1 << 2;
/// With 13 pieces or fewer a small evaluation is shrunk (#145).
pub const ENDING_SCALE: u32 = 1 << 3;
/// "Improving" compares with four plies ago after a check (#96).
pub const IMP_CHECK: u32 = 1 << 4;
/// Moves other than the hash move are scored after its search (#40).
pub const LAZY_NOISY: u32 = 1 << 5;
/// ProbCut (#148).
pub const PROBCUT: u32 = 1 << 6;
/// The second search's depth follows the margin of the first (#157).
pub const SECOND_DEPTH: u32 = 1 << 7;

/// Number of ideas on the shelf (bits 0 to COUNT - 1).
pub const COUNT: u32 = 8;

#[inline(always)]
pub fn on(idea: u32) -> bool {
    SHELF.load(Ordering::Relaxed) & idea != 0
}

pub fn set(switches: u32) {
    SHELF.store(switches & ((1 << COUNT) - 1), Ordering::Relaxed);
}
