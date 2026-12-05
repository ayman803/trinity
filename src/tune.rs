//! Search settings that the SPSA tuner may adjust (see
//! `.github/workflows/spsa.yml`). In a normal build each one is a constant.
//! Built with `--features tune`, each is also a UCI option, so the tuner can
//! play games with different values.
//!
//! Every entry: name, default, minimum, maximum, and the SPSA step size
//! (`c_end`: how far a value is moved when testing it).

macro_rules! tunables {
    ($($name:ident = $default:expr, $min:expr, $max:expr, $step:expr;)*) => {
        #[cfg(feature = "tune")]
        mod values {
            use std::sync::atomic::AtomicI32;
            $(pub static $name: AtomicI32 = AtomicI32::new($default);)*
        }

        $(
            #[inline(always)]
            #[allow(non_snake_case, dead_code)]
            pub fn $name() -> i32 {
                #[cfg(feature = "tune")]
                {
                    values::$name.load(std::sync::atomic::Ordering::Relaxed)
                }
                #[cfg(not(feature = "tune"))]
                {
                    $default
                }
            }
        )*

        /// (name, default, min, max, step) of every tunable setting.
        #[cfg_attr(not(feature = "tune"), allow(dead_code))]
        pub const LIST: &[(&str, i32, i32, i32, f64)] = &[$((stringify!($name), $default, $min, $max, $step as f64)),*];

        /// Set a value by its UCI option name; false if there is no such setting.
        #[cfg(feature = "tune")]
        pub fn set(name: &str, value: i32) -> bool {
            $(
                if name.eq_ignore_ascii_case(stringify!($name)) {
                    values::$name.store(value.clamp($min, $max), std::sync::atomic::Ordering::Relaxed);
                    return true;
                }
            )*
            false
        }
    };
}

tunables! {
    // Reverse futility pruning margin per ply.
    RFP_MARGIN = 85, 30, 150, 8;
    // Razoring: margin = base + mul * depth.
    RAZOR_BASE = 215, 50, 400, 20;
    RAZOR_MUL = 279, 100, 450, 20;
    // Null move: one more ply of reduction per this much eval above beta.
    NMP_EVAL_DIV = 199, 80, 400, 20;
    // ProbCut: how far above beta a capture must stay in a search four
    // plies less deep for the node to be cut.
    PROBCUT_MARGIN = 150, 80, 400, 15;
    // Late move pruning: quiet moves allowed = (base + mul * depth^2) / 100,
    // halved when not improving.
    LMP_BASE = 359, 100, 800, 40;
    LMP_MUL = 103, 50, 200, 8;
    // Futility pruning: margin = base + mul * depth.
    FUT_BASE = 180, 30, 400, 10;
    FUT_MUL = 208, 50, 400, 8;
    // SEE pruning thresholds: quiet moves -x * depth^2, captures -x * depth.
    SEE_QUIET = 29, 10, 80, 4;
    SEE_NOISY = 89, 40, 180, 8;
    // Singular extension margin, in 16ths of a centipawn per ply.
    SE_MUL = 16, 8, 48, 2;
    // Late move reductions: base and divisor (in hundredths) of the
    // ln(depth) * ln(moves) formula, and the history that cancels a ply.
    LMR_NOISY_BASE = 19, 0, 80, 5;
    LMR_NOISY_DIV = 340, 200, 500, 15;
    LMR_QUIET_BASE = 80, 30, 150, 6;
    LMR_QUIET_DIV = 225, 150, 350, 10;
    LMR_HIST_DIV = 7860, 4000, 16000, 600;
    // Quiescence search futility margin.
    QS_FUTILITY = 171, 50, 300, 12;
    // First aspiration window half-width.
    ASP_DELTA = 20, 8, 50, 2;
    // History bonus: min(mul * depth - sub, max).
    HIST_MUL = 172, 80, 300, 10;
    HIST_SUB = 79, 0, 200, 10;
    HIST_MAX = 1705, 800, 3000, 100;
    // Network output scale in hundredths (Scout, 14 November: a network's
    // scale set by the tuner, not by each margin compensating).
    EVAL_SCALE = 120, 90, 150, 4;
    // Ending scale (Scout, 3 December 2026): with few pieces left a SMALL
    // evaluation is shrunk towards this share of itself (in hundredths);
    // one value for each of the three smallest piece-count groups (2-5,
    // 6-9, 10-13 pieces). 100 switches a group off.
    END_K_5 = 25, 10, 100, 5;
    END_K_9 = 25, 10, 100, 5;
    END_K_13 = 35, 10, 100, 5;
}
