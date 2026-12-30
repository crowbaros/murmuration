//! Keep local media helpers tied to the lifetime of the player.
use std::process::{Child, Command};

pub fn spawn(command: &mut Command) -> std::io::Result<Child> {
    #[cfg(target_os = "linux")]
    {
        use rustix::process::{Signal, getpid, getppid, set_parent_process_death_signal};
        use std::os::unix::process::CommandExt;

        // A helper may be blocked in a device or filesystem operation at dismissal.
        let parent = getpid();
        // SAFETY: only direct Linux syscalls between fork and exec, no locks
        // or allocation. Check for death before the signal was installed too.
        unsafe {
            command.pre_exec(move || {
                set_parent_process_death_signal(Some(Signal::KILL))?;
                if getppid() != Some(parent) {
                    return Err(rustix::io::Errno::SRCH.into());
                }
                Ok(())
            });
        }
    }
    command.spawn()
}
