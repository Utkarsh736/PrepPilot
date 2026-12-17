use fframes::{
    Duration, FFramesContext, FontStyle, Frame, Scene, Svgr, Transform, animation::Easing,
};

use crate::theme::*;

pub const VISIBLE: f32 = 4.7;
pub const DURATION: f32 = VISIBLE;

/// Two documents slide in, get scanned, and settle into one private
/// knowledge base. The dashed connectors are the retrieval path.
#[derive(Debug)]
pub struct ContextScene;

fn doc_lines<'a>(x: f32, top: f32, widths: &'a [f32], highlight: usize) -> Vec<Svgr<'a>> {
    widths
        .iter()
        .enumerate()
        .map(|(i, w)| {
            let y = top + i as f32 * 33.0;
            let fill = if i == highlight { GREEN_SOFT } else { LINE };
            fframes::svgr!(
                <rect x={x} y={y} width={w} height="12" rx="6" fill={fill} />
            )
        })
        .collect()
}

impl Scene for ContextScene {
    fn duration(&self) -> Duration<'_> {
        Duration::Seconds(DURATION)
    }

    fn render_frame<'a>(&'a self, mut frame: Frame, ctx: &FFramesContext<'a, '_>) -> Svgr<'a> {
        let t = frame.seconds();
        let fade = 1.0;
        let heading = fit_size(
            &mut frame,
            ctx,
            "It reads your resume",
            SERIF,
            600,
            FontStyle::Normal,
            104,
            1120,
        ) as f32;
        let w1 = measure(
            &mut frame,
            ctx,
            "It reads your resume",
            SERIF,
            600,
            FontStyle::Normal,
            heading as usize,
        );
        let w2 = measure(
            &mut frame,
            ctx,
            "and the job.",
            SERIF,
            600,
            FontStyle::Normal,
            heading as usize,
        );

        let line1 = fframes::svgr!(
            <text x="144" y="252" font-family={SERIF} font-size={heading} font-weight="600" letter-spacing="-3" fill={INK}>
                "It reads your resume"
            </text>
        );
        let line2 = fframes::svgr!(
            <text x="144" y="358" font-family={SERIF} font-size={heading} font-weight="600" letter-spacing="-3" fill={INK}>
                "and the job."
            </text>
        );

        let resume_lines = doc_lines(
            170.0,
            646.0,
            &[250.0, 220.0, 268.0, 180.0, 242.0, 206.0, 226.0],
            2,
        );
        let jd_lines = doc_lines(
            1472.0,
            646.0,
            &[236.0, 262.0, 190.0, 250.0, 212.0, 238.0, 176.0],
            4,
        );

        let scan_resume = {
            let p = ease_out(((t - 0.95) / 0.95).clamp(0.0, 1.0));
            let on = if (0.95..1.9).contains(&t) { 1.0 } else { 0.0 };
            (510.0 + 96.0 + p * 244.0, on)
        };
        let scan_jd = {
            let p = ease_out(((t - 2.15) / 0.95).clamp(0.0, 1.0));
            let on = if (2.15..3.1).contains(&t) { 1.0 } else { 0.0 };
            (510.0 + 96.0 + p * 244.0, on)
        };

        let rows = [
            ("resume.pdf", "PDF"),
            ("work history", "DOCX"),
            ("education", "PDF"),
            ("job description", "TXT"),
        ]
        .into_iter()
        .enumerate()
        .map(|(i, (name, kind))| {
            let start = -0.05 + i as f32 * 0.08;
            let p = frame.animate_runtime(fframes::AnimateRuntimeInput {
                on_second: start,
                from: 0.0,
                to: 1.0,
                animation_runtime: &RISE,
            });
            fframes::svgr!(
                <g opacity={p}
                transform={Transform::translate(0.0, (1.0 - p) * 14.0)}>
                    <rect x="794" y={640.0 + i as f32 * 62.0} width="7" height="7" fill={GREEN} />
                    <text x="820" y={651.0 + i as f32 * 62.0} font-family={SANS} font-size="24" font-weight="400" fill={INK}>
                        {name}
                    </text>
                    <text x="1126" y={651.0 + i as f32 * 62.0} text-anchor="end" font-family={MONO} font-size="15" font-weight="500" letter-spacing="2" fill={FAINT}>
                        {kind}
                    </text>
                </g>
            )
        })
        .collect::<Vec<_>>();

        fframes::svgr!(
            <g opacity={fade}>
                <rect width="1920" height="1080" fill={PAPER} />
                {chrome("02 / 07", "BRIEFING")}

                {reveal(&frame, "ctx-l1", 144.0, 252.0, w1, heading, -0.95, line1)}
                {reveal(&frame, "ctx-l2", 144.0, 358.0, w2, heading, -0.8, line2)}

                <text x="144" y="442" font-family={SANS} font-size="34" font-weight="400" fill={MUTED} opacity={frame.animate(fframes::timeline!(
                    at -0.55 => 0.15, animate 0.0 => 1.0, Easing::EaseOut,
                ))}>
                    "Then every answer is grounded in what you actually did."
                </text>

                <g opacity={frame.animate(fframes::timeline!(
                    at -0.55 => 0.2, animate 0.0 => 1.0, Easing::EaseOut,
                ))}
                transform={frame.animate(fframes::timeline!(
                    at -0.55,
                    animate Transform::translate(-90.0, 0.0) => Transform::translate(0.0, 0.0),
                    Easing::Spring { mass: 1.0, stiffness: 150.0, damping: 20.0 },
                ))}>
                    <defs>
                        <clipPath id="ctx-resume">
                            <rect x="144" y="510" width="330" height="390" rx="10" />
                        </clipPath>
                    </defs>
                    {card_shell(144.0, 510.0, 330.0, 390.0, CARD)}
                    <circle cx="432" cy="556" r="5" fill={GREEN} />
                    <text x="170" y="564" font-family={MONO} font-size="20" font-weight="500" fill={INK}>
                        "resume.pdf"
                    </text>
                    {resume_lines}
                    <g clip-path="url(#ctx-resume)" opacity={scan_resume.1}>
                        <rect x="144" y={scan_resume.0 - 22.0} width="330" height="22" fill={GREEN} opacity="0.07" />
                        <path d={format!("M170 {} H448", scan_resume.0)} stroke={GREEN} stroke-width="2" />
                    </g>
                    <path d="M170 862 H448" stroke={LINE} stroke-width="1.5" />
                    <rect x="170" y="878" width="10" height="10" fill={GREEN} />
                    <text x="192" y="889" font-family={MONO} font-size="16" font-weight="500" letter-spacing="2" fill={GREEN}>
                        "PARSED"
                    </text>
                    <text x="448" y="889" text-anchor="end" font-family={MONO} font-size="14" font-weight="500" letter-spacing="2" fill={FAINT}>
                        "TXT · PDF · DOCX"
                    </text>
                </g>

                <g opacity={frame.animate(fframes::timeline!(
                    at -0.48 => 0.27, animate 0.0 => 1.0, Easing::EaseOut,
                ))}
                transform={frame.animate(fframes::timeline!(
                    at -0.48,
                    animate Transform::translate(90.0, 0.0) => Transform::translate(0.0, 0.0),
                    Easing::Spring { mass: 1.0, stiffness: 150.0, damping: 20.0 },
                ))}>
                    <defs>
                        <clipPath id="ctx-jd">
                            <rect x="1446" y="510" width="330" height="390" rx="10" />
                        </clipPath>
                    </defs>
                    {card_shell(1446.0, 510.0, 330.0, 390.0, CARD)}
                    <circle cx="1734" cy="556" r="5" fill={AMBER} />
                    <text x="1472" y="564" font-family={MONO} font-size="20" font-weight="500" fill={INK}>
                        "payments-jd.txt"
                    </text>
                    {jd_lines}
                    <g clip-path="url(#ctx-jd)" opacity={scan_jd.1}>
                        <rect x="1446" y={scan_jd.0 - 22.0} width="330" height="22" fill={AMBER} opacity="0.08" />
                        <path d={format!("M1472 {} H1750", scan_jd.0)} stroke={AMBER} stroke-width="2" />
                    </g>
                    <path d="M1472 862 H1750" stroke={LINE} stroke-width="1.5" />
                    <rect x="1472" y="878" width="10" height="10" fill={GREEN} />
                    <text x="1494" y="889" font-family={MONO} font-size="16" font-weight="500" letter-spacing="2" fill={GREEN}>
                        "PARSED"
                    </text>
                    <text x="1750" y="889" text-anchor="end" font-family={MONO} font-size="14" font-weight="500" letter-spacing="2" fill={FAINT}>
                        "TARGET ROLE"
                    </text>
                </g>

                <g opacity={frame.animate(fframes::timeline!(
                    at 0.15 => 0.75, animate 0.0 => 1.0, Easing::EaseOut,
                ))}>
                    <path d="M474 705 H768" stroke={GREEN} stroke-width="2" stroke-dasharray="4 10" stroke-linecap="round" />
                    <path d="M1152 705 H1446" stroke={GREEN} stroke-width="2" stroke-dasharray="4 10" stroke-linecap="round" />
                    <circle cx="474" cy="705" r="4" fill={GREEN} />
                    <circle cx="1446" cy="705" r="4" fill={GREEN} />
                </g>

                <g opacity={frame.animate(fframes::timeline!(
                    at -0.35 => 0.35, animate 0.0 => 1.0, Easing::EaseOut,
                ))}
                transform={frame.animate(fframes::timeline!(
                    at -0.35,
                    animate Transform::scale(0.94) => Transform::scale(1.0),
                    Easing::Spring { mass: 1.0, stiffness: 160.0, damping: 20.0 },
                ))}>
                    {card_shell(768.0, 500.0, 384.0, 410.0, CARD)}
                    <text x="960" y="552" text-anchor="middle" font-family={MONO} font-size="18" font-weight="500" letter-spacing="3" fill={GREEN}>
                        "PRIVATE KNOWLEDGE BASE"
                    </text>
                    <path d="M794 576 H1126" stroke={LINE} stroke-width="1.5" />
                    {rows}
                    <path d="M794 872 H1126" stroke={LINE} stroke-width="1.5" />
                </g>

                <text x="144" y="1002" font-family={MONO} font-size="18" font-weight="500" letter-spacing="2.5" fill={MUTED}>
                    "PARSE · CHUNK · EMBED · RETRIEVE"
                </text>
                <text x="1776" y="1002" text-anchor="end" font-family={MONO} font-size="18" font-weight="500" letter-spacing="2.5" fill={FAINT}>
                    "PRIVATE TO YOUR SESSION"
                </text>
            </g>
        )
    }
}
