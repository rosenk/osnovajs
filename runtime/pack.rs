// Maintainer tool only. Split a checked OSNC at the body of main and
// the JS source label. The frontend writes real Core expressions there.
use osnova::core::{Span, ast::*, package};
use std::fs;

fn unique(data: &[u8], key: &[u8]) -> usize {
    let mut hits = data
        .windows(key.len())
        .enumerate()
        .filter(|(_, s)| *s == key);
    let at = hits.next().expect("missing relocation").0;
    assert!(hits.next().is_none());
    at
}

fn main() {
    let mut p = package::decode(&fs::read("target/io.osnc").unwrap()).unwrap();
    let entry = p.main.unwrap();
    let mut slots = Vec::<u64>::new();
    for label in [
        "js_number",
        "js_missing",
        "js_length",
        "js_print_number",
        "js_print_bool",
        "js_write_arg",
        "js_newline",
        "js_write_text",
        "js_nan",
    ] {
        slots.push(p.fns.iter().position(|f| f.name == label).unwrap() as u64);
    }
    slots.push(p.vars.len() as u64);
    for _ in 0..16420 {
        p.vars.push("js".into());
    }
    p.source_paths.clear();
    for f in &mut p.fns {
        if let Some(local) = f.name.strip_prefix("std/host::") {
            f.name = format!("io_{local}");
        }
    }
    for (_, origin) in p.hidden.values_mut() {
        *origin = "io".into();
    }
    for file in &mut p.source_files {
        if file.starts_with("std/") {
            *file = format!("io/{}", file.rsplit('/').next().unwrap());
        }
    }
    let marker = "JS_INPUT_SOURCE";
    slots.push(p.source_files.len() as u64);
    p.source_files.push(marker.into());
    let body = &mut p.fns[entry].body;
    assert!(matches!(body.kind, ExprKind::Atom(Atom::Unit)));
    body.span = Span {
        file: 0,
        line: 987654,
        col: 123456,
    };
    let data = package::encode(&p).unwrap();
    let mut key = vec![0, 5, 0, 0, 0, 0];
    key.extend(987654u32.to_le_bytes());
    key.extend(123456u32.to_le_bytes());
    let begin = unique(&data, &key);
    let end = unique(&data, marker.as_bytes()) - 8;
    assert!(begin + key.len() < end);
    slots.extend([begin as u64, (end - begin - key.len()) as u64]);

    for label in ["js_math", "js_extreme", "js_finite"] {
        slots.push(p.fns.iter().position(|f| f.name == label).unwrap() as u64);
    }
    // Locate the two relocation points with the real v1 encoder.
    // The variable table immediately follows the last function.
    let first_change = |program: &Program| {
        let changed = package::encode(program).unwrap();
        data.iter().zip(&changed).position(|(a,b)| a != b).unwrap()
    };
    // Include handler signatures and nested effect rows as emitted by
    // Osnova. Only the main source span can differ between these builds.
    let mut busy = package::decode(&fs::read("target/io-busy.osnc").unwrap()).unwrap();
    assert_eq!(busy.fns.len(), p.fns.len());
    busy.fns[entry].body.span = p.fns[entry].body.span;
    let mut variant = p.clone();
    for (f, mut other) in variant.fns.iter_mut().zip(busy.fns) {
        other.name = f.name.clone();
        *f = other;
    }
    let encoded = package::encode(&variant).unwrap();
    assert_eq!(data.len(), encoded.len());
    let mut patches = vec![];
    for (at, (a, b)) in data.iter().zip(encoded).enumerate() {
        if *a != b {
            assert_eq!((*a, b), (0, 1), "unexpected difference at {at}");
            assert!(at < begin || (begin + key.len()..end).contains(&at));
            patches.push(if at < begin { at } else { at - key.len() } as u64);
        }
    }
    assert!(!patches.is_empty());
    slots.insert(13, patches.len() as u64);
    let count = p.fns.len() as u64;
    p.fns.push(p.fns[entry].clone());
    let count_at = first_change(&p);
    p.fns.pop();
    p.vars.push("end".into());
    let vars_at = first_change(&p);
    assert_eq!(&data[count_at..count_at+8], &count.to_le_bytes());
    assert_eq!(&data[vars_at..vars_at+8], &((p.vars.len()-1) as u64).to_le_bytes());
    assert!(count_at < begin && vars_at > begin + key.len() && vars_at < end);
    slots.extend([count, count_at as u64, (vars_at - begin - key.len()) as u64]);
    slots.push(p.fns.iter().position(|f| f.name == "js_parse").unwrap() as u64);
    slots.push(p.fns.iter().position(|f| f.name == "js_matches").unwrap() as u64);
    slots.push(p.fns.iter().position(|f| f.name == "js_radix").unwrap() as u64);
    slots.push(p.fns.iter().position(|f| f.name == "js_integer").unwrap() as u64);
    for label in ["js_fixed", "js_fixed_input", "js_decimal", "js_decimal_length", "js_char_code", "js_set_match", "js_set_count", "js_map_hit", "js_map_pick", "js_map_found", "js_map_size", "js_arg_compare", "js_arg_pick", "js_join_arg", "js_repeat_count", "js_upper", "js_index_of", "js_contains", "js_replace_parts", "js_slice"] {
        slots.push(p.fns.iter().position(|f| f.name == label).unwrap() as u64);
    }
    slots.extend(patches);
    let mut out: Vec<_> = slots.into_iter().flat_map(u64::to_le_bytes).collect();
    out.extend(&data[..begin]);
    out.extend(&data[begin + key.len()..end]);
    out.extend(&data[end + 8 + marker.len()..]);
    assert!(!out.windows(4).any(|s| s == b"std/"));
    let part = out.len().div_ceil(11);
    assert!(out.len() < 720896, "size {}", out.len());
    for (i, section) in out.chunks(part).enumerate() {
        fs::write(format!("target/io.{i}"), section).unwrap();
    }
}
