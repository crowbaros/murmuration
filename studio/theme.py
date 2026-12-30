"""Studio's colours and style sheet."""

import gi

gi.require_version("Adw", "1")
gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gallery import STYLE as GALLERY_STYLE
from gi.repository import Adw, Gdk, GLib, Gtk

PALETTE = b"""
window.studio {
  --window-bg-color: #121c25;
  --window-fg-color: #edf4f9;
  --dialog-bg-color: #16232e;
  --dialog-fg-color: var(--window-fg-color);
  --card-bg-color: #1e2c38;
  --card-fg-color: #edf4f9;
  --headerbar-bg-color: var(--window-bg-color);
  --accent-bg-color: #75d8e5;
  --accent-fg-color: #09242c;
  --accent-color: #90e3ed;
}
.studio .subtitle, .studio .dim-label, .studio .scene-choice .caption { opacity: 0.77; }
"""
STYLE = (
    GALLERY_STYLE
    + b"""
.directions list.boxed-list > row, .capture-controls list.boxed-list > row { padding-top: 0; padding-bottom: 0; }
.clip-actions > button { padding-left: 9px; padding-right: 9px; }
.capture-controls.short row > box.header { min-height: 34px; }
.capture-controls.clip row > box.header > box.title { margin: 0; border-spacing: 0; }
.capture-controls.short row.spin spinbutton > button.image-button { margin: 2px; }
.capture-controls.clip dropdown > button { padding-left: 6px; padding-right: 6px; }
.capture-controls.clip row.clip-size > box.header { border-spacing: 4px; }
.landscape { border-radius: 14px; background: #17212b; }
.world-title { font-weight: 700; font-size: 2.15em; letter-spacing: -1px; }
.opening-title { font-weight: 700; font-size: 1.7em; letter-spacing: -0.5px; }
.world {
  padding: 36px 16px 16px 20px;
  color: white;
  background: linear-gradient(transparent, rgba(5, 14, 24, 0.86));
}
.footer { padding: 12px 0 16px; }
.watch > button { padding: 10px 12px; }
.watch > menubutton > button { min-width: 26px; }
.time-steps button { min-width: 30px; min-height: 30px; padding: 0; }
.presets button { padding: 6px 8px; }
.shortcut-tabs > button { min-width: 0; padding: 6px 10px; }
"""
)


def appearance(style):
    provider = Gtk.CssProvider()

    def refresh(*_):
        contrast = style.get_high_contrast()
        style.set_color_scheme(Adw.ColorScheme.DEFAULT if contrast else Adw.ColorScheme.FORCE_DARK)
        extra = b".world { color: white; background: black; }" if contrast else PALETTE
        provider.load_from_bytes(GLib.Bytes.new(STYLE + extra))

    refresh()
    style.connect("notify::high-contrast", refresh)
    Gtk.StyleContext.add_provider_for_display(
        Gdk.Display.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
    )
    return provider
