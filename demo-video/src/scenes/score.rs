use fframes::{
    Duration, FFramesContext, FontStyle, Frame, Scene, Svgr, Transform, animation::Easing,
};

use crate::theme::*;

pub const VISIBLE: f32 = 4.8;
pub const DURATION: f32 = VISIBLE;

/// One answer, one rubric. The stamp lands first, then the four dimensions
/// fill in and the STAR chips resolve.
#[derive(Debug)]
pub struct ScoreScene;

impl Scene for ScoreScene {
    fn duration(&self) -> Duration<'_> {
        Duration::Seconds(DURATION)
    }

    fn render_frame<'a>(&'a self, mut frame: Frame, ctx: &FFramesContext<'a, '_>) -> Svgr<'a> {
        let heading = fit_size(
            &mut frame,
            ctx,
            "Every answer gets",
            SERIF,
            600,
            FontStyle::Normal,
            100,
            1120,
        ) as f32;
        let w1 = measure(
            &mut frame,
            ctx,
            "Every answer gets",
            SERIF,
            600,
            FontStyle::Normal,
            heading as usize,
        );
        let w2 = measure(
            &mut frame,
            ctx,
            "a scorecard.",
            SERIF,
            600,
            FontStyle::Normal,
            heading as usize,
        );

        let line1 = fframes::svgr!(
            <text x="144" y="246" font-family={SERIF} font-size={heading} font-weight="600" letter-spacing="-3" fill={INK}>
                "Every answer gets"
            </text>
        );
        let line2 = fframes::svgr!(
            <text x="144" y="352" font-family={SERIF} font-size={heading} font-weight="600" letter-spacing="-3" fill={GREEN}>
                "a scorecard."
            </text>
        );

        let dims = [
            ("Relevance", 9.0),
            ("Structure", 8.0),
            ("Depth", 8.0),
            ("Communication", 9.0),
        ];
        let bars = dims
            .into_iter()
            .enumerate()
            .map(|(i, (label, score))| {
                let start = 0.30 + i as f32 * 0.09;
                let width: f32 = frame.animate_runtime(fframes::AnimateRuntimeInput {
                    on_second: start,
                    from: 0.0,
                    to: score / 10.0 * 600.0,
                    animation_runtime: &RISE,
                });
                let y = 620.0 + i as f32 * 70.0;
                fframes::svgr!(
                    <g>
                        <text x="720" y={y} font-family={MONO} font-size="17" font-weight="500" letter-spacing="2" fill={MUTED}>
                            {label.to_uppercase()}
                        </text>
                        <rect x="960" y={y - 15.0} width="600" height="10" rx="5" fill={LINE} />
                        <rect x="960" y={y - 15.0} width={width.max(0.5)} height="10" rx="5" fill={GREEN} />
                        <text x="1600" y={y} text-anchor="end" font-family={MONO} font-size="20" font-weight="600" fill={INK}>
                            {format!("{score:.0}")}
                        </text>
                    </g>
                )
            })
            .collect::<Vec<_>>();

        let star = ["S", "T", "A", "R"];
        let chips = star
            .into_iter()
            .enumerate()
            .map(|(i, letter)| {
                let start = 1.25 + i as f32 * 0.07;
                let p = frame.animate_runtime(fframes::AnimateRuntimeInput {
                    on_second: start,
                    from: 0.0,
                    to: 1.0,
                    animation_runtime: &RISE,
                });
                let x = 200.0 + i as f32 * 78.0;
                fframes::svgr!(
                    <g opacity={p} transform={Transform::translate(0.0, (1.0 - p) * 10.0)}>
                        <rect x={x} y="812" width="64" height="44" rx="5" fill={GREEN_TINT} stroke={GREEN_SOFT} stroke-width="1.2" />
                        <text x={x + 32.0} y="842" text-anchor="middle" font-family={MONO} font-size="20" font-weight="600" fill={GREEN}>
                            {letter}
                        </text>
                    </g>
                )
            })
            .collect::<Vec<_>>();

        fframes::svgr!(
            <g>
                <rect width="1920" height="1080" fill={PAPER} />
                {chrome("04 / 07", "DEBRIEF")}

                {reveal(&frame, "score-l1", 144.0, 246.0, w1, heading, -0.95, line1)}
                {reveal(&frame, "score-l2", 144.0, 352.0, w2, heading, -0.8, line2)}

                <text x="144" y="418" font-family={SANS} font-size="34" font-weight="400" fill={MUTED} opacity={frame.animate(fframes::timeline!(
                    at -0.55 => 0.15, animate 0.0 => 1.0, Easing::EaseOut,
                ))}>
                    "Relevance, structure, depth, communication."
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

                    <text x="200" y="566" font-family={MONO} font-size="17" font-weight="500" letter-spacing="3" fill={MUTED}>
                        "OVERALL"
                    </text>

                    <g opacity={frame.animate(fframes::timeline!(
                        at 0.45 => 0.85, animate 0.0 => 1.0, Easing::EaseOut,
                    ))}
                    transform={frame.animate(fframes::timeline!(
                        at 0.45,
                        animate Transform::scale(0.86) => Transform::scale(1.0),
                        Easing::Spring { mass: 1.0, stiffness: 180.0, damping: 16.0 },
                    ))}>
                        <rect x="188" y="590" width="360" height="150" rx="5" fill="none" stroke={GREEN} stroke-width="2" />
                        <text x="206" y="716" font-family={MONO} font-size="126" font-weight="600" letter-spacing="-6" fill={GREEN}>
                            "8.4"
                        </text>
                        <text x="448" y="712" font-family={MONO} font-size="26" font-weight="500" fill={MUTED}>
                            "/ 10"
                        </text>
                    </g>

                    <text x="200" y="792" font-family={MONO} font-size="15" font-weight="500" letter-spacing="2.5" fill={FAINT}>
                        "STAR STRUCTURE"
                    </text>
                    {chips}

                    <path d="M680 550 V872" stroke={LINE} stroke-width="1.5" />

                    <text x="720" y="566" font-family={MONO} font-size="17" font-weight="500" letter-spacing="3" fill={MUTED}>
                        "RUBRIC"
                    </text>
                    {bars}

                    <path d="M720 862 H1600" stroke={LINE} stroke-width="1.5" />
                    <rect x="720" y="882" width="9" height="9" fill={AMBER} />
                    <text x="742" y="892" font-family={MONO} font-size="15" font-weight="500" letter-spacing="2" fill={AMBER}>
                        "FIX"
                    </text>
                    <text x="796" y="892" font-family={SANS} font-size="22" font-weight="400" fill={INK}>
                        "Name the metric: latency, cost, or uptime."
                    </text>
                </g>

                <text x="144" y="1002" font-family={MONO} font-size="18" font-weight="500" letter-spacing="2.5" fill={MUTED}>
                    "RUBRIC · STAR · ONE FIX AT A TIME"
                </text>
                <text x="1776" y="1002" text-anchor="end" font-family={MONO} font-size="18" font-weight="500" letter-spacing="2.5" fill={FAINT}>
                    "HEURISTIC SCORING IN DEMO MODE"
                </text>
            </g>
        )
    }
}
