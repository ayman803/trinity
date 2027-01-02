//! NNUE evaluation: a `(768xKB -> HIDDEN)x2 -> 1` network with SCReLU
//! activation, king input buckets (one set of input weights per region of
//! the board the perspective's own king stands in, mirrored so the king is
//! always on files a-d) and output buckets (one set of output weights per
//! material range), matching the layout that the bullet trainer writes (see
//! `trainer/src/main.rs`).
//!
//! The first layer ("accumulator") is updated incrementally as moves are
//! made, which is what makes NNUE fast enough for alpha-beta search.
//!
//! A network file may also hold two small layers between the first layer
//! and the output (`layers` below); its size tells build.rs which kind it
//! is, and the engine is then built for that kind.

use crate::board::Board;
use crate::types::*;

#[allow(dead_code)]
#[path = "layers.rs"]
pub mod layers;

/// Hidden layer size, chosen at build time from the embedded network
/// (build.rs). Smaller networks still load into the 512 layout.
#[cfg(not(trinity_hidden_1024))]
pub const HIDDEN: usize = 512;
#[cfg(trinity_hidden_1024)]
pub const HIDDEN: usize = 1024;
/// Output buckets by number of pieces on the board: (pieces - 2) / 4.
pub const OUTPUT_BUCKETS: usize = 8;
pub const QA: i32 = 255;
#[cfg_attr(trinity_layers, allow(dead_code))]
pub const QB: i32 = 64;
pub const SCALE: i32 = 400;
const INPUTS: usize = 768;

/// Sizes of the two small layers of a network that has them (the first one
/// is 8 or 16, as the network file says).
#[cfg_attr(not(any(trinity_layers, test)), allow(dead_code))]
pub const SMALL_1: usize = if cfg!(trinity_small_8) { 8 } else { 16 };
#[cfg_attr(not(any(trinity_layers, test)), allow(dead_code))]
pub const SMALL_2: usize = 32;

/// King bucket for each square of the own king, seen from its side, after
/// mirroring onto files a-d (index = rank * 4 + file). MUST match the
/// trainer. Fine near the home corner where kings usually stand, coarse
/// further up.
#[rustfmt::skip]
pub const KING_BUCKET_LAYOUT: [usize; 32] = [
    0, 1, 2, 3,
    4, 4, 5, 5,
    6, 6, 6, 6,
    6, 6, 6, 6,
    7, 7, 7, 7,
    7, 7, 7, 7,
    7, 7, 7, 7,
    7, 7, 7, 7,
];
pub const KING_BUCKETS: usize = 8;

/// (bucket offset, square xor for mirroring) of a king on `rel_ksq` (a
/// square seen from the king's own side).
#[inline(always)]
fn king_bucket(rel_ksq: Square) -> (usize, usize) {
    let file = rel_ksq % 8;
    let (f4, flip) = if file > 3 { (7 - file, 7) } else { (file, 0) };
    (KING_BUCKET_LAYOUT[(rel_ksq / 8) * 4 + f4] * INPUTS, flip)
}

#[derive(Clone, Copy)]
#[repr(C, align(64))]
pub struct Accumulator {
    pub vals: [i16; HIDDEN],
}

/// A first-layer column with one byte a weight. Used only for a network
/// whose first-layer weights all fit in one byte (-127 to 127): its
/// columns then take half the memory, and reading them after every move
/// is most of what a wide network costs (Speed #5, 23 December 2026: the
/// 2048-neuron build ran 10% to 23% more positions a second this way).
/// A network trained with that limit is the same network in either
/// form; any other network keeps its two-byte columns.
#[derive(Clone, Copy)]
#[repr(C, align(64))]
struct LowColumn {
    vals: [i8; HIDDEN],
}

/// A first-layer column the update code can read: the network's own
/// two-byte weights, or the same weights as one byte each.
trait Column {
    type Weight: Copy + Into<i16>;
    fn weights(&self) -> &[Self::Weight; HIDDEN];
}

impl Column for Accumulator {
    type Weight = i16;
    #[inline(always)]
    fn weights(&self) -> &[i16; HIDDEN] {
        &self.vals
    }
}

impl Column for LowColumn {
    type Weight = i8;
    #[inline(always)]
    fn weights(&self) -> &[i8; HIDDEN] {
        &self.vals
    }
}

/// The network's numbers, laid out exactly as they stand in the network
/// file, so that a file of the current architecture can be read where it
/// lies (see `embedded_weights`).
#[repr(C, align(64))]
struct Weights {
    /// One column of `HIDDEN` weights per input feature and king bucket
    /// (quantised by QA).
    feature_weights: [Accumulator; INPUTS * KING_BUCKETS],
    feature_bias: Accumulator,
    /// Per bucket: the first `HIDDEN` weights apply to the side to move,
    /// the rest to the other side (quantised by QB).
    #[cfg(not(trinity_layers))]
    output_weights: [[i16; 2 * HIDDEN]; OUTPUT_BUCKETS],
    #[cfg(not(trinity_layers))]
    output_bias: [i16; OUTPUT_BUCKETS],
    /// Everything after the first layer, in the file's own order (see
    /// `layers::Layers::from_file`).
    #[cfg(trinity_layers)]
    small: [i16; layers::FILE_NUMBERS],
}

pub struct Network {
    weights: &'static Weights,
    /// The first-layer columns once more as one byte a weight, for the
    /// search's updates; only when every first-layer weight fits in one.
    feature_low: Option<&'static [LowColumn; INPUTS * KING_BUCKETS]>,
    /// The small layers, arranged for the processor.
    #[cfg(trinity_layers)]
    layers: &'static layers::Layers,
    /// False for networks trained without king buckets: they use bucket 0
    /// and no mirroring, so they evaluate exactly as before.
    bucketed: bool,
}

/// Size in bytes of a network file without bullet's trailing padding.
#[cfg_attr(not(trinity_net), allow(dead_code))]
#[cfg(not(trinity_layers))]
pub const NET_BYTES: usize = 2 * (KING_BUCKETS * INPUTS * HIDDEN + HIDDEN + OUTPUT_BUCKETS * (2 * HIDDEN + 1));
#[cfg(trinity_layers)]
pub const NET_BYTES: usize = 2 * (KING_BUCKETS * INPUTS * HIDDEN + HIDDEN + layers::FILE_NUMBERS);

/// The previous architecture without king buckets. Loaded as it was trained:
/// a single bucket and no mirroring (see `Network::bucketed`).
#[cfg_attr(not(trinity_net), allow(dead_code))]
const UNBUCKETED_BYTES: usize = 2 * (INPUTS * HIDDEN + HIDDEN + OUTPUT_BUCKETS * (2 * HIDDEN + 1));

/// The earlier architecture (256 hidden, no output buckets). Such files are
/// still accepted: they convert exactly into the current layout by giving
/// the extra neurons zero weights and every bucket the same output weights.
const LEGACY_HIDDEN: usize = 256;
#[cfg_attr(not(trinity_net), allow(dead_code))]
const LEGACY_BYTES: usize = 2 * (INPUTS * LEGACY_HIDDEN + LEGACY_HIDDEN + 2 * LEGACY_HIDDEN + 1);

impl Network {
    /// Parse a network from the raw little-endian i16 layout that bullet
    /// writes to `quantised.bin`. Trailing padding is ignored. The numbers
    /// are copied to memory that is never given back: a network lives as
    /// long as the engine runs.
    #[cfg_attr(not(trinity_net), allow(dead_code))]
    pub fn from_bytes(bytes: &[u8]) -> Result<Network, String> {
        // bullet pads files to a multiple of 64 bytes.
        let fits = |size: usize| (size..size + 64).contains(&bytes.len());
        let (hidden, buckets, king_buckets, size) = if fits(NET_BYTES) {
            (HIDDEN, OUTPUT_BUCKETS, KING_BUCKETS, NET_BYTES)
        } else if fits(UNBUCKETED_BYTES) {
            (HIDDEN, OUTPUT_BUCKETS, 1, UNBUCKETED_BYTES)
        } else if fits(LEGACY_BYTES) {
            (LEGACY_HIDDEN, 1, 1, LEGACY_BYTES)
        } else {
            return Err(format!(
                "network file is {} bytes, expected {NET_BYTES} (hidden size {HIDDEN}, {KING_BUCKETS} king buckets, \
                 {OUTPUT_BUCKETS} output buckets), {UNBUCKETED_BYTES} (no king buckets) or {LEGACY_BYTES} \
                 (hidden size {LEGACY_HIDDEN}), plus padding",
                bytes.len()
            ));
        };
        let mut vals = bytes[..size].chunks_exact(2).map(|c| i16::from_le_bytes([c[0], c[1]]));
        // Allocate zeroed on the heap: the struct is too large for the stack.
        let mut net: Box<Weights> = unsafe {
            let layout = std::alloc::Layout::new::<Weights>();
            let ptr = std::alloc::alloc_zeroed(layout) as *mut Weights;
            if ptr.is_null() {
                std::alloc::handle_alloc_error(layout);
            }
            Box::from_raw(ptr)
        };
        // Anything not read stays zero (unused neurons of a legacy net).
        for col in net.feature_weights[..king_buckets * INPUTS].iter_mut() {
            for v in col.vals[..hidden].iter_mut() {
                *v = vals.next().unwrap();
            }
        }
        for v in net.feature_bias.vals[..hidden].iter_mut() {
            *v = vals.next().unwrap();
        }
        #[cfg(trinity_layers)]
        {
            if size != NET_BYTES || buckets != OUTPUT_BUCKETS {
                return Err("this build is for a network with two small layers".into());
            }
            net.small.iter_mut().for_each(|v| *v = vals.next().unwrap());
        }
        #[cfg(not(trinity_layers))]
        for bucket in 0..buckets {
            for half in 0..2 {
                for v in net.output_weights[bucket][half * HIDDEN..half * HIDDEN + hidden].iter_mut() {
                    *v = vals.next().unwrap();
                }
            }
        }
        #[cfg(not(trinity_layers))]
        for b in net.output_bias[..buckets].iter_mut() {
            *b = vals.next().unwrap();
        }
        // A single-bucket net uses the same output layer for every bucket.
        #[cfg(not(trinity_layers))]
        for bucket in buckets..OUTPUT_BUCKETS {
            net.output_weights[bucket] = net.output_weights[0];
            net.output_bias[bucket] = net.output_bias[0];
        }
        Ok(Network::new(Box::leak(net), king_buckets > 1))
    }

    #[cfg_attr(not(trinity_net), allow(dead_code))]
    fn new(weights: &'static Weights, bucketed: bool) -> Network {
        let one_byte = weights.feature_weights.iter().all(|col| col.vals.iter().all(|w| (-127..=127).contains(w)));
        let feature_low = one_byte.then(|| {
            let low: Vec<LowColumn> =
                weights.feature_weights.iter().map(|col| LowColumn { vals: col.vals.map(|w| w as i8) }).collect();
            let low: &'static [LowColumn] = low.leak();
            low.try_into().unwrap()
        });
        Network {
            weights,
            feature_low,
            #[cfg(trinity_layers)]
            layers: Box::leak(layers::Layers::from_file(&weights.small)),
            bucketed,
        }
    }

    /// Whether the search's updates read one-byte columns (a network
    /// whose first-layer weights all fit in one byte).
    #[cfg(test)]
    pub fn one_byte(&self) -> bool {
        self.feature_low.is_some()
    }
}

/// Puts the embedded file on a 64-byte boundary, as `Weights` needs.
#[cfg(trinity_net)]
#[repr(C, align(64))]
struct Aligned<T: ?Sized>(T);

#[cfg(trinity_net)]
static EMBEDDED: &Aligned<[u8]> = &Aligned(*include_bytes!(concat!(env!("OUT_DIR"), "/net.bin")));

/// The embedded file read where it lies, if it has the current
/// architecture. Windows and Linux keep one copy of a program file's
/// read-only pages for all processes that run it, so engines playing side
/// by side then share one network, in the processor's shared cache too;
/// a copy of its own for each of them (as until 24 December 2026) makes
/// 14 engines compete for that cache with 14 copies of the same numbers.
#[cfg(trinity_net)]
fn embedded_weights(bytes: &'static [u8]) -> Option<&'static Weights> {
    let ptr = bytes.as_ptr() as *const Weights;
    let current = (NET_BYTES..NET_BYTES + 64).contains(&bytes.len()) && bytes.len() >= std::mem::size_of::<Weights>();
    if !(current && ptr.is_aligned() && cfg!(target_endian = "little")) {
        return None;
    }
    // SAFETY: the bytes are read-only and live as long as the program,
    // there are enough of them, they are aligned, and `Weights` is made of
    // i16 only, for which every bit pattern is valid.
    Some(unsafe { &*ptr })
}

static NETWORK: std::sync::OnceLock<Option<&'static Network>> = std::sync::OnceLock::new();

/// The network compiled into the binary, if any.
pub fn network() -> Option<&'static Network> {
    *NETWORK.get_or_init(load_embedded)
}

#[cfg(trinity_net)]
fn load_embedded() -> Option<&'static Network> {
    if let Some(weights) = embedded_weights(&EMBEDDED.0) {
        return Some(Box::leak(Box::new(Network::new(weights, true))));
    }
    // A mismatched network is a build mistake: fail loudly rather than
    // silently playing with a different evaluation.
    match Network::from_bytes(&EMBEDDED.0) {
        Ok(n) => Some(Box::leak(Box::new(n))),
        Err(e) => panic!("embedded network is invalid: {e}"),
    }
}

#[cfg(not(trinity_net))]
fn load_embedded() -> Option<&'static Network> {
    None
}

/// Where `perspective`'s input weights come from in `b`: (offset of its
/// king bucket, square xor that mirrors files when its king is on e-h).
#[inline(always)]
fn view(net: &Network, b: &Board, perspective: usize) -> (usize, usize) {
    if !net.bucketed {
        return (0, 0);
    }
    let ksq = b.king_sq(perspective);
    king_bucket(if perspective == WHITE { ksq } else { flip(ksq) })
}

/// Input feature index of `piece` on `sq`, seen from `perspective` (whose
/// king bucket and mirroring are `v`): our pieces come first, and Black's
/// view is flipped vertically, so both sides share the same weights.
#[inline(always)]
fn feature(perspective: usize, v: (usize, usize), piece: Piece, sq: Square) -> usize {
    let (color, pt) = (piece_color(piece), piece_type(piece));
    let (offset, mirror) = v;
    if perspective == WHITE {
        offset + (color * 6 + pt) * 64 + (sq ^ mirror)
    } else {
        offset + ((color ^ 1) * 6 + pt) * 64 + (flip(sq) ^ mirror)
    }
}

/// Accumulators for both perspectives, indexed by colour.
#[derive(Clone, Copy)]
pub struct AccPair {
    pub acc: [Accumulator; 2],
}

impl AccPair {
    pub fn from_board(net: &Network, b: &Board) -> AccPair {
        AccPair { acc: [refresh(net, b, WHITE), refresh(net, b, BLACK)] }
    }

    /// Compute the accumulators after `m` (played on `before`, giving
    /// `after`) from the parent's accumulators by adding/removing only the
    /// changed features.
    #[cfg(test)]
    pub fn update(&self, net: &Network, before: &Board, after: &Board, m: Move) -> AccPair {
        let mut out = *self;
        self.update_into(&mut out, net, &mut RefreshCache::new(net), before, after, m);
        out
    }

    /// Like `update`, but writes into `out` (no temporary copy). When the
    /// mover's king changes bucket or side of the board, its accumulator is
    /// rebuilt instead, through `cache`.
    #[inline(always)]
    pub fn update_into(
        &self,
        out: &mut AccPair,
        net: &Network,
        cache: &mut RefreshCache,
        before: &Board,
        after: &Board,
        m: Move,
    ) {
        let us = before.stm;
        let moved = before.piece_at(m.from());
        let mut adds: [(Piece, Square); 2] = [(NO_PIECE, 0); 2];
        let mut subs: [(Piece, Square); 2] = [(NO_PIECE, 0); 2];
        let (mut na, mut ns) = (0, 0);

        subs[ns] = (moved, m.from());
        ns += 1;
        let placed = if m.is_promotion() { make_piece(us, m.promo_piece()) } else { moved };
        adds[na] = (placed, m.to());
        na += 1;
        if m.is_capture() {
            let cap_sq = if m.is_ep() { m.to() ^ 8 } else { m.to() };
            subs[ns] = (before.piece_at(cap_sq), cap_sq);
            ns += 1;
        } else if m.is_castle() {
            let (rf, rt) =
                if m.flag() == FLAG_KING_CASTLE { (m.to() + 1, m.to() - 1) } else { (m.to() - 2, m.to() + 1) };
            let rook = make_piece(us, ROOK);
            subs[ns] = (rook, rf);
            ns += 1;
            adds[na] = (rook, rt);
            na += 1;
        }

        for persp in [WHITE, BLACK] {
            let v = view(net, before, persp);
            if persp == us && piece_type(moved) == KING && view(net, after, persp) != v {
                cache.refresh_into(net, after, persp, &mut out.acc[persp]);
                continue;
            }
            let src = &self.acc[persp].vals;
            let dst = &mut out.acc[persp].vals;
            let fa = [feature(persp, v, adds[0].0, adds[0].1), feature(persp, v, adds[na - 1].0, adds[na - 1].1)];
            let fs = [feature(persp, v, subs[0].0, subs[0].1), feature(persp, v, subs[ns - 1].0, subs[ns - 1].1)];
            if let Some(low) = net.feature_low {
                update_side(low, dst, src, &fa[..na], &fs[..ns]);
            } else {
                update_side(&net.weights.feature_weights, dst, src, &fa[..na], &fs[..ns]);
            }
        }
    }
}

/// The accumulator of `perspective` for `b`, computed from scratch.
fn refresh(net: &Network, b: &Board, perspective: usize) -> Accumulator {
    let v = view(net, b, perspective);
    let mut acc = net.weights.feature_bias;
    for sq in Bits(b.occupied()) {
        let col = &net.weights.feature_weights[feature(perspective, v, b.piece_at(sq), sq)].vals;
        for (a, w) in acc.vals.iter_mut().zip(col) {
            *a += *w;
        }
    }
    acc
}

/// Accumulator cache for king-bucket changes (an idea known as "Finny
/// tables"): for each perspective, king bucket and mirroring, the
/// accumulator of the last position rebuilt there and that position's
/// pieces. A rebuild then only adds and removes the pieces that differ,
/// usually a handful instead of all of them.
pub struct RefreshCache {
    entries: [[CacheEntry; 2 * KING_BUCKETS]; 2],
}

#[derive(Clone, Copy)]
struct CacheEntry {
    acc: Accumulator,
    pieces: [Bitboard; 6],
    colors: [Bitboard; 2],
}

impl RefreshCache {
    /// Every entry starts as the empty board (bias only), which is exact.
    pub fn new(net: &Network) -> Box<RefreshCache> {
        let empty = CacheEntry { acc: net.weights.feature_bias, pieces: [0; 6], colors: [0; 2] };
        Box::new(RefreshCache { entries: [[empty; 2 * KING_BUCKETS]; 2] })
    }

    /// Bring the entry for `perspective`'s king bucket in `b` up to date and
    /// write the result to `out`. The pieces that differ are gathered first
    /// and then added and removed up to four at a time in one pass each
    /// (as a move's update is), and the last pass writes the entry and
    /// `out` together, so nothing is copied afterwards. Same sums as one
    /// pass a piece: integer additions in another order.
    fn refresh_into(&mut self, net: &Network, b: &Board, perspective: usize, out: &mut Accumulator) {
        let v = view(net, b, perspective);
        let e = &mut self.entries[perspective][v.0 / INPUTS * 2 + usize::from(v.1 != 0)];
        // At most 32 pieces stand on the board now and at most 32 stood there then.
        let mut adds = [0usize; 32];
        let mut subs = [0usize; 32];
        let (mut na, mut ns) = (0, 0);
        for color in [WHITE, BLACK] {
            for pt in 0..6 {
                let now = b.colors[color] & b.pieces[pt];
                let then = e.colors[color] & e.pieces[pt];
                let piece = make_piece(color, pt);
                for sq in Bits(now & !then) {
                    adds[na] = feature(perspective, v, piece, sq);
                    na += 1;
                }
                for sq in Bits(then & !now) {
                    subs[ns] = feature(perspective, v, piece, sq);
                    ns += 1;
                }
            }
        }
        e.pieces = b.pieces;
        e.colors = b.colors;
        if let Some(low) = net.feature_low {
            apply_changes(low, &mut e.acc.vals, &mut out.vals, &adds[..na], &subs[..ns]);
        } else {
            apply_changes(&net.weights.feature_weights, &mut e.acc.vals, &mut out.vals, &adds[..na], &subs[..ns]);
        }
    }
}

/// One side's update after a move, in one fused pass over the columns of
/// `table`: dst = src + adds - subs (one or two of each).
#[inline(always)]
fn update_side<C: Column>(
    table: &[C; INPUTS * KING_BUCKETS],
    dst: &mut [i16; HIDDEN],
    src: &[i16; HIDDEN],
    adds: &[usize],
    subs: &[usize],
) {
    let col = |f: usize| table[f].weights();
    let w = |x: C::Weight| -> i16 { x.into() };
    match (adds.len(), subs.len()) {
        (1, 1) => {
            let (a0, s0) = (col(adds[0]), col(subs[0]));
            for i in 0..HIDDEN {
                dst[i] = src[i] + w(a0[i]) - w(s0[i]);
            }
        }
        (1, 2) => {
            let (a0, s0, s1) = (col(adds[0]), col(subs[0]), col(subs[1]));
            for i in 0..HIDDEN {
                dst[i] = src[i] + w(a0[i]) - w(s0[i]) - w(s1[i]);
            }
        }
        _ => {
            let (a0, a1, s0, s1) = (col(adds[0]), col(adds[1]), col(subs[0]), col(subs[1]));
            for i in 0..HIDDEN {
                dst[i] = src[i] + w(a0[i]) + w(a1[i]) - w(s0[i]) - w(s1[i]);
            }
        }
    }
}

/// Add the columns `adds` of `table` to `acc` and remove the columns
/// `subs`, up to four at a time in one pass each; the pass that uses up
/// what is left writes `out` as well, so nothing is copied afterwards.
#[inline(always)]
fn apply_changes<C: Column>(
    table: &[C; INPUTS * KING_BUCKETS],
    acc: &mut [i16; HIDDEN],
    dst: &mut [i16; HIDDEN],
    adds: &[usize],
    subs: &[usize],
) {
    let col = |f: usize| table[f].weights();
    let w = |x: C::Weight| -> i16 { x.into() };
    let (na, ns) = (adds.len(), subs.len());
    let (mut ia, mut is) = (0, 0);
    loop {
        let (ra, rs) = (na - ia, ns - is);
        let last = ra <= 2 && rs <= 2;
        let o = if last { Some(&mut *dst) } else { None };
        match (ra.min(2), rs.min(2)) {
            (2, 2) => {
                let (a0, a1, s0, s1) = (col(adds[ia]), col(adds[ia + 1]), col(subs[is]), col(subs[is + 1]));
                fused_pass(acc, o, |i| w(a0[i]) + w(a1[i]) - w(s0[i]) - w(s1[i]));
            }
            (2, 1) => {
                let (a0, a1, s0) = (col(adds[ia]), col(adds[ia + 1]), col(subs[is]));
                fused_pass(acc, o, |i| w(a0[i]) + w(a1[i]) - w(s0[i]));
            }
            (1, 2) => {
                let (a0, s0, s1) = (col(adds[ia]), col(subs[is]), col(subs[is + 1]));
                fused_pass(acc, o, |i| w(a0[i]) - w(s0[i]) - w(s1[i]));
            }
            (1, 1) => {
                let (a0, s0) = (col(adds[ia]), col(subs[is]));
                fused_pass(acc, o, |i| w(a0[i]) - w(s0[i]));
            }
            (2, 0) => {
                let (a0, a1) = (col(adds[ia]), col(adds[ia + 1]));
                fused_pass(acc, o, |i| w(a0[i]) + w(a1[i]));
            }
            (0, 2) => {
                let (s0, s1) = (col(subs[is]), col(subs[is + 1]));
                fused_pass(acc, o, |i| -w(s0[i]) - w(s1[i]));
            }
            (1, 0) => {
                let a0 = col(adds[ia]);
                fused_pass(acc, o, |i| w(a0[i]));
            }
            (0, 1) => {
                let s0 = col(subs[is]);
                fused_pass(acc, o, |i| -w(s0[i]));
            }
            _ => *dst = *acc,
        }
        if last {
            break;
        }
        ia += ra.min(2);
        is += rs.min(2);
    }
}

/// One pass over an accumulator: add `delta(i)` to every number, and write
/// the result to `out` as well when one is given.
#[inline(always)]
fn fused_pass(acc: &mut [i16; HIDDEN], out: Option<&mut [i16; HIDDEN]>, delta: impl Fn(usize) -> i16) {
    match out {
        Some(dst) => {
            for i in 0..HIDDEN {
                let x = acc[i] + delta(i);
                acc[i] = x;
                dst[i] = x;
            }
        }
        None => {
            for i in 0..HIDDEN {
                acc[i] += delta(i);
            }
        }
    }
}

/// Squared clipped ReLU, dotted with the output weights. Written as
/// `(v * w) * v` with the first product in i16 so the compiler can use
/// the `madd` SIMD instruction; `v * w` fits in i16 because |w| < 128.
/// AVX2 version: the same arithmetic 16 neurons at a time. The i32 lanes
/// cannot overflow: each holds at most 2 * HIDDEN / 16 products of at most
/// 255 * 127 * 255.
#[cfg(all(target_arch = "x86_64", target_feature = "avx2"))]
#[cfg_attr(trinity_layers, allow(dead_code))]
#[inline(always)]
fn screlu_dot(acc: &[i16; HIDDEN], weights: &[i16]) -> i32 {
    use std::arch::x86_64::*;
    let weights = &weights[..HIDDEN];
    // SAFETY: AVX2 is enabled at compile time (cfg above); every load reads
    // 16 i16 values inside `acc` or `weights`, both HIDDEN long, and
    // unaligned loads are used.
    unsafe {
        let zero = _mm256_setzero_si256();
        let qa = _mm256_set1_epi16(QA as i16);
        let mut sum = _mm256_setzero_si256();
        for i in (0..HIDDEN).step_by(16) {
            let a = _mm256_loadu_si256(acc.as_ptr().add(i) as *const __m256i);
            let w = _mm256_loadu_si256(weights.as_ptr().add(i) as *const __m256i);
            let v = _mm256_min_epi16(_mm256_max_epi16(a, zero), qa);
            let vw = _mm256_mullo_epi16(v, w);
            sum = _mm256_add_epi32(sum, _mm256_madd_epi16(vw, v));
        }
        let half = _mm_add_epi32(_mm256_castsi256_si128(sum), _mm256_extracti128_si256(sum, 1));
        let quad = _mm_add_epi32(half, _mm_shuffle_epi32(half, 0b01_00_11_10));
        let pair = _mm_add_epi32(quad, _mm_shuffle_epi32(quad, 0b10_11_00_01));
        _mm_cvtsi128_si32(pair)
    }
}

#[cfg(not(all(target_arch = "x86_64", target_feature = "avx2")))]
#[cfg_attr(trinity_layers, allow(dead_code))]
#[inline(always)]
fn screlu_dot(acc: &[i16; HIDDEN], weights: &[i16]) -> i32 {
    let mut sum = 0i32;
    for (&a, &w) in acc.iter().zip(weights) {
        let v = a.clamp(0, QA as i16);
        sum += i32::from(v.wrapping_mul(w)) * i32::from(v);
    }
    sum
}

#[inline(always)]
fn output_bucket(b: &Board) -> usize {
    (b.occupied().count_ones() as usize - 2) / 32usize.div_ceil(OUTPUT_BUCKETS)
}

/// Evaluation of `b` (whose accumulators are `pair`) for the side to move.
#[cfg(trinity_layers)]
pub fn evaluate(net: &Network, pair: &AccPair, b: &Board) -> i32 {
    net.layers.score(&pair.acc[b.stm].vals, &pair.acc[b.stm ^ 1].vals, output_bucket(b))
}

/// Evaluation of `b` (whose accumulators are `pair`) for the side to move.
#[cfg(not(trinity_layers))]
pub fn evaluate(net: &Network, pair: &AccPair, b: &Board) -> i32 {
    let bucket = output_bucket(b);
    let weights = &net.weights.output_weights[bucket];
    let mut out = screlu_dot(&pair.acc[b.stm].vals, &weights[..HIDDEN])
        + screlu_dot(&pair.acc[b.stm ^ 1].vals, &weights[HIDDEN..]);
    // SPEED EXPERIMENT ONLY (never for main): work done beside today's
    // network and thrown away. BALLAST: 1 = today's output step once more,
    // 2 = the two small layers.
    if layers::BALLAST == 1 {
        let (x, y) = std::hint::black_box((&pair.acc[b.stm].vals, &pair.acc[b.stm ^ 1].vals));
        let w = std::hint::black_box(&net.weights.output_weights[bucket]);
        std::hint::black_box(screlu_dot(x, &w[..HIDDEN]) + screlu_dot(y, &w[HIDDEN..]));
    } else if layers::BALLAST == 2 {
        let (x, y) = std::hint::black_box((&pair.acc[b.stm].vals, &pair.acc[b.stm ^ 1].vals));
        std::hint::black_box(layers::ballast().score(x, y, bucket));
    }
    out /= QA;
    out += i32::from(net.weights.output_bias[bucket]);
    out * SCALE / (QA * QB)
}

#[cfg(test)]
pub mod tests {
    use super::*;
    use crate::movegen::legal_moves;

    /// A random network in the bullet file layout, for testing.
    pub fn random_net_bytes(seed: u64) -> Vec<u8> {
        random_bytes(seed, NET_BYTES, INPUTS * HIDDEN + HIDDEN)
    }

    /// A random network both ways: as made (first-layer weights within
    /// -50..50, so the updates read one-byte columns) and with its
    /// first-layer weights six times as large (-300..300: they do not fit
    /// in a byte, so the updates read the two-byte columns).
    fn both_kinds(seed: u64) -> [Network; 2] {
        let small = random_net_bytes(seed);
        let mut large = small.clone();
        for c in large[..2 * KING_BUCKETS * INPUTS * HIDDEN].chunks_exact_mut(2) {
            let v = i16::from_le_bytes([c[0], c[1]]) * 6;
            c.copy_from_slice(&v.to_le_bytes());
        }
        let nets = [Network::from_bytes(&small).unwrap(), Network::from_bytes(&large).unwrap()];
        assert!(nets[0].one_byte() && !nets[1].one_byte());
        nets
    }

    fn random_bytes(seed: u64, size: usize, out_start: usize) -> Vec<u8> {
        let mut s = seed;
        let mut next = || {
            s ^= s << 13;
            s ^= s >> 7;
            s ^= s << 17;
            s
        };
        let n = size / 2;
        let mut bytes = Vec::with_capacity(size + 64);
        for i in 0..n {
            // Keep output weights within |w| < 128 as the trainer's clipping
            // does (a small layer's within 63).
            let top = if cfg!(trinity_layers) { 63 } else { 127 };
            let v: i16 = if i >= out_start { (next() % (2 * top + 1)) as i16 - top as i16 } else { (next() % 101) as i16 - 50 };
            bytes.extend_from_slice(&v.to_le_bytes());
        }
        bytes.resize(size.div_ceil(64) * 64, 0);
        bytes
    }

    /// Straightforward floating-point reference implementation (a network
    /// with small layers has its own, in `layers`).
    #[cfg(not(trinity_layers))]
    fn reference_eval(net: &Network, b: &Board) -> f64 {
        let mut hidden = [[0f64; HIDDEN]; 2];
        for persp in [WHITE, BLACK] {
            for i in 0..HIDDEN {
                hidden[persp][i] = f64::from(net.weights.feature_bias.vals[i]) / QA as f64;
            }
            for sq in Bits(b.occupied()) {
                let f = feature(persp, view(net, b, persp), b.piece_at(sq), sq);
                for i in 0..HIDDEN {
                    hidden[persp][i] += f64::from(net.weights.feature_weights[f].vals[i]) / QA as f64;
                }
            }
        }
        let bucket = (b.occupied().count_ones() as usize - 2) / 4;
        let mut out = f64::from(net.weights.output_bias[bucket]) / (QA * QB) as f64;
        for (k, persp) in [b.stm, b.stm ^ 1].into_iter().enumerate() {
            for i in 0..HIDDEN {
                let v = hidden[persp][i].clamp(0.0, 1.0);
                out += v * v * f64::from(net.weights.output_weights[bucket][k * HIDDEN + i]) / QB as f64;
            }
        }
        out * SCALE as f64
    }

    #[test]
    fn incremental_matches_refresh_and_reference() {
        for net in both_kinds(0x5eed) {
            incremental_matches(&net);
        }
    }

    fn incremental_matches(net: &Network) {
        let fens = [
            "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
            "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
            "8/8/8/2k5/3Pp3/8/8/4K2R b K d3 0 1",
            "8/8/8/1k6/3Pp3/8/8/4K2R w K - 0 1",
            "4k3/8/8/8/8/8/8/R3K2R w KQ - 0 1",
            "r3k2r/8/8/8/8/8/8/4K3 b kq - 0 1",
            "8/8/3k4/8/8/4K3/8/8 w - - 0 1",
        ];
        for fen in fens {
            let b = Board::from_fen(fen).unwrap();
            let pair = AccPair::from_board(net, &b);
            for &m in legal_moves(&b).iter() {
                let child = b.make_move(m);
                let inc = pair.update(net, &b, &child, m);
                let fresh = AccPair::from_board(net, &child);
                assert!(inc.acc[0].vals == fresh.acc[0].vals && inc.acc[1].vals == fresh.acc[1].vals, "{fen} {m}");
                let q = evaluate(net, &inc, &child);
                assert_eq!(q, evaluate(net, &fresh, &child));
                #[cfg(not(trinity_layers))]
                {
                    let (q, r) = (q as f64, reference_eval(net, &child));
                    assert!((q - r).abs() <= 2.0 + r.abs() * 0.01, "quantised {q} vs reference {r}");
                }
            }
        }
    }

    /// One cache reused across a long random game stays exact.
    #[test]
    fn refresh_cache_stays_exact() {
        for net in both_kinds(0xcafe) {
            cache_stays_exact(&net);
        }
    }

    fn cache_stays_exact(net: &Network) {
        let mut cache = RefreshCache::new(net);
        let mut b = Board::from_fen("r3k2r/pppq1ppp/2npbn2/4p3/4P3/2NPBN2/PPPQ1PPP/R3K2R w KQkq - 0 1").unwrap();
        let mut pair = AccPair::from_board(net, &b);
        let mut seed = 12345u64;
        for _ in 0..300 {
            let moves = legal_moves(&b);
            if moves.is_empty() {
                break;
            }
            seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
            // Prefer king moves so the cache is exercised often.
            let kings: Vec<Move> = moves.iter().copied().filter(|m| piece_type(b.piece_at(m.from())) == KING).collect();
            let pool: &[Move] = if !kings.is_empty() && seed % 3 != 0 { &kings } else { moves.as_slice() };
            let m = pool[(seed >> 33) as usize % pool.len()];
            let child = b.make_move(m);
            let mut next = pair;
            pair.update_into(&mut next, net, &mut cache, &b, &child, m);
            let fresh = AccPair::from_board(net, &child);
            assert!(next.acc[0].vals == fresh.acc[0].vals && next.acc[1].vals == fresh.acc[1].vals, "{m}");
            b = child;
            pair = next;
        }
    }

    /// A legacy (256 hidden, single output) network must evaluate exactly
    /// as the old engine did.
    #[cfg(not(trinity_layers))]
    #[test]
    fn legacy_network_converts_exactly() {
        let bytes = random_bytes(0xbeef, LEGACY_BYTES, INPUTS * LEGACY_HIDDEN + LEGACY_HIDDEN);
        let raw: Vec<i32> = bytes.chunks_exact(2).map(|c| i32::from(i16::from_le_bytes([c[0], c[1]]))).collect();
        let net = Network::from_bytes(&bytes).unwrap();
        let fens = [
            "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
            "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R b KQkq - 0 1",
            "8/8/8/2k5/3Pp3/8/8/4K2R b K d3 0 1",
        ];
        for fen in fens {
            let b = Board::from_fen(fen).unwrap();
            // The old engine's integer arithmetic, straight from the file.
            let h = LEGACY_HIDDEN;
            let mut acc = [[0i32; LEGACY_HIDDEN]; 2];
            for persp in [WHITE, BLACK] {
                for i in 0..h {
                    acc[persp][i] = raw[INPUTS * h + i];
                }
                for sq in Bits(b.occupied()) {
                    let f = feature(persp, (0, 0), b.piece_at(sq), sq);
                    for i in 0..h {
                        acc[persp][i] += raw[f * h + i];
                    }
                }
            }
            let out_w = &raw[INPUTS * h + h..];
            let mut sum = 0;
            for (k, persp) in [b.stm, b.stm ^ 1].into_iter().enumerate() {
                for i in 0..h {
                    let v = acc[persp][i].clamp(0, QA);
                    sum += v * v * out_w[k * h + i];
                }
            }
            let expected = (sum / QA + out_w[2 * h]) * SCALE / (QA * QB);
            let pair = AccPair::from_board(&net, &b);
            assert_eq!(evaluate(&net, &pair, &b), expected, "{fen}");
        }
    }

    /// The embedded network read in place holds the same numbers as a copy
    /// made of it, and it is the file's own memory, not a copy.
    #[cfg(trinity_net)]
    #[test]
    fn embedded_network_is_read_in_place() {
        let net = network().unwrap();
        let start = EMBEDDED.0.as_ptr() as usize;
        assert_eq!(net.weights as *const Weights as usize, start);
        let copy = Network::from_bytes(&EMBEDDED.0).unwrap();
        assert!(net.bucketed == copy.bucketed && net.one_byte() == copy.one_byte());
        let same = |a: &Accumulator, b: &Accumulator| a.vals == b.vals;
        assert!(net.weights.feature_weights.iter().zip(&copy.weights.feature_weights).all(|(a, b)| same(a, b)));
        assert!(same(&net.weights.feature_bias, &copy.weights.feature_bias));
        #[cfg(not(trinity_layers))]
        assert!(net.weights.output_weights == copy.weights.output_weights);
        #[cfg(not(trinity_layers))]
        assert!(net.weights.output_bias == copy.weights.output_bias);
        #[cfg(trinity_layers)]
        assert!(net.weights.small == copy.weights.small);
    }

    #[test]
    fn rejects_wrong_size() {
        assert!(Network::from_bytes(&[0u8; 1000]).is_err());
    }

    /// The output layer gives exactly the plain formula's result, including
    /// the extreme values (accumulators far outside 0..QA, weights +-127).
    #[test]
    fn screlu_dot_matches_plain_formula() {
        let mut s = 0x9e37_79b9_7f4a_7c15u64;
        let mut next = || {
            s ^= s << 13;
            s ^= s >> 7;
            s ^= s << 17;
            s
        };
        for round in 0..200 {
            let mut acc = [0i16; HIDDEN];
            let mut w = vec![0i16; HIDDEN];
            for i in 0..HIDDEN {
                acc[i] = match round % 3 {
                    0 => next() as i16,
                    1 => QA as i16,
                    _ => (next() % 400) as i16 - 100,
                };
                w[i] = if round % 3 == 1 { 127 } else { (next() % 255) as i16 - 127 };
            }
            let plain: i32 = acc.iter().zip(&w).map(|(&a, &w)| {
                let v = i32::from(a.clamp(0, QA as i16));
                v * v * i32::from(w)
            }).sum();
            assert_eq!(screlu_dot(&acc, &w), plain, "round {round}");
        }
    }
}

#[cfg(test)]
mod speed_probe {
    use super::*;
    use crate::board::Board;
    use crate::movegen;
    use std::time::Instant;

    /// Prints the cost of one evaluate() and one update_into() call, to
    /// compare with the time per node of `bench`. Run with
    /// `cargo test --release speed_probe -- --nocapture`.
    #[test]
    #[ignore = "timing only: cargo test --release speed_probe -- --ignored --nocapture"]
    fn speed_probe() {
        let Some(net) = network() else { return };
        let b = Board::from_fen("r1bq1rk1/pp2bppp/2n1pn2/3p4/2PP4/2N1PN2/PP3PPP/R2QKB1R w KQ - 0 8").unwrap();
        let pair = AccPair::from_board(net, &b);
        let n = 2_000_000;
        let t = Instant::now();
        let mut s = 0i64;
        for i in 0..n {
            s += evaluate(net, &pair, &b) as i64 + (i & 1) as i64;
        }
        let eval_ns = t.elapsed().as_nanos() as f64 / n as f64;
        let moves = movegen::legal_moves(&b);
        let mut cache = RefreshCache::new(net);
        let mut out = AccPair::from_board(net, &b);
        let t = Instant::now();
        let mut k = 0;
        for i in 0..n {
            let m = moves.as_slice()[i % moves.len()];
            let after = b.make_move(m);
            pair.update_into(&mut out, net, &mut cache, &b, &after, m);
            k += out.acc[0].vals[0] as i64;
        }
        let upd_ns = t.elapsed().as_nanos() as f64 / n as f64;
        let t = Instant::now();
        for i in 0..n {
            let m = moves.as_slice()[i % moves.len()];
            let after = b.make_move(m);
            k += after.hash as i64 & 1;
        }
        let mk_ns = t.elapsed().as_nanos() as f64 / n as f64;
        println!("SPEEDPROBE evaluate {eval_ns:.0} ns, make_move+update {upd_ns:.0} ns, make_move alone {mk_ns:.0} ns (s={s} k={k})");
    }
}
