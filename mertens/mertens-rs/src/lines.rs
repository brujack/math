//! The text of the two files and of the screen, the same bytes as `mertens.py`.

use mertens::Point;

/// The widths of the columns of the two files. x is the first column of both.
const X_WIDTH: usize = 5;
const DEFAULT_WIDTHS: [usize; 2] = [15, 13];
const WALK_WIDTHS: [usize; 7] = [15, 13, 19, 13, 13, 19, 13];

/// n with commas between thousands.
pub fn grouped(n: u64) -> String {
    let digits = n.to_string();
    let mut text = String::new();
    for (i, digit) in digits.chars().enumerate() {
        if i > 0 && (digits.len() - i).is_multiple_of(3) {
            text.push(',');
        }
        text.push(digit);
    }
    text
}

/// total with its sign and commas between thousands.
pub fn signed(total: i64) -> String {
    let sign = if total < 0 { "-" } else { "" };
    let digits = grouped(total.unsigned_abs());
    format!("{sign}{digits}")
}

/// M(n) / root(n) with six decimals. For reading only, nothing compares it.
pub fn ratio_text(total: i64, n: u64) -> String {
    let ratio = total as f64 / (n as f64).sqrt();
    format!("{ratio:.6}")
}

/// One line of a file: x to the left, each cell to the right in its width. The
/// last column is to the right, so no line ends in a space.
fn table_line<const COLUMNS: usize>(
    x: &str,
    cells: [String; COLUMNS],
    widths: [usize; COLUMNS],
) -> String {
    let padded = cells.iter().zip(widths).map(|(cell, width)| format!("  {cell:>width$}"));
    format!("{x:<X_WIDTH$}{}", padded.collect::<String>())
}

/// The three columns of a highest or lowest point: ratio, n and M(n).
fn point_cells(point: Point) -> [String; 3] {
    [ratio_text(point.total, point.n), grouped(point.n), signed(point.total)]
}

/// The lines above the rows of the default file.
pub fn default_header() -> Vec<String> {
    let names = ["M(x)", "M(x)/sqrt(x)"].map(String::from);
    vec![table_line("x", names, DEFAULT_WIDTHS)]
}

/// The row of the default file for x = 10^k.
pub fn default_line(k: u32, total: i64) -> String {
    let cells = [signed(total), ratio_text(total, 10u64.pow(k))];
    table_line(&format!("10^{k}"), cells, DEFAULT_WIDTHS)
}

/// The two lines above the rows of the walk file.
pub fn walk_header() -> Vec<String> {
    let title = "walk: highest and lowest M(n)/sqrt(n) for n after the previous row";
    let names = ["M(x)", "highest", "at n", "M(n)", "lowest", "at n", "M(n)"].map(String::from);
    vec![format!("{title} up to x, from n = 2"), table_line("x", names, WALK_WIDTHS)]
}

/// The row of the walk file for x = 10^k.
pub fn walk_line(k: u32, total: i64, highest: Point, lowest: Point) -> String {
    let [high, at_high, high_total] = point_cells(highest);
    let [low, at_low, low_total] = point_cells(lowest);
    let cells = [signed(total), high, at_high, high_total, low, at_low, low_total];
    table_line(&format!("10^{k}"), cells, WALK_WIDTHS)
}

/// The range of M(n) / root(n) in the last row, for the screen.
pub fn stretch_line(n: u32, highest: Point, lowest: Point) -> String {
    let [high, at_high, _] = point_cells(highest);
    let [low, at_low, _] = point_cells(lowest);
    let before = n - 1;
    format!(
        "For 10^{before} < n <= 10^{n}, M(n)/sqrt(n) goes from \
         {low} (n = {at_low}) to {high} (n = {at_high})"
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    fn point(n: u64, total: i64) -> Point {
        Point { n, total }
    }

    #[test]
    fn whole_numbers_have_commas_between_thousands() {
        for (n, text) in [
            (0, "0"),
            (999, "999"),
            (1_000, "1,000"),
            (1_234_567, "1,234,567"),
            (10_000_000_000_000_000_000, "10,000,000,000,000,000,000"),
        ] {
            assert_eq!(grouped(n), text);
        }
    }

    #[test]
    fn a_total_keeps_its_sign() {
        for (total, text) in [
            (0, "0"),
            (5, "5"),
            (-5, "-5"),
            (-258, "-258"),
            (-1_000, "-1,000"),
            (i64::MIN, "-9,223,372,036,854,775,808"),
        ] {
            assert_eq!(signed(total), text);
        }
    }

    /// The texts are those that Python prints for the same numbers.
    #[test]
    fn a_ratio_has_six_decimals_and_keeps_the_sign_of_a_tiny_one() {
        for (total, n, text) in [
            (-1, 10, "-0.316228"),
            (1, 100, "0.100000"),
            (0, 2, "0.000000"),
            (-1, 10_000_000_000_000, "-0.000000"),
            (1, 10_000_000_000_000, "0.000000"),
        ] {
            assert_eq!(ratio_text(total, n), text);
        }
    }

    #[test]
    fn a_default_file_has_its_columns_in_their_widths() {
        assert_eq!(default_header(), ["x                 M(x)   M(x)/sqrt(x)"]);
        assert_eq!(default_line(1, -1), "10^1                -1      -0.316228");
        assert_eq!(default_line(6, 212), "10^6               212       0.212000");
    }

    #[test]
    fn a_walk_file_has_a_title_and_its_columns() {
        assert_eq!(
            walk_header(),
            [
                "walk: highest and lowest M(n)/sqrt(n) for n after the previous row up to x, from n = 2",
                "x                 M(x)        highest                 at n           M(n)         lowest                 at n           M(n)",
            ]
        );
        assert_eq!(
            walk_line(6, 212, point(300_551, 240), point(355_733, -258)),
            "10^6               212       0.437776              300,551            240      -0.432571              355,733           -258"
        );
    }

    #[test]
    fn the_stretch_line_names_the_range_of_the_last_row() {
        assert_eq!(
            stretch_line(6, point(300_551, 240), point(355_733, -258)),
            "For 10^5 < n <= 10^6, M(n)/sqrt(n) goes from -0.432571 (n = 355,733) to 0.437776 (n = 300,551)"
        );
    }
}
