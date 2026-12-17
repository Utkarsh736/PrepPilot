use fframes::{
    Duration, FFramesContext, FontStyle, Frame, Scene, Svgr, Transform, animation::Easing,
};

use crate::theme::*;

pub const VISIBLE: f32 = 4.2;
pub const DURATION: f32 = VISIBLE;

/// The route behind one answer: intent router, knowledge retrieval, then the
/// HR coach. Pulses cross the gaps as each node lights up.
#[derive(Debug)]
pub struct TraceScene;

impl Scene for TraceScene {
    fn duration(&self) -> Duration<'_> {
        Duration::Seconds(DURATION)
    }

    fn render_frame<'a>(&'a self, mut frame: Frame, ctx: &FFramesContext<'a, '_>) -> Svgr<'a> {
        let heading = fit_size(
            &mut frame,
            ctx,
            "Every hop is",
            SERIF,
            600,
            FontStyle::Normal,
            100,
            1120,
        ) as f32;
        let w1 = measure(
            &mut frame,
            ctx,
            "Every hop is",
            SERIF,
            600,
            FontStyle::Normal,
            heading as usize,
        );
        let w2 = measure(
            &mut frame,
            ctx,
            "on the record.",
            SERIF,
            600,
            FontStyle::Normal,
            heading as usize,
        );

        let line1 = fframes::svgr!(
            <text x="144" y="246" font-family={SERIF} font-size={heading} font-weight="600" letter-spacing="-3" fill={INK}>
                "Every hop is"
            </text>
        );
        let line2 = fframes::svgr!(
            <text x="144" y="352" font-family={SERIF} font-size={heading} font-weight="600" letter-spacing="-3" fill={GREEN}>
                "on the record."
            </text>
        );

        let nodes = [
            ("01", "Intent router", "HR / behavioral", -0.25),
            ("02", "Knowledge retrieval", "2 sources pulled", 0.42),
            ("03", "HR coach", "question ready", 1.0),
        ];
        let node_cards = nodes
            .into_iter()
            .enumerate()
            .map(|(i, (number, title, detail, active_at))| {
                let x = 184.0 + i as f32 * 576.0;
                let appear = frame.animate_runtime(fframes::AnimateRuntimeInput {
                    on_second: -0.55 + i as f32 * 0.08,
                    from: 0.0,
                    to: 1.0,
                    animation_runtime: &RISE,
                });
                let active = frame.animate_runtime(fframes::AnimateRuntimeInput {
                    on_second: active_at,
                    from: 0.0,
                    to: 1.0,
                    animation_runtime: &RISE,
                });
                fframes::svgr!(
                    <g opacity={appear} transform={Transform::translate(0.0, (1.0 - appear) * 22.0)}>
                        <rect x={x} y="570" width="400" height="120" rx="8" fill={CARD} stroke={LINE} stroke-width="1.5" />
                        <rect x={x} y="570" width="400" height="120" rx="8" fill={GREEN_TINT} stroke={GREEN} stroke-width="1.6" opacity={active} />
                        <rect x={x} y="604" width="6" height="52" rx="3" fill={GREEN} opacity={active} />
                        <text x={x + 24.0} y="606" font-family={MONO} font-size="14" font-weight="500" letter-spacing="2" fill={GREEN} opacity={active}>
                            {number}
                        </text>
                        <text x={x + 24.0} y="646" font-family={SANS} font-size="27" font-weight="600" fill={INK}>
                            {title}
                        </text>
                        <text x={x + 24.0} y="674" font-family={MONO} font-size="14" font-weight="500" fill={MUTED}>
                            {detail}
                        </text>
                    </g>
                )
            })
            .collect::<Vec<_>>();

        fframes::svgr!(
            <g>
                <rect width="1920" height="1080" fill={PAPER} />
                {chrome("06 / 07", "TRACE")}

                {reveal(&frame, "trace-l1", 144.0, 246.0, w1, heading, -0.95, line1)}
                {reveal(&frame, "trace-l2", 144.0, 352.0, w2, heading, -0.8, line2)}

                <text x="144" y="418" font-family={SANS} font-size="34" font-weight="400" fill={MUTED} opacity={frame.animate(fframes::timeline!(
                    at -0.55 => 0.15, animate 0.0 => 1.0, Easing::EaseOut,
                ))}>
                    "Intent router, knowledge retrieval, then the right coach."
                </text>

                <g opacity={frame.animate(fframes::timeline!(
                    at -0.5 => 0.2, animate 0.0 => 1.0, Easing::EaseOut,
                ))}
                transform={frame.animate(fframes::timeline!(
                    at -0.5,
                    animate Transform::translate(0.0, 34.0) => Transform::translate(0.0, 0.0),
                    Easing::Spring { mass: 1.0, stiffness: 150.0, damping: 20.0 },
                ))}>
                    {card_shell(144.0, 495.0, 1632.0, 430.0, CARD)}

                    <text x="184" y="545" font-family={MONO} font-size="17" font-weight="500" letter-spacing="3" fill={MUTED}>
                        "AGENT PIPELINE"
                    </text>
                    <g opacity={frame.animate(fframes::timeline!(
                        at 1.25 => 1.55, animate 0.0 => 1.0, Easing::EaseOut,
                    ))}>
                        <circle cx="1668" cy="539" r="5" fill={GREEN} />
                        <text x="1736" y="550" text-anchor="end" font-family={MONO} font-size="22" font-weight="600" fill={GREEN}>
                            "1.8s"
                        </text>
                    </g>

                    <path d="M584 630 H760" stroke={LINE} stroke-width="2" stroke-dasharray="4 9" stroke-linecap="round" />
                    <path d="M1160 630 H1336" stroke={LINE} stroke-width="2" stroke-dasharray="4 9" stroke-linecap="round" />
                    <path d="M584 630 H760" stroke={GREEN} stroke-width="2" stroke-dasharray="4 9" stroke-linecap="round" opacity={frame.animate(fframes::timeline!(
                        at 0.35 => 0.55, animate 0.0 => 1.0, Easing::EaseOut,
                    ))} />
                    <path d="M1160 630 H1336" stroke={GREEN} stroke-width="2" stroke-dasharray="4 9" stroke-linecap="round" opacity={frame.animate(fframes::timeline!(
                        at 0.93 => 1.13, animate 0.0 => 1.0, Easing::EaseOut,
                    ))} />

                    <g opacity={frame.animate(fframes::timeline!(
                        at 0.42 => 0.58, animate 0.0 => 1.0, Easing::EaseOut,
                    ))}
                    transform={frame.animate(fframes::timeline!(
                        at 0.42 => 0.86,
                        animate Transform::translate(584.0, 630.0) => Transform::translate(760.0, 630.0),
                        Easing::EaseInOut,
                    ))}>
                        <circle r="7" fill={GREEN} />
                    </g>
                    <g opacity={frame.animate(fframes::timeline!(
                        at 1.0 => 1.16, animate 0.0 => 1.0, Easing::EaseOut,
                    ))}
                    transform={frame.animate(fframes::timeline!(
                        at 1.0 => 1.44,
                        animate Transform::translate(1160.0, 630.0) => Transform::translate(1336.0, 630.0),
                        Easing::EaseInOut,
                    ))}>
                        <circle r="7" fill={GREEN} />
                    </g>

                    {node_cards}

                    <path d="M184 718 H1736" stroke={LINE} stroke-width="1.5" />
                    <text x="184" y="754" font-family={MONO} font-size="14" font-weight="500" letter-spacing="3" fill={GREEN}>
                        "GROUNDED CONTEXT"
                    </text>
                    <text x="1736" y="754" text-anchor="end" font-family={MONO} font-size="13" font-weight="500" letter-spacing="2" fill={FAINT}>
                        "ATTACHED BEFORE THE MODEL SPEAKS"
                    </text>

                    <g opacity={frame.animate(fframes::timeline!(
                        at 1.25 => 1.55, animate 0.0 => 1.0, Easing::EaseOut,
                    ))}>
                        <rect x="184" y="781" width="8" height="8" fill={GREEN} />
                        <text x="208" y="794" font-family={MONO} font-size="15" font-weight="500" fill={GREEN}>
                            "resume.pdf"
                        </text>
                        <text x="430" y="796" font-family={SANS} font-size="21" font-weight="400" fill={INK}>
                            "Led a 6-service payments split."
                        </text>

                        <rect x="184" y="827" width="8" height="8" fill={AMBER} />
                        <text x="208" y="840" font-family={MONO} font-size="15" font-weight="500" fill={AMBER}>
                            "payments-jd.txt"
                        </text>
                        <text x="430" y="842" font-family={SANS} font-size="21" font-weight="400" fill={INK}>
                            "Event-driven systems, on-call ownership."
                        </text>
                    </g>

                    <text x="184" y="892" font-family={MONO} font-size="13" font-weight="500" letter-spacing="2" fill={FAINT}>
                        "THE SELECTED FRAGMENTS RIDE WITH THE PROMPT"
                    </text>
                </g>

                <text x="144" y="1002" font-family={MONO} font-size="18" font-weight="500" letter-spacing="2.5" fill={MUTED}>
                    "ROUTER / RETRIEVAL / COACH"
                </text>
                <text x="1776" y="1002" text-anchor="end" font-family={MONO} font-size="18" font-weight="500" letter-spacing="2.5" fill={FAINT}>
                    "PIPELINE TRACE · EVERY MESSAGE"
                </text>
            </g>
        )
    }
}
