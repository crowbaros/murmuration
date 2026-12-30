//! Feed FFmpeg the player's own top-first RGBA pictures and optional synthesized track.
use anyhow::{Context, Result, ensure};
use std::{
    fs::File,
    io::Write,
    os::{fd::AsRawFd, unix::process::CommandExt},
    path::{Path, PathBuf},
    process::{Child, Command, Stdio},
};

pub struct Movie {
    encoder: Child,
    path: PathBuf,
}

impl Movie {
    pub fn start(
        path: &Path,
        [width, height]: [u32; 2],
        fps: u32,
        track: Option<File>,
    ) -> Result<Self> {
        // An absolute local filename cannot be an FFmpeg option or protocol.
        let path = std::path::absolute(path)?;
        ensure!(!path.try_exists()?, "choose a new MP4 destination");
        let filter = concat!(
            "scale=in_range=full:out_color_matrix=bt709:out_range=tv,format=yuv420p,setsar=1,",
            "setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709"
        );
        let mut encoder = Command::new("ffmpeg");
        encoder
            .args(["-nostdin", "-loglevel", "error", "-xerror", "-n"])
            .args(["-f", "rawvideo", "-pixel_format", "rgba"])
            .args(["-video_size", &format!("{width}x{height}")])
            .args(["-framerate", &fps.to_string(), "-i", "pipe:0"]);
        if let Some(file) = track {
            // Keep the input outside the three standard descriptors. Only
            // the encoder child may inherit it, even during another launch.
            let sound = rustix::io::fcntl_dupfd_cloexec(file, 3)?;
            encoder
                .args([
                    "-f",
                    "s16le",
                    "-ar",
                    &crate::audio::RATE.to_string(),
                    "-ac",
                    "2",
                ])
                .args(["-i", &format!("pipe:{}", sound.as_raw_fd())])
                .args([
                    "-map", "0:v:0", "-map", "1:a:0", "-c:a", "aac", "-b:a", "160k",
                ]);
            // SAFETY: the closure owns the descriptor and only issues
            // fcntl in the child between fork and exec.
            unsafe {
                encoder.pre_exec(move || {
                    rustix::io::fcntl_setfd(&sound, rustix::io::FdFlags::empty())?;
                    Ok(())
                });
            }
        } else {
            encoder.args(["-map", "0:v:0", "-an"]);
        }
        encoder
            .args(["-map_metadata", "-1"])
            .args(["-filter_threads", "2", "-vf", filter])
            .args(["-c:v", "libx264", "-threads", "4", "-crf", "16"])
            .args(["-movflags", "+faststart", "-f", "mp4"])
            .arg(&path)
            .stdin(Stdio::piped())
            .stdout(Stdio::null());
        let encoder = crate::helper::spawn(&mut encoder)
            .context("install FFmpeg with libx264 to record MP4 clips")?;
        Ok(Self { encoder, path })
    }

    pub fn write(&mut self, rgba: &[u8]) -> Result<()> {
        self.encoder
            .stdin
            .as_mut()
            .unwrap()
            .write_all(rgba)
            .context("could not send the frame to FFmpeg")
    }

    pub fn finish(mut self) -> Result<()> {
        // wait closes stdin and lets the encoder flush delayed frames and
        // finish the container before Studio replaces the selected file.
        let status = self.encoder.wait()?;
        ensure!(
            status.success(),
            "FFmpeg could not finish the clip ({status})"
        );
        let file = self.path.metadata().context("FFmpeg did not save a clip")?;
        ensure!(
            file.is_file() && file.len() > 0,
            "FFmpeg returned an empty clip"
        );
        Ok(())
    }
}

impl Drop for Movie {
    fn drop(&mut self) {
        let _ = self.encoder.kill();
        let _ = self.encoder.wait();
    }
}
