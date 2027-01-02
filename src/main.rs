// The board beside the phantom. bin/board starts it, and has the commands of the phantom too (store.py).
mod board;
mod clock;
mod draw;
mod entry;
mod json;
mod place;
mod py;
mod store;
mod work;

use md_editor::page;

fn main() {
    let words: Vec<String> = std::env::args_os().skip(1).map(|w| w.to_string_lossy().into_owned()).collect();
    if words.first().is_some_and(|w| w == "work") {
        std::process::exit(work::run(&words[1..]));
    }
    let (Some(store), Some(dir)) = (std::env::var_os("BOARD_STORE"), std::env::var_os("BOARD_DIR")) else { fail("start it with bin/board, which knows where its entries are", 1) };
    // The three colours that lead, as ph names them: rrggbb,rrggbb,rrggbb.
    let one = |h: &str| u32::from_str_radix(h, 16).ok().map(|v| ((v >> 16) as u8, (v >> 8) as u8, v as u8));
    let theme: Option<Vec<page::Rgb>> = std::env::var("PH_THEME").ok().and_then(|t| t.split(',').map(one).collect());
    if let Some(Ok(l)) = theme.map(<[page::Rgb; 3]>::try_from) {
        let _ = page::LEAD.set(l);
    }
    let Ok(mut tty) = board::Tty::open() else { fail("no terminal", 1) };
    let (size, pictures) = tty.ask();
    if !pictures {
        drop(tty);
        fail("Phactory Floor needs a terminal that shows pictures, as Ghostty does", 3);
    }
    if let Err(e) = board::run(tty, store.into(), dir.into(), size) {
        fail(&e, 1);
    }
}

fn fail(what: &str, code: i32) -> ! {
    eprintln!("floor: {what}");
    std::process::exit(code)
}
