//! Two small layers between the network's first layer and its output, so
//! that what the first layer notices can be weighed together instead of
//! only being added up. Written from the description in words on the Chess
//! Programming Wiki, page NNUE, sections "Pairwise Multiplication",
//! "Multiple Layers" and "LayerStacks"
//! (https://www.chessprogramming.org/NNUE).
//!
//! For each side the first layer's numbers are limited to 0..1 and the
//! first half is multiplied with the second half, number by number. The
//! side to move's products and the other side's then go through
//! `HIDDEN -> SMALL_1 -> SMALL_2 -> 1`, each small layer followed by a
//! clipped square (SCReLU). The weights of all three steps are chosen by
//! the number of pieces on the board, as the output weights were.
//!
//! Everything is whole numbers, so every machine computes the same score.
//! What "1" is worth at each step:
//!   product   255 * 255 / 512                 = 127.00  (fits in 7 bits)
//!   layer 1   127.00 * 64                     = 8128.1
//!   squared   8128.1^2 / 2^13                 = 8064.7
//!   layer 2   8064.7 * 1024, then / 1024      = 8064.7
//!   squared   8064.7^2 / 2^13                 = 7939.4
//!   output    7939.4 * 1024                   = 8129930

use super::{HIDDEN, OUTPUT_BUCKETS, SCALE, SMALL_1, SMALL_2};

/// Numbers in the file after the first layer. In this order, each for all
/// piece-count buckets before the next begins: layer 1's weights (output by
/// output: `HIDDEN` weights each, the side to move's half first) and
/// biases, layer 2's weights and biases, the output's weights and biases.
pub const FILE_NUMBERS: usize = OUTPUT_BUCKETS * ((HIDDEN + 1) * SMALL_1 + (SMALL_1 + 1) * SMALL_2 + (SMALL_2 + 1));

/// How the file's numbers are rounded: layer 1's weights in 1/64, the other
/// weights in 1/1024, every bias in 1/8192.
const ONE_BIAS: f64 = 8192.0;
const ONE_1: f64 = 255.0 * 255.0 / 512.0 * 64.0;
const ONE_2: f64 = ONE_1 * ONE_1 / 8192.0 * 1024.0;
const ONE_OUT: f64 = (ONE_2 / 1024.0) * (ONE_2 / 1024.0) / 8192.0 * 1024.0;
/// The largest value a small layer's number is limited to (its "1").
const TOP_1: i32 = ONE_1 as i32;
const TOP_2: i32 = (ONE_2 / 1024.0) as i32;

/// Inputs of layer 1 are taken four at a time (four bytes, one 32-bit lane).
const GROUPS: usize = HIDDEN / 4;
/// The largest weight of layer 1, 0.99 in 1/64 (the trainer's limit). Four
/// products of at most 127 and such a weight fit in 16 bits (32004), so two
/// groups can be added up before they are widened to 32 bits. That makes
/// the plain walk over all groups faster than looking for the groups that
/// are zero and skipping them, until about 7 in 10 are (1 January 2027).
const LARGEST_1: i16 = 63;

#[repr(C, align(64))]
struct Bucket {
    /// Per group of four inputs, per output: the four weights.
    first: [[[i8; 4]; SMALL_1]; GROUPS],
    first_bias: [i32; SMALL_1],
    /// Per pair of inputs, per output: the two weights.
    second: [[[i16; 2]; SMALL_2]; SMALL_1 / 2],
    second_bias: [i32; SMALL_2],
    output: [i16; SMALL_2],
    output_bias: i32,
}

#[repr(C, align(64))]
pub struct Layers {
    buckets: [Bucket; OUTPUT_BUCKETS],
}

pub const BALLAST: u32 = 1;
pub const SKIP: u32 = 0;

/// Made-up weights for the speed experiment.
pub fn ballast() -> &'static Layers {
    static L: std::sync::OnceLock<Box<Layers>> = std::sync::OnceLock::new();
    L.get_or_init(|| {
        let mut s = 0x5eedu64;
        let v: Vec<i16> = (0..FILE_NUMBERS).map(|_| { s ^= s << 13; s ^= s >> 7; s ^= s << 17; ((s >> 20) % 61) as i16 - 30 }).collect();
        Layers::from_file(v.as_slice().try_into().unwrap())
    })
}

#[repr(C, align(64))]
struct Products([u8; HIDDEN]);

impl Layers {
    /// Arrange the file's numbers for `score`.
    pub fn from_file(file: &[i16; FILE_NUMBERS]) -> Box<Layers> {
        // SAFETY: made of whole numbers only, for which zero is valid;
        // allocated on the heap because it is large.
        let mut l: Box<Layers> = unsafe {
            let layout = std::alloc::Layout::new::<Layers>();
            let ptr = std::alloc::alloc_zeroed(layout) as *mut Layers;
            if ptr.is_null() {
                std::alloc::handle_alloc_error(layout);
            }
            Box::from_raw(ptr)
        };
        let mut next = file.iter().copied();
        let mut take = || next.next().unwrap();
        let bias = |v: i16, one: f64| (f64::from(v) * one / ONE_BIAS).round() as i32;
        for b in l.buckets.iter_mut() {
            for o in 0..SMALL_1 {
                for i in 0..HIDDEN {
                    let w = take();
                    assert!(w.abs() <= LARGEST_1, "the network's first small layer has a weight of {w}/64");
                    b.first[i / 4][o][i % 4] = w as i8;
                }
            }
        }
        for b in l.buckets.iter_mut() {
            b.first_bias.iter_mut().for_each(|v| *v = bias(take(), ONE_1));
        }
        for b in l.buckets.iter_mut() {
            for o in 0..SMALL_2 {
                for i in 0..SMALL_1 {
                    b.second[i / 2][o][i % 2] = take();
                }
            }
        }
        for b in l.buckets.iter_mut() {
            // 512: half a unit of the division by 1024, to round to nearest.
            b.second_bias.iter_mut().for_each(|v| *v = bias(take(), ONE_2) + 512);
        }
        for b in l.buckets.iter_mut() {
            b.output.iter_mut().for_each(|v| *v = take());
        }
        for b in l.buckets.iter_mut() {
            b.output_bias = bias(take(), ONE_OUT);
        }
        l
    }

    /// The score for the side to move, whose first-layer numbers are `own`.
    #[inline(always)]
    pub fn score(&self, own: &[i16; HIDDEN], other: &[i16; HIDDEN], bucket: usize) -> i32 {
        let b = &self.buckets[bucket];
        #[cfg(all(target_arch = "x86_64", target_feature = "avx2"))]
        let sum = avx2::sum(b, own, other);
        #[cfg(not(all(target_arch = "x86_64", target_feature = "avx2")))]
        let sum = plain_sum(b, own, other);
        (i64::from(sum) * i64::from(SCALE) / ONE_OUT as i64) as i32
    }
}

/// The plain version of the arithmetic (and the yardstick of the other).
#[cfg_attr(all(target_arch = "x86_64", target_feature = "avx2", not(test)), allow(dead_code))]
fn plain_sum(b: &Bucket, own: &[i16; HIDDEN], other: &[i16; HIDDEN]) -> i32 {
    let mut p = Products([0; HIDDEN]);
    for (half, acc) in p.0.chunks_exact_mut(HIDDEN / 2).zip([own, other]) {
        for (i, v) in half.iter_mut().enumerate() {
            let (x, y) = (i32::from(acc[i].clamp(0, 255)), i32::from(acc[i + HIDDEN / 2].clamp(0, 255)));
            *v = ((x * y + 256) >> 9) as u8;
        }
    }
    let squared = |v: i32, top: i32| {
        let v = v.clamp(0, top);
        (v * v + 4096) >> 13
    };
    let mut one = b.first_bias;
    for (g, four) in p.0.chunks_exact(4).enumerate() {
        for (sum, w) in one.iter_mut().zip(&b.first[g]) {
            *sum += four.iter().zip(w).map(|(&x, &w)| i32::from(x) * i32::from(w)).sum::<i32>();
        }
    }
    let one = one.map(|v| squared(v, TOP_1));
    let mut two = b.second_bias;
    for (pair, inputs) in one.chunks_exact(2).enumerate() {
        for (sum, w) in two.iter_mut().zip(&b.second[pair]) {
            *sum += inputs[0] * i32::from(w[0]) + inputs[1] * i32::from(w[1]);
        }
    }
    let two = two.map(|v| squared(v >> 10, TOP_2));
    b.output_bias + two.iter().zip(&b.output).map(|(&x, &w)| x * i32::from(w)).sum::<i32>()
}

/// The same arithmetic with AVX2 instructions.
#[cfg(all(target_arch = "x86_64", target_feature = "avx2"))]
mod avx2 {
    use super::*;
    use std::arch::x86_64::*;

    // The loops below are written for exactly these sizes.
    const _: () = assert!((SMALL_1 == 8 || SMALL_1 == 16) && SMALL_2 == 32 && HIDDEN % 128 == 0);

    /// No sum can overflow: in layer 1 see `LARGEST_1`; layer 2 and the
    /// output add at most 32 products of 8064 and a weight that the
    /// trainer keeps under 2 (2048 in 1/1024).
    #[inline(always)]
    pub fn sum(b: &Bucket, own: &[i16; HIDDEN], other: &[i16; HIDDEN]) -> i32 {
        // SAFETY: AVX2 is enabled at compile time (cfg above); every read
        // and write stays inside the array it names, as the loop bounds
        // and the sizes asserted above show; unaligned forms are used
        // except for `Products`, which is aligned to 64 bytes.
        unsafe {
            let mut p = Products([0; HIDDEN]);
            let zero = _mm256_setzero_si256();
            let top = _mm256_set1_epi16(255);
            let read = |acc: &[i16; HIDDEN], i: usize| _mm256_loadu_si256(acc.as_ptr().add(i) as *const __m256i);
            // 16 products: (64x * y + 2^14) / 2^15 = (x * y + 256) / 512.
            // Only x needs its lower limit here: a negative y makes the
            // product negative, and packing to bytes turns that into zero.
            let products = |acc: &[i16; HIDDEN], i: usize| {
                let x = _mm256_min_epi16(_mm256_max_epi16(read(acc, i), zero), top);
                let y = _mm256_min_epi16(read(acc, i + HIDDEN / 2), top);
                _mm256_mulhrs_epi16(_mm256_slli_epi16(x, 6), y)
            };
            for (half, acc) in [own, other].into_iter().enumerate() {
                for i in (0..HIDDEN / 2).step_by(32) {
                    let v = _mm256_packus_epi16(products(acc, i), products(acc, i + 16));
                    let v = _mm256_permute4x64_epi64(v, 0b11_01_10_00);
                    _mm256_store_si256(p.0.as_mut_ptr().add(half * HIDDEN / 2 + i) as *mut __m256i, v);
                }
            }

            let ones = _mm256_set1_epi16(1);
            let mut s = [zero; SMALL_1 / 8];
            for (k, s) in s.iter_mut().enumerate() {
                *s = _mm256_loadu_si256(b.first_bias.as_ptr().add(8 * k) as *const __m256i);
            }
            let groups = p.0.as_ptr() as *const i32;
            for g in (0..GROUPS).step_by(2) {
                let (x, y) = (_mm256_set1_epi32(*groups.add(g)), _mm256_set1_epi32(*groups.add(g + 1)));
                let (v, w) = (b.first[g].as_ptr() as *const __m256i, b.first[g + 1].as_ptr() as *const __m256i);
                for (k, s) in s.iter_mut().enumerate() {
                    let two = _mm256_add_epi16(
                        _mm256_maddubs_epi16(x, _mm256_load_si256(v.add(k))),
                        _mm256_maddubs_epi16(y, _mm256_load_si256(w.add(k))),
                    );
                    *s = _mm256_add_epi32(*s, _mm256_madd_epi16(two, ones));
                }
            }

            // 16 numbers: limit to 0..top, square, divide by 2^13 (nearest).
            let squares = |lo: __m256i, hi: __m256i, top: i32| {
                let v = _mm256_permute4x64_epi64(_mm256_packs_epi32(lo, hi), 0b11_01_10_00);
                let v = _mm256_min_epi16(_mm256_max_epi16(v, zero), _mm256_set1_epi16(top as i16));
                let v = _mm256_slli_epi16(v, 1);
                _mm256_mulhrs_epi16(v, v)
            };
            // (With 8 numbers the second half is a copy and is not read.)
            let mut one = [0i32; 8];
            _mm256_storeu_si256(one.as_mut_ptr() as *mut __m256i, squares(s[0], s[SMALL_1 / 8 - 1], TOP_1));

            let mut t = [zero; 4];
            for (k, t) in t.iter_mut().enumerate() {
                *t = _mm256_loadu_si256(b.second_bias.as_ptr().add(8 * k) as *const __m256i);
            }
            for (pair, &x) in one[..SMALL_1 / 2].iter().enumerate() {
                let x = _mm256_set1_epi32(x);
                let w = b.second.as_ptr().add(pair) as *const __m256i;
                for (k, t) in t.iter_mut().enumerate() {
                    *t = _mm256_add_epi32(*t, _mm256_madd_epi16(x, _mm256_loadu_si256(w.add(k))));
                }
            }
            let t = t.map(|v| _mm256_srai_epi32(v, 10));
            let w = b.output.as_ptr() as *const __m256i;
            let sum = _mm256_add_epi32(
                _mm256_madd_epi16(squares(t[0], t[1], TOP_2), _mm256_loadu_si256(w)),
                _mm256_madd_epi16(squares(t[2], t[3], TOP_2), _mm256_loadu_si256(w.add(1))),
            );
            let half = _mm_add_epi32(_mm256_castsi256_si128(sum), _mm256_extracti128_si256(sum, 1));
            let quad = _mm_add_epi32(half, _mm_shuffle_epi32(half, 0b01_00_11_10));
            b.output_bias + _mm_cvtsi128_si32(_mm_add_epi32(quad, _mm_shuffle_epi32(quad, 0b10_11_00_01)))
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    struct Random(u64);
    impl Random {
        fn up_to(&mut self, n: u64) -> i16 {
            self.0 ^= self.0 << 13;
            self.0 ^= self.0 >> 7;
            self.0 ^= self.0 << 17;
            ((self.0 >> 20) % (2 * n + 1)) as i16 - n as i16
        }
    }

    /// Random numbers of the size `limit` allows, in the file's order.
    fn random_file(r: &mut Random, limits: [u64; 6]) -> Box<[i16; FILE_NUMBERS]> {
        let sizes = [HIDDEN * SMALL_1, SMALL_1, SMALL_1 * SMALL_2, SMALL_2, SMALL_2, 1];
        let mut v = Vec::with_capacity(FILE_NUMBERS);
        for (size, limit) in sizes.into_iter().zip(limits) {
            v.extend((0..OUTPUT_BUCKETS * size).map(|_| r.up_to(limit)));
        }
        v.into_boxed_slice().try_into().unwrap()
    }

    fn sides(r: &mut Random, sleepy: u64) -> [[i16; HIDDEN]; 2] {
        [0, 1].map(|_| std::array::from_fn(|_| if r.up_to(50) as i64 + 50 < sleepy as i64 { -5 } else { r.up_to(400) }))
    }

    /// Straight from the description, in floating point, file order and all.
    fn reference(file: &[i16; FILE_NUMBERS], own: &[i16; HIDDEN], other: &[i16; HIDDEN], bucket: usize) -> f64 {
        let unit = |v: i16| f64::from(v.clamp(0, 255)) / 255.0;
        let square = |v: f64| v.clamp(0.0, 1.0).powi(2);
        let mut x: Vec<f64> = Vec::new();
        for acc in [own, other] {
            x.extend((0..HIDDEN / 2).map(|i| unit(acc[i]) * unit(acc[i + HIDDEN / 2])));
        }
        let mut at = 0;
        for (outputs, one) in [(SMALL_1, 64.0), (SMALL_2, 1024.0), (1, 1024.0)] {
            let weights = at + bucket * outputs * x.len();
            let biases = at + OUTPUT_BUCKETS * outputs * x.len() + bucket * outputs;
            at += OUTPUT_BUCKETS * outputs * (x.len() + 1);
            let y: Vec<f64> = (0..outputs)
                .map(|o| {
                    let w = &file[weights + o * x.len()..][..x.len()];
                    f64::from(file[biases + o]) / 8192.0
                        + x.iter().zip(w).map(|(x, &w)| x * f64::from(w) / one).sum::<f64>()
                })
                .collect();
            x = if outputs == 1 { y } else { y.into_iter().map(square).collect() };
        }
        assert_eq!(at, FILE_NUMBERS);
        x[0] * f64::from(SCALE)
    }

    /// Rounding may move a score by a few hundredths of a pawn, but not to
    /// one side.
    #[test]
    fn close_to_the_description() {
        let mut r = Random(0x1a7e5);
        let (mut sum, mut size, mut n) = (0.0, 0.0, 0.0);
        for round in 0..100 {
            let file = random_file(&mut r, [4, 6000, 900, 6000, 2000, 6000]);
            let l = Layers::from_file(&file);
            let [own, other] = sides(&mut r, 40 + round % 50);
            for bucket in 0..OUTPUT_BUCKETS {
                let f = reference(&file, &own, &other, bucket);
                let gap = f64::from(l.score(&own, &other, bucket)) - f;
                assert!(gap.abs() <= 12.0 + f.abs() * 0.01, "gap {gap:.1} at {f:.1}");
                (sum, size, n) = (sum + gap, size + gap.abs(), n + 1.0);
            }
        }
        println!("mean gap {:.2}, mean size {:.2}", sum / n, size / n);
        assert!((sum / n).abs() <= 0.5 && size / n <= 2.5, "mean gap {:.2}, mean size {:.2}", sum / n, size / n);
    }

    /// The fast version equals the plain one, at the largest weights too
    /// (also with every one of them, and every product, at its limit).
    #[test]
    fn fast_equals_plain() {
        let mut r = Random(0xfa57);
        for round in 0..200 {
            let big = [LARGEST_1 as u64, 16220, 2028, 16220, 2028, 16220];
            let mut file = random_file(&mut r, if round % 2 == 0 { big } else { [6, 9000, 700, 9000, 900, 9000] });
            if round % 20 == 0 {
                let top = if round % 40 == 0 { LARGEST_1 } else { -LARGEST_1 };
                file[..OUTPUT_BUCKETS * HIDDEN * SMALL_1].fill(top);
            }
            let l = Layers::from_file(&file);
            let [own, other] = if round % 10 == 0 { [[300; HIDDEN]; 2] } else { sides(&mut r, round % 101) };
            for (bucket, b) in l.buckets.iter().enumerate() {
                let plain = i64::from(plain_sum(b, &own, &other)) * i64::from(SCALE) / ONE_OUT as i64;
                assert_eq!(i64::from(l.score(&own, &other, bucket)), plain);
            }
        }
    }
}
