//! Match late GPU timings to their diagnostic rows.
use super::Player;
use anyhow::Result;

impl Player {
    pub(super) fn record_gpu_samples(
        &mut self,
        samples: Vec<crate::quality::GpuSample>,
    ) -> Result<()> {
        for sample in samples {
            if let Some(mut row) = self.pending_diagnostics.remove(&sample.submission) {
                row.gpu_ms = sample.gpu_ms;
                if let Some(log) = &mut self.diagnostics {
                    log.record(row)?;
                }
            }
        }
        Ok(())
    }

    pub(super) fn finish_diagnostics(&mut self) -> Result<()> {
        if self.diagnostics.is_some()
            && let Some(mut monitor) = self.monitor.take()
        {
            let samples = monitor.finish(
                &self.renderer,
                &mut self.flight.detail,
                self.options.adaptive,
            )?;
            self.record_gpu_samples(samples)?;
            self.monitor = Some(monitor);
        }
        if let Some(log) = &mut self.diagnostics {
            for (_, row) in self.pending_diagnostics.drain() {
                log.record(row)?;
            }
            log.flush()?;
        }
        Ok(())
    }
}
