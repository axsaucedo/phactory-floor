// What the board draws itself: a few words, boxes and lines, in the fonts and colours of the reader. All else is md-editor's.
use objc2_core_foundation::*;
use objc2_core_graphics::*;
use objc2_core_text::*;
use std::ptr;

/// Red, green, blue.
pub type Rgb = (u8, u8, u8);

/// The three colours that lead, which ph names by its theme.
#[derive(Clone, Copy)]
pub struct Theme {
    pub lead: [Rgb; 3],
}

/// Letters on a button that is lit.
pub const DARK: Rgb = (11, 9, 18);
pub const DIM: Rgb = (143, 138, 163);
pub const LINE: Rgb = (42, 35, 64);

#[derive(Clone, Copy, Default, Debug)]
pub struct Rect {
    pub x: f64,
    pub y: f64,
    pub w: f64,
    pub h: f64,
}

impl Rect {
    pub fn has(&self, x: f64, y: f64) -> bool {
        x >= self.x && x < self.x + self.w && y >= self.y && y < self.y + self.h
    }
}

/// A line that has been broken and measured: how many letters, how wide, and its height above and below the base line.
#[cfg_attr(test, derive(Clone))]
struct Line {
    ct: CFRetained<CTLine>,
    letters: usize,
    wide: f64,
    up: f64,
    down: f64,
    /// What it says, for screens.rs.
    #[cfg(test)]
    what: String,
}

enum Draw {
    /// A line of text; the last says whether it has the three colours.
    Text(CFRetained<CTLine>, f64, f64, f64, bool),
    /// The last is how much of the ground it covers, 1 all of it.
    Fill(Rect, Rgb, f64, f64),
    Frame(Rect, Rgb, f64),
    /// Nothing is there again, and the ground of the terminal shows.
    Cut(Rect, f64),
}

/// An empty page that is drawn on by hand. All numbers are pixels of the screen, from its top left.
pub struct Sheet {
    /// From where to where each thing stands, and what it is.
    draws: Vec<(f64, f64, Draw)>,
    u: f64,
    theme: Theme,
    fonts: Vec<((u32, bool), CFRetained<CTFont>)>,
    space: CFRetained<CGColorSpace>,
    /// The same in words, for screens.rs: from the top, how high, from the left, and what.
    #[cfg(test)]
    pub said: Vec<(f64, f64, f64, String)>,
    /// Where each text and each box stands, and whether it is a text, for the check that nothing leaves its card.
    #[cfg(test)]
    pub spans: Vec<(Rect, bool, String)>,
}

#[cfg(test)]
type Words = (String, u64, Rgb, bool, u64);
#[cfg(test)]
thread_local!(static SET: std::cell::RefCell<std::collections::HashMap<Words, Vec<Line>>> = Default::default());

#[cfg(test)]
pub fn colour(c: Rgb) -> String {
    format!("#{:02x}{:02x}{:02x}", c.0, c.1, c.2)
}

impl Sheet {
    pub fn new(u: f64, theme: Theme) -> Sheet {
        Sheet { draws: Vec::new(), u, theme, fonts: Vec::new(), space: CGColorSpace::new_device_rgb().expect("colours"), #[cfg(test)] said: Vec::new(), #[cfg(test)] spans: Vec::new() }
    }

    #[cfg(test)]
    fn say(&mut self, r: Rect, what: String) {
        self.said.push((r.y, r.h, r.x, format!("{what} {:.0}x{:.0}", r.w, r.h)));
        self.spans.push((r, false, what));
    }

    fn font(&mut self, size: f64, bold: bool) -> CFRetained<CTFont> {
        let key = ((size * 10.0) as u32, bold);
        if let Some(f) = self.fonts.iter().find(|f| f.0 == key) {
            return f.1.clone();
        }
        // SAFETY: plain calls with valid arguments; a null matrix is none.
        let f = unsafe {
            let plain = CTFont::new_ui_font_for_language(CTFontUIFontType::System, size, None).unwrap_or_else(|| CTFont::with_name(&CFString::from_static_str("Helvetica Neue"), size, ptr::null()));
            let b = CTFontSymbolicTraits::TraitBold;
            if bold { plain.copy_with_symbolic_traits(0.0, ptr::null(), b, b).unwrap_or(plain) } else { plain }
        };
        self.fonts.push((key, f.clone()));
        f
    }

    /// Break a text into lines of a width.
    fn lines(&mut self, text: &str, size: f64, ink: Rgb, bold: bool, width: f64) -> Vec<Line> {
        // The same words come out the same each time, and setting them was a third of the work of the checks.
        #[cfg(test)]
        let key = (text.to_string(), size.to_bits(), ink, bold, width.to_bits());
        #[cfg(test)]
        if let Some(l) = SET.with_borrow(|s| s.get(&key).cloned()) {
            return l;
        }
        let Some(s) = CFMutableAttributedString::new(None, 0).filter(|_| !text.is_empty()) else { return Vec::new() };
        let n = text.encode_utf16().count() as isize;
        let (font, mut out) = (self.font(size, bold), Vec::new());
        #[cfg(test)]
        let (letters, how) = (text.encode_utf16().collect::<Vec<_>>(), format!("{size:.1}{} {}", if bold { " bold" } else { "" }, colour(ink)));
        let ink = CGColor::new_generic_rgb(ink.0 as f64 / 255.0, ink.1 as f64 / 255.0, ink.2 as f64 / 255.0, 1.0);
        // SAFETY: every range is inside the string, and each attribute has the type its name asks for.
        unsafe {
            CFMutableAttributedString::replace_string(Some(&s), CFRange { location: 0, length: 0 }, Some(&CFString::from_str(text)));
            let all = CFRange { location: 0, length: n };
            CFMutableAttributedString::set_attribute(Some(&s), all, Some(kCTFontAttributeName), Some(&font));
            CFMutableAttributedString::set_attribute(Some(&s), all, Some(kCTForegroundColorAttributeName), Some(&ink));
            let setter = CTTypesetter::with_attributed_string(&s);
            let mut at = 0;
            while at < n {
                let len = setter.suggest_line_break(at, width).clamp(1, n - at);
                let ct = setter.line(CFRange { location: at, length: len });
                let (mut up, mut down, mut lead) = (0.0, 0.0, 0.0);
                let wide = ct.typographic_bounds(&mut up, &mut down, &mut lead);
                out.push(Line { ct, letters: len as usize, wide, up, down, #[cfg(test)] what: format!("{how} \"{}\"", String::from_utf16_lossy(&letters[at as usize..(at + len) as usize])) });
                at += len;
            }
        }
        #[cfg(test)]
        SET.with_borrow_mut(|s| s.insert(key, out.clone()));
        out
    }

    fn set(&mut self, l: Line, x: f64, y: f64, height: f64, rainbow: bool) {
        #[cfg(test)]
        self.said.push((y, height, x, format!("{}{}", l.what, if rainbow { " in 3 colours" } else { "" })));
        #[cfg(test)]
        self.spans.push((Rect { x, y, w: l.wide, h: height }, true, l.what.clone()));
        self.draws.push((y - height, y + height * 2.0, Draw::Text(l.ct, x, y + (height + l.up - l.down) / 2.0, l.wide, rainbow)));
    }

    /// One line of words, cut with three dots if it is too long, from `at` or ending there. Its width.
    #[allow(clippy::too_many_arguments)]
    pub fn one(&mut self, text: &str, size: f64, ink: Rgb, bold: bool, at: (f64, f64), width: f64, height: f64, right: bool) -> f64 {
        let mut lines = self.lines(text, size * self.u, ink, bold, width);
        if lines.len() > 1 {
            let keep: String = text.chars().take(lines[0].letters.saturating_sub(2)).collect();
            lines = self.lines(&format!("{}\u{2026}", keep.trim_end()), size * self.u, ink, bold, 1e6);
        }
        let Some(l) = lines.into_iter().next() else { return 0.0 };
        let wide = l.wide;
        self.set(l, if right { at.0 - wide } else { at.0 }, at.1, height, false);
        wide
    }

    /// Words broken to a width. Where they end.
    #[allow(clippy::too_many_arguments)]
    pub fn words(&mut self, text: &str, size: f64, ink: Rgb, bold: bool, at: (f64, f64), width: f64, height: f64, rainbow: bool) -> f64 {
        let mut y = at.1;
        for l in self.lines(text, size * self.u, ink, bold, width) {
            self.set(l, at.0, y, height, rainbow);
            y += height;
        }
        y
    }

    pub fn fill(&mut self, r: Rect, c: Rgb, round: f64) {
        #[cfg(test)]
        self.say(r, format!("box {} round {round:.0}", colour(c)));
        self.draws.push((r.y, r.y + r.h, Draw::Fill(r, c, round, 1.0)));
    }

    pub fn cut(&mut self, r: Rect, round: f64) {
        #[cfg(test)]
        self.say(r, format!("hole round {round:.0}"));
        self.draws.push((r.y, r.y + r.h, Draw::Cut(r, round)));
    }

    /// A box under all that is on the page already. Its tone covers only a little, so that the wallpaper of the terminal
    /// shows through it nearly as beside it.
    pub fn ground(&mut self, r: Rect, fill: (Rgb, f64), line: Rgb, round: f64) {
        #[cfg(test)]
        self.say(r, format!("card {} at {:.2}, line {}, round {round:.0}", colour(fill.0), fill.1, colour(line)));
        self.draws.insert(0, (r.y, r.y + r.h, Draw::Frame(r, line, round)));
        self.draws.insert(0, (r.y, r.y + r.h, Draw::Fill(r, fill.0, round, fill.1)));
    }

    /// A light around a box, under all that is on the page already.
    pub fn glow(&mut self, r: Rect, c: Rgb, far: f64) {
        #[cfg(test)]
        self.say(r, format!("light {} far {far:.0}", colour(c)));
        for i in 1..=8 {
            let d = far * i as f64 / 8.0;
            self.draws.insert(0, (r.y - d, r.y + r.h + d, Draw::Fill(Rect { x: r.x - d, y: r.y - d, w: r.w + 2.0 * d, h: r.h + 2.0 * d }, c, r.h / 2.0 + d, 0.11)));
        }
    }

    /// Draw one thing into a strip that begins at `top` and is `h` high.
    fn paint(&self, ctx: &CGContext, d: &Draw, top: f64, h: f64) {
        let c = Some(ctx);
        // Core Graphics counts from the bottom.
        let path = |r: &Rect, round: f64| {
            let r = CGRect { origin: CGPoint { x: r.x, y: h - (r.y - top) - r.h }, size: CGSize { width: r.w, height: r.h } };
            let round = round.min(r.size.width / 2.0).min(r.size.height / 2.0).max(0.0);
            // SAFETY: no transform.
            let p = unsafe { CGPath::with_rounded_rect(r, round, round, ptr::null()) };
            CGContext::begin_path(c);
            CGContext::add_path(c, Some(&p));
        };
        let part = |v: u8| v as f64 / 255.0;
        match d {
            Draw::Text(l, x, base, wide, rainbow) => {
                CGContext::save_g_state(c);
                if *rainbow {
                    CGContext::set_text_drawing_mode(c, CGTextDrawingMode::Clip);
                }
                CGContext::set_text_position(c, *x, h - (base - top));
                // SAFETY: a line and a context, both alive.
                unsafe { l.draw(ctx) };
                if *rainbow {
                    self.rainbow(ctx, *x, *wide);
                }
                CGContext::restore_g_state(c);
            }
            Draw::Fill(r, k, round, much) => {
                CGContext::set_rgb_fill_color(c, part(k.0), part(k.1), part(k.2), *much);
                path(r, *round);
                CGContext::fill_path(c);
            }
            Draw::Cut(r, round) => {
                CGContext::save_g_state(c);
                CGContext::set_blend_mode(c, CGBlendMode::Clear);
                path(r, *round);
                CGContext::fill_path(c);
                CGContext::restore_g_state(c);
            }
            Draw::Frame(r, k, round) => {
                CGContext::set_rgb_stroke_color(c, part(k.0), part(k.1), part(k.2), 1.0);
                CGContext::set_line_width(c, self.u / 2.0 + 0.5);
                path(r, *round);
                CGContext::stroke_path(c);
            }
        }
    }

    /// The three colours of the theme from left to right, where the clip is.
    fn rainbow(&self, c: &CGContext, x: f64, wide: f64) {
        let k: Vec<f64> = self.theme.lead.iter().flat_map(|c| [c.0 as f64 / 255.0, c.1 as f64 / 255.0, c.2 as f64 / 255.0, 1.0]).collect();
        let at = [0.0, 0.4, 0.8];
        // SAFETY: three colours of four numbers, and three places.
        let g = unsafe { CGGradient::with_color_components(Some(&self.space), k.as_ptr(), at.as_ptr(), 3) };
        let all = CGGradientDrawingOptions::DrawsBeforeStartLocation | CGGradientDrawingOptions::DrawsAfterEndLocation;
        CGContext::draw_linear_gradient(Some(c), g.as_deref(), CGPoint { x, y: 0.0 }, CGPoint { x: x + wide, y: 0.0 }, all);
    }
}

/// One picture of several pages, each in its part of it: from `a` to `b` below the top of the picture, with the line `top`
/// of the page where the top of the picture is. Where nothing is drawn there is nothing: the terminal has its own ground.
pub fn compose(width: usize, height: usize, parts: &[(&Sheet, f64, f64, f64)]) -> Vec<u8> {
    let mut px = vec![0u8; width * height * 4];
    let Some(space) = CGColorSpace::new_device_rgb() else { return px };
    // SAFETY: the context writes into `px`, which is that large and lives longer.
    let ctx = unsafe { CGBitmapContextCreate(px.as_mut_ptr().cast(), width, height, 8, width * 4, Some(&space), CGImageAlphaInfo::PremultipliedLast.0) };
    let Some(ctx) = ctx else { return px };
    let (c, h) = (Some(&*ctx), height as f64);
    for (sheet, top, a, b) in parts {
        CGContext::save_g_state(c);
        CGContext::clip_to_rect(c, CGRect { origin: CGPoint { x: 0.0, y: h - b }, size: CGSize { width: width as f64, height: b - a } });
        sheet.draws.iter().filter(|d| d.1 > *top && d.0 < top + h).for_each(|d| sheet.paint(&ctx, &d.2, *top, h));
        CGContext::restore_g_state(c);
    }
    drop(ctx);
    px
}

/// A colour over part of a picture.
pub fn tint(px: &mut [u8], width: usize, r: &Rect, c: Rgb) {
    let height = px.len() / 4 / width.max(1);
    let clip = |v: f64, max: usize| (v.round().max(0.0) as usize).min(max);
    for y in clip(r.y, height)..clip(r.y + r.h, height) {
        for p in px[(y * width + clip(r.x, width)) * 4..(y * width + clip(r.x + r.w, width)) * 4].chunks_exact_mut(4) {
            p.copy_from_slice(&[c.0, c.1, c.2, 255]);
        }
    }
}

/// Core Graphics has each colour multiplied with its alpha, and a terminal takes it as it is.
pub fn straight(px: &mut [u8]) {
    for p in px.chunks_exact_mut(4).filter(|p| p[3] != 0 && p[3] != 255) {
        let a = p[3] as u32;
        p[..3].iter_mut().for_each(|v| *v = (*v as u32 * 255 / a).min(255) as u8);
    }
}
