"""Run the player for one job at a time and deliver its result."""

import re
from functools import partial
from tempfile import TemporaryFile

import gi

gi.require_version("Adw", "1")
gi.require_version("Gtk", "4.0")
from captures import HeldShot
from clip_review import ClipDialog
from gi.repository import Adw, Gio, GLib, Gtk
from scene import Scene, capture_time, command
from snapshot import SnapshotDialog, dimensions, start_watch
from watch_from import WatchFromDialog


class Jobs:
    """Start the player, follow its status and hand over what it made.

    From the window: options, dialogs, overlay, closing, picking, message(),
    apply_opening(), watch_from(), save() and compose().
    Kept on the window: process, progress, cancelled, diagnostics and
    sound_failed for the running job, held for a player waiting with a shot,
    and picture_size after an export.
    """

    def busy(self):
        return self.closing or self.picking is not None or self.process is not None

    def release_shot(self, *_, session=None):
        if not self.held:
            return
        if session is not None and session is not self.held.key[0]:
            return
        # An export opened from F12 borrows the picture's session. Going
        # back from the editor or cancelling a picker leaves it available.
        if session is not None and any(
            isinstance(d, SnapshotDialog) and d.session is session and not d.cancel.is_cancelled()
            for d in self.dialogs
        ):
            return
        process = self.held.process
        self.held = None
        self.finish_shot(process)

    @staticmethod
    def finish_shot(process):
        try:
            process.get_stdin_pipe().close(None)
        except GLib.Error:
            process.force_exit()
        process.wait_async(None, None)

    def start_capture(self, argv, flags, capture):
        key = capture.request.shot if capture else None
        if (
            self.held
            and self.held.key == key
            and self.held.process.get_identifier() is not None
            and (request := self.held.request(capture))
        ):
            line, keep = request
            self.process, self.held = self.held.process, None
            pipe = self.process.get_stdin_pipe()
            # The previous ready line acknowledges a drained pipe. Only
            # one request can be in flight. A final save closes the pipe.
            pipe.write_all(line, None)
            if not keep:
                pipe.close(None)
            return
        self.release_shot()
        # An active session can revisit zero. A new one has no approach
        # to save at launch.
        if key and capture.target is None and capture.request.offset > 0:
            argv = [*argv, "--hold-shot"]
            flags |= Gio.SubprocessFlags.STDIN_PIPE
        self.process = Gio.Subprocess.new(argv, flags)

    def launch(self, args, capture=None, *, sky_input=None, edit=None, photo_origin=None):
        if self.busy():
            if capture:
                capture.folder.cleanup()
            return
        argv = command(self.options.player, self.options.pack, args)
        picture = None
        try:
            flags = Gio.SubprocessFlags.STDERR_PIPE
            if args[0] == "scene":
                flags |= Gio.SubprocessFlags.STDOUT_PIPE
            if sky_input is not None:
                flags |= Gio.SubprocessFlags.STDIN_PIPE
            if args[0] in ("still", "record"):
                self.start_capture(argv, flags, capture)
            elif args[0] == "watch" and "--idle" in args:
                # Any key dismisses an idle preview, including F12.
                self.process = Gio.Subprocess.new(
                    [*argv, "--ready"], flags | Gio.SubprocessFlags.STDOUT_SILENCE
                )
            elif args[0] == "watch":
                # The asynchronous exit handler or the review dialog closes it.
                picture = TemporaryFile(  # noqa: SIM115
                    dir=GLib.get_user_runtime_dir(), buffering=0
                )
                if photo_origin is not None:
                    argv.append("--snapshot-mark")
                    if photo_origin.flock:
                        flags |= Gio.SubprocessFlags.STDIN_PIPE
                        argv.append("--hold-shot")
                self.process = start_watch(argv, flags, picture)
            else:
                self.process = Gio.Subprocess.new(argv, flags)
            if sky_input is not None:
                # At most one pair of decimal numbers on a fresh pipe.
                pipe = self.process.get_stdin_pipe()
                pipe.write_all(sky_input, None)
                pipe.close(None)
        except (GLib.Error, OSError) as error:
            if picture:
                picture.close()
            if self.process is not None:
                self.process.force_exit()
                self.process.wait_async(None, None)
                self.process = None
            if capture:
                capture.folder.cleanup()
            self.message(
                "Could not start The Fjord", f"Check the player or use --player.\n\n{error}"
            )
            return
        self.cancelled = False
        kind = "preview" if capture and capture.frame else args[0]
        self.progress = Adw.AlertDialog(
            heading={
                "scene": "Saving scene…" if capture else "Opening scene…",
                "still": "Rendering still…",
                "preview": "Preparing the view…",
                "record": "Recording clip…",
                "watch": "Opening idle preview…" if "--idle" in args else "Opening The Fjord…",
            }[kind],
            extra_child=Adw.Spinner(halign=Gtk.Align.CENTER, width_request=24, height_request=24),
        )
        self.progress.add_response("cancel", "Cancel")
        self.progress.connect("response", self.cancel)
        self.progress.present(self)
        job = kind, capture, picture, photo_origin
        if kind == "scene":
            # Only this launch may open an editor, and only after validation.
            self.process.communicate_async(None, None, partial(self.finished, edit=edit), job)
        else:
            self.diagnostics = b""
            self.sound_failed = False
            self.read_status(self.process.get_stderr_pipe(), job)

    def read_status(self, stream, job):
        stream.read_bytes_async(4096, GLib.PRIORITY_DEFAULT, None, self.status, job)

    def status(self, stream, result, job):
        try:
            chunk = stream.read_bytes_finish(result).get_data()
        except GLib.Error as error:
            self.diagnostics = error.message.encode()
            self.process.force_exit()
            chunk = None
        if not chunk:
            self.process.wait_async(None, self.finished, job)
            return
        data = self.diagnostics + chunk
        self.diagnostics = data[-2048:]
        if not self.cancelled and re.search(rb"(?m)^shot-ready\n", data):
            if job[0] == "watch" and job[3] is not None:
                self.finished(self.process, None, job, held=True)
                return
            if (
                job[0] in ("preview", "record")
                and job[1].target is None
                and (key := job[1].request.shot)
            ):
                self.held = HeldShot.reported(key, self.process, job[1].request.offset, data)
                self.finished(self.process, None, job, held=True)
                return
        if job[0] == "watch" and b"Environmental audio unavailable." in data:
            self.sound_failed = True
        if self.progress:
            if job[0] == "watch" and re.search(rb"(?m)^ready\n", data):
                progress, self.progress = self.progress, None
                progress.force_close()
                self.set_visible(False)
                self.unrealize()
            elif job[0] == "watch" or job[1]:
                self.capture_progress(data)
        self.read_status(stream, job)

    def capture_progress(self, data):
        # A line can span reads or arrive with several newer reports.
        matches = re.findall(rb"(?m)^(lead|recorded)=([0-9]{1,8}) total=([0-9]{1,8})\n", data)
        if not matches:
            return
        stage, done, total = matches[-1]
        done, total = int(done), int(total)
        if not 0 <= done <= total or not total:
            return
        bar = self.progress.get_extra_child()
        if not isinstance(bar, Gtk.ProgressBar):
            bar = Gtk.ProgressBar(show_text=True)
            self.progress.set_extra_child(bar)
        bar.set_fraction(done / total)
        if stage == b"lead":
            bar.set_text(
                f"Flying to the start · {done / total:.0%}" if done < total else "Rendering…"
            )
        else:
            bar.set_text(f"Frame {done} of {total}" if done < total else "Finishing clip…")

    def cancel(self, dialog, *_):
        if self.process and self.progress == dialog:
            self.cancelled = True
            self.process.force_exit()
            self.progress = None

    def saved(self, target, kind=None, mark=None):
        # A closing preview or progress sheet can still be on top. Confirm
        # in the dialog the person returns to, where a toast can hide controls.
        for dialog in reversed(list(self.dialogs)):
            if kind == "still" and isinstance(dialog, ClipDialog):
                dialog.saved(kind)
                return
            if kind and isinstance(dialog, WatchFromDialog):
                dialog.saved(kind, mark)
                return
            if (
                kind
                and isinstance(dialog, SnapshotDialog)
                and dialog.moment
                and (kind == "scene" or dialog.session)
            ):
                dialog.saved(kind)
                return
        self.overlay.add_toast(Adw.Toast(title=f"Saved {target.name}", use_markup=False))

    def finished(self, process, result, job, *, held=False, edit=None):
        kind, capture, picture, photo_origin = job
        waiting = held and kind == "watch"
        self.process = None
        progress, self.progress = self.progress, None
        if progress:
            progress.force_close()
        try:
            if kind == "scene":
                _, stdout, stderr = process.communicate_finish(result)
                diagnostics = stderr.get_data()
            else:
                if not held:
                    process.wait_finish(result)
                diagnostics = self.diagnostics
                if kind == "watch":
                    self.present()
            if self.cancelled:
                return
            if not held and not process.get_successful():
                lines = (diagnostics or b"").decode(errors="replace").splitlines()
                reason = "\n".join(
                    line
                    for line in lines
                    if line
                    not in (
                        "ready",
                        "shot-ready",
                        "shot-forward",
                        "shot-rewind",
                        "shot-clip",
                        "shot-mix",
                        "shot-60",
                    )
                    and not line.startswith(
                        ("lead=", "recorded=", "frame=", "adapter=", "content=", "snapshot=")
                    )
                ).strip()[-480:]
                heading = {
                    "scene": "Could not save scene" if capture else "Could not open scene",
                    "record": "Could not record clip",
                    "preview": "Could not prepare the view",
                }.get(kind, "The Fjord stopped")
                self.message(heading, reason or "Check the player, pack and Vulkan driver.")
                return
            if kind == "watch" and self.sound_failed:
                self.overlay.add_toast(
                    Adw.Toast(title="Sound unavailable. Check PipeWire and pw-cat.")
                )
            if picture and (size := dimensions(picture)):
                moment = photo_origin.picture_scene(diagnostics) if photo_origin else None
                dialog = SnapshotDialog(self, picture, size, moment=moment)
                if waiting and moment:
                    offset = capture_time(moment.mark)
                    if key := moment.shot_key(offset):
                        self.held = HeldShot.reported(
                            (dialog.session, key), process, offset, diagnostics
                        )
                        waiting = False
                dialog.present(self)
                picture = None  # The dialog now owns the file through any save retries.
                return
            if kind == "preview":
                if capture.review is None:
                    self.compose(capture)
                    return
                picture = capture.output.open("rb")
                request = capture.request
                size = request.size.width, request.size.height
                if dimensions(picture) != size:
                    raise ValueError("The preview has the wrong picture size.")
                # The open file survives removal of the private render directory.
                SnapshotDialog(self, picture, size, request, capture.review).present(self)
                picture = None
                return
            if kind == "scene":
                data = stdout.get_data()
                opening = Scene.from_opening(data)
                if not capture:
                    self.apply_opening(opening)
                    if edit is None and opening.mark:
                        edit = ("watch", opening.mark)
                    if edit is not None:
                        if edit[0] == "watch":
                            self.watch_from(edit[1])
                        else:
                            self.save(*edit)
                    return
                capture.output.write_bytes(data)
            if capture:
                if capture.output.stat().st_size == 0:
                    raise ValueError("The player returned an empty file.")
                if capture.playback:
                    # Save As and the decoder need independent seek positions.
                    picture = capture.output.open("rb")
                    stream = Gio.File.new_for_path(str(capture.output)).read(None)
                    dialog = ClipDialog(self, picture, stream, capture.request, capture.playback)
                    dialog.present(self)
                    picture = None
                    return
                capture.output.replace(capture.target)
                if capture.request.kind in ("still", "clip"):
                    self.picture_size = capture.request.size
                self.saved(capture.target, capture.request.kind, capture.request.scene.mark)
        except (GLib.Error, OSError, ValueError) as error:
            if held:
                self.release_shot()
            if not self.cancelled:
                self.present()
                self.message("Could not finish", str(error))
        finally:
            if waiting:
                # An unreadable or unmarked picture cannot own a flight.
                self.finish_shot(process)
            if picture:
                picture.close()
            if capture:
                capture.folder.cleanup()
