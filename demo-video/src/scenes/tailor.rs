use fframes::{
    Duration, FFramesContext, FontStyle, Frame, Scene, Svgr, Transform, animation::Easing,
};

use crate::theme::*;

pub const VISIBLE: f32 = 5.4;
pub const DURATION: f32 = VISIBLE;

/// The same work history, aimed at the job. The old bullet is struck out,
/// the rewritten one lands, and JD keywords resolve into ATS coverage.
#[derive(Debug)]
pub struct TailorScene;

impl Scene for TailorScene {
    fn duration(&self) -> Duration<'_> {
        Duration::Seconds(DURATION)
    }

    fn render_frame<'a>(&'a self, mut frame: Frame, ctx: &FFramesContext<'a, '_>) -> Svgr<'a> {
        let heading = fit_size(
            &mut frame,
            ctx,
            "Same experience.",
            SERIF,
            600,
            FontStyle::Normal,
            100,
            1120,
        ) as f32;
        let w1 = measure(
            &mut frame,
            ctx,
            "Same experience.",
            SERIF,
            600,
            FontStyle::Normal,
            heading as usize,
        );
        let w2 = measure(
            &mut frame,
            ctx,
            "Sharper aim.",
            SERIF,
            600,
            FontStyle::Normal,
            heading as usize,
        );
        let old_width = measure(
            &mut frame,
            ctx,
            "Worked on payments systems.",
            SANS,
            400,
            FontStyle::Normal,
            30,
        );

        let line1 = fframes::svgr!(
            <text x="144" y="246" font-family={SERIF} font-size={heading} font-weight="600" letter-spacing="-3" fill={INK}>
                "Same experience."
            </text>
        );
        let line2 = fframes::svgr!(
            <text x="144" y="352" font-family={SERIF} font-size={heading} font-weight="600" letter-spacing="-3" fill={GREEN}>
                "Sharper aim."
            </text>
        );

        let keywords = [
            ("event-driven", true),
            ("Kubernetes", true),
            ("observability", true),
            ("on-call", true),
            ("payments", true),
            ("latency", true),
            ("microservices", true),
            ("ownership", true),
            ("SLOs", true),
            ("incident", true),
            ("mentoring", true),
            ("Terraform", false),
            ("GraphQL", false),
            ("FinOps", false),
        ];
        let chips = keywords
            .into_iter()
            .enumerate()
            .map(|(i, (word, matched))| {
                let start = 0.95 + i as f32 * 0.055;
                let p = frame.animate_runtime(fframes::AnimateRuntimeInput {
                    on_second: start,
                    from: 0.0,
                    to: 1.0,
                    animation_runtime: &RISE,
                });
                let col = i % 5;
                let row = i / 5;
                let x = 1050.0 + col as f32 * 138.0;
                let y = 626.0 + row as f32 * 52.0;
                let (fill, stroke, ink) = if matched {
                    (GREEN_TINT, GREEN_SOFT, GREEN)
                } else {
                    (PAPER, LINE, FAINT)
                };
                fframes::svgr!(
                    <g opacity={p} transform={Transform::translate(0.0, (1.0 - p) * 12.0)}>
                        <rect x={x} y={y} width="130" height="38" rx="4" fill={fill} stroke={stroke} stroke-width="1.2" />
                        {if matched {
                            Some(fframes::svgr!(
                                <path d={format!("M{} {} l4 4 l8 -9", x + 12.0, y + 19.0)} stroke={GREEN} stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round" />
                            ))
                        } else {
                            Some(fframes::svgr!(
                                <path d={format!("M{} {} h10 M{} {} v10", x + 12.0, y + 19.0, x + 17.0, y + 14.0)} stroke={FAINT} stroke-width="2" stroke-linecap="round" />
                            ))
                        }}
                        <text x={x + 32.0} y={y + 24.0} font-family={MONO} font-size="12" font-weight="500" fill={ink}>
                            {word}
                        </text>
                    </g>
                )
            })
            .collect::<Vec<_>>();

        let coverage: f32 = frame.animate_runtime(fframes::AnimateRuntimeInput {
            on_second: 1.75,
            from: 0.0,
            to: 544.0,
            animation_runtime: &RISE,
        });

        fframes::svgr!(
            <g>
                <rect width="1920" height="1080" fill={PAPER} />
                {chrome("05 / 07", "TAILOR")}

                {reveal(&frame, "tailor-l1", 144.0, 246.0, w1, heading, -0.95, line1)}
                {reveal(&frame, "tailor-l2", 144.0, 352.0, w2, heading, -0.8, line2)}

                <text x="144" y="418" font-family={SANS} font-size="34" font-weight="400" fill={MUTED} opacity={frame.animate(fframes::timeline!(
                    at -0.55 => 0.15, animate 0.0 => 1.0, Easing::EaseOut,
                ))}>
                    "The Resume Tailor mirrors the JD without inventing history."
                </text>

                <g opacity={frame.animate(fframes::timeline!(
                    at -0.5 => 0.2, animate 0.0 => 1.0, Easing::EaseOut,
                ))}
                transform={frame.animate(fframes::timeline!(
                    at -0.5,
                    animate Transform::translate(-50.0, 0.0) => Transform::translate(0.0, 0.0),
                    Easing::Spring { mass: 1.0, stiffness: 150.0, damping: 20.0 },
                ))}>
                    {card_shell(144.0, 495.0, 820.0, 430.0, CARD)}
                    <text x="184" y="550" font-family={MONO} font-size="20" font-weight="500" fill={INK}>
                        "resume.pdf"
                    </text>
                    <text x="924" y="550" text-anchor="end" font-family={MONO} font-size="15" font-weight="500" letter-spacing="2" fill={GREEN}>
                        "REWRITTEN"
                    </text>
                    <path d="M184 578 H924" stroke={LINE} stroke-width="1.5" />

                    <text x="184" y="626" font-family={MONO} font-size="14" font-weight="500" letter-spacing="2.5" fill={AMBER}>
                        "BEFORE"
                    </text>
                    <text x="184" y="672" font-family={SANS} font-size="30" font-weight="400" fill={MUTED}>
                        "Worked on payments systems."
                    </text>
                    <rect x="184" y="659" width={old_width.max(0.5)} height="2" fill={AMBER} opacity={frame.animate(fframes::timeline!(
                        at 0.55 => 0.95, animate 0.0 => 1.0, Easing::EaseOut,
                    ))} />

                    <text x="184" y="746" font-family={MONO} font-size="14" font-weight="500" letter-spacing="2.5" fill={GREEN}>
                        "AFTER"
                    </text>
                    <g opacity={frame.animate(fframes::timeline!(
                        at 0.9 => 1.3, animate 0.0 => 1.0, Easing::EaseOut,
                    ))}>
                        <text x="184" y="792" font-family={SANS} font-size="30" font-weight="500" fill={INK}>
                            "Led a 6-service payments split."
                        </text>
                        <text x="184" y="834" font-family={SANS} font-size="30" font-weight="500" fill={INK}>
                            "Cut p95 latency 38%."
                        </text>
                    </g>

                    <path d="M184 868 H924" stroke={LINE} stroke-width="1.5" />
                    <text x="184" y="897" font-family={MONO} font-size="14" font-weight="500" letter-spacing="2" fill={FAINT}>
                        "SOURCE · work-history.docx"
                    </text>
                </g>

                <g opacity={frame.animate(fframes::timeline!(
                    at -0.44 => 0.26, animate 0.0 => 1.0, Easing::EaseOut,
                ))}
                transform={frame.animate(fframes::timeline!(
                    at -0.44,
                    animate Transform::translate(50.0, 0.0) => Transform::translate(0.0, 0.0),
                    Easing::Spring { mass: 1.0, stiffness: 150.0, damping: 20.0 },
                ))}>
                    {card_shell(1004.0, 495.0, 772.0, 430.0, CARD)}
                    <text x="1044" y="550" font-family={MONO} font-size="17" font-weight="500" letter-spacing="3" fill={MUTED}>
                        "ATS COVERAGE"
                    </text>
                    <text x="1736" y="560" text-anchor="end" font-family={MONO} font-size="38" font-weight="600" fill={GREEN}>
                        "11 / 14"
                    </text>
                    <path d="M1044 578 H1736" stroke={LINE} stroke-width="1.5" />

                    {chips}

                    <rect x="1044" y="796" width="692" height="10" rx="5" fill={LINE} />
                    <rect x="1044" y="796" width={coverage.max(0.5)} height="10" rx="5" fill={GREEN} />
                    <text x="1044" y="832" font-family={MONO} font-size="13" font-weight="500" letter-spacing="2" fill={GREEN}>
                        "MATCHED"
                    </text>
                    <text x="1736" y="832" text-anchor="end" font-family={MONO} font-size="13" font-weight="500" letter-spacing="2" fill={AMBER}>
                        "3 GAPS"
                    </text>

                    <path d="M1044 852 H1736" stroke={LINE} stroke-width="1.5" />
                    <text x="1044" y="888" font-family={SANS} font-size="21" font-weight="400" fill={MUTED}>
                        "Mirrored from the JD. Your history stays intact."
                    </text>
                </g>

                <text x="144" y="1002" font-family={MONO} font-size="18" font-weight="500" letter-spacing="2.5" fill={MUTED}>
                    "MIRROR THE JOB · KEEP THE TRUTH"
                </text>
                <text x="1776" y="1002" text-anchor="end" font-family={MONO} font-size="18" font-weight="500" letter-spacing="2.5" fill={FAINT}>
                    "ATS COVERAGE, LINE BY LINE"
                </text>
            </g>
        )
    }
}
