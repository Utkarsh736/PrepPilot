use fframes::{Duration, FFramesContext, Frame, Scene, Svgr, Transform, animation::Easing};

use crate::theme::*;

pub const VISIBLE: f32 = 4.4;
pub const DURATION: f32 = VISIBLE;

/// End card. The mark settles, the stamp lands, and the plane crosses the
/// dotted path. The last frame stays fully composed instead of fading out.
#[derive(Debug)]
pub struct CloseScene;

impl Scene for CloseScene {
    fn duration(&self) -> Duration<'_> {
        Duration::Seconds(DURATION)
    }

    fn render_frame<'a>(&'a self, frame: Frame, _ctx: &FFramesContext<'a, '_>) -> Svgr<'a> {
        let t = frame.seconds();

        let p = ease_out(((t - 0.15) / 2.8).clamp(0.0, 1.0));
        let plane_x = 220.0 + 1480.0 * p;
        let plane_y = 930.0 - 60.0 * p - 280.0 * p * (1.0 - p);
        let plane_angle = (-340.0 + 560.0 * p).atan2(1480.0).to_degrees();

        let mut path = String::new();
        for i in 0..=48 {
            let q = i as f32 / 48.0;
            let x = 220.0 + 1480.0 * q;
            let y = 930.0 - 60.0 * q - 280.0 * q * (1.0 - q);
            if i == 0 {
                path.push_str(&format!("M{x:.1} {y:.1}"));
            } else {
                path.push_str(&format!(" L{x:.1} {y:.1}"));
            }
        }

        fframes::svgr!(
            <g>
                <rect width="1920" height="1080" fill={PAPER} />
                {chrome("07 / 07", "CLEARED")}

                <g opacity={frame.animate(fframes::timeline!(
                    at -0.35 => 0.05, animate 0.0 => 1.0, Easing::EaseOut,
                ))}
                transform={frame.animate(fframes::timeline!(
                    at -0.35,
                    animate Transform::scale(0.9) => Transform::scale(1.0),
                    Easing::Spring { mass: 1.0, stiffness: 150.0, damping: 18.0 },
                ))}>
                    <g transform={Transform::translate(960.0, 270.0 + (t * 1.1).sin() * 3.0)}>
                        <g transform={frame.animate(fframes::timeline!(
                            at 0.0 => 4.4,
                            animate Transform::rotate(0.0) => Transform::rotate(24.0),
                            Easing::Linear,
                        ))}>
                            {tick_ring(0.0, 0.0, 136.0, GREEN, 0.22)}
                        </g>
                        <circle r="108" fill={CARD} stroke={LINE} stroke-width="1.5" />
                        {mark(0.0, 0.0, 60.0, GREEN)}
                    </g>
                </g>

                <text x="960" y="470" text-anchor="middle" font-family={SERIF} font-size="84" font-weight="600" letter-spacing="-2" fill={INK} opacity={frame.animate(fframes::timeline!(
                    at 0.05 => 0.55, animate 0.0 => 1.0, Easing::EaseOut,
                ))}>
                    "Prep Pilot"
                </text>

                <text x="960" y="540" text-anchor="middle" font-family={SANS} font-size="34" font-weight="400" fill={MUTED} opacity={frame.animate(fframes::timeline!(
                    at 0.25 => 0.75, animate 0.0 => 1.0, Easing::EaseOut,
                ))}>
                    "Practice the interview "
                    <tspan font-family={SERIF} font-style="italic" font-size="40" fill={INK}>"before"</tspan>
                    " it happens."
                </text>

                <g opacity={frame.animate(fframes::timeline!(
                    at 0.75 => 1.0, animate 0.0 => 1.0, Easing::EaseOut,
                ))}
                transform={Transform::translate(960.0, 630.0)}>
                    <g transform={frame.animate(fframes::timeline!(
                        at 0.75,
                        animate Transform::scale(1.32) => Transform::scale(1.0),
                        Easing::Spring { mass: 1.0, stiffness: 170.0, damping: 15.0 },
                    ))}>
                        <g transform="rotate(-3)">
                            <rect x="-300" y="-34" width="600" height="68" rx="4" fill={GREEN_TINT} stroke={GREEN} stroke-width="2.5" />
                            <rect x="-292" y="-26" width="584" height="52" rx="2" fill="none" stroke={GREEN} stroke-width="1" opacity="0.55" />
                            <text x="0" y="8" text-anchor="middle" font-family={MONO} font-size="22" font-weight="600" letter-spacing="4" fill={GREEN}>
                                "CLEARED FOR PRACTICE"
                            </text>
                        </g>
                    </g>
                </g>

                <g opacity={frame.animate(fframes::timeline!(
                    at 1.2 => 1.7, animate 0.0 => 1.0, Easing::EaseOut,
                ))}>
                    <circle cx="662" cy="733" r="5" fill={GREEN} />
                    <text x="684" y="740" font-family={MONO} font-size="17" font-weight="500" letter-spacing="2.5" fill={MUTED}>
                        "DEMO MODE INCLUDED · ADD A KEY FOR FULL AI"
                    </text>
                </g>

                <path d={path} fill="none" stroke={GREEN} stroke-width="2" stroke-dasharray="1 12" stroke-linecap="round" opacity="0.38" />
                <circle cx="220" cy="930" r="5" fill={GREEN} opacity="0.55" />
                <circle cx="1700" cy="870" r="5" fill={GREEN} opacity="0.55" />
                {plane(plane_x, plane_y, 2.0, plane_angle, GREEN)}
            </g>
        )
    }
}
