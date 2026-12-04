//! `trinity rescore`: teacher-student re-scoring (Ayman, 3 December 2026:
//! "lets start teacher-student"; ESTIMATES.md, "Plan after 1.2", table B).
//!
//! Reads converted training positions (bulletformat, 32 bytes each),
//! evaluates each with THIS build's network (the teacher: this branch
//! carries the 2048-neuron network) and writes the same positions with the
//! score replaced by a blend of the old score and the teacher's. Pieces
//! and game result are left exactly as they are, and so is the order.
//!
//! The method is knowledge distillation: G. Hinton, O. Vinyals, J. Dean,
//! "Distilling the Knowledge in a Neural Network", 2015,
//! https://arxiv.org/abs/1503.02531 . A small network is trained on the
//! judgement of a larger one instead of (here: together with) the
//! original labels.
//!
//! The input is only read; the output is a new file. Nothing is deleted.

use std::fs::File;
use std::io::{BufWriter, Write};

use bulletformat::{BulletFormat, ChessBoard};

use crate::nnue;
use crate::select::{read_chunk, to_board, CHUNK};

/// Scores stay inside this range (the data's own scores do).
const SCORE_LIMIT: i32 = 32_000;
/// Only scores this small enter the "how alike" figures: beyond it both
/// numbers just say "won".
const COMPARE_LIMIT: i32 = 1_500;

/// What a run found, for the report.
#[derive(Clone, Copy, Default, Debug, PartialEq)]
pub struct Stats {
    pub positions: u64,
    /// Records whose board could not be rebuilt (kept unchanged).
    pub unreadable: u64,
    /// Over positions where both scores are within COMPARE_LIMIT:
    pub compared: u64,
    sum_old: f64,
    sum_new: f64,
    sum_old2: f64,
    sum_new2: f64,
    sum_prod: f64,
    sum_abs_diff: f64,
    /// Old score and teacher's score on opposite sides of zero, both
    /// beyond 100.
    pub opposite: u64,
}

impl Stats {
    fn add(&mut self, o: &Stats) {
        self.positions += o.positions;
        self.unreadable += o.unreadable;
        self.compared += o.compared;
        self.sum_old += o.sum_old;
        self.sum_new += o.sum_new;
        self.sum_old2 += o.sum_old2;
        self.sum_new2 += o.sum_new2;
        self.sum_prod += o.sum_prod;
        self.sum_abs_diff += o.sum_abs_diff;
        self.opposite += o.opposite;
    }

    /// Mean distance between the old score and the teacher's, centipawns.
    pub fn mean_abs_diff(&self) -> f64 {
        self.sum_abs_diff / self.compared.max(1) as f64
    }

    /// How alike the two scores are, from -1 to 1.
    pub fn correlation(&self) -> f64 {
        let n = self.compared.max(1) as f64;
        let cov = self.sum_prod / n - (self.sum_old / n) * (self.sum_new / n);
        let var_old = self.sum_old2 / n - (self.sum_old / n).powi(2);
        let var_new = self.sum_new2 / n - (self.sum_new / n).powi(2);
        if var_old <= 0.0 || var_new <= 0.0 {
            return 0.0;
        }
        cov / (var_old * var_new).sqrt()
    }
}

/// The teacher's score for a record, from the side to move's point of view
/// (as the record's own score is), in the units of the data.
fn teacher_score(net: &nnue::Network, rec: &ChessBoard) -> Option<i32> {
    let b = to_board(rec)?;
    Some(nnue::evaluate(net, &nnue::AccPair::from_board(net, &b), &b))
}

/// `blend` hundredths of the teacher's score and the rest of the old one,
/// rounded to the nearest whole number.
fn blended(old: i32, teacher: i32, blend: i32) -> i16 {
    let x = blend * teacher + (100 - blend) * old;
    let rounded = if x >= 0 { (x + 50) / 100 } else { (x - 50) / 100 };
    rounded.clamp(-SCORE_LIMIT, SCORE_LIMIT) as i16
}

fn rescore_slice(net: &nnue::Network, recs: &mut [ChessBoard], blend: i32) -> Stats {
    let mut st = Stats::default();
    for rec in recs.iter_mut() {
        st.positions += 1;
        let old = i32::from(rec.score);
        let Some(teacher) = teacher_score(net, rec) else {
            st.unreadable += 1;
            continue;
        };
        if old.abs() <= COMPARE_LIMIT && teacher.abs() <= COMPARE_LIMIT {
            st.compared += 1;
            let (o, t) = (f64::from(old), f64::from(teacher));
            st.sum_old += o;
            st.sum_new += t;
            st.sum_old2 += o * o;
            st.sum_new2 += t * t;
            st.sum_prod += o * t;
            st.sum_abs_diff += (o - t).abs();
            if (old > 100 && teacher < -100) || (old < -100 && teacher > 100) {
                st.opposite += 1;
            }
        }
        rec.score = blended(old, teacher, blend);
    }
    st
}

/// Re-score `input` into `output`. `blend`: 0 keeps the old scores, 100
/// takes the teacher's alone. `max_positions`: 0 for the whole file.
pub fn run(input: &str, output: &str, blend: i32, threads: usize, max_positions: u64) -> Result<Stats, String> {
    if !(0..=100).contains(&blend) {
        return Err("the blend must be between 0 and 100".into());
    }
    if std::path::Path::new(input) == std::path::Path::new(output) {
        return Err("the output must be a different file from the input".into());
    }
    let net = nnue::network().ok_or("this build has no network")?;
    let mut file = File::open(input).map_err(|e| format!("cannot open {input}: {e}"))?;
    let size = file.metadata().map(|m| m.len()).unwrap_or(0);
    if size % 32 != 0 {
        return Err(format!("{input} is not a whole number of 32-byte positions ({size} bytes)"));
    }
    let total = if max_positions > 0 { (size / 32).min(max_positions) } else { size / 32 };
    let mut writer =
        BufWriter::with_capacity(1 << 22, File::create(output).map_err(|e| format!("cannot create {output}: {e}"))?);
    let threads = threads.max(1);
    let mut stats = Stats::default();
    let mut buf = Vec::with_capacity(CHUNK);
    let start = std::time::Instant::now();
    let mut next_report = 50 * CHUNK as u64;
    while stats.positions < total {
        let mut n = read_chunk(&mut file, &mut buf);
        if n == 0 {
            break;
        }
        if stats.positions + n as u64 > total {
            n = (total - stats.positions) as usize;
            buf.truncate(n);
        }
        let per = n.div_ceil(threads);
        let parts: Vec<Stats> = std::thread::scope(|s| {
            let handles: Vec<_> =
                buf.chunks_mut(per).map(|recs| s.spawn(move || rescore_slice(net, recs, blend))).collect();
            handles.into_iter().map(|h| h.join().expect("a worker failed")).collect()
        });
        for p in &parts {
            stats.add(p);
        }
        ChessBoard::write_to_bin(&mut writer, &buf).map_err(|e| format!("writing {output}: {e}"))?;
        if stats.positions >= next_report {
            next_report += 50 * CHUNK as u64;
            println!(
                "re-scored {} of {} positions ({:.0} per second)",
                stats.positions,
                total,
                stats.positions as f64 / start.elapsed().as_secs_f64()
            );
        }
    }
    writer.flush().map_err(|e| format!("writing {output}: {e}"))?;
    drop(writer);
    let written = std::fs::metadata(output).map(|m| m.len()).unwrap_or(0);
    if written != stats.positions * 32 || stats.positions != total {
        return Err(format!("{output}: {} bytes written for {} positions of {total} expected", written, stats.positions));
    }
    // One line a script can read.
    println!(
        "RESCORED positions {} unreadable {} blend {} compared {} mean_abs_diff {:.1} correlation {:.4} opposite {} seconds {:.0}",
        stats.positions,
        stats.unreadable,
        blend,
        stats.compared,
        stats.mean_abs_diff(),
        stats.correlation(),
        stats.opposite,
        start.elapsed().as_secs_f64()
    );
    Ok(stats)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::board::Board;
    use crate::datagen::to_bullet;

    const FENS: [&str; 5] = [
        "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
        "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R b KQkq - 0 1",
        "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 b - - 0 1",
        "r4rk1/4qppp/b1p1p3/R1PnN3/8/Q5P1/4PPBP/4K2R b K - 0 20",
        "8/5pk1/6p1/8/3RP3/6P1/5PK1/3r4 w - - 0 1",
    ];

    fn sample(copies: usize) -> Vec<ChessBoard> {
        let mut out = Vec::new();
        for i in 0..copies {
            for (k, fen) in FENS.iter().enumerate() {
                let b = Board::from_fen(fen).unwrap();
                let score = (k as i32 * 137 - 250) + i as i32 % 7;
                out.push(to_bullet(&b, score, [1.0, 0.5, 0.0][(i + k) % 3]));
            }
        }
        out
    }

    fn write(path: &std::path::Path, recs: &[ChessBoard]) {
        let mut w = BufWriter::new(File::create(path).unwrap());
        ChessBoard::write_to_bin(&mut w, recs).unwrap();
        w.flush().unwrap();
    }

    fn read(path: &std::path::Path) -> Vec<ChessBoard> {
        let bytes = std::fs::read(path).unwrap();
        assert_eq!(bytes.len() % 32, 0);
        bytes
            .chunks(32)
            .map(|c| {
                let mut r = ChessBoard::default();
                // SAFETY: ChessBoard is repr(C), 32 bytes, valid for any bit pattern.
                unsafe { std::ptr::copy_nonoverlapping(c.as_ptr(), &mut r as *mut ChessBoard as *mut u8, 32) };
                r
            })
            .collect()
    }

    #[test]
    fn blend_rounds_and_stays_in_range() {
        assert_eq!(blended(100, 200, 50), 150);
        assert_eq!(blended(100, 201, 50), 151); // 150.5 rounds away from zero
        assert_eq!(blended(-100, -201, 50), -151);
        assert_eq!(blended(123, -456, 0), 123);
        assert_eq!(blended(123, -456, 100), -456);
        assert_eq!(blended(32_000, 100_000, 100), 32_000);
        assert_eq!(blended(-32_000, -100_000, 100), -32_000);
    }

    /// The whole path on a small file: same positions in the same order,
    /// same results, scores exactly the blend; blend 0 changes nothing.
    #[test]
    fn rescoring_changes_only_the_score() {
        let Some(net) = nnue::network() else { return };
        let dir = std::env::temp_dir().join(format!("trinity-rescore-test-{}", std::process::id()));
        std::fs::create_dir_all(&dir).unwrap();
        let (input, same, half, full) = (dir.join("in.data"), dir.join("b0.data"), dir.join("b50.data"), dir.join("b100.data"));
        let recs = sample(700);
        write(&input, &recs);
        let s = |p: &std::path::Path| p.to_str().unwrap().to_string();

        let st0 = run(&s(&input), &s(&same), 0, 3, 0).unwrap();
        assert_eq!(st0.positions, recs.len() as u64);
        assert_eq!(st0.unreadable, 0);
        assert_eq!(std::fs::read(&input).unwrap(), std::fs::read(&same).unwrap(), "blend 0 must copy the file");

        run(&s(&input), &s(&half), 50, 2, 0).unwrap();
        run(&s(&input), &s(&full), 100, 4, 0).unwrap();
        let (h, f) = (read(&half), read(&full));
        assert_eq!(h.len(), recs.len());
        for ((old, half), full) in recs.iter().zip(&h).zip(&f) {
            let teacher = teacher_score(net, old).unwrap();
            assert_eq!(half.score, blended(i32::from(old.score), teacher, 50));
            assert_eq!(i32::from(full.score), teacher.clamp(-SCORE_LIMIT, SCORE_LIMIT));
            for new in [half, full] {
                let mut restored = *new;
                restored.score = old.score;
                assert_eq!(restored, *old, "only the score may change");
            }
        }

        // A part of the file only.
        let part = dir.join("part.data");
        let stp = run(&s(&input), &s(&part), 50, 2, 1000).unwrap();
        assert_eq!(stp.positions, 1000);
        assert_eq!(read(&part), h[..1000]);

        // The output may not be the input.
        assert!(run(&s(&input), &s(&input), 50, 1, 0).is_err());
        std::fs::remove_dir_all(&dir).ok();
    }
}
