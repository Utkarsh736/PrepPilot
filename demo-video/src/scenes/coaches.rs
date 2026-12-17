use fframes::{
    Duration, FFramesContext, FontStyle, Frame, Scene, Svgr, Transform, animation::Easing,
};

use crate::theme::*;

pub const VISIBLE: f32 = 5.2;
pub const DURATION: f32 = VISIBLE;

/// Four rounds on the left, one live question on the right. The question
/// types itself in so the scene keeps moving through the hold.
#[derive(Debug)]
pub struct CoachesScene;

impl Scene for CoachesScene {
    fn duration(&self) -> Duration<'_> {
        Duration::Seconds(DURATION)
    }

    fn render_frame<'a>(&'a self, mut frame: Frame, ctx: &FFramesContext<'a, '_>) -> Svgr<'a> {
        let t = frame.seconds();
        let heading = fit_size(
            &mut frame,
            ctx,
            "One question at a time.",
            SERIF,
            600,
            FontStyle::Normal,
            100,
            1120,
        ) as f32;
        let w1 = measure(
            &mut frame,
            ctx,
            "Four coaches.",
            SERIF,
            600,
            FontStyle::Normal,
            heading as usize,
        );
        let w2 = measure(
            &mut frame,
            ctx,
            "One question at a time.",
            SERIF,
            600,
            FontStyle::Normal,
            heading as usize,
        );

        let line1 = fframes::svgr!(
            <text x="144" y="246" font-family={SERIF} font-size={heading} font-weight="600" letter-spacing="-3" fill={INK}>
                "Four coaches."
            </text>
        );
        let line2 = fframes::svgr!(
            <text x="144" y="352" font-family={SERIF} font-size={heading} font-weight="600" letter-spacing="-3" fill={GREEN}>
                "One question at a time."
            </text>
        );

        let rounds = [
            ("01", "HR / behavioral", GREEN, true),
            ("02", "Technical", AMBER, false),
            ("03", "Coding", ORANGE, false),
            ("04", "Culture fit", TEAL, false),
        ];
        let rows = rounds
            .into_iter()
            .enumerate()
            .map(|(i, (number, name, dot, active))| {
                let start = -0.45 + i as f32 * 0.08;
                let p = frame.animate_runtime(fframes::AnimateRuntimeInput {
                    on_second: start,
                    from: 0.0,
                    to: 1.0,
                    animation_runtime: &RISE,
                });
                let y = 520.0 + i as f32 * 100.0;
                let fill = if active { GREEN_TINT } else { CARD };
                let stroke = if active { GREEN } else { LINE };
                fframes::svgr!(
                    <g opacity={p} transform={Transform::translate((1.0 - p) * -28.0, 0.0)}>
                        <rect x="144" y={y} width="600" height="78" rx="8" fill={fill} stroke={stroke} stroke-width={if active { 1.6 } else { 1.2 }} />
                        <rect x="144" y={y} width="6" height="78" rx="3" fill={if active { GREEN } else { LINE }} />
                        <text x="176" y={y + 48.0} font-family={MONO} font-size="18" font-weight="500" letter-spacing="2" fill={FAINT}>
                            {number}
                        </text>
                        <circle cx="238" cy={y + 40.0} r="5.5" fill={dot} />
                        <text x="264" y={y + 49.0} font-family={SANS} font-size="29" font-weight={if active { "600" } else { "400" }} fill={INK}>
                            {name}
                        </text>
                        {if active {
                            Some(fframes::svgr!(
                                <g opacity={frame.animate(fframes::timeline!(
                                    at 0.25 => 0.65, animate 0.0 => 1.0, Easing::EaseOut,
                                ))}>
                                    <circle cx="650" cy={y + 40.0} r="5" fill={GREEN} />
                                    <text x="662" y={y + 46.0} font-family={MONO} font-size="14" font-weight="500" letter-spacing="2" fill={GREEN}>
                                        "ACTIVE"
                                    </text>
                                </g>
                            ))
                        } else {
                            None
                        }}
                    </g>
                )
            })
            .collect::<Vec<_>>();

        let question_1 = "Walk me through the payments split.";
        let question_2 = "What was the hardest trade-off?";
        let n1 = (((t - 0.5) * 30.0).max(0.0) as usize).min(question_1.len());
        let n2 = (((t - 1.15) * 30.0).max(0.0) as usize).min(question_2.len());
        let shown_1 = &question_1[..n1];
        let shown_2 = &question_2[..n2];

        let caret = if n1 < question_1.len() {
            Some((
                860.0 + measure(&mut frame, ctx, shown_1, SANS, 400, FontStyle::Normal, 40),
                650.0,
            ))
        } else if n2 < question_2.len() {
            Some((
                860.0 + measure(&mut frame, ctx, shown_2, SANS, 400, FontStyle::Normal, 40),
                712.0,
            ))
        } else if t < 3.8 {
            Some((
                860.0
                    + measure(
                        &mut frame,
                        ctx,
                        question_2,
                        SANS,
                        400,
                        FontStyle::Normal,
                        40,
                    ),
                712.0,
            ))
        } else {
            None
        };
        let blink = ((t * 2.4).sin() > -0.1) as u8 as f32;

        fframes::svgr!(
            <g>
                <rect width="1920" height="1080" fill={PAPER} />
                {chrome("03 / 07", "PATTERN")}

                {reveal(&frame, "coach-l1", 144.0, 246.0, w1, heading, -0.95, line1)}
                {reveal(&frame, "coach-l2", 144.0, 352.0, w2, heading, -0.8, line2)}

                <text x="144" y="418" font-family={SANS} font-size="34" font-weight="400" fill={MUTED} opacity={frame.animate(fframes::timeline!(
                    at -0.55 => 0.15, animate 0.0 => 1.0, Easing::EaseOut,
                ))}>
                    "HR, technical, coding, culture fit. Each runs its own round."
                </text>

                {rows}

                <g opacity={frame.animate(fframes::timeline!(
                    at -0.55 => 0.2, animate 0.0 => 1.0, Easing::EaseOut,
                ))}
                transform={frame.animate(fframes::timeline!(
                    at -0.55,
                    animate Transform::translate(0.0, 44.0) => Transform::translate(0.0, 0.0),
                    Easing::Spring { mass: 1.0, stiffness: 150.0, damping: 20.0 },
                ))}>
                    <rect x="820" y="500" width="956" height="420" rx="10" fill={CARD} stroke={LINE} stroke-width="1.5" />
                    <text x="860" y="552" font-family={MONO} font-size="19" font-weight="500" letter-spacing="3" fill={GREEN}>
                        "HR COACH"
                    </text>
                    <g opacity={frame.animate(fframes::timeline!(
                        at 0.1 => 0.5, animate 0.0 => 1.0, Easing::EaseOut,
                    ))}>
                        <circle cx="1666" cy="546" r="5" fill={GREEN} />
                        <text x="1680" y="553" font-family={MONO} font-size="16" font-weight="500" letter-spacing="2.5" fill={GREEN}>
                            "LIVE"
                        </text>
                    </g>
                    <path d="M860 578 H1736" stroke={LINE} stroke-width="1.5" />

                    <text x="860" y="650" font-family={SANS} font-size="40" font-weight="400" fill={INK}>
                        {shown_1}
                    </text>
                    <text x="860" y="712" font-family={SANS} font-size="40" font-weight="400" fill={INK}>
                        {shown_2}
                    </text>
                    {caret.map(|(x, y)| fframes::svgr!(
                        <rect x={x + 3.0} y={y - 30.0} width="3" height="34" fill={GREEN} opacity={blink} />
                    ))}

                    <path d="M860 790 H1736" stroke={LINE} stroke-width="1.5" />
                    <rect x="860" y="814" width="10" height="10" fill={GREEN} />
                    <text x="882" y="825" font-family={MONO} font-size="16" font-weight="500" letter-spacing="2" fill={MUTED}>
                        "GROUNDED IN"
                    </text>
                    <text x="1052" y="825" font-family={MONO} font-size="18" font-weight="500" fill={INK}>
                        "resume.pdf + payments-jd.txt"
                    </text>
                    <text x="1736" y="825" text-anchor="end" font-family={MONO} font-size="15" font-weight="500" letter-spacing="2" fill={FAINT}>
                        "ONE QUESTION AT A TIME"
                    </text>

                    <rect x="860" y="848" width="876" height="48" rx="6" fill={PAPER} stroke={LINE} stroke-width="1.2" />
                    <text x="882" y="879" font-family={MONO} font-size="17" font-weight="500" letter-spacing="1.5" fill={FAINT}>
                        "TYPE YOUR ANSWER"
                    </text>
                </g>
            </g>
        )
    }
}
