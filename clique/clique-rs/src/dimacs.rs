//! Text and binary DIMACS input.
//!
//! The input is untrusted: every count read from it is checked against a fixed limit before it
//! sizes an allocation or indexes a graph, and a line keeps at most the four tokens it can use,
//! so no input can panic or allocate more than one `MAX_VERTICES` graph beside the file itself.

use crate::graph::Graph;
use std::fmt;

pub const MAX_VERTICES: usize = 4096;
const MAX_PREAMBLE: u64 = 1_048_576;
/// Longest piece of input quoted back in an error message.
const SHOWN: usize = 20;

#[derive(Debug)]
pub struct Parsed {
    pub graph: Graph,
    /// The M of the `p` line.
    pub header_edges: u64,
    /// Number of `e` lines for text; for binary, the number of edges set (every one is distinct).
    pub edge_lines: u64,
    pub binary: bool,
}

impl Parsed {
    /// Text of the stderr warning when the header's M matches neither the `e` line count nor the
    /// distinct edge count. For binary both counts are the same number, so one rule serves both.
    pub fn warning(&self) -> Option<String> {
        let distinct = self.graph.edge_count() as u64;
        let silent = self.header_edges == self.edge_lines || self.header_edges == distinct;
        (!silent)
            .then(|| format!("Warning: header says {} edges, read {distinct}", self.header_edges))
    }
}

/// A user-visible message; the caller adds the `Error: ` prefix.
#[derive(Debug, PartialEq, Eq)]
pub struct DimacsError(String);

impl DimacsError {
    fn at_line(line: usize, message: &str) -> Self {
        Self(format!("line {line}: {message}"))
    }
}

impl fmt::Display for DimacsError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.0)
    }
}

impl std::error::Error for DimacsError {}

struct Header {
    n: usize,
    m: u64,
}

/// Escapes each character so a control, C1 or invisible character cannot reach a terminal; plain quotes stay
/// as they are to read clearly. Shared with the command line, which quotes file paths the same way.
pub(crate) fn escape(chars: impl Iterator<Item = char>) -> String {
    let mut out = String::new();
    for c in chars {
        if c == '\'' || c == '"' {
            out.push(c);
        } else {
            out.extend(c.escape_debug());
        }
    }
    out
}

/// Quote at most `SHOWN` characters of untrusted input, escaped.
fn show(token: &str) -> String {
    let mut chars = token.chars();
    let mut out = escape(chars.by_ref().take(SHOWN));
    if chars.next().is_some() {
        out.push_str("...");
    }
    out
}

/// Digits only: a sign is an error, as is a value past `u64`.
fn number(token: &str) -> Result<u64, String> {
    if !token.bytes().all(|b| b.is_ascii_digit()) {
        return Err(format!("'{}' is not a number", show(token)));
    }
    token.parse::<u64>().map_err(|_| format!("'{}' is too large", show(token)))
}

/// `fields` holds at most the first four tokens; `count` is how many the line really has.
fn header(fields: &[&str], count: usize) -> Result<Header, String> {
    if count != 4 {
        return Err(format!("'p' line needs 4 fields, found {count}"));
    }
    if fields[1] != "edge" && fields[1] != "col" {
        return Err(format!("unknown format '{}', expected 'edge' or 'col'", show(fields[1])));
    }
    let n = number(fields[2])?;
    let m = number(fields[3])?;
    if n > MAX_VERTICES as u64 {
        return Err(format!("{n} vertices is above the limit of {MAX_VERTICES}"));
    }
    Ok(Header { n: n as usize, m })
}

/// Zero-based vertex from a one-based token.
fn vertex(token: &str, n: usize) -> Result<usize, String> {
    let v = number(token)?;
    if n == 0 {
        return Err("the graph has no vertices".to_string());
    }
    if v == 0 || v > n as u64 {
        return Err(format!("vertex {v} is outside 1..{n}"));
    }
    Ok((v - 1) as usize)
}

/// `fields` holds at most the first three tokens; `count` is how many the line really has.
fn edge(fields: &[&str], count: usize, n: usize) -> Result<(usize, usize), String> {
    if count != 3 {
        return Err(format!("'e' line needs 3 fields, found {count}"));
    }
    let u = vertex(fields[1], n)?;
    let v = vertex(fields[2], n)?;
    if u == v {
        return Err(format!("self-loop on vertex {}", u + 1));
    }
    Ok((u, v))
}

/// The first token and the next `after` tokens of a line, plus the true token count. Counting the
/// rest without storing it keeps a line of millions of tokens from costing memory per token.
fn leading<'a>(
    first: &'a str,
    mut rest: impl Iterator<Item = &'a str>,
    after: usize,
) -> (Vec<&'a str>, usize) {
    // Four is the longest valid line; growing from one token cost 2.4x parse time on a large file.
    let mut kept = Vec::with_capacity(4);
    kept.extend(std::iter::once(first).chain(rest.by_ref().take(after)));
    let count = kept.len() + rest.count();
    (kept, count)
}

/// Line-by-line state shared by the text body and the binary preamble.
#[derive(Default)]
struct Reader {
    head: Option<(Header, Graph)>,
    edge_lines: u64,
}

impl Reader {
    fn line(&mut self, raw: &[u8], in_preamble: bool) -> Result<(), String> {
        let text = std::str::from_utf8(raw).map_err(|_| "not valid UTF-8".to_string())?;
        let text = text.strip_suffix('\r').unwrap_or(text);
        let mut tokens = text.split([' ', '\t']).filter(|f| !f.is_empty());
        match tokens.next() {
            None | Some("c") => Ok(()),
            Some("p") => self.problem(&leading("p", tokens, 3)),
            Some("e") => self.edge_line(&leading("e", tokens, 2), in_preamble),
            Some(other) => Err(format!("unknown line type '{}'", show(other))),
        }
    }

    fn problem(&mut self, (fields, count): &(Vec<&str>, usize)) -> Result<(), String> {
        if self.head.is_some() {
            return Err("second 'p' line".to_string());
        }
        let h = header(fields, *count)?;
        let graph = Graph::new(h.n);
        self.head = Some((h, graph));
        Ok(())
    }

    fn edge_line(
        &mut self,
        (fields, count): &(Vec<&str>, usize),
        in_preamble: bool,
    ) -> Result<(), String> {
        if in_preamble {
            return Err("'e' line in the preamble".to_string());
        }
        let Some((h, graph)) = self.head.as_mut() else {
            return Err("'e' line before the 'p' line".to_string());
        };
        let (u, v) = edge(fields, *count, h.n)?;
        graph.add_edge(u, v);
        self.edge_lines += 1;
        Ok(())
    }

    fn finish(self) -> Result<(Header, Graph, u64), String> {
        let (h, g) = self.head.ok_or_else(|| "no 'p' line".to_string())?;
        Ok((h, g, self.edge_lines))
    }
}

pub fn parse(bytes: &[u8]) -> Result<Parsed, DimacsError> {
    let newline = bytes.iter().position(|&b| b == b'\n');
    let first = &bytes[..newline.unwrap_or(bytes.len())];
    if is_digits(first) {
        let rest = &bytes[newline.map_or(bytes.len(), |p| p + 1)..];
        return parse_binary(first, rest).map_err(DimacsError);
    }
    if is_digits(first.trim_ascii_end()) {
        return Err(DimacsError("line 1: binary files need digits only on this line".to_string()));
    }
    parse_text(bytes)
}

fn is_digits(bytes: &[u8]) -> bool {
    !bytes.is_empty() && bytes.iter().all(u8::is_ascii_digit)
}

fn parse_text(bytes: &[u8]) -> Result<Parsed, DimacsError> {
    let mut reader = Reader::default();
    for (i, raw) in bytes.split(|&b| b == b'\n').enumerate() {
        reader.line(raw, false).map_err(|m| DimacsError::at_line(i + 1, &m))?;
    }
    let (h, graph, edge_lines) = reader.finish().map_err(DimacsError)?;
    Ok(Parsed { graph, header_edges: h.m, edge_lines, binary: false })
}

/// Preamble length from the digits of the first line.
fn preamble_length(digits: &[u8]) -> Result<usize, String> {
    let text = String::from_utf8_lossy(digits);
    let length = text
        .parse::<u64>()
        .map_err(|_| format!("preamble length '{}' is too large", show(&text)))?;
    if length > MAX_PREAMBLE {
        return Err(format!("preamble length {length} is over the limit of {MAX_PREAMBLE} bytes"));
    }
    Ok(length as usize)
}

fn parse_binary(digits: &[u8], rest: &[u8]) -> Result<Parsed, String> {
    let length = preamble_length(digits)?;
    if rest.len() < length {
        return Err(format!("preamble is shorter than its stated {length} bytes"));
    }
    let (preamble, body) = rest.split_at(length);
    let mut reader = Reader::default();
    for raw in preamble.split(|&b| b == b'\n') {
        reader.line(raw, true).map_err(|m| format!("binary preamble: {m}"))?;
    }
    let (h, mut graph, _) = reader.finish().map_err(|m| format!("binary preamble: {m}"))?;
    check_body_length(h.n, body.len())?;
    fill_rows(&mut graph, body)?;
    let edges = graph.edge_count() as u64;
    Ok(Parsed { graph, header_edges: h.m, edge_lines: edges, binary: true })
}

/// Row `i` takes floor(i / 8) + 1 bytes: the bits for j < i and the always-zero diagonal bit, padded to whole bytes.
fn row_bytes(i: usize) -> usize {
    (i + 8) / 8
}

fn check_body_length(n: usize, found: usize) -> Result<(), String> {
    let expected: usize = (0..n).map(row_bytes).sum();
    if found < expected {
        return Err(format!("binary body is short: expected {expected} bytes, found {found}"));
    }
    if found > expected {
        let extra = found - expected;
        let plural = if extra == 1 { "" } else { "s" };
        return Err(format!("binary body has {extra} extra byte{plural}"));
    }
    Ok(())
}

fn fill_rows(graph: &mut Graph, body: &[u8]) -> Result<(), String> {
    let mut start = 0;
    for i in 0..graph.n() {
        let end = start + row_bytes(i);
        fill_row(graph, i, &body[start..end])?;
        start = end;
    }
    Ok(())
}

fn fill_row(graph: &mut Graph, i: usize, row: &[u8]) -> Result<(), String> {
    for (j, bit) in (0..row.len() * 8).map(|j| (j, row[j / 8] & (0x80 >> (j % 8)) != 0)) {
        if !bit {
            continue;
        }
        if j >= i {
            return Err(format!("binary row {i} sets bit {j}, which is not below the diagonal"));
        }
        graph.add_edge(i, j);
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::random::random_graph;
    use proptest::prelude::*;

    fn err(bytes: &[u8]) -> String {
        parse(bytes).unwrap_err().to_string()
    }

    fn rows(g: &Graph) -> Vec<Vec<u64>> {
        (0..g.n()).map(|v| g.row(v).to_vec()).collect()
    }

    /// Test-side encoders, independent of the parser's loops.
    fn encode_text(g: &Graph, header_edges: u64) -> Vec<u8> {
        let mut s = format!("p edge {} {header_edges}\n", g.n());
        for u in 0..g.n() {
            for v in (u + 1)..g.n() {
                if g.has(u, v) {
                    s.push_str(&format!("e {} {}\n", u + 1, v + 1));
                }
            }
        }
        s.into_bytes()
    }

    fn encode_binary(g: &Graph, header_edges: u64) -> Vec<u8> {
        let pre = format!("c made by a test\np edge {} {header_edges}\n", g.n());
        let mut out = format!("{}\n{pre}", pre.len()).into_bytes();
        for i in 0..g.n() {
            let mut row = vec![0u8; (i + 8) / 8];
            for j in 0..i {
                if g.has(i, j) {
                    row[j / 8] |= 0x80 >> (j % 8);
                }
            }
            out.extend(row);
        }
        out
    }

    #[test]
    fn text_path_graph() {
        let p = parse(b"p edge 3 2\ne 1 2\ne 2 3\n").unwrap();
        assert!(p.graph.has(0, 1) && p.graph.has(1, 2) && !p.graph.has(0, 2));
        assert_eq!((p.header_edges, p.edge_lines, p.binary), (2, 2, false));
    }

    #[test]
    fn text_crlf_comments_blank_and_col() {
        let p = parse(b"c hello\r\n\r\np col 2 1\r\n  c indented\r\ne 1 2\r\n").unwrap();
        assert!(p.graph.has(0, 1));
        assert_eq!(p.graph.n(), 2);
    }

    #[test]
    fn text_runs_of_spaces_and_tabs() {
        let p = parse(b"p edge  300     33390\t\ne\t1  \t2\n").unwrap();
        assert_eq!((p.graph.n(), p.header_edges, p.edge_lines), (300, 33390, 1));
        assert!(p.graph.has(0, 1));
    }

    #[test]
    fn text_only_one_trailing_cr_is_dropped() {
        assert_eq!(err(b"p edge 2 1\r\r\n"), "line 1: '1\\r' is not a number");
    }

    #[test]
    fn text_reversed_and_repeated_edges_merge() {
        let p = parse(b"p edge 3 3\ne 1 2\ne 2 1\ne 1 2\n").unwrap();
        assert_eq!((p.edge_lines, p.graph.edge_count()), (3, 1));
    }

    #[test]
    fn text_without_trailing_newline() {
        assert!(parse(b"p edge 2 1\ne 1 2").unwrap().graph.has(0, 1));
    }

    #[test]
    fn text_vertex_count_boundaries() {
        assert_eq!(parse(b"p edge 0 0\n").unwrap().graph.n(), 0);
        assert_eq!(parse(b"p edge 4096 0\n").unwrap().graph.n(), 4096);
        let p = parse(b"p edge 4096 1\ne 1 4096\n").unwrap();
        assert!(p.graph.has(0, 4095));
        assert_eq!(err(b"p edge 4097 0\n"), "line 1: 4097 vertices is above the limit of 4096");
        // A graph this size cannot be allocated, so the limit must be tested before any allocation.
        assert_eq!(
            err(b"p edge 18446744073709551615 0\n"),
            "line 1: 18446744073709551615 vertices is above the limit of 4096"
        );
    }

    #[test]
    fn text_errors_have_exact_wording() {
        assert_eq!(err(b""), "no 'p' line");
        assert_eq!(err(b"c only a comment\n"), "no 'p' line");
        assert_eq!(err(b"c a\np edge 2 0\np edge 2 0\n"), "line 3: second 'p' line");
        assert_eq!(err(b"e 1 2\np edge 2 1\n"), "line 1: 'e' line before the 'p' line");
        assert_eq!(err(b"p edge 2\n"), "line 1: 'p' line needs 4 fields, found 3");
        assert_eq!(err(b"p edge 2 1 9\n"), "line 1: 'p' line needs 4 fields, found 5");
        assert_eq!(err(b"p edge 2 1\ne 1\n"), "line 2: 'e' line needs 3 fields, found 2");
        assert_eq!(err(b"p edge 2 1\ne 1 2 3\n"), "line 2: 'e' line needs 3 fields, found 4");
        assert_eq!(err(b"p foo 2 1\n"), "line 1: unknown format 'foo', expected 'edge' or 'col'");
        assert_eq!(err(b"p edge x 1\n"), "line 1: 'x' is not a number");
        assert_eq!(err(b"p edge 2 1\ne a 2\n"), "line 2: 'a' is not a number");
        assert_eq!(err(b"p edge 2 1\nq 1 2\n"), "line 2: unknown line type 'q'");
        assert_eq!(err(b"p edge 2 1\ne 2 2\n"), "line 2: self-loop on vertex 2");
        assert_eq!(err(b"p edge 2 1\ne 0 1\n"), "line 2: vertex 0 is outside 1..2");
        assert_eq!(err(b"p edge 2 1\ne 1 3\n"), "line 2: vertex 3 is outside 1..2");
        assert_eq!(err(b"p edge 2 1\ne 3 1\n"), "line 2: vertex 3 is outside 1..2");
        assert_eq!(err(b"p edge 2 1\ne \xff 1\n"), "line 2: not valid UTF-8");
        assert_eq!(err(b"p edge 0 0\ne 1 1\n"), "line 2: the graph has no vertices");
    }

    #[test]
    fn numbers_reject_signs_and_overflow() {
        assert_eq!(err(b"p edge +3 2\n"), "line 1: '+3' is not a number");
        assert_eq!(err(b"p edge 3 -2\n"), "line 1: '-2' is not a number");
        assert_eq!(err(b"+5\n"), "line 1: unknown line type '+5'");
        let p = parse(b"p edge 1 18446744073709551615\n").unwrap();
        assert_eq!(p.header_edges, u64::MAX);
        assert_eq!(
            err(b"p edge 1 18446744073709551616\n"),
            "line 1: '18446744073709551616' is too large"
        );
        assert_eq!(
            err(b"p edge 1 99999999999999999999999\n"),
            "line 1: '99999999999999999999...' is too large"
        );
        assert_eq!(
            err(b"p edge 1 9999999999999999999x\n"),
            "line 1: '9999999999999999999x' is not a number"
        );
        let long = format!("p edge 1 {}x\n", "7".repeat(30));
        assert_eq!(
            err(long.as_bytes()),
            format!("line 1: '{}...' is not a number", "7".repeat(20))
        );
    }

    /// Path 0-1-2 by hand: preamble "p edge 3 2\n" is 11 bytes; rows are 0x00, 0x80, 0x40.
    const PATH3: &[u8] = b"11\np edge 3 2\n\x00\x80\x40";

    #[test]
    fn binary_hand_written_path() {
        let p = parse(PATH3).unwrap();
        assert!(p.binary);
        assert_eq!((p.header_edges, p.edge_lines), (2, 2));
        assert_eq!(p.graph.n(), 3);
        assert!(p.graph.has(0, 1) && p.graph.has(1, 2) && !p.graph.has(0, 2));
        assert!(p.warning().is_none());
    }

    #[test]
    fn binary_preamble_comments_blanks_and_zero_length_edge_cases() {
        let pre = "c x\n\np col 2 1\n";
        let mut bytes = format!("{}\n{pre}", pre.len()).into_bytes();
        bytes.extend([0x00, 0x80]);
        assert!(parse(&bytes).unwrap().graph.has(0, 1));
        assert_eq!(err(b"0\n"), "binary preamble: no 'p' line");
        assert_eq!(err(b"0"), "binary preamble: no 'p' line");
        assert_eq!(err(b"3\n"), "preamble is shorter than its stated 3 bytes");
    }

    #[test]
    fn binary_row_widths_cross_a_byte_boundary() {
        // Nine vertices: rows 0..=7 take one byte each and row 8 takes two, ten bytes in all.
        let pre = "p edge 9 1\n";
        let mut bytes = format!("{}\n{pre}", pre.len()).into_bytes();
        let mut body = vec![0u8; 10];
        body[9] = 0x00;
        body[8] = 0x80; // row 8, bits 0..7 live in byte 8 (bit 0 set: edge 8-0)
        bytes.extend(&body);
        let p = parse(&bytes).unwrap();
        assert!(p.graph.has(8, 0));
        assert_eq!(p.graph.edge_count(), 1);
        bytes.pop();
        assert_eq!(err(&bytes), "binary body is short: expected 10 bytes, found 9");
        let mut row8_second_byte = body.clone();
        row8_second_byte[9] = 0x80; // bit 8 of row 8 is the diagonal
        let mut full = format!("{}\n{pre}", pre.len()).into_bytes();
        full.extend(row8_second_byte);
        assert_eq!(err(&full), "binary row 8 sets bit 8, which is not below the diagonal");
    }

    #[test]
    fn binary_errors_have_exact_wording() {
        assert_eq!(
            err(b"11\np edge 3 2\n\x00\x80"),
            "binary body is short: expected 3 bytes, found 2"
        );
        assert_eq!(err(b"11\np edge 3 2\n\x00\x80\x40\x00"), "binary body has 1 extra byte");
        assert_eq!(err(b"11\np edge 3 2\n\x00\x80\x40\x00\x00"), "binary body has 2 extra bytes");
        assert_eq!(
            err(b"11\np edge 3 2\n\x00\x40\x40"),
            "binary row 1 sets bit 1, which is not below the diagonal"
        );
        assert_eq!(
            err(b"11\np edge 3 2\n\x80\x80\x40"),
            "binary row 0 sets bit 0, which is not below the diagonal"
        );
        assert_eq!(
            err(b"11\np edge 3 2\n\x00\x81\x40"),
            "binary row 1 sets bit 7, which is not below the diagonal"
        );
        assert_eq!(
            err(b"11\np edge 3 2\n\x00\x80\x41"),
            "binary row 2 sets bit 7, which is not below the diagonal"
        );
        assert_eq!(
            err(b"15\np edge 3 2\n\x00\x80\x40"),
            "preamble is shorter than its stated 15 bytes"
        );
        assert_eq!(err(b"2\nc \n\x00"), "binary preamble: no 'p' line");
        assert_eq!(err(b"16\np edge 3 2\ne 1 2\n"), "binary preamble: 'e' line in the preamble");
        assert_eq!(err(b"2\nq\n"), "binary preamble: unknown line type 'q'");
        assert_eq!(err(b"2\n\xff\n"), "binary preamble: not valid UTF-8");
        assert_eq!(err(b"10\np edge 3\n"), "preamble is shorter than its stated 10 bytes");
        assert_eq!(err(b"10\np edge 3\n\n"), "binary preamble: 'p' line needs 4 fields, found 3");
        assert_eq!(err(b"20\np edge 1 0\np edge 1 0\n"), "binary preamble: second 'p' line");
        assert_eq!(
            err(b"13\np edge 4097 0\n"),
            "binary preamble: 4097 vertices is above the limit of 4096"
        );
    }

    #[test]
    fn binary_preamble_length_limits() {
        assert_eq!(err(b"1048577\n"), "preamble length 1048577 is over the limit of 1048576 bytes");
        assert_eq!(err(b"1048576\n"), "preamble is shorter than its stated 1048576 bytes");
        assert_eq!(
            err(b"18446744073709551616\n"),
            "preamble length '18446744073709551616' is too large"
        );
        assert_eq!(
            err(b"99999999999999999999999\n"),
            "preamble length '99999999999999999999...' is too large"
        );
    }

    #[test]
    fn binary_preamble_of_exactly_the_limit_is_read() {
        let mut pre = String::from("p edge 1 0\n");
        pre.push_str(&format!("c{}", " ".repeat(MAX_PREAMBLE as usize - pre.len() - 2)));
        pre.push('\n');
        assert_eq!(pre.len() as u64, MAX_PREAMBLE);
        let mut bytes = format!("{MAX_PREAMBLE}\n{pre}").into_bytes();
        bytes.push(0);
        assert_eq!(parse(&bytes).unwrap().graph.n(), 1);
    }

    #[test]
    fn blank_first_line_or_non_digit_first_line_is_text() {
        assert!(!parse(b"\np edge 1 0\n").unwrap().binary);
        assert_eq!(err(b"12 x\np edge 1 0\n"), "line 1: unknown line type '12'");
        assert_eq!(err(b" 12\np edge 1 0\n"), "line 1: unknown line type '12'");
    }

    #[test]
    fn digits_with_trailing_whitespace_on_the_first_line_explain_the_binary_rule() {
        let msg = "line 1: binary files need digits only on this line";
        assert_eq!(err(b"12 \np edge 1 0\n"), msg);
        assert_eq!(err(b"12\t\np edge 1 0\n"), msg);
        assert_eq!(err(b"12\r\np edge 1 0\n"), msg);
        assert_eq!(err(b"12\r"), msg);
    }

    #[test]
    fn warning_text_form() {
        let silent = |s: &[u8]| parse(s).unwrap().warning();
        assert_eq!(silent(b"p edge 3 2\ne 1 2\ne 2 3\n"), None);
        // Every edge listed twice: M matches the line count.
        assert_eq!(silent(b"p edge 2 2\ne 1 2\ne 2 1\n"), None);
        // M matches the distinct count only.
        assert_eq!(silent(b"p edge 2 1\ne 1 2\ne 2 1\n"), None);
        assert_eq!(
            silent(b"p edge 2 5\ne 1 2\ne 2 1\n"),
            Some("Warning: header says 5 edges, read 1".into())
        );
        assert_eq!(
            silent(b"p edge 3 0\ne 1 2\n"),
            Some("Warning: header says 0 edges, read 1".into())
        );
        assert_eq!(
            silent(b"p edge 3 3\ne 1 2\n"),
            Some("Warning: header says 3 edges, read 1".into())
        );
    }

    #[test]
    fn hostile_text_is_escaped_in_messages() {
        assert_eq!(
            err(b"p edge 2 1\n\x1b]0;pwn\x07 1\n"),
            "line 2: unknown line type '\\u{1b}]0;pwn\\u{7}'"
        );
        assert_eq!(
            err("p edge 2 1\ne \u{9b}1 1\n".as_bytes()),
            "line 2: '\\u{9b}1' is not a number"
        );
        assert_eq!(
            err("\u{feff}p edge 1 0\n".as_bytes()),
            "line 1: unknown line type '\\u{feff}p'"
        );
        assert_eq!(err(b"p edge 2 1\ne a'b 1\n"), "line 2: 'a'b' is not a number");
        assert_eq!(err(b"p edge 2 1\ne a\"b 1\n"), "line 2: 'a\"b' is not a number");
        assert_eq!(err(b"p edge 2 1\ne a\\b 1\n"), "line 2: 'a\\\\b' is not a number");
    }

    #[test]
    fn escaping_happens_after_truncation() {
        let token = "\u{1b}".repeat(21);
        let shown = format!("{}...", "\\u{1b}".repeat(20));
        assert_eq!(
            err(format!("p edge 2 1\ne {token} 1\n").as_bytes()),
            format!("line 2: '{shown}' is not a number")
        );
    }

    #[test]
    fn truncation_counts_characters_not_bytes() {
        let msg = |t: &str| err(format!("p edge 2 1\ne {t} 1\n").as_bytes());
        let e20 = "\u{e9}".repeat(20);
        let e21 = "\u{e9}".repeat(21);
        assert_eq!(msg(&e20), format!("line 2: '{e20}' is not a number"));
        assert_eq!(msg(&e21), format!("line 2: '{e20}...' is not a number"));
        let x19 = format!("x{}", "\u{e9}".repeat(19));
        assert_eq!(msg(&x19), format!("line 2: '{x19}' is not a number"));
        let x20 = format!("x{}", "\u{e9}".repeat(20));
        assert_eq!(msg(&x20), format!("line 2: '{x19}...' is not a number"));
    }

    #[test]
    fn line_numbers_count_blank_lines() {
        assert_eq!(err(b"\n\r\np edge 2 1\nq\n"), "line 4: unknown line type 'q'");
    }

    #[test]
    fn field_counts_in_messages_are_exact() {
        assert_eq!(err(b"p edge 2 1 9 9 9 9\n"), "line 1: 'p' line needs 4 fields, found 8");
        assert_eq!(err(b"p edge 2 1 9\n"), "line 1: 'p' line needs 4 fields, found 5");
        assert_eq!(err(b"p edge 2\n"), "line 1: 'p' line needs 4 fields, found 3");
        assert_eq!(err(b"p\n"), "line 1: 'p' line needs 4 fields, found 1");
        assert_eq!(
            err(b"p edge 2 1\ne 1 2 3 4 5 6 7\n"),
            "line 2: 'e' line needs 3 fields, found 8"
        );
        assert_eq!(err(b"p edge 2 1\ne 1 2 3 4\n"), "line 2: 'e' line needs 3 fields, found 5");
        assert_eq!(err(b"p edge 2 1\ne\n"), "line 2: 'e' line needs 3 fields, found 1");
    }

    #[test]
    fn a_huge_comment_line_is_skipped_and_a_huge_field_list_is_counted() {
        let mut bytes = b"p edge 2 1\nc".to_vec();
        bytes.extend(" x".repeat(1_000_000).as_bytes());
        bytes.extend(b"\ne 1 2\n");
        assert!(parse(&bytes).unwrap().graph.has(0, 1));
        let mut bad = b"p edge 2 1\ne".to_vec();
        bad.extend(" 1".repeat(1_000_000).as_bytes());
        assert_eq!(err(&bad), "line 2: 'e' line needs 3 fields, found 1000001");
    }

    #[test]
    fn leading_keeps_only_what_the_line_needs_and_counts_the_rest() {
        let many = std::iter::repeat_n("1", 1000);
        assert_eq!(leading("e", many, 2), (vec!["e", "1", "1"], 1001));
        assert_eq!(leading("p", std::iter::empty(), 3), (vec!["p"], 1));
    }

    #[test]
    fn c_must_stand_alone_to_be_a_comment() {
        assert_eq!(err(b"cx\np edge 1 0\n"), "line 1: unknown line type 'cx'");
        assert!(parse(b"c\np edge 1 0\n").is_ok());
    }

    #[test]
    fn second_p_line_is_an_error_even_for_an_empty_graph() {
        assert_eq!(err(b"p edge 0 0\np edge 0 0\n"), "line 2: second 'p' line");
    }

    #[test]
    fn warning_binary_header_twice_the_edges() {
        assert_eq!(
            parse(b"11\np edge 3 4\n\x00\x80\x40").unwrap().warning(),
            Some("Warning: header says 4 edges, read 2".into())
        );
    }

    #[test]
    fn warning_binary_form() {
        assert_eq!(
            parse(b"11\np edge 3 3\n\x00\x80\x40").unwrap().warning(),
            Some("Warning: header says 3 edges, read 2".into())
        );
        assert_eq!(
            parse(b"11\np edge 3 1\n\x00\x80\x40").unwrap().warning(),
            Some("Warning: header says 1 edges, read 2".into())
        );
        assert_eq!(parse(PATH3).unwrap().warning(), None);
    }

    #[test]
    fn display_and_error_trait() {
        let e = parse(b"").unwrap_err();
        assert_eq!(e.to_string(), "no 'p' line");
        let dynamic: &dyn std::error::Error = &e;
        assert_eq!(dynamic.to_string(), "no 'p' line");
    }

    proptest! {
        #[test]
        fn parse_never_panics_on_arbitrary_bytes(bytes in prop::collection::vec(any::<u8>(), 0..300)) {
            let _ = parse(&bytes);
        }

        #[test]
        fn parse_never_panics_behind_a_valid_start(
            start in prop::sample::select(vec!["p edge 5 3\n", "p col 70 0\n", "8\np edge 3\n", "11\np edge 3 2\n", "0\n", "99999999999999999999\n", "4096\n"]),
            tail in prop::collection::vec(any::<u8>(), 0..300),
        ) {
            let mut bytes = start.as_bytes().to_vec();
            bytes.extend(tail);
            let _ = parse(&bytes);
        }

        #[test]
        fn parse_never_panics_on_text_shaped_input(s in "[pec0-9 \\t\\r\\n+-]{0,120}") {
            let _ = parse(s.as_bytes());
        }

        #[test]
        fn random_graph_round_trips_in_both_forms(n in 0usize..70, density in 0u64..=100, seed in any::<u64>()) {
            let g = random_graph(n, density, seed);
            let m = g.edge_count() as u64;
            let text = parse(&encode_text(&g, m)).unwrap();
            let binary = parse(&encode_binary(&g, m)).unwrap();
            prop_assert!(!text.binary && binary.binary);
            prop_assert_eq!(rows(&text.graph), rows(&g));
            prop_assert_eq!(rows(&binary.graph), rows(&g));
            prop_assert_eq!(text.warning(), None);
            prop_assert_eq!(binary.warning(), None);
        }
    }
}
