//! Prep Pilot demo — a 1920x1080 social visual built from the app's own
//! "quiet cockpit" design language: warm paper, hairline instruments,
//! Fraunces display type and mono flight labels.
//!
//! Each scene is one idea. Run `cargo run --release -- timeline` to see the
//! cuts, `strip` to review the motion and `render` for the final file.

use fframes::{
    AudioMap, Color, Duration, FFramesContext, Frame, Scene, Scenes, Svgr, Video, include_media_dir,
};

mod scenes;
mod theme;

use scenes::{
    close::CloseScene, coaches::CoachesScene, context::ContextScene, hook::HookScene,
    score::ScoreScene, tailor::TailorScene, trace::TraceScene,
};
use theme::PAPER;

include_media_dir!(pub struct PreppilotDemoMedia, "media");

pub const WIDTH: usize = 1920;
pub const HEIGHT: usize = 1080;

pub struct PreppilotDemoVideo<'a> {
    pub media: &'a PreppilotDemoMedia,
    hook: HookScene,
    context: ContextScene,
    coaches: CoachesScene,
    score: ScoreScene,
    tailor: TailorScene,
    trace: TraceScene,
    close: CloseScene,
}

impl<'a> PreppilotDemoVideo<'a> {
    pub fn new(media: &'a PreppilotDemoMedia) -> Self {
        Self {
            media,
            hook: HookScene,
            context: ContextScene,
            coaches: CoachesScene,
            score: ScoreScene,
            tailor: TailorScene,
            trace: TraceScene,
            close: CloseScene,
        }
    }
}

impl std::fmt::Debug for PreppilotDemoVideo<'_> {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.debug_struct("PreppilotDemoVideo").finish()
    }
}

impl Video for PreppilotDemoVideo<'_> {
    const FPS: usize = 30;
    const WIDTH: usize = WIDTH;
    const HEIGHT: usize = HEIGHT;
    const BACKGROUND_COLOR: Color = Color::hex(PAPER);

    fn duration(&self) -> Duration<'_> {
        Duration::Auto
    }

    fn audio(&self) -> AudioMap<'_> {
        AudioMap::none()
    }

    fn define_scenes(&self) -> Scenes<'_> {
        Scenes::from(vec![
            &self.hook as &dyn Scene,
            &self.context,
            &self.coaches,
            &self.score,
            &self.tailor,
            &self.trace,
            &self.close,
        ])
    }

    fn render_frame<'a>(&'a self, frame: Frame, ctx: &FFramesContext<'a, '_>) -> Svgr<'a> {
        fframes::svgr!(
            <svg xmlns="http://www.w3.org/2000/svg" width={WIDTH} height={HEIGHT} viewBox="0 0 1920 1080">
                <rect width="1920" height="1080" fill={PAPER} />
                {ctx.render_scenes(&frame)}
            </svg>
        )
    }
}
