//! The Prep Pilot visual system: warm paper, warm ink, one clearance green,
//! hairline rules and mono instrument labels. Everything here is drawn from
//! the app's `globals.css` and brand mark, scaled for a 1920x1080 canvas.

use fframes::animation::{AnimationRuntime, Easing};
use fframes::{
    AnimateRuntimeInput, FFramesContext, FontQuery, FontStyle, Frame, Svgr, Transform,
};
use std::sync::LazyLock;

pub const PAPER: &str = "#faf9f6";
pub const PANEL: &str = "#f5f4f1";
pub const CARD: &str = "#ffffff";
pub const INK: &str = "#262420";
pub const MUTED: &str = "#67635a";
pub const FAINT: &str = "#9a958b";
pub const LINE: &str = "#e5e3dd";
pub const GREEN: &str = "#195e3f";
pub const GREEN_SOFT: &str = "#cee5d7";
pub const GREEN_TINT: &str = "#eaf2ed";
pub const AMBER: &str = "#b47825";
pub const ORANGE: &str = "#a74639";
pub const TEAL: &str = "#00848b";

pub const SERIF: &str = "Fraunces";
pub const SANS: &str = "Geist";
pub const MONO: &str = "Geist Mono";

/// Time a scene spends fading out while the next one fades in.
pub const OVERLAP: f32 = 0.35;

pub static RISE: LazyLock<AnimationRuntime> =
    LazyLock::new(|| AnimationRuntime::new(0.75, &Easing::EaseOut));

/// Editorial line reveal: the line slides up from behind a clipping edge.
/// `start` may differ per line, so this uses the runtime API instead of a
/// cached inline timeline.
pub fn reveal<'a>(
    frame: &Frame,
    id: &'a str,
    x: f32,
    y: f32,
    width: f32,
    size: f32,
    start: f32,
    content: Svgr<'a>,
) -> Svgr<'a> {
    let p = frame.animate_runtime(AnimateRuntimeInput {
        on_second: start,
        from: 0.0,
        to: 1.0,
        animation_runtime: &RISE,
    });
    let dy = (1.0 - p) * size * 1.08;
    let top = y - size * 1.02;
    let height = size * 1.34;

    fframes::svgr!(
        <g>
            <defs>
                <clipPath id={id}>
                    <rect x={x - 8.0} y={top} width={width + 16.0} height={height} />
                </clipPath>
            </defs>
            <g clip-path={format!("url(#{id})")}>
                <g transform={Transform::translate(0.0, dy)}>{content}</g>
            </g>
        </g>
    )
}

/// Cross-fade envelope for the middle scenes.
pub fn crossfade(t: f32, duration: f32) -> f32 {
    let enter = (t / 0.26).clamp(0.0, 1.0);
    let leave = ((duration - t) / OVERLAP).clamp(0.0, 1.0);
    enter * leave
}

/// Fade-out only, for the opening scene.
pub fn fade_out(t: f32, duration: f32) -> f32 {
    ((duration - t) / OVERLAP).clamp(0.0, 1.0)
}

pub fn ease_out(x: f32) -> f32 {
    let x = x.clamp(0.0, 1.0);
    1.0 - (1.0 - x).powi(3)
}

/// Largest size up to `preferred` where `text` fits `max_width`.
pub fn fit_size<'a>(
    frame: &mut Frame,
    ctx: &FFramesContext<'a, '_>,
    text: &'a str,
    family: &str,
    weight: u16,
    style: FontStyle,
    preferred: usize,
    max_width: usize,
) -> usize {
    let mut size = preferred;
    loop {
        let font = FontQuery {
            family,
            size,
            weight,
            style,
            ..Default::default()
        };
        match frame.text_width(ctx, font, text) {
            Some(width) if width > max_width && size > 24 => size -= 2,
            _ => return size,
        }
    }
}

pub fn measure<'a>(
    frame: &mut Frame,
    ctx: &FFramesContext<'a, '_>,
    text: &'a str,
    family: &str,
    weight: u16,
    style: FontStyle,
    size: usize,
) -> f32 {
    let font = FontQuery {
        family,
        size,
        weight,
        style,
        ..Default::default()
    };
    frame.text_width(ctx, font, text).unwrap_or(0) as f32
}

/// Simplified attitude indicator — the same construction as `BrandMark`.
pub fn mark<'a>(x: f32, y: f32, r: f32, color: &'a str) -> Svgr<'a> {
    let stroke = (r * 0.168).max(1.2);
    let half = r * 0.78;
    let horizon = format!("M{} {} H{}", x - half, y, x + half);
    let top_tick = format!("M{} {} V{}", x, y - r * 0.94, y - r * 0.72);
    let bottom_tick = format!("M{} {} V{}", x, y + r * 0.72, y + r * 0.94);

    fframes::svgr!(
        <g>
            <circle cx={x} cy={y} r={r} stroke={color} stroke-width={stroke} fill="none" />
            <path d={horizon} stroke={color} stroke-width={stroke} stroke-linecap="round" />
            <path d={top_tick} stroke={color} stroke-width={stroke * 0.86} stroke-linecap="round" />
            <path d={bottom_tick} stroke={color} stroke-width={stroke * 0.86} stroke-linecap="round" />
            <circle cx={x} cy={y} r={r * 0.22} fill={color} />
        </g>
    )
}

/// Instrument ring with 72 ticks, a long one every five degrees.
pub fn tick_ring<'a>(x: f32, y: f32, r: f32, color: &'a str, opacity: f32) -> Svgr<'a> {
    let mut d = String::new();
    for i in 0..72 {
        let angle = (i as f32) * 5.0 * std::f32::consts::PI / 180.0;
        let long = i % 6 == 0;
        let inner = if long { r * 0.90 } else { r * 0.95 };
        let (sin, cos) = angle.sin_cos();
        d.push_str(&format!(
            "M{:.2} {:.2} L{:.2} {:.2}",
            x + inner * sin,
            y - inner * cos,
            x + r * sin,
            y - r * cos
        ));
    }
    fframes::svgr!(
        <path d={d} stroke={color} stroke-width="1.6" stroke-linecap="round" opacity={opacity} />
    )
}

/// Small plane silhouette, centered on `x, y`.
pub fn plane<'a>(x: f32, y: f32, scale: f32, rotate: f32, color: &'a str) -> Svgr<'a> {
    fframes::svgr!(
        <g transform={format!(
            "translate({x} {y}) rotate({rotate}) scale({scale}) translate(-12 -12)"
        )}>
            <path d="M2 12.5 22 3l-7.2 18.4-2.6-7.6L2 12.5Z" fill={color} />
        </g>
    )
}

/// Top instrument chrome: mark + wordmark on the left, phase on the right.
pub fn chrome<'a>(index: &'a str, phase: &'a str) -> Svgr<'a> {
    fframes::svgr!(
        <g>
            <g transform={Transform::translate(144.0, 78.0)}>
                {mark(0.0, 0.0, 13.0, GREEN)}
            </g>
            <text x="174" y="86" font-family={MONO} font-size="19" font-weight="500" letter-spacing="3" fill={MUTED}>
                "PREP PILOT"
            </text>
            <text x="1776" y="86" text-anchor="end" font-family={MONO} font-size="19" font-weight="500" letter-spacing="3" fill={MUTED}>
                {format!("{index}  ·  {phase}")}
            </text>
            <path d="M144 112 H1776" stroke={LINE} stroke-width="1.5" />
        </g>
    )
}

/// Hairline card with a paper-stack offset instead of a shadow.
pub fn card_shell<'a>(x: f32, y: f32, w: f32, h: f32, fill: &'a str) -> Svgr<'a> {
    fframes::svgr!(
        <g>
            <rect x={x + 7.0} y={y + 7.0} width={w} height={h} rx="10" fill="#ece9e2" />
            <rect x={x} y={y} width={w} height={h} rx="10" fill={fill} stroke={LINE} stroke-width="1.5" />
        </g>
    )
}
