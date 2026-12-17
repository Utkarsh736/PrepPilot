use fframes::{EncoderOptions, RenderOptions, StaticMediaProvider, cli};
#[cfg(all(
    not(test),
    feature = "dynamic-linking",
    any(target_os = "macos", target_os = "linux"),
    not(target_feature = "crt-static"),
))]
use fframes_dylib as _;
use fframes_skia_renderer::{
    SkiaFFramesRenderer, SkiaPipelineConcurrencyPolicy, SkiaPipelineConfig, vulkan::SkiaVulkanCtx,
};
use preppilot_demo::{HEIGHT, PreppilotDemoMedia, PreppilotDemoVideo, WIDTH};
use std::process::ExitCode;

fn main() -> ExitCode {
    let media = PreppilotDemoMedia::prepare().expect("media");
    let video = PreppilotDemoVideo::new(&media);
    let gpu = SkiaVulkanCtx::new(WIDTH, HEIGHT).expect("GPU context");

    cli::new(
        &video,
        RenderOptions {
            media: Some(&media),
            video_encoder_options: EncoderOptions {
                preferred_encoder: Some("libx264"),
                codec_params: Some(&[("crf", "20"), ("preset", "medium"), ("tune", "animation")]),
                ..Default::default()
            },
            ..Default::default()
        },
    )
    .backend(
        SkiaFFramesRenderer::new_vulkan(
            &gpu,
            SkiaPipelineConfig {
                concurrency_policy: SkiaPipelineConcurrencyPolicy::MaxPerformance,
                ..Default::default()
            },
        )
        .expect("skia renderer"),
    )
    .preview(fframes_native_player::cli_preview)
    .run()
}
