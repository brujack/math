//! A drawing of a graph and the set the search printed, as SVG text: a pure function of its inputs.

use std::f64::consts::PI;

use crate::graph::Graph;
use crate::problem::Problem;

/// The SVG text with the number of edges it draws and the number the graph has.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Drawing {
    pub text: String,
    pub drawn: usize,
    pub total: usize,
}

/// Draws `g` with the 0-based, distinct, in-range vertices `set` highlighted. For a clique the edges inside
/// the set are red; for the other two problems the set marks vertices only and every edge is faint.
pub fn draw(g: &Graph, problem: Problem, set: &[usize]) -> Drawing {
    let n = g.n();
    let mut sorted = set.to_vec();
    sorted.sort_unstable();
    let in_set: Vec<bool> = (0..n).map(|v| sorted.binary_search(&v).is_ok()).collect();
    // Only a clique draws its set's edges apart; an empty marking leaves every edge in the faint group.
    let marked: Vec<bool> = in_set.iter().map(|&b| b && problem == Problem::Clique).collect();
    let pos: Vec<(f64, f64)> = (0..n).map(|v| point(rank(&sorted, v), n)).collect();

    let mut text = String::new();
    text.push_str("<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"1000\" height=\"1000\" viewBox=\"0 0 1000 1000\">\n");
    text.push_str("<rect width=\"1000\" height=\"1000\" fill=\"#ffffff\"/>\n");
    let faint = lines(&mut text, g, &marked, &pos, false);
    let solid = lines(&mut text, g, &marked, &pos, true);
    let r = radius(n);
    for (v, &(x, y)) in pos.iter().enumerate() {
        let colour = if in_set[v] { SOLUTION } else { OTHER };
        let label = v + 1;
        text.push_str(&format!("<circle cx=\"{x:.2}\" cy=\"{y:.2}\" r=\"{r:.2}\" fill=\"{colour}\"><title>{label}</title></circle>\n"));
    }
    let drawn = faint + solid;
    let total = g.edge_count();
    text.push_str(&format!("<text x=\"500\" y=\"980\" text-anchor=\"middle\" font-family=\"sans-serif\" font-size=\"20\">Edges drawn: {drawn} of {total}</text>\n"));
    text.push_str("</svg>\n");
    Drawing { text, drawn, total }
}

/// Appends one group of lines, the edges whose "both ends marked" equals `inside`, and returns how many it drew.
fn lines(text: &mut String, g: &Graph, marked: &[bool], pos: &[(f64, f64)], inside: bool) -> usize {
    let colour = if inside { SOLUTION } else { FAINT };
    text.push_str(&format!("<g stroke=\"{colour}\" stroke-width=\"1\">\n"));
    // The group is counted first so the sample walks the edges once more without ever holding them all.
    let m = edges(g, marked, inside).count();
    let mut drawn = 0;
    for (u, v) in sample(edges(g, marked, inside), m) {
        let ((x1, y1), (x2, y2)) = (pos[u], pos[v]);
        text.push_str(&format!(
            "<line x1=\"{x1:.2}\" y1=\"{y1:.2}\" x2=\"{x2:.2}\" y2=\"{y2:.2}\"/>\n"
        ));
        drawn += 1;
    }
    text.push_str("</g>\n");
    drawn
}

/// Edges `(u, v)` with `u < v`, ascending, whose "both ends marked" equals `inside`.
fn edges<'a>(
    g: &'a Graph,
    marked: &'a [bool],
    inside: bool,
) -> impl Iterator<Item = (usize, usize)> + 'a {
    // v starts at u, not u + 1: a vertex has no edge to itself, so `has` rejects v == u and each pair is met once.
    (0..g.n()).flat_map(move |u| {
        (u..g.n())
            .filter(move |&v| g.has(u, v) && (marked[u] && marked[v]) == inside)
            .map(move |v| (u, v))
    })
}

/// The edges at the indices `picks(m)` names, where `m` is how many `edges` yields.
fn sample(
    edges: impl Iterator<Item = (usize, usize)>,
    m: usize,
) -> impl Iterator<Item = (usize, usize)> {
    let mut wanted = picks(m).peekable();
    edges.enumerate().filter_map(move |(i, e)| wanted.next_if_eq(&i).map(|_| e))
}

const SOLUTION: &str = "#d62728";
const FAINT: &str = "#cccccc";
const OTHER: &str = "#7f7f7f";

/// Position of vertex `v` on the ring: the sorted set first, then every other vertex ascending.
fn rank(sorted: &[usize], v: usize) -> usize {
    match sorted.binary_search(&v) {
        Ok(i) => i,
        Err(i) => sorted.len() + v - i,
    }
}

// The ring's centre and radius in the 1000 by 1000 canvas.
const CENTRE_X: f64 = 500.0;
const CENTRE_Y: f64 = 490.0;
const RING: f64 = 450.0;
// The most edges one group draws.
const GROUP_LIMIT: usize = 2000;

/// Where rank `rank` of `n` sits: the top of the ring for rank 0, then clockwise.
fn point(rank: usize, n: usize) -> (f64, f64) {
    let angle = 2.0 * PI * rank as f64 / n as f64;
    (CENTRE_X + RING * angle.sin(), CENTRE_Y - RING * angle.cos())
}

/// The circle radius, equal for every vertex: shrinks as `n` grows, down to a floor of 1.
fn radius(n: usize) -> f64 {
    (0.8 * PI * RING / n as f64).clamp(1.0, 8.0)
}

/// Indices, ascending, of the edges a group of `m` draws: all of them up to the limit, else an even sample.
fn picks(m: usize) -> impl Iterator<Item = usize> {
    let drawn = m.min(GROUP_LIMIT);
    (0..drawn).map(move |i| i * m / drawn)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn rank_of_a_member_is_its_index_and_of_a_stranger_follows_the_set() {
        assert_eq!(rank(&[], 0), 0);
        assert_eq!(rank(&[], 5), 5);
        let set = [1, 3];
        assert_eq!([0, 1, 2, 3, 4].map(|v| rank(&set, v)), [2, 0, 3, 1, 4]);
        assert_eq!([0, 1, 2].map(|v| rank(&[0, 1, 2], v)), [0, 1, 2]);
        assert_eq!(rank(&[7], 7), 0);
        assert_eq!(rank(&[7], 8), 8);
        assert_eq!(rank(&[300, 301], 302), 302);
        assert_eq!(rank(&[300, 301], 299), 301);
    }

    #[test]
    fn point_walks_clockwise_from_the_top() {
        let at = |r, n| {
            let (x, y) = point(r, n);
            format!("{x:.2} {y:.2}")
        };
        assert_eq!(
            [0, 1, 2, 3].map(|r| at(r, 4)),
            ["500.00 40.00", "950.00 490.00", "500.00 940.00", "50.00 490.00"]
        );
        assert_eq!(at(0, 1), "500.00 40.00");
    }

    #[test]
    fn radius_is_clamped_between_1_and_8() {
        assert_eq!(radius(0), 8.0);
        assert_eq!(radius(1), 8.0);
        assert_eq!(radius(141), 8.0);
        assert!((radius(142) - 7.9646).abs() < 1e-3);
        assert!(radius(1130) > 1.0 && radius(1130) < 1.001);
        assert_eq!(radius(1131), 1.0);
        assert_eq!(radius(4096), 1.0);
    }

    #[test]
    fn picks_keeps_every_index_up_to_the_limit_and_samples_above_it() {
        for m in [0, 1, 1999, 2000] {
            assert_eq!(picks(m).collect::<Vec<_>>(), (0..m).collect::<Vec<_>>(), "m={m}");
        }
        let sampled: Vec<usize> = picks(2001).collect();
        assert_eq!(sampled.len(), 2000);
        assert!(sampled.iter().enumerate().all(|(i, &p)| p == i * 2001 / 2000));
        assert!(sampled.windows(2).all(|w| w[0] < w[1]));
        assert_eq!((sampled[0], sampled[1], sampled[1999]), (0, 1, 1999 * 2001 / 2000));
        assert_eq!(picks(4000).nth(1999), Some(3998));
        let big = picks(8_386_560).collect::<Vec<_>>();
        assert_eq!(
            (big.len(), big[0], big[1], big[1999]),
            (2000, 0, 4193, 1999 * 8_386_560 / 2000)
        );
        assert!(big.windows(2).all(|w| w[0] < w[1]));
    }

    fn triangle_with_a_pendant() -> Graph {
        let mut g = Graph::new(4);
        for (u, v) in [(0, 1), (0, 2), (1, 2), (2, 3)] {
            g.add_edge(u, v);
        }
        g
    }

    const TRIANGLE_DRAWING: &str = r##"<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="1000" viewBox="0 0 1000 1000">
<rect width="1000" height="1000" fill="#ffffff"/>
<g stroke="#cccccc" stroke-width="1">
<line x1="500.00" y1="940.00" x2="50.00" y2="490.00"/>
</g>
<g stroke="#d62728" stroke-width="1">
<line x1="500.00" y1="40.00" x2="950.00" y2="490.00"/>
<line x1="500.00" y1="40.00" x2="500.00" y2="940.00"/>
<line x1="950.00" y1="490.00" x2="500.00" y2="940.00"/>
</g>
<circle cx="500.00" cy="40.00" r="8.00" fill="#d62728"><title>1</title></circle>
<circle cx="950.00" cy="490.00" r="8.00" fill="#d62728"><title>2</title></circle>
<circle cx="500.00" cy="940.00" r="8.00" fill="#d62728"><title>3</title></circle>
<circle cx="50.00" cy="490.00" r="8.00" fill="#7f7f7f"><title>4</title></circle>
<text x="500" y="980" text-anchor="middle" font-family="sans-serif" font-size="20">Edges drawn: 4 of 4</text>
</svg>
"##;

    #[test]
    fn a_triangle_with_a_pendant_edge_draws_exactly_this_text() {
        let d = draw(&triangle_with_a_pendant(), Problem::Clique, &[0, 1, 2]);
        assert_eq!(d.text, TRIANGLE_DRAWING);
        assert_eq!((d.drawn, d.total), (4, 4));
    }

    /// The `<line>` elements of the group drawn in `colour`.
    fn group<'a>(text: &'a str, colour: &str) -> Vec<&'a str> {
        let open = format!("<g stroke=\"{colour}\" stroke-width=\"1\">");
        let mut inside = false;
        let mut found = Vec::new();
        for l in text.lines() {
            if l == open {
                inside = true;
            } else if l == "</g>" {
                inside = false;
            } else if inside {
                found.push(l);
            }
        }
        found
    }

    /// The titles of the circles filled with `colour`.
    fn titles<'a>(text: &'a str, colour: &str) -> Vec<&'a str> {
        let fill = format!("fill=\"{colour}\"><title>");
        text.lines()
            .filter(|l| l.starts_with("<circle") && l.contains(&fill))
            .map(|l| l.split("<title>").nth(1).unwrap().split("</title>").next().unwrap())
            .collect()
    }

    fn line_text(a: (f64, f64), b: (f64, f64)) -> String {
        format!("<line x1=\"{:.2}\" y1=\"{:.2}\" x2=\"{:.2}\" y2=\"{:.2}\"/>", a.0, a.1, b.0, b.1)
    }

    fn complete(n: usize) -> Graph {
        let mut g = Graph::new(n);
        for u in 0..n {
            for v in u + 1..n {
                g.add_edge(u, v);
            }
        }
        g
    }

    #[test]
    fn independent_set_and_vertex_cover_draw_every_edge_faint_and_colour_only_the_set() {
        for problem in [Problem::IndependentSet, Problem::VertexCover] {
            let d = draw(&triangle_with_a_pendant(), problem, &[0, 1, 2]);
            assert_eq!(group(&d.text, "#cccccc").len(), 4, "{problem:?}");
            assert!(group(&d.text, "#d62728").is_empty(), "{problem:?}");
            assert_eq!(titles(&d.text, "#d62728"), ["1", "2", "3"]);
            assert_eq!(titles(&d.text, "#7f7f7f"), ["4"]);
            assert_eq!((d.drawn, d.total), (4, 4));
        }
    }

    #[test]
    fn a_clique_splits_edges_into_those_inside_the_set_and_the_rest() {
        let d = draw(&triangle_with_a_pendant(), Problem::Clique, &[0, 2]);
        assert_eq!(group(&d.text, "#d62728").len(), 1);
        assert_eq!(group(&d.text, "#cccccc").len(), 3);
    }

    #[test]
    fn a_group_above_the_limit_draws_the_sampled_edges_and_the_other_group_is_counted_apart() {
        let g = complete(70);
        // The set starts at vertex 6, so no vertex's rank equals its number and the ring order is exercised.
        let set: Vec<usize> = (6..70).collect();
        let d = draw(&g, Problem::Clique, &set);
        let n = 70;
        let pos = |v: usize| point(rank(&set, v), n);
        let inside: Vec<(usize, usize)> = set
            .iter()
            .flat_map(|&u| set.iter().filter(move |&&v| u < v).map(move |&v| (u, v)))
            .collect();
        assert_eq!(inside.len(), 2016);
        let want: Vec<String> = (0..2000)
            .map(|i| inside[i * 2016 / 2000])
            .map(|(u, v)| line_text(pos(u), pos(v)))
            .collect();
        assert_eq!(group(&d.text, "#d62728"), want);
        assert_eq!(group(&d.text, "#cccccc").len(), 399);
        assert_eq!((d.drawn, d.total), (2399, 2415));
        assert!(d.text.contains("Edges drawn: 2399 of 2415"));
    }

    #[test]
    fn complete_graphs_of_70_split_their_edges_between_the_groups_as_counted() {
        let g = complete(70);
        let all: Vec<usize> = (0..70).collect();
        let d = draw(&g, Problem::Clique, &all);
        assert_eq!((group(&d.text, "#d62728").len(), group(&d.text, "#cccccc").len()), (2000, 0));
        assert_eq!((d.drawn, d.total), (2000, 2415));
        assert!(d.text.contains("Edges drawn: 2000 of 2415"));
        let d = draw(&g, Problem::Clique, &(7..70).collect::<Vec<_>>());
        assert_eq!((group(&d.text, "#d62728").len(), group(&d.text, "#cccccc").len()), (1953, 462));
        assert_eq!((d.drawn, d.total), (2415, 2415));
        assert!(d.text.contains("Edges drawn: 2415 of 2415"));
    }

    #[test]
    fn vertex_numbers_past_255_are_titled_and_placed_by_their_own_rank() {
        let mut g = Graph::new(300);
        g.add_edge(256, 299);
        g.add_edge(0, 299);
        let d = draw(&g, Problem::Clique, &[299, 256]);
        assert_eq!(titles(&d.text, "#d62728"), ["257", "300"]);
        assert_eq!(group(&d.text, "#d62728"), [line_text(point(0, 300), point(1, 300))]);
        assert_eq!(group(&d.text, "#cccccc"), [line_text(point(2, 300), point(1, 300))]);
        assert_eq!(d.text.lines().filter(|l| l.starts_with("<circle")).count(), 300);
        assert!(d.text.contains("<title>256</title>"));
    }

    #[test]
    fn empty_one_vertex_and_edgeless_graphs_are_well_formed() {
        let d = draw(&Graph::new(0), Problem::Clique, &[]);
        assert!(!d.text.contains("<circle") && !d.text.contains("<line"));
        assert!(d.text.contains("Edges drawn: 0 of 0") && d.text.ends_with("</svg>\n"));
        assert_eq!((d.drawn, d.total), (0, 0));
        let d = draw(&Graph::new(1), Problem::Clique, &[0]);
        assert_eq!(titles(&d.text, "#d62728"), ["1"]);
        assert!(d.text.contains("<circle cx=\"500.00\" cy=\"40.00\" r=\"8.00\""));
        assert!(d.text.contains("Edges drawn: 0 of 0"));
        assert_eq!((d.drawn, d.total), (0, 0));
        let d = draw(&Graph::new(5), Problem::VertexCover, &[]);
        assert_eq!(d.text.lines().filter(|l| l.starts_with("<circle")).count(), 5);
        assert!(titles(&d.text, "#d62728").is_empty() && group(&d.text, "#cccccc").is_empty());
        assert!(d.text.contains("Edges drawn: 0 of 0"));
        assert_eq!((d.drawn, d.total), (0, 0));
    }

    fn circle_lines(text: &str) -> Vec<&str> {
        text.lines().filter(|l| l.starts_with("<circle")).collect()
    }

    #[test]
    fn every_problem_places_a_non_prefix_set_first_on_the_ring() {
        let mut g = Graph::new(5);
        for (u, v) in [(0, 1), (1, 2), (2, 3), (3, 4)] {
            g.add_edge(u, v);
        }
        // Set {1, 3}: ring ranks by vertex are 2, 0, 3, 1, 4, written out here so `rank` is not the oracle.
        let ranks = [2, 0, 3, 1, 4];
        let want: Vec<String> = ranks
            .iter()
            .enumerate()
            .map(|(v, &r)| {
                let (x, y) = point(r, 5);
                let colour = if v == 1 || v == 3 { "#d62728" } else { "#7f7f7f" };
                format!("<circle cx=\"{x:.2}\" cy=\"{y:.2}\" r=\"8.00\" fill=\"{colour}\"><title>{}</title></circle>", v + 1)
            })
            .collect();
        for problem in [Problem::Clique, Problem::IndependentSet, Problem::VertexCover] {
            let d = draw(&g, problem, &[3, 1]);
            assert_eq!(circle_lines(&d.text), want, "{problem:?}");
        }
    }

    #[test]
    fn the_radius_comes_from_the_vertex_count_not_the_vertices_left_outside_the_set() {
        // 1130.97 / 200 = 5.65 but 1130.97 / 198 = 5.71.
        let d = draw(&Graph::new(200), Problem::VertexCover, &[3, 4]);
        let circles = circle_lines(&d.text);
        assert_eq!(circles.len(), 200);
        assert!(circles.iter().all(|c| c.contains("r=\"5.65\"")));
    }

    #[test]
    fn the_whole_ring_shrinks_the_circles_for_a_big_graph() {
        let d = draw(&Graph::new(1131), Problem::Clique, &[]);
        assert!(d.text.contains("r=\"1.00\""));
        assert!(!d.text.contains("r=\"8.00\""));
    }

    #[test]
    fn a_complete_graph_of_4096_draws_2000_sampled_edges_of_8386560() {
        let g = complete(4096);
        let d = draw(&g, Problem::IndependentSet, &[]);
        assert_eq!((d.drawn, d.total), (2000, 8_386_560));
        let drawn = group(&d.text, "#cccccc");
        assert_eq!(drawn.len(), 2000);
        // Index 4193 is the pair (1, 100) in ascending order: row 0 holds 4095 edges, so it is the 99th of row 1.
        assert_eq!(drawn[1], line_text(point(1, 4096), point(100, 4096)));
        assert!(d.text.contains("Edges drawn: 2000 of 8386560"));
    }

    #[test]
    fn an_unsorted_set_draws_the_same_bytes_as_the_sorted_one() {
        let g = triangle_with_a_pendant();
        for problem in [Problem::Clique, Problem::IndependentSet, Problem::VertexCover] {
            assert_eq!(draw(&g, problem, &[2, 0, 1]), draw(&g, problem, &[0, 1, 2]));
        }
    }

    #[test]
    fn drawing_is_deterministic_and_the_ring_is_a_bijection_on_random_graphs() {
        use crate::random::random_graph;
        use proptest::prelude::*;
        let config = ProptestConfig { cases: 48, ..ProptestConfig::default() };
        proptest!(config, |(n in 0usize..=90, density in prop_oneof![Just(5u64), Just(50u64)], seed in 1u64..=500, mask in any::<u128>(), which in 0usize..3)| {
            let g = random_graph(n, density, seed);
            let set: Vec<usize> = (0..n).filter(|&v| mask >> (v % 128) & 1 == 1).collect();
            let problem = [Problem::Clique, Problem::IndependentSet, Problem::VertexCover][which];
            prop_assert_eq!(draw(&g, problem, &set), draw(&g, problem, &set));
            let mut ranks: Vec<usize> = (0..n).map(|v| rank(&set, v)).collect();
            ranks.sort_unstable();
            prop_assert_eq!(ranks, (0..n).collect::<Vec<_>>());
        });
    }
}
