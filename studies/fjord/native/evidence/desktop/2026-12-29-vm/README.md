# The Fjord on a CrowbarOS desktop · 29 December 2026 UTC

The installed release and a local pre-#49 Void working candidate both started after two minutes idle and through **Start Screensaver** in a disposable CrowbarOS guest for [#33](https://github.com/crowbaros/murmuration/issues/33). Lock and suspend proceeded even with a frozen, killed or missing candidate.

**Visible return from deep sleep depended on the virtual display.** Bochs woke to the lock screen. The lab's default virtio display stayed inactive, including in a control with no player.

## What ran

We built [CrowbarOS `e752a30b`](https://github.com/crowbaros/crowbaros/tree/e752a30bce15cbbe08bbf9fc689c37b58d5ef9f8) with the lab account. QEMU 11.2.0 used KVM, UEFI, four virtual CPUs and 4 GiB of RAM. Unless noted, one 1280 × 960 virtio display was connected. The guest ran Void Linux with kernel 6.18.71_1 and Mesa Lavapipe 26.2.8_2 for software Vulkan. No GPU was passed through.

Fulcrum owned the virtual terminal. We used the image's shell, launcher and unlock helper. The player's parent and arguments confirmed the launcher ran [`fjord watch --desktop-v1`](../../../../../../engine/README.md#desktop-idle-session-v1) with a pack and a private weather directory. We sent keyboard and tablet input and sampled the virtual display through the QEMU Machine Protocol (QMP).

| File | SHA-256 |
| --- | --- |
| [Base release](https://github.com/crowbaros/murmuration/releases/tag/fjord-void-2026.12.21) player | `af59779523bc6ae95caa9c6686ced8d9e59feb2b55b7d9cd04397391c4d49014` |
| Local pre-#49 Void working candidate player | `046ff7d3c196a97ac405f6a69616b2b12d6328548666154ffcf1bdcbc2e3de83` |
| Common `Fjord.pack` | `7599397113be1b607d7bc65ad6c6a8a8d1b264339f8786ba1550249b9cecde9a` |

The candidate has no recorded source revision and differs from the verified [v1 Void record](../../pair/2026-12-29-v1-void.json), whose player digest is `d616f442…`. v1 lifecycle behavior in CrowbarOS was not tested here. The release's `edition.json` identified revision `4352f7bb6284104edd6aba74585cd8bda9f17abf`. After testing it, we substituted the candidate executable and its [`pair.sha256`](https://github.com/crowbaros/crowbaros/blob/e752a30bce15cbbe08bbf9fc689c37b58d5ef9f8/base/launcher/README.md#the-installed-pair) inside the guest copy, verified both hashes and checked the launcher's installed status. The pack stayed the same. The candidate is identified by its binary hash. Release packaging and upgrades remain separate checks.

## Starting and dismissing

On first boot, automatic starts and **Wake on mouse** were on. The profile was **Automatic**, all comfort switches were off and both power timers were zero. We set lock to 300 seconds, sent one key and left the desktop idle. In both visits captures 2.5 seconds apart showed the scene moving.

| Player | Last poll without player | First poll with player | First observed picture |
| --- | ---: | ---: | ---: |
| Base | 120.021 s | 120.137 s | 123.612 s |
| Candidate | 120.008 s | 120.123 s | 136.669 s |

These are single observations. The candidate was starting for the first time and Base had played before. Timing includes software rendering and polling. For the first picture we checked that the player covered the probe window, a weather save existed and the session was unlocked. With automatic starts disabled on Bochs, 96 polls over 124.179 s found no player and the save stayed unchanged.

For manual visits we disabled automatic starts, pressed **Super**, searched for `screensaver` and selected **Start Screensaver** with **Enter**. With mouse wake off, movement, a click and three wheel steps left the same player on screen on both builds. **Q** dismissed it. Both settings stayed off.

| Visit | Wake on mouse | Dismissal | Desktop visible by | Player absent by |
| --- | --- | --- | ---: | ---: |
| Base idle | On | Motion | 59 ms | 358 ms |
| Base manual | Off | Q | 40 ms | 347 ms |
| Candidate idle | On | Q | 35 ms | 1,295 ms |
| Candidate manual | Off | Q | 35 ms | 500 ms |
| Candidate manual | On | Motion | 34 ms | 247 ms |
| Candidate manual | On | Click | 54 ms | 433 ms |
| Candidate manual | On | Wheel | 55 ms | 338 ms |

We timed from the host's monotonic clock just before QEMU input, checking the display first and then the process. In a control run, a focused probe window logged a click and a key with their releases. It logged zero new key or button events during each dismissal. Its log does not count movement or scroll events.

In the candidate guest, libinput recognized a virtual touchpad's three-finger swipe, two-finger pinch, finger scroll and single-finger motion. With mouse wake off, all four left the visit running until **Q**. With wake on, separate swipe and pinch trials each ended the visit. The probe logged no added key or button events.

## Lock preemption

With mouse wake off we moved and clicked about four seconds before lock in three manual visits, freezing one candidate with `SIGSTOP` after the click. We timed those visits from Enter. In a fourth trial on Bochs we timed from the last key before idle. The candidate appeared in the process list by 120.086 s and on screen by 123.487 s. At 147 s we moved, clicked and scrolled. Fulcrum logged an idle lock in all four trials.

| Visit | Lock due | Display samples | Largest gap | Background by | Clock by | Player absent by |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Base manual | 16 s | 133 | 66.32 ms | 16.020 s | 16.235 s | 17.755 s |
| Candidate manual | 18 s | 174 | 65.41 ms | 18.025 s | 18.199 s | 18.304 s |
| Candidate manual, stopped | 18 s | 190 | 61.45 ms | 18.022 s | 18.167 s | 19.237 s |
| Candidate idle, Bochs | 154 s | 173 | 64.90 ms | 154.021 s | 154.208 s | 154.454 s |

The [sample groups](lock-samples.csv) cover 670 QEMU screendumps. We counted the probe's solid fill (`#1e6f8c` or dimmed `#154457`) every fourth pixel on both axes. The unobscured window gave about 9,600 hits. No lock sample had more than one. Each sequence showed Fjord, the dark lock background and then the clock. No old desktop was visible. A flash between samples remains possible. Gaps measure time between completed captures, including the preceding group's last sample.

We checked Base's process only after sampling. For the candidate a parallel observer polled for exit every 15 ms. All four players were gone before we sent any unlock input. The probe regained focus on unlock and recorded the final Enter release. We did not type during child cleanup. The separate [Fulcrum test](https://github.com/crowbaros/crowbaros/blob/e752a30bce15cbbe08bbf9fc689c37b58d5ef9f8/compositor/tests/suite/idle_art.rs#L384) checks that the private display advertises no `wl_seat`, the interface for keyboard and pointer access.

## Failures and the saved suspend time

With a 20-second idle lock, we killed the visible candidate with `SIGKILL`. The probe returned within 289 ms of starting the test action. The startup save was intact. The session locked by 20.017 s after Enter. With the executable moved aside inside the guest, `installed` became false, the launcher refused the pair and the session locked by 20.036 s. Both unlocked normally without a service restart. The missing-file time comes from a repeat after one QEMU capture timed out. The first run also logged the idle lock.

**Input before the first picture can still reach the visible app.** On Bochs, **Q** sent 321 ms after Enter cancelled startup and the probe recorded both Q events. When the launcher was still visible after a virtio reconnect, **Q** cancelled another launch and appeared in the search field. Neither attempt changed the save. With the candidate frozen during loading, the guest's suspend lock hook locked within 107 ms while the child was still stopped. The child was gone by 1.088 s.

CrowbarOS [saves a suspend time](https://github.com/crowbaros/crowbaros/blob/e752a30bce15cbbe08bbf9fc689c37b58d5ef9f8/apps/studio-settings/README.md#input-and-power) and [uses the deadline to retire art](https://github.com/crowbaros/crowbaros/blob/e752a30bce15cbbe08bbf9fc689c37b58d5ef9f8/compositor/src/lock.rs#L90). This build does not automatically put the machine to sleep. With idle locking disabled these candidate visits returned to the unlocked probe. QEMU kept running.

| Visit | Deadline from Enter | Desktop by | Player absent by |
| --- | ---: | ---: | ---: |
| Ordinary flight | 18 s | 18.034 s | 18.483 s |
| The Stillness, at its scheduled peak | 22 s | 22.037 s | 22.580 s |
| Player stopped with SIGSTOP | 18 s | 18.027 s | 19.264 s |

## Losing the last display

Forcing the guest's virtio connector off changed the kernel status, but the player was still running five seconds later. We repeated the test and triggered a hotplug event by resizing that head. Fulcrum then reported zero outputs. The live player was gone by 1.12 s and a stopped one by 1.46 s, including the lab driver's one-second wait. After the child disappeared the save held steady. Restoring detection and the original size brought back the probe. A new visit showed moving pictures, then returned to the open launcher on dismissal.

We also disconnected and restored the last head after killing the player, with its file missing and with no visit. The shell exited when its last layer disappeared and restarted in all cases, including the control. The compositor and launcher stayed up. This emulates disconnection. Physical display power management remains untested here.

## Guest suspend and wake

We ran the guest's normal `zzz` suspend hooks, observed QEMU enter ACPI S3 and woke it through QMP. The guest recorded kernel suspend entry and exit. This exercises a requested suspend independently of the saved idle deadline.

**The default virtio display failed to resume visibly.** We suspended the guest for 12 s while the Base player showed The Great Crow. The guest woke locked, with no player. QEMU reported “Display output is not active” even though guest DRM reported a connected, enabled output. The same failure occurred on a fresh boot with no player launched, and with the candidate on two virtual heads (1280 × 960 and 1024 × 768). We reset only the disposable guest between affected runs.

The display also stayed inactive after a single-head candidate suspend-to-idle. A virtual power-button press restored guest access after the RTC alarm failed to do so. We confirmed lock through the shell before using the lab unlock helper. A new launcher visit wrote a valid weather save while QEMU still showed no picture.

**A single Bochs display restored a visible session.** We booted a fresh copy of the same image with QEMU `bochs-display,id=gpu0,xres=1280,yres=960` and just the first VNC head. The guest used `bochs-drm`. Each of eight S3 trials added one successful suspend, showed the lock screen with no remaining player, accepted the lab unlock and restored the probe. Fulcrum, the shell and the launcher kept their process IDs across each suspend.

| Before suspend | QMP sleep interval | Samples just after wake | Largest gap |
| --- | ---: | ---: | ---: |
| No visit | 7.022 s | Single lock check | — |
| Base playing | 12.028 s | Single lock check | — |
| Candidate playing | 16.036 s | 111 | 65.67 ms |
| Candidate during The Feather | 73.029 s | 138 | 49.96 ms |
| Candidate stopped | 11.030 s | 127 | 58.45 ms |
| Candidate killed | 9.030 s | 107 | 56.52 ms |
| Candidate missing | 8.018 s | 95 | 55.18 ms |
| Candidate playing, fresh copy | 16.033 s | 129 | 78.32 ms |

The sleep interval runs from observing `suspended` until the wake command returned. The 707 candidate samples across the first 2.25 s of each wake showed the dark lock background and the lock screen. No sample had more than one probe colour match. After the long sleep the clock briefly showed an earlier minute. We saw no old desktop frame. Sampling cannot rule one out between captures.

Two pictures 2.5 seconds apart on the visit after the first 16-second sleep were identical. The desktop returned within 43 ms of a keypress and the startup save stayed unchanged. In longer observations we counted a change when more than 0.1% of pixels differed from the last counted picture. A fresh-copy repeat showed 13 changes in 12.3 seconds and a new exit save. After the 73-second sleep we saw seven changes in 8.3 seconds. After restoring the missing file we saw seven changes in 7.4 seconds and **Q** returned the probe within 34 ms.

## Weather after an absence

We compared the last complete [weather checkpoint](../../../../../../engine/README.md#persistent-weather-and-clock) with the new process's startup save. Each retained its version, world, seed and pack identity. The intervals include time spent waiting, unlocking and relaunching. They measure the gap **between saves**, which can start after wake if the old process finished saving then.

| Return | Calendar gap | Before (tick, carry, milli-step) | After | Added simulation steps |
| --- | ---: | --- | --- | ---: |
| Base, virtio S3 and guest reset | 275,501 ms | 1, 1744, 840 | 5, 6004, 960 | 0 |
| Candidate, virtio suspend-to-idle, output still inactive | 218,382 ms | 17, 690, 240 | 20, 5296, 80 | 0 |
| Candidate, Bochs S3 during The Feather | 36,743 ms | 4, 6319, 760 | 5, 3528, 920 | 0 |
| Candidate, after kill and missing-file trials | 53,783 ms | 6, 3070, 400 | 7, 2324, 360 | 0 |
| Candidate, automatic starts disabled | 134,437 ms | 10, 2027, 560 | 12, 3760, 0 | 0 |

For each row the change in `1000 × (7200 × weather_tick + weather_carry) + milli_step` equalled 120 times the difference in `calendar_ms`. Cover, fog, wind and heading changed. The separate interval from the start of The Feather visit through its final save spanned 130,538 ms including 73 s asleep. Weather advanced within one 1/120 s step of elapsed time. The player recorded 4,743 simulation steps.

## Repeat in a disposable guest

Use a separate clean checkout of the CrowbarOS revision above. Build with `python3 base/void_base.py build --lab-account`. The Void lab's [Guest](https://github.com/crowbaros/crowbaros/blob/e752a30bce15cbbe08bbf9fc689c37b58d5ef9f8/lab/void/guest.py#L267) boots a disk copy with private QMP and a free loopback SSH port. We added `restrict=on` to QEMU's user network. For the Bochs trials, replace the virtual GPU as described above and omit the VNC argument for head 1. Leave the source image untouched.

1. Use [DesktopSession](https://github.com/crowbaros/crowbaros/blob/e752a30bce15cbbe08bbf9fc689c37b58d5ef9f8/lab/void/desktop_session.py) to wait for the lock screen, unlock the lab account and open `crowbar-probe inputlog Marker`. Check the fill, click and type a key. Run all settings, fault and power operations below inside the disposable guest.
2. From the guest app environment run `crowbar idle-art get --json`, then `crowbar power set --lock-after-secs 300 --suspend-after-secs 0` and `crowbar idle-art set --profile automatic --wake-on-mouse true`. Send a key, wait through 120 s and check the process parent, arguments and screen.
3. Run `crowbar idle-art set --wake-on-mouse false` followed by `crowbar idle-art disable`. Start a manual visit as above. Repeat with mouse wake on, setting it before disabling the timer. For touch, create a guest uinput touchpad with five absolute multitouch slots. Check its classification with udev and its gestures with libinput on that device alone.
4. Use the tables' lock or suspend values with the other timer at zero. Check QMP `screendump`, the shell's lock state and child presence separately. Sample head 0 of `gpu0` in PPM format. Count fewer than 100 fill matches as covered and more than 1,000 as returned, using the colours and stride above. Signal only the verified player. To test a missing file, move the guest executable aside for the whole trial. Restore it, verify the pair and start a new visit.
5. Read the [spectacle guide](../../../../../../engine/README.md#find-a-spectacle) in the guest's player directory with `./fjord scene --moment "$seconds" --weather changing --flock 2048 --spectacle-times`. Use guest seconds since 1 January 2026 UTC. Choose an upcoming peak and check the live scene. Leave the clock alone.
6. For output loss, write `off` to the guest virtual connector's DRM status file, call `guest.plug_monitor(0, 1024, 768)` and verify the display bridge lists zero outputs. Restore `detect` and request 1280 × 960.
7. For deep sleep, run `zzz -z` in the guest with its [normal lock hook](https://github.com/crowbaros/crowbaros/blob/e752a30bce15cbbe08bbf9fc689c37b58d5ef9f8/base/desktop/zzz-lock). Check QMP `suspended` before sending `system_wakeup`. Verify kernel entry and exit, the suspend success counter, lock and child exit before unlocking. Compare the last complete weather save with the next startup. Stop the lab guest and discard its disk.

## Separate automated checks

The two [Base checks](https://github.com/crowbaros/crowbaros/blob/e752a30bce15cbbe08bbf9fc689c37b58d5ef9f8/base/boot_checks.py#L2961) passed with the installed release in the guest. These checked the invitation socket, defaults, manifest, greeting, cancellation and disable. We restored the defaults afterward.

Outside the VM, two filters on the same CrowbarOS source passed 26 Fulcrum tests and 11 launcher tests. Each skipped one half of the optional nested-player trial.

```sh
python3 base/capacity.py run -- cargo test --locked --manifest-path compositor/Cargo.toml -p crowbar-compositor --test suite idle_art::
python3 base/capacity.py run -- cargo test --locked -p crowbar-launcher --bin crowbar-launcher idle::tests::
```
