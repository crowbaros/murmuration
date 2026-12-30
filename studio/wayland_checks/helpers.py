"""Shared steps for finding, resizing and reading Studio's windows."""

import json
import os
import subprocess


def panorama():
    def visit(node):
        if node.get("visible") and node.get("app_id") == "murmuration":
            return True
        return any(visit(child) for child in node["nodes"] + node.get("floating_nodes", []))

    tree = json.loads(subprocess.check_output(["swaymsg", "-rt", "get_tree"], timeout=4))
    return {n["name"] for n in tree["nodes"] if visit(n)} == {"HEADLESS-1", "HEADLESS-2"}


def choose(window, picker, settings):
    window.pick(picker, settings)
    _, _, complete, request = picker.save.call_args.args
    complete(picker, None, request)


def fields_in(widget, adw):
    def entries(widget):
        if isinstance(widget, adw.PreferencesRow):
            yield widget.get_title(), widget
        else:
            child = widget.get_first_child()
            while child:
                yield from entries(child)
                child = child.get_next_sibling()

    return dict(entries(widget))


def viewfinder(window, until):
    window.frame_button.emit("clicked")
    assert window.progress.get_heading() == "Preparing the view…"
    until(lambda: window.process is None, timeout=90)
    dialog = window.get_visible_dialog()
    until(lambda: dialog.finder.get_width() > 0)
    return dialog


def resize(window, until, width, height):
    # On its first configure Studio may already be active but still report
    # its default size. Let it commit the compositor's tiled size first.
    def configured():
        node = json.loads(subprocess.check_output(["swaymsg", "-rt", "get_tree"], timeout=4))
        while not node.get("focused") and node["focus"]:
            children = node["nodes"] + node.get("floating_nodes", [])
            node = next(child for child in children if child["id"] == node["focus"][0])
        rect = node["rect"]
        return (
            node.get("pid") == os.getpid()
            and rect["width"] == window.get_width()
            and rect["height"] == window.get_height()
        )

    until(configured, timeout=4)
    subprocess.run(
        ["swaymsg", "-q", f"floating enable, resize set width {width} px height {height} px"],
        check=True,
        timeout=4,
    )
    until(lambda: window.get_height() == height and window.get_width() == width)


def visible_labels(widget, gtk):
    if isinstance(widget, gtk.Label) and widget.get_mapped():
        yield widget
    child = widget.get_first_child()
    while child:
        yield from visible_labels(child, gtk)
        child = child.get_next_sibling()


def apply_dialog(dialog, window, until):
    dialog.emit("response", "apply")
    dialog.force_close()
    until(lambda: window.get_visible_dialog() is None)


def check_movie(path, size=(1920, 1080), *, stereo=False):
    result = subprocess.check_output(
        ["ffprobe", "-v", "error", "-count_frames", "-show_streams", "-of", "json", path],
        timeout=15,
    )
    if stereo:
        from check_capture import check_soundtrack

        check_soundtrack(path)
        movie, _ = json.loads(result)["streams"]
    else:
        (movie,) = json.loads(result)["streams"]
    assert movie["codec_name"] == "h264" and movie["pix_fmt"] == "yuv420p"
    assert (movie["width"], movie["height"]) == size
    assert movie["avg_frame_rate"] == "30/1" and movie["nb_read_frames"] == "30"
    assert float(movie["duration"]) == 1 and movie["color_range"] == "tv"
    for key in ("color_space", "color_transfer", "color_primaries"):
        assert movie[key] == "bt709"


def waiter(GLib):
    def until(test, timeout=30):
        loop = GLib.MainLoop()

        def poll():
            if not test():
                return GLib.SOURCE_CONTINUE
            loop.quit()
            return GLib.SOURCE_REMOVE

        timer = GLib.timeout_add(timeout * 1000, loop.quit)
        check = GLib.timeout_add(10, poll)
        try:
            loop.run()
        finally:
            # If the deadline and the change arrive together, either
            # callback can have removed itself before we leave the loop.
            for handle in (timer, check):
                if source := loop.get_context().find_source_by_id(handle):
                    source.destroy()
        assert test(), "GTK transition timed out"

    return until
