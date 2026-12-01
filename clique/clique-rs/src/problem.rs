//! The three problems on one graph: a clique is the colouring search itself, and an independent set or a
//! vertex cover is reduced, split into components and routed to the engine that suits each piece.

use clap::ValueEnum;

/// What to find. A vertex cover is every vertex outside a maximum independent set.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default, ValueEnum)]
pub enum Problem {
    #[default]
    Clique,
    IndependentSet,
    VertexCover,
}

/// The engine a component goes to. `budget` is the node count after which a `fold` run gives up.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Route {
    Fold { budget: Option<u64> },
    Colouring,
}

/// Where a component of `n` vertices and `m` edges goes. Integer arithmetic on twice the edge count, so no
/// average degree is ever rounded.
pub fn route(n: usize, m: usize) -> Route {
    if n > 512 || 2 * m > 8 * n {
        return Route::Colouring;
    }
    Route::Fold { budget: if 2 * m <= 4 * n { None } else { Some(16_000_000) } }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn small_sparse_components_fold_and_everything_else_is_coloured() {
        let fold = |budget| Route::Fold { budget };
        // Size: 512 folds, 513 does not (at average degree 2, far below the density limit).
        assert_eq!(route(512, 512), fold(None));
        assert_eq!(route(513, 513), Route::Colouring);
        // Density: twice the edges at 8n folds with a budget, 8n + 1 is coloured.
        assert_eq!(route(100, 400), fold(Some(16_000_000)));
        assert_eq!(route(100, 400 + 1), Route::Colouring);
        // Budget: twice the edges at 4n has none, 4n + 1 has the cap.
        assert_eq!(route(100, 200), fold(None));
        assert_eq!(route(100, 201), fold(Some(16_000_000)));
        // Odd n: 2m is compared, not m against a rounded 4n.
        assert_eq!(route(5, 10), fold(None));
        assert_eq!(route(5, 11), fold(Some(16_000_000)));
        assert_eq!(route(5, 20), fold(Some(16_000_000)));
        assert_eq!(route(5, 21), Route::Colouring);
        // Nothing at all.
        assert_eq!(route(0, 0), fold(None));
    }

    #[test]
    fn the_default_problem_is_the_clique() {
        assert_eq!(Problem::default(), Problem::Clique);
    }

    #[test]
    fn the_command_line_names_are_the_kebab_case_variants() {
        for (name, want) in [
            ("clique", Problem::Clique),
            ("independent-set", Problem::IndependentSet),
            ("vertex-cover", Problem::VertexCover),
        ] {
            assert_eq!(Problem::from_str(name, false), Ok(want));
        }
        assert!(Problem::from_str("independent_set", false).is_err());
    }
}
