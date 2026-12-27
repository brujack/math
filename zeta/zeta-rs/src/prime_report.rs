//! The text of `--primes`: a braille drawing of each staircase, then the table.

use crate::primes::{COLUMNS, PrimeCounts, RIGHT_MAX, column_x, exact_counts};
use std::fmt::Display;
use std::io::{self, Write};

/// Rows of dots in a drawing.
const DOT_ROWS: usize = 48;
/// Dot rows to one unit of y: a whole number sits in the middle of its row.
const ROWS_PER_UNIT: f64 = 3.0;
/// The braille bits of a cell's left and right dots, from the top dot down.
const BITS: [[u8; 4]; 2] = [[1, 2, 4, 64], [8, 16, 32, 128]];
/// Characters in a line of a drawing: two columns of dots in each.
const CELLS: usize = COLUMNS.div_ceil(2);
/// The last x that can carry a prime's mark.
const LAST_MARKED: usize = 47;
/// Rows that get a drawing; a further row is only in the table.
const DRAWN_ROWS: usize = 4;
/// Width of the first column of the table, and of x = 10^1 ..= 10^4.
const ZEROS_WIDTH: usize = 13;
const POWER_WIDTHS: [usize; 4] = [9, 9, 10, 11];
const RIGHT_WIDTH: usize = 14;

/// The dot row of a value, counted from the bottom.
fn dot_row(y: f64) -> usize {
    (ROWS_PER_UNIT * y).round().clamp(0.0, (DOT_ROWS - 1) as f64) as usize
}

/// The curve in braille, top line first. Each column also fills the rows back to the
/// column before it, so that a step is drawn as a step.
fn draw(curve: &[f64]) -> Vec<String> {
    let rows: Vec<usize> = curve.iter().map(|&y| dot_row(y)).collect();
    let mut cells = [[0_u8; CELLS]; DOT_ROWS / 4];
    for (i, &row) in rows.iter().enumerate() {
        let before = rows[i.saturating_sub(1)];
        for filled in row.min(before)..=row.max(before) {
            let from_top = DOT_ROWS - 1 - filled;
            // Each dot is visited once, so adding its bit sets it.
            cells[from_top / 4][i / 2] += BITS[i % 2][from_top % 4];
        }
    }
    cells.iter().map(|line| trimmed(line.iter().map(|&bits| braille(bits)))).collect()
}

/// The character with these dots; a space, not the blank pattern, for none.
fn braille(bits: u8) -> char {
    char::from_u32(0x2800 + u32::from(bits)).filter(|_| bits != 0).unwrap_or(' ')
}

fn trimmed(cells: impl Iterator<Item = char>) -> String {
    cells.collect::<String>().trim_end().to_string()
}

/// `^` under the first column at or past each prime, where the exact curve steps up.
fn prime_marks() -> String {
    let counts = exact_counts(LAST_MARKED);
    let mut marks = [' '; CELLS];
    (2..=LAST_MARKED)
        .filter(|&p| counts[p] > counts[p - 1])
        .filter_map(|p| (0..COLUMNS).find(|&i| column_x(i) >= p as f64))
        .for_each(|i| marks[i / 2] = '^');
    trimmed(marks.into_iter())
}

fn label(zeros: usize) -> String {
    match zeros {
        0 => "0 zeros: the smooth estimate alone".to_string(),
        _ => format!("{zeros} zeros"),
    }
}

fn write_drawing<W: Write>(out: &mut W, label: &str, curve: &[f64]) -> io::Result<()> {
    writeln!(out, "\n{label}")?;
    for line in draw(curve) {
        writeln!(out, "{line}")?;
    }
    writeln!(out, "{}", prime_marks())
}

/// A table line up to the last power of ten.
fn table_line(first: impl Display, powers: impl Iterator<Item = String>) -> String {
    let cells: String =
        powers.zip(POWER_WIDTHS).map(|(text, width)| format!("{text:>width$}")).collect();
    format!("{first:>ZEROS_WIDTH$}{cells}")
}

fn write_table<W: Write>(out: &mut W, counts: &PrimeCounts) -> io::Result<()> {
    let names = (1..).zip(&counts.exact_powers).map(|(p, _)| format!("x={}", 10_u32.pow(p)));
    let header = table_line("zeros", names);
    writeln!(out, "{header}{:>RIGHT_WIDTH$}", "right")?;
    let tried = RIGHT_MAX - 1;
    for row in &counts.rows {
        let line = table_line(row.zeros, row.powers.iter().map(|value| format!("{value:.3}")));
        let right = format!("{} of {tried}", row.right);
        writeln!(out, "{line}{right:>RIGHT_WIDTH$}")?;
    }
    let exact = counts.exact_powers.iter().map(u32::to_string);
    writeln!(out, "{}", table_line("exact", exact))
}

/// Writes the drawings and the table. Every line fits in 80 columns.
pub fn write_prime_report<W: Write>(out: &mut W, counts: &PrimeCounts) -> io::Result<()> {
    writeln!(out, "\nPrime counts rebuilt from the zeros (an approximation, not certified)")?;
    writeln!(out, "x from 2 to 50, y from 0 to 16; ^ marks a prime")?;
    for row in counts.rows.iter().take(DRAWN_ROWS) {
        write_drawing(out, &label(row.zeros), &row.curve)?;
    }
    write_drawing(out, "exact", &counts.exact_curve)?;
    writeln!(out, "\nEach zero adds one wave to the smooth estimate.")?;
    writeln!(
        out,
        "right = whole x from 2 to {RIGHT_MAX}, taken at x + 0.5, that round to the exact count"
    )?;
    write_table(out, counts)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::primes::Row;

    const MARKS: &str = "^^  ^  ^     ^  ^     ^  ^    ^        ^  ^        ^     ^  ^    ^";

    /// Twelve lines, empty but for `line`, which is `text`.
    fn one_line(line: usize, text: &str) -> Vec<String> {
        let mut lines = vec![String::new(); 12];
        lines[line] = text.to_string();
        lines
    }

    fn flat(y: f64) -> Vec<f64> {
        vec![y; COLUMNS]
    }

    fn step(from: f64, to: f64) -> Vec<f64> {
        let mut curve = flat(from);
        curve[71..].fill(to);
        curve
    }

    fn exact_curve() -> Vec<f64> {
        let exact = exact_counts(50);
        (0..COLUMNS).map(|i| f64::from(exact[column_x(i) as usize])).collect()
    }

    #[test]
    fn values_near_a_whole_number_draw_the_same_flat_line() {
        for y in [3.9, 4.0, 4.1] {
            assert_eq!(draw(&flat(y)), one_line(8, &"⣀".repeat(70)), "y = {y}");
        }
    }

    #[test]
    fn values_outside_the_range_are_drawn_at_the_edge() {
        for y in [0.0, -5.0] {
            assert_eq!(draw(&flat(y)), one_line(11, &"⣀".repeat(70)), "y = {y}");
        }
        for y in [16.0, 20.0] {
            assert_eq!(draw(&flat(y)), one_line(0, &"⠉".repeat(70)), "y = {y}");
        }
    }

    #[test]
    fn each_of_the_four_dot_rows_has_its_own_left_and_right_bit() {
        // Dot rows 47, 46, 45 and 44: the four of the top line.
        for (row, left, both) in [(47, "⠁", "⠉"), (46, "⠂", "⠒"), (45, "⠄", "⠤"), (44, "⡀", "⣀")]
        {
            let y = f64::from(row) / 3.0;
            assert_eq!(draw(&[y]), one_line(0, left), "row {row}");
            assert_eq!(draw(&[y, y]), one_line(0, both), "row {row}");
        }
        assert_eq!(draw(&[]), vec![String::new(); 12]);
    }

    #[test]
    fn a_step_up_fills_the_rows_between_in_its_own_column_only() {
        let mut want = one_line(9, &format!("{}⢠{}", " ".repeat(35), "⠤".repeat(34)));
        want[10] = format!("{}⢸", " ".repeat(35));
        want[11] = "⠉".repeat(36);
        assert_eq!(draw(&step(1.0, 3.0)), want);
    }

    #[test]
    fn a_step_down_fills_the_rows_between_as_well() {
        let mut want = one_line(9, &format!("{}⢤", "⠤".repeat(35)));
        want[10] = format!("{}⢸", " ".repeat(35));
        want[11] = format!("{}⠈{}", " ".repeat(35), "⠉".repeat(34));
        assert_eq!(draw(&step(3.0, 1.0)), want);
    }

    #[test]
    fn each_prime_up_to_47_has_its_mark() {
        assert_eq!(prime_marks(), MARKS);
    }

    #[test]
    fn a_mark_after_the_first_is_where_the_exact_curve_rises() {
        let curve = exact_curve();
        let rises: Vec<usize> = (1..COLUMNS)
            .filter(|&i| dot_row(curve[i]) > dot_row(curve[i - 1]))
            .map(|i| i / 2)
            .collect();
        let marked: Vec<usize> = prime_marks().match_indices('^').map(|(cell, _)| cell).collect();
        assert_eq!(rises, marked[1..]);
    }

    #[test]
    fn the_exact_drawing_is_the_one_in_the_fixture() {
        let fixture = include_str!("../tests/fixtures/primes_n2.txt");
        let want: Vec<&str> =
            fixture.lines().skip_while(|&l| l != "exact").skip(1).take(13).collect();
        let mut got = draw(&exact_curve());
        got.push(prime_marks());
        assert_eq!(got, want);
    }

    fn row(zeros: usize, y: f64, powers: &[f64], right: usize) -> Row {
        Row { zeros, curve: flat(y), powers: powers.to_vec(), right }
    }

    /// N = 2 with two rows; every curve is flat at its own height.
    fn made_up_two() -> PrimeCounts {
        PrimeCounts {
            rows: vec![row(0, 0.0, &[4.426, 25.689], 516), row(10, 16.0, &[3.9294, 25.2806], 7)],
            exact_curve: flat(4.0),
            exact_powers: vec![4, 25],
        }
    }

    fn made_up_four() -> PrimeCounts {
        PrimeCounts {
            rows: vec![
                row(0, 0.0, &[4.426, 25.689, 168.335, 1226.889], 516),
                row(10, 16.0, &[3.929, 25.281, 168.090, 1229.808], 738),
                row(100, 0.0, &[4.011, 24.915, 167.595, 1229.665], 924),
                row(649, 16.0, &[4.0, 24.964, 168.156, 1229.497], 998),
                row(10142, 4.0, &[4.0, 25.004, 168.002, 1228.994], 998),
            ],
            exact_curve: flat(4.0),
            exact_powers: vec![4, 25, 168, 1229],
        }
    }

    /// A drawing as it stands in the text: `curve` is the only line with dots.
    fn drawing(label: &str, line: usize, dots: &str) -> String {
        let lines = one_line(line, &dots.repeat(70)).join("\n");
        format!("\n{label}\n{lines}\n{MARKS}\n")
    }

    const TITLE: &str = "\nPrime counts rebuilt from the zeros (an approximation, not certified)\n\
        x from 2 to 50, y from 0 to 16; ^ marks a prime\n";
    const NOTES: &str = "\nEach zero adds one wave to the smooth estimate.\n\
        right = whole x from 2 to 999, taken at x + 0.5, that round to the exact count\n";

    fn text(counts: &PrimeCounts) -> String {
        let mut out = Vec::new();
        write_prime_report(&mut out, counts).unwrap();
        String::from_utf8(out).unwrap()
    }

    #[test]
    fn the_whole_text_of_two_rows() {
        let table = concat!(
            "        zeros     x=10    x=100         right\n",
            "            0    4.426   25.689    516 of 998\n",
            "           10    3.929   25.281      7 of 998\n",
            "        exact        4       25\n",
        );
        let want = [
            TITLE,
            &drawing("0 zeros: the smooth estimate alone", 11, "⣀"),
            &drawing("10 zeros", 0, "⠉"),
            &drawing("exact", 8, "⣀"),
            NOTES,
            table,
        ]
        .concat();
        assert_eq!(text(&made_up_two()), want);
    }

    #[test]
    fn a_fifth_row_is_in_the_table_and_has_no_drawing() {
        let table = concat!(
            "        zeros     x=10    x=100    x=1000    x=10000         right\n",
            "            0    4.426   25.689   168.335   1226.889    516 of 998\n",
            "           10    3.929   25.281   168.090   1229.808    738 of 998\n",
            "          100    4.011   24.915   167.595   1229.665    924 of 998\n",
            "          649    4.000   24.964   168.156   1229.497    998 of 998\n",
            "        10142    4.000   25.004   168.002   1228.994    998 of 998\n",
            "        exact        4       25       168       1229\n",
        );
        let want = [
            TITLE,
            &drawing("0 zeros: the smooth estimate alone", 11, "⣀"),
            &drawing("10 zeros", 0, "⠉"),
            &drawing("100 zeros", 11, "⣀"),
            &drawing("649 zeros", 0, "⠉"),
            &drawing("exact", 8, "⣀"),
            NOTES,
            table,
        ]
        .concat();
        let got = text(&made_up_four());
        assert_eq!(got, want);
        for line in got.lines() {
            assert!(line.chars().count() <= 80, "{line}");
        }
    }

    /// Takes `room` bytes, fails once, and then takes everything, so that an error the
    /// report ignores is not raised again by its next write.
    struct FailsOnce {
        room: usize,
    }

    impl Write for FailsOnce {
        fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
            if self.room == 0 {
                self.room = usize::MAX;
                return Err(io::Error::other("full"));
            }
            let taken = bytes.len().min(self.room);
            self.room -= taken;
            Ok(taken)
        }

        fn flush(&mut self) -> io::Result<()> {
            Ok(())
        }
    }

    #[test]
    fn a_writer_that_fails_anywhere_returns_its_error() {
        let counts = made_up_two();
        // Every byte: the title, the drawings, the notes and the table.
        for room in 0..text(&counts).len() {
            let error = write_prime_report(&mut FailsOnce { room }, &counts).unwrap_err();
            assert_eq!(error.to_string(), "full", "after {room} bytes");
        }
    }
}
