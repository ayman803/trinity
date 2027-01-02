//! Trains Trinity's NNUE with the bullet library.
//!
//! Network: (768x8 -> 512)x2 -> 1 with SCReLU, 8 king input buckets
//! (horizontally mirrored; 16 with TRINITY_KING_BUCKETS=16) and 8 output
//! buckets chosen by piece count. The
//! sizes, bucket layout and quantisation constants below MUST match
//! `src/nnue.rs` in the engine.
//!
//! The input layer is trained as a shared part (`l0f`, the "factoriser",
//! the same for every king bucket) plus a per-bucket part (`l0w`); the saved
//! network contains their sum.
//!
//! Usage:
//!   trinity-trainer <shuffled data file> [superbatches] [name]
//!       Train from scratch on our own self-play data (bulletformat).
//!   trinity-trainer convert <file.binpack> <out.data> [max positions] [skip]
//!       Convert a Stockfish-format binpack (such as the Lc0-derived
//!       datasets) to bulletformat, keeping only useful positions.
//!   trinity-trainer finetune <checkpoint dir> <superbatches> <name> <shuffled data file> [start lr]
//!       Continue training a finished network on other data (the converted
//!       Lc0 data), as the Stockfish team advises: first learn from our own
//!       data, then refine on the stronger data. A checkpoint of the older
//!       network without king buckets is accepted too: its input weights
//!       become the shared part and the per-bucket parts start at zero, so
//!       training starts from (almost exactly) the old network.
//!   trinity-trainer part <planned total> <stop at> <name> <start lr> <wdl> <checkpoint dir or -> <data files...>
//!       One part of a from-scratch run planned as <planned total>
//!       superbatches (resumable training, 12 November 2026): from random
//!       weights ("-") or from a checkpoint <dir>/<name>-<N> of the same
//!       network (weights and the optimiser's running averages), it trains
//!       superbatches N+1 to <stop at> on the same data order and the same
//!       cosine learning rate (to 1% of <start lr> at <planned total>) as
//!       one uninterrupted run. `part T T <name> ... -` is `scratch T`.
//!       With <stop at> beyond <planned total> it continues at the final
//!       (1%) learning rate (the lowlr-tail experiment).
//!   trinity-trainer compare <checkpoint a> <checkpoint b>
//!       How far apart two checkpoints' weights are (checks a resumed run).
//! With the environment variable TRINITY_SAVE_EVERY (for example 10) a
//! from-scratch or resumable run is saved that often instead of every 50
//! superbatches.
//! With the environment variable TRINITY_LAYERS=16 (or 8) the network has
//! two small layers (16 or 8, and 32 numbers) between the first layer and the output, and
//! the first layer's halves are multiplied with each other; see
//! `src/layers.rs` in the engine, which the sizes and the rounding here
//! MUST match.
//!
//! With the environment variable TRINITY_L0_CLIP (for example 0.249) the
//! first-layer weights are kept small enough to fit in one byte each
//! (see the comment where the optimiser is set up).
//! Output: checkpoints/<name>-<N>/quantised.bin  (copy it to nets/default.nnue)

use std::{
    fs::File,
    io::{BufReader, BufWriter, Write},
};

use bulletformat::{BulletFormat, ChessBoard};
use sfbinpack::{
    CompressedTrainingDataEntryReader, TrainingDataEntry,
    chess::{color::Color, r#move::MoveType, piecetype::PieceType},
};

use bullet_lib::{
    game::{
        inputs::{ChessBucketsMirrored, get_num_buckets},
        outputs::MaterialCount,
    },
    nn::{
        InitSettings, Shape,
        optimiser::{AdamW, AdamWParams},
    },
    trainer::{
        save::SavedFormat,
        schedule::{TrainingSchedule, TrainingSteps, lr, wdl},
        settings::LocalSettings,
    },
    value::{ValueTrainerBuilder, loader},
};

/// Hidden layer size: 512 unless the environment variable TRINITY_HIDDEN
/// says otherwise (1024 is the other size the engine supports).
fn hidden_size() -> usize {
    std::env::var("TRINITY_HIDDEN").ok().and_then(|v| v.parse().ok()).unwrap_or(512)
}
const OUTPUT_BUCKETS: usize = 8;
const SCALE: i32 = 400;
const QA: i16 = 255;
const QB: i16 = 64;
/// The second small layer's size, and the small layers' rounding.
const SMALL_2: usize = 32;
const SMALL_WEIGHT: i16 = 1024;
const SMALL_BIAS: i16 = 8192;

/// King bucket per own-king square (seen from its side, mirrored onto files
/// a-d; index = rank * 4 + file). MUST match `KING_BUCKET_LAYOUT` in
/// `src/nnue.rs`.
#[rustfmt::skip]
const KING_BUCKET_LAYOUT_8: [usize; 32] = [
    0, 1, 2, 3,
    4, 4, 5, 5,
    6, 6, 6, 6,
    6, 6, 6, 6,
    7, 7, 7, 7,
    7, 7, 7, 7,
    7, 7, 7, 7,
    7, 7, 7, 7,
];
/// The finer 16-bucket layout (the engine picks it from the network file's
/// size); each of its buckets lies inside one bucket of the 8-bucket layout.
#[rustfmt::skip]
const KING_BUCKET_LAYOUT_16: [usize; 32] = [
     0,  1,  2,  3,
     4,  5,  6,  7,
     8,  8,  9,  9,
    10, 10, 11, 11,
    12, 12, 13, 13,
    12, 12, 13, 13,
    14, 14, 15, 15,
    14, 14, 15, 15,
];

/// The king bucket layout: 8 buckets unless the environment variable
/// TRINITY_KING_BUCKETS is 16.
fn king_bucket_layout() -> [usize; 32] {
    match std::env::var("TRINITY_KING_BUCKETS").ok().as_deref() {
        Some("16") => KING_BUCKET_LAYOUT_16,
        _ => KING_BUCKET_LAYOUT_8,
    }
}

/// Weights file format used in bullet checkpoints: per tensor, its name and
/// a newline, its length as a little-endian u64, then f32 values.
fn read_weights(path: &str) -> Vec<(String, Vec<f32>)> {
    let bytes = std::fs::read(path).unwrap_or_else(|e| panic!("cannot read {path}: {e}"));
    let mut out = Vec::new();
    let mut i = 0;
    while i < bytes.len() {
        let nl = bytes[i..].iter().position(|&c| c == b'\n').expect("bad weights file") + i;
        let name = String::from_utf8_lossy(&bytes[i..nl]).into_owned();
        let len = u64::from_le_bytes(bytes[nl + 1..nl + 9].try_into().unwrap()) as usize;
        let start = nl + 9;
        let vals =
            bytes[start..start + 4 * len].chunks_exact(4).map(|c| f32::from_le_bytes(c.try_into().unwrap())).collect();
        out.push((name, vals));
        i = start + 4 * len;
    }
    out
}

fn write_weights(path: &str, weights: &[(String, Vec<f32>)]) {
    let mut buf = Vec::new();
    for (name, vals) in weights {
        buf.extend_from_slice(name.as_bytes());
        buf.push(b'\n');
        buf.extend_from_slice(&(vals.len() as u64).to_le_bytes());
        for v in vals {
            buf.extend_from_slice(&v.to_le_bytes());
        }
    }
    std::fs::write(path, buf).unwrap_or_else(|e| panic!("cannot write {path}: {e}"));
}

/// If `checkpoint` holds a network without king buckets, write a weights
/// file for the bucketed network that starts from it (old input weights as
/// the shared part, per-bucket parts zero) and return its path.
fn warm_start_weights(checkpoint: &str) -> Option<String> {
    let old = read_weights(&format!("{checkpoint}/optimiser_state/weights.bin"));
    if old.iter().any(|(name, _)| name == "l0f") {
        return None;
    }
    let mut new = Vec::new();
    for (name, vals) in old {
        if name == "l0w" {
            assert_eq!(vals.len(), 768 * hidden_size(), "unexpected input layer size in {checkpoint}");
            new.push(("l0w".to_string(), vec![0.0; vals.len() * get_num_buckets(&king_bucket_layout())]));
            new.push(("l0f".to_string(), vals));
        } else {
            new.push((name, vals));
        }
    }
    let path = format!("{checkpoint}/king-bucket-start.bin");
    write_weights(&path, &new);
    Some(path)
}

/// The superbatch a checkpoint folder `<name>-<N>` was saved at.
fn checkpoint_superbatch(checkpoint: &str) -> usize {
    let dir = checkpoint.trim_end_matches(['/', '\\']);
    let base = dir.rsplit(['/', '\\']).next().unwrap_or(dir);
    base.rsplit('-').next().and_then(|n| n.parse().ok()).unwrap_or_else(|| {
        eprintln!("{checkpoint} is not a checkpoint folder (<name>-<superbatch>)");
        std::process::exit(1)
    })
}

fn usage() -> ! {
    eprintln!("usage: trinity-trainer <shuffled data file> [superbatches] [name]");
    eprintln!("       trinity-trainer convert <file.binpack> <out.data> [max positions] [skip]");
    eprintln!("       trinity-trainer convert-chunks <file.binpack> <out prefix> <chunks> <positions per chunk>");
    eprintln!("       trinity-trainer scratch <superbatches> <name> <start lr> <wdl> <data files...>");
    eprintln!("       trinity-trainer finetune <checkpoint dir> <superbatches> <name> <shuffled data file> [start lr]");
    eprintln!("       trinity-trainer average <out file> <checkpoint dirs...>");
    eprintln!("       trinity-trainer part <planned total> <stop at> <name> <start lr> <wdl> <checkpoint dir or -> <data files...>");
    eprintln!("       trinity-trainer compare <checkpoint a> <checkpoint b>");
    std::process::exit(1);
}

/// Positions worth learning from in binpack data: past the opening, not in
/// check, a quiet best move (captures make the score unstable) and a score
/// that is not a mate.
fn binpack_filter(entry: &TrainingDataEntry) -> bool {
    entry.ply >= 16
        && !entry.pos.is_checked(entry.pos.side_to_move())
        && entry.score.unsigned_abs() <= 10_000
        && entry.mv.mtype() == MoveType::Normal
        && entry.pos.piece_at(entry.mv.to()).piece_type() == PieceType::None
}

/// Stockfish's internal score units per pawn in these datasets; scores are
/// rescaled to centipawns so they match our own data.
const SF_PAWN: i32 = 208;

/// Convert one binpack entry to bulletformat (white-relative score and
/// result), or None if it can't be represented.
fn convert_entry(entry: &TrainingDataEntry) -> Option<ChessBoard> {
    let pos = &entry.pos;
    let both = |pt| pos.pieces_bb_color(Color::White, pt).bits() | pos.pieces_bb_color(Color::Black, pt).bits();
    let bbs = [
        pos.pieces_bb(Color::White).bits(),
        pos.pieces_bb(Color::Black).bits(),
        both(PieceType::Pawn),
        both(PieceType::Knight),
        both(PieceType::Bishop),
        both(PieceType::Rook),
        both(PieceType::Queen),
        both(PieceType::King),
    ];
    let stm = usize::from(pos.side_to_move().ordinal());
    let mut score = i32::from(entry.score) * 100 / SF_PAWN;
    let mut result = f32::from(1 + entry.result) / 2.0;
    if stm == 1 {
        score = -score;
        result = 1.0 - result;
    }
    ChessBoard::from_raw(bbs, stm, score as i16, result).ok()
}

/// `skip`: number of entries at the start of the file to pass over, so a
/// later conversion can continue where an earlier one stopped.
fn convert(input: &str, output: &str, max: u64, skip: u64) {
    convert_into(input, &[output.to_string()], max, skip);
}

/// Convert into several files of `per_file` positions each (the last one may
/// hold fewer if the binpack ends), in one pass over the binpack.
fn convert_into(input: &str, outputs: &[String], per_file: u64, skip: u64) {
    let file = File::open(input).unwrap_or_else(|e| panic!("cannot open {input}: {e}"));
    let total = file.metadata().map(|m| m.len()).unwrap_or(0).max(1);
    let mut reader = CompressedTrainingDataEntryReader::new(BufReader::with_capacity(1 << 20, file))
        .unwrap_or_else(|e| panic!("{input} is not a valid binpack: {e:?}"));
    let create = |path: &str| BufWriter::with_capacity(1 << 22, File::create(path).expect("cannot create output"));
    let mut index = 0;
    let mut writer = create(&outputs[0]);
    let mut skipped = 0u64;
    while skipped < skip && reader.has_next() {
        reader.next();
        skipped += 1;
        if skipped % 100_000_000 == 0 {
            println!("skipped {skipped} of {skip} already used positions");
        }
    }
    let (mut seen, mut kept) = (0u64, 0u64);
    let mut buffer = Vec::with_capacity(1 << 16);
    let max = per_file.saturating_mul(outputs.len() as u64);
    while reader.has_next() && kept < max {
        let entry = reader.next();
        seen += 1;
        if binpack_filter(&entry) {
            if let Some(board) = convert_entry(&entry) {
                buffer.push(board);
                kept += 1;
            }
        }
        if buffer.len() == buffer.capacity() || (kept > 0 && kept % per_file == 0 && !buffer.is_empty()) {
            ChessBoard::write_to_bin(&mut writer, &buffer).expect("write failed");
            buffer.clear();
            if kept % per_file == 0 && kept < max && index + 1 < outputs.len() {
                writer.flush().expect("write failed");
                index += 1;
                writer = create(&outputs[index]);
                println!("file {} of {} written", index, outputs.len());
            }
        }
        if seen % 50_000_000 == 0 {
            println!(
                "read {seen} positions ({:.1}% of the file), kept {kept}",
                100.0 * reader.read_bytes() as f64 / total as f64
            );
        }
    }
    ChessBoard::write_to_bin(&mut writer, &buffer).expect("write failed");
    writer.flush().expect("write failed");
    println!("done: read {seen} positions, kept {kept} (stopped at file position {})", skipped + seen);
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let mode = args.get(1).map(String::as_str);
    if mode == Some("convert") {
        if args.len() < 4 {
            usage();
        }
        let max = args.get(4).map_or(u64::MAX, |m| m.parse().unwrap_or_else(|_| usage()));
        let skip = args.get(5).map_or(0, |m| m.parse().unwrap_or_else(|_| usage()));
        convert(&args[2], &args[3], max, skip);
        return;
    }
    if mode == Some("convert-chunks") {
        if args.len() < 6 {
            usage();
        }
        let chunks: usize = args[4].parse().unwrap_or_else(|_| usage());
        let per_chunk: u64 = args[5].parse().unwrap_or_else(|_| usage());
        let outputs: Vec<String> = (1..=chunks).map(|i| format!("{}-{i}.raw", args[3])).collect();
        convert_into(&args[2], &outputs, per_chunk, 0);
        return;
    }
    if mode == Some("compare") {
        // compare <checkpoint a> <checkpoint b>: largest and mean absolute
        // difference of the two checkpoints' weights, tensor by tensor and
        // overall, with the mean absolute weight for scale.
        if args.len() < 4 {
            usage();
        }
        let a = read_weights(&format!("{}/optimiser_state/weights.bin", args[2]));
        let b = read_weights(&format!("{}/optimiser_state/weights.bin", args[3]));
        assert_eq!(a.len(), b.len(), "checkpoints have different layouts");
        let (mut max, mut sum, mut size, mut count) = (0f32, 0f64, 0f64, 0usize);
        for ((name, x), (other, y)) in a.iter().zip(&b) {
            assert!(name == other && x.len() == y.len(), "checkpoints have different layouts");
            let m = x.iter().zip(y).map(|(p, q)| (p - q).abs()).fold(0f32, f32::max);
            let s: f64 = x.iter().zip(y).map(|(p, q)| f64::from((p - q).abs())).sum();
            println!("{name}: largest difference {m:.8}, mean {:.10}", s / x.len().max(1) as f64);
            max = max.max(m);
            sum += s;
            size += x.iter().map(|p| f64::from(p.abs())).sum::<f64>();
            count += x.len();
        }
        let n = count.max(1) as f64;
        println!("WEIGHTS: largest difference {max:.8}, mean difference {:.10}, mean weight {:.8}", sum / n, size / n);
        return;
    }
    let scratch = mode == Some("scratch");
    if scratch && args.len() < 7 {
        usage();
    }
    let part = mode == Some("part");
    if part && args.len() < 9 {
        usage();
    }
    let hidden = hidden_size();
    let layout = king_bucket_layout();
    let king_buckets = get_num_buckets(&layout);
    println!("Hidden layer size: {hidden}, king buckets: {king_buckets}");
    let finetune = mode == Some("finetune");
    // Hidden check: `kbcheck <old checkpoint> <out file>` saves the warm-started
    // king-bucket network without training (to verify the layout).
    let kbcheck = mode == Some("kbcheck");
    if args.len() < 2 || (finetune && args.len() < 6) || (mode == Some("average") && args.len() < 5) {
        usage();
    }

    // Random start of the weights: bullet's fixed default unless TRINITY_SEED
    // is set (the control run's new random start, 18 October).
    let seed = std::env::var("TRINITY_SEED").ok().and_then(|v| v.parse().ok()).unwrap_or(198_273_612);
    println!("Weight seed: {seed}");
    // Two small layers (1 January 2027). The idea is published in words
    // (Chess Programming Wiki, NNUE, "Pairwise Multiplication", "Multiple
    // Layers", "LayerStacks"); without the variable nothing changes.
    let layers: usize = match std::env::var("TRINITY_LAYERS").ok().as_deref() {
        None | Some("") | Some("0") => 0,
        Some("8") => 8,
        Some("16") => 16,
        Some(v) => panic!("TRINITY_LAYERS must be 0, 8 or 16, not {v}"),
    };
    println!("Small layers: {}", if layers > 0 { format!("{layers} and {SMALL_2}") } else { "none".to_string() });
    let mut format = vec![
        // Each bucket's weights = its own part + the shared part.
        SavedFormat::id("l0w")
            .transform(move |store, weights| {
                let shared = store.get("l0f").values.f32().repeat(king_buckets);
                weights.into_iter().zip(shared).map(|(a, b)| a + b).collect()
            })
            .round()
            .quantise::<i16>(QA),
        SavedFormat::id("l0b").round().quantise::<i16>(QA),
    ];
    // Transposed: all weights of one output number are stored together.
    if layers > 0 {
        format.extend([
            SavedFormat::id("l1w").round().quantise::<i16>(QB).transpose(),
            SavedFormat::id("l1b").round().quantise::<i16>(SMALL_BIAS),
            SavedFormat::id("l2w").round().quantise::<i16>(SMALL_WEIGHT).transpose(),
            SavedFormat::id("l2b").round().quantise::<i16>(SMALL_BIAS),
            SavedFormat::id("l3w").round().quantise::<i16>(SMALL_WEIGHT).transpose(),
            SavedFormat::id("l3b").round().quantise::<i16>(SMALL_BIAS),
        ]);
    } else {
        format.extend([
            SavedFormat::id("l1w").round().quantise::<i16>(QB).transpose(),
            SavedFormat::id("l1b").round().quantise::<i16>(QA * QB),
        ]);
    }
    let mut trainer = ValueTrainerBuilder::default()
        .seed(seed)
        .dual_perspective()
        .optimiser(AdamW)
        .inputs(ChessBucketsMirrored::new(layout))
        .output_buckets(MaterialCount::<OUTPUT_BUCKETS>)
        .save_format(&format)
        .loss_fn(|output, target| output.sigmoid().squared_error(target))
        .build(move |builder, stm_inputs, ntm_inputs, output_buckets| {
            let l0f = builder.new_weights("l0f", Shape::new(hidden, 768), InitSettings::Zeroed);
            let mut l0 = builder.new_affine("l0", 768 * king_buckets, hidden);
            l0.weights = l0.weights + l0f.repeat(king_buckets);
            if layers > 0 {
                let l1 = builder.new_affine("l1", hidden, OUTPUT_BUCKETS * layers);
                let l2 = builder.new_affine("l2", layers, OUTPUT_BUCKETS * SMALL_2);
                let l3 = builder.new_affine("l3", SMALL_2, OUTPUT_BUCKETS);
                // Each side: number i times number i + hidden / 2.
                let stm_products = l0.forward(stm_inputs).crelu().pairwise_mul();
                let ntm_products = l0.forward(ntm_inputs).crelu().pairwise_mul();
                let one = l1.forward(stm_products.concat(ntm_products)).select(output_buckets).screlu();
                let two = l2.forward(one).select(output_buckets).screlu();
                return l3.forward(two).select(output_buckets);
            }
            let l1 = builder.new_affine("l1", 2 * hidden, OUTPUT_BUCKETS);
            let stm_hidden = l0.forward(stm_inputs).screlu();
            let ntm_hidden = l0.forward(ntm_inputs).screlu();
            l1.forward(stm_hidden.concat(ntm_hidden)).select(output_buckets)
        });

    // Keep the sum of the shared and per-bucket parts within what the
    // quantised network can hold (the shared part may use the full range,
    // as the input weights of the older networks it starts from do).
    //
    // One-byte first layer (23 December 2026): with TRINITY_L0_CLIP set
    // (0.249), the shared part and the per-bucket part are each kept within
    // that limit, so every saved first-layer weight (their sum times QA, at
    // most 0.498 x 255 = 127) fits in one byte, and the engine can keep its
    // columns in half the memory. Without the variable nothing changes.
    let l0_clip = std::env::var("TRINITY_L0_CLIP").ok().and_then(|v| v.parse().ok());
    match l0_clip {
        Some(clip) => {
            trainer
                .optimiser
                .set_params_for_weight("l0w", AdamWParams { max_weight: clip, min_weight: -clip, ..Default::default() });
            trainer
                .optimiser
                .set_params_for_weight("l0f", AdamWParams { max_weight: clip, min_weight: -clip, ..Default::default() });
            println!("First-layer weights limited to +/- {clip} (the shared part and the per-bucket part each)");
        }
        None => trainer
            .optimiser
            .set_params_for_weight("l0w", AdamWParams { max_weight: 0.99, min_weight: -0.99, ..Default::default() }),
    }

    // The engine's whole numbers hold these weights only within +/- 1.98,
    // and layer 1's within +/- 0.99 (LARGEST_1 in src/layers.rs).
    if layers > 0 {
        trainer
            .optimiser
            .set_params_for_weight("l1w", AdamWParams { max_weight: 0.99, min_weight: -0.99, ..Default::default() });
        for id in ["l1b", "l2w", "l2b", "l3w", "l3b"] {
            trainer
                .optimiser
                .set_params_for_weight(id, AdamWParams { max_weight: 1.98, min_weight: -1.98, ..Default::default() });
        }
    }

    let settings = LocalSettings { threads: 4, test_set: None, output_directory: "checkpoints", batch_queue_size: 64 };
    let steps = |superbatches: usize| TrainingSteps {
        batch_size: 16_384,
        batches_per_superbatch: 6104,
        start_superbatch: 1,
        end_superbatch: superbatches,
    };

    if mode == Some("average") {
        // average <out file> <checkpoint dirs...>: the element-wise mean of
        // the checkpoints' weights, saved as a quantised network (no
        // training). Polyak-Ruppert / stochastic weight averaging.
        if args.len() < 5 {
            usage();
        }
        let sets: Vec<Vec<(String, Vec<f32>)>> =
            args[3..].iter().map(|c| read_weights(&format!("{c}/optimiser_state/weights.bin"))).collect();
        let mut mean = sets[0].clone();
        for set in &sets[1..] {
            assert_eq!(set.len(), mean.len(), "checkpoints have different layouts");
            for ((name, acc), (other, vals)) in mean.iter_mut().zip(set) {
                assert!(name == other && acc.len() == vals.len(), "checkpoints have different layouts");
                acc.iter_mut().zip(vals).for_each(|(a, v)| *a += v);
            }
        }
        // How far apart the checkpoints are (0 would make averaging pointless).
        let spread = sets[0]
            .iter()
            .zip(sets.last().unwrap())
            .flat_map(|((_, a), (_, b))| a.iter().zip(b).map(|(x, y)| (x - y).abs()))
            .fold((0f32, 0f64, 0usize), |(m, s, c), d| (m.max(d), s + d as f64, c + 1));
        println!(
            "First vs last checkpoint: largest weight difference {:.6}, average {:.8}",
            spread.0,
            spread.1 / spread.2.max(1) as f64
        );
        let n = sets.len() as f32;
        mean.iter_mut().for_each(|(_, vals)| vals.iter_mut().for_each(|v| *v /= n));
        let tmp = format!("{}.weights.bin", args[2]);
        write_weights(&tmp, &mean);
        if let Err(e) = trainer.optimiser.load_weights_from_file(&tmp) {
            panic!("cannot load {tmp}: {e:?}");
        }
        trainer.save_quantised(&args[2]).expect("cannot save");
        let _ = std::fs::remove_file(&tmp);
        println!("Averaged {} checkpoints into {}", sets.len(), args[2]);
        return;
    }
    if kbcheck {
        let path = warm_start_weights(&args[2]).expect("checkpoint already has king buckets");
        if let Err(e) = trainer.optimiser.load_weights_from_file(&path) {
            panic!("cannot load {path}: {e:?}");
        }
        trainer.save_quantised(&args[3]).expect("cannot save");
        return;
    }
    if scratch {
        // scratch <superbatches> <name> <start lr> <wdl> <data files...>:
        // train from random weights; the LR slides smoothly to 1% of its start.
        let superbatches: usize = args[2].parse().unwrap_or_else(|_| usage());
        let name = args[3].clone();
        let start_lr: f32 = args[4].parse().unwrap_or_else(|_| usage());
        let wdl: f32 = args[5].parse().unwrap_or_else(|_| usage());
        let files: Vec<&str> = args[6..].iter().map(String::as_str).collect();
        let schedule = TrainingSchedule {
            net_id: name,
            eval_scale: SCALE as f32,
            steps: steps(superbatches),
            wdl_scheduler: wdl::ConstantWDL { value: wdl },
            lr_scheduler: lr::CosineDecayLR {
                initial_lr: start_lr,
                final_lr: start_lr * 0.01,
                final_superbatch: superbatches,
            },
            // Saved every 50 superbatches unless TRINITY_SAVE_EVERY says
            // otherwise (23 December 2026: a wide network takes over a
            // minute a superbatch, so a stop by the keyboard could lose
            // more than an hour of training).
            save_rate: std::env::var("TRINITY_SAVE_EVERY").ok().and_then(|v| v.parse().ok()).unwrap_or(50),
        };
        let data_loader = loader::DirectSequentialDataLoader::new(&files);
        trainer.run(&schedule, &settings, &data_loader);
        return;
    }
    if part {
        // part <planned total> <stop at> <name> <start lr> <wdl> <checkpoint dir or -> <data files...>
        let planned: usize = args[2].parse().unwrap_or_else(|_| usage());
        let stop: usize = args[3].parse().unwrap_or_else(|_| usage());
        let name = args[4].clone();
        let start_lr: f32 = args[5].parse().unwrap_or_else(|_| usage());
        let wdl: f32 = args[6].parse().unwrap_or_else(|_| usage());
        let from = args[7].as_str();
        let files: Vec<&str> = args[8..].iter().map(String::as_str).collect();
        let start = if from == "-" {
            1
        } else {
            let done = checkpoint_superbatch(from);
            // Weights and the optimiser's running averages (momentum and
            // velocity), as saved with every checkpoint.
            trainer.load_from_checkpoint(from);
            println!("Resuming from {from}: superbatch {done} done, continuing at {}", done + 1);
            done + 1
        };
        if planned == 0 || start > stop {
            println!("Nothing to train: superbatch {} is already done (stop at {stop}).", start - 1);
            return;
        }
        let schedule = TrainingSchedule {
            net_id: name,
            eval_scale: SCALE as f32,
            // The data loader skips the positions superbatches 1..start-1
            // used, so the data order is that of one uninterrupted run.
            steps: TrainingSteps {
                batch_size: 16_384,
                batches_per_superbatch: 6104,
                start_superbatch: start,
                end_superbatch: stop,
            },
            wdl_scheduler: wdl::ConstantWDL { value: wdl },
            // Depends only on the superbatch number and the planned total;
            // from the planned total on it stays at its final value.
            lr_scheduler: lr::CosineDecayLR {
                initial_lr: start_lr,
                final_lr: start_lr * 0.01,
                final_superbatch: planned,
            },
            // Saved every 50 superbatches unless TRINITY_SAVE_EVERY says
            // otherwise (23 December 2026: a wide network takes over a
            // minute a superbatch, so a stop by the keyboard could lose
            // more than an hour of training).
            save_rate: std::env::var("TRINITY_SAVE_EVERY").ok().and_then(|v| v.parse().ok()).unwrap_or(50),
        };
        let data_loader = loader::DirectSequentialDataLoader::new(&files);
        trainer.run(&schedule, &settings, &data_loader);
        return;
    }
    if finetune {
        let checkpoint = &args[2];
        let superbatches: usize = args[3].parse().unwrap_or_else(|_| usage());
        let name = args[4].clone();
        let data_path = &args[5];
        let start_lr: f32 = args.get(6).map_or(0.0005, |l| l.parse().unwrap_or_else(|_| usage()));
        match warm_start_weights(checkpoint) {
            Some(path) => {
                println!("Starting the king-bucket network from {checkpoint} (no king buckets)");
                if let Err(e) = trainer.optimiser.load_weights_from_file(&path) {
                    panic!("cannot load {path}: {e:?}");
                }
            }
            None => trainer.load_from_checkpoint(checkpoint),
        }

        let schedule = TrainingSchedule {
            net_id: name,
            eval_scale: SCALE as f32,
            steps: steps(superbatches),
            // Lean a little more on game results: Lc0-derived scores are
            // only approximately on our scale.
            wdl_scheduler: wdl::ConstantWDL { value: 0.5 },
            // Start lower than from scratch (the network is already trained)
            // and slide smoothly down to 1% of the start.
            lr_scheduler: lr::CosineDecayLR {
                initial_lr: start_lr,
                final_lr: start_lr * 0.01,
                final_superbatch: superbatches,
            },
            save_rate: 10,
        };
        let data_loader = loader::DirectSequentialDataLoader::new(&[data_path.as_str()]);
        trainer.run(&schedule, &settings, &data_loader);
    } else {
        let data_path = &args[1];
        let superbatches: usize = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(40);
        let name = args.get(3).cloned().unwrap_or_else(|| "trinity".to_string());

        let schedule = TrainingSchedule {
            net_id: name,
            eval_scale: SCALE as f32,
            steps: steps(superbatches),
            // Blend of game result (WDL) and search score in the training target.
            wdl_scheduler: wdl::ConstantWDL { value: 0.4 },
            // Drop the learning rate 10x at 45% and 90% of training.
            lr_scheduler: lr::StepLR { start: 0.001, gamma: 0.1, step: (superbatches * 9 / 20).max(1) },
            save_rate: 10,
        };
        let data_loader = loader::DirectSequentialDataLoader::new(&[data_path.as_str()]);
        trainer.run(&schedule, &settings, &data_loader);
    }
}
