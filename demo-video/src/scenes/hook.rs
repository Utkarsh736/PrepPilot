use fframes::{
    animation::Easing, Duration, FFramesContext, FontStyle, Frame, Scene, Svgr, Transform,
};

use crate::theme::*;

pub const VISIBLE: f32 = 3.7;
pub const DURATION: f32 = VISIBLE + OVERLAP;

/// Cold open: the attitude indicator settles while the product line rises
/// line by line. The first frame already carries the brand and the headline.
#[derive(Debug)]
pub struct HookScene;

impl Scene for HookScene {
    fn duration(&self) -> Duration<'_> {
        Duration::Seconds(DURATION)
    }

    fn render_frame<'a>(&'a self, mut frame: Frame, ctx: &FFramesContext<'a, '_>) -> Svgr<'a> {
        let t = frame.seconds();
        let fade = fade_out(t, DURATION);
        let size = fit_size(
            &mut frame,
            ctx,
            "before it happens.",
            SERIF,
            600,
            FontStyle::Normal,
            136,
            1120,
        ) as f32;

        let w1 = measure(
            &mut frame,
            ctx,
            "Practice the",
            SERIF,
            600,
            FontStyle::Normal,
            size as usize,
        );
        let w2 = measure(
            &mut frame,
            ctx,
            "interview",
            SERIF,
            600,
            FontStyle::Normal,
            size as usize,
        );
        let w3 = measure(
            &mut frame,
            ctx,
            "before it happens.",
            SERIF,
            600,
            FontStyle::Normal,
            size as usize,
        );
        let before = measure(
            &mut frame,
            ctx,
            "before",
            SERIF,
            600,
            FontStyle::Italic,
            size as usize,
        );

        let underline = {
            let p = ease_out(((t - 0.95) / 0.55).clamp(0.0, 1.0));
            ((before + 14.0) * p).max(0.5)
        };

        let line1 = fframes::svgr!(
            <text x="144" y="455" font-family={SERIF} font-size={size} font-weight="600" letter-spacing="-3" fill={INK}>
                "Practice the"
            </text>
        );
        let line2 = fframes::svgr!(
            <text x="144" y="588" font-family={SERIF} font-size={size} font-weight="600" letter-spacing="-3" fill={GREEN}>
                "interview"
            </text>
        );
        let line3 = fframes::svgr!(
            <text x="144" y="721" font-family={SERIF} font-size={size} font-weight="600" letter-spacing="-3" fill={INK}>
                <tspan font-style="italic">"before"</tspan>
                " it happens."
            </text>
        );

        fframes::svgr!(
            <g opacity={fade}>
                <rect width="1920" height="1080" fill={PAPER} />
                {chrome("01 / 07", "PREFLIGHT")}

                <g opacity={frame.animate(fframes::timeline!(
                    at -0.4 => 0.25, animate 0.0 => 1.0, Easing::EaseOut,
                ))}>
                    <rect x="144" y="279" width="10" height="10" fill={GREEN} />
                    <text x="170" y="290" font-family={MONO} font-size="20" font-weight="500" letter-spacing="3" fill={MUTED}>
                        "AI INTERVIEW COACH · GROUNDED IN YOUR DOCUMENTS"
                    </text>
                </g>

                {reveal(&frame, "hook-l1", 144.0, 455.0, w1, size, -0.95, line1)}
                {reveal(&frame, "hook-l2", 144.0, 588.0, w2, size, 0.10, line2)}
                {reveal(&frame, "hook-l3", 144.0, 721.0, w3, size, 0.26, line3)}

                <rect x="144" y={735.0} width={underline} height="5" rx="2" fill={GREEN} opacity={if t > 0.95 { 1.0 } else { 0.0 }} />

                <g opacity={frame.animate(fframes::timeline!(
                    at 1.0 => 1.45, animate 0.0 => 1.0, Easing::EaseOut,
                ))}>
                    <text x="144" y="806" font-family={SANS} font-size="36" font-weight="400" fill={MUTED}>
                        "Realistic rounds, scored answers,"
                    </text>
                    <text x="144" y="854" font-family={SANS} font-size="36" font-weight="400" fill={MUTED}>
                        "and a resume rewritten for the job."
                    </text>
                </g>

                <path d="M1258 180 V930" stroke={LINE} stroke-width="1.5" />

                <g transform={Transform::translate(1520.0, 552.0 + (t * 1.1).sin() * 3.0)}>
                    {tick_ring(0.0, 0.0, 232.0, GREEN, 0.26)}
                    <circle r="196" fill={CARD} stroke={LINE} stroke-width="1.5" />
                    <circle r="196" fill="none" stroke={GREEN_SOFT} stroke-width="2" />

                    <defs>
                        <clipPath id="hook-dial">
                            <circle r="192" />
                        </clipPath>
                    </defs>
                    <g clip-path="url(#hook-dial)">
                        <g transform={frame.animate(fframes::timeline!(
                            at 0.0 => 1.7,
                            animate Transform::rotate(-18.0) => Transform::rotate(0.0),
                            Easing::Spring { mass: 1.0, stiffness: 80.0, damping: 13.0 },
                        ))}>
                            <path d="M-196 0 A196 196 0 0 0 196 0 Z" fill={GREEN_TINT} />
                            <path d="M-196 0 H196" stroke={GREEN} stroke-width="3.5" stroke-linecap="round" />
                            <path d="M-56 0 V-16 M56 0 V-16 M-116 0 V-9 M116 0 V-9" stroke={GREEN} stroke-width="3" stroke-linecap="round" />
                        </g>
                    </g>

                    <path d="M-60 -172 V-158 M60 -172 V-158 M-118 -128 L-106 -119 M118 -128 L106 -119" stroke={GREEN} stroke-width="2.5" stroke-linecap="round" opacity="0.5" />
                    <circle r="9" fill={GREEN} />
                    <circle r="3.5" fill={PAPER} />
                </g>

                <g opacity={frame.animate(fframes::timeline!(
                    at 1.25 => 1.7, animate 0.0 => 1.0, Easing::EaseOut,
                ))}>
                    <rect x="1362" y="824" width="316" height="54" rx="27" fill={GREEN_TINT} stroke={GREEN_SOFT} stroke-width="1.5" />
                    <circle cx="1396" cy="851" r="5" fill={GREEN} />
                    <text x="1416" y="858" font-family={MONO} font-size="18" font-weight="500" letter-spacing="2.5" fill={GREEN}>
                        "FOUR COACHES READY"
                    </text>
                </g>

                <text x="144" y="1002" font-family={MONO} font-size="18" font-weight="500" letter-spacing="2.5" fill={FAINT} opacity={frame.animate(fframes::timeline!(
                    at 1.35 => 1.8, animate 0.0 => 1.0, Easing::EaseOut,
                ))}>
                    "NO ACCOUNT · NO API KEY · DEMO MODE INCLUDED"
                </text>
            </g>
        )
    }
}
