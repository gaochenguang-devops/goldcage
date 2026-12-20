"""Navigation, overview and keyboard command palette for GoldCage Studio."""
from pathlib import Path
from studio_i18n import tr
from gi.repository import Gdk, GdkPixbuf, GLib, GObject, Gtk, Pango

PAGES = (
    ("Dashboard", "dashboard", "home dashboard"),
    ("Settings", "settings", "settings theme"),
    ("Projects", "projects", "projects git branch tag worktree 分支 标签 工作树"),
    ("Updates", "updates", "updates"),
    ("Local services", "services", "ports services tcp"),
    ("Release notes", "history", "changelog releases history"),
    ("AI tools", "spark", "ai tools cli codex claude AI 工具"),
    ("Toolchains", "source", "node npm npx toolchain 开发环境 工具链"),
    ("Monitor", "display", "cpu ram memory processes resources 进程 监控"),
    ("SSH", "source", "ssh sftp remote connections 远程连接 跳板机"),
)


def glyph(name):
    image = Gtk.Image()
    path = Path(__file__).with_name("glyphs") / (name + ".png")
    mask = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(path), 21, 21, True)

    def tint(widget):
        color = widget.get_style_context().get_color(Gtk.StateFlags.NORMAL)
        rgb = bytes(round(v * 255) for v in (color.red, color.green, color.blue))
        pixels = bytearray(rgb + b"\0") * (mask.get_width() * mask.get_height())
        pixels[3::4] = mask.get_pixels()[3::4]
        widget.set_from_pixbuf(GdkPixbuf.Pixbuf.new_from_bytes(
            GLib.Bytes.new(bytes(pixels)), GdkPixbuf.Colorspace.RGB, True, 8,
            mask.get_width(), mask.get_height(), mask.get_rowstride()))

    image.connect("style-updated", tint)
    tint(image)
    return image


def text(value, style=""):
    result = Gtk.Label(label=value, xalign=0)
    if style:
        result.get_style_context().add_class(style)
    return result


def sidebar(window):
    bar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
    bar.get_style_context().add_class("sidebar")
    captions = []

    def item(name, symbol, callback, style="tab"):
        line = Gtk.Box(spacing=12)
        line.add(glyph(symbol))
        caption = text(tr(name))
        captions.append(caption)
        line.add(caption)
        control = Gtk.Button()
        control.add(line)
        control.get_style_context().add_class(style)
        control.set_tooltip_text(tr(name))
        control.get_accessible().set_name(tr(name))
        control.connect("clicked", lambda _: callback())
        return control

    def resize(_, allocation):
        compact = allocation.width < 920
        ctx = window.get_style_context()
        (ctx.add_class if compact else ctx.remove_class)("compact")
        for caption in captions:
            caption.set_visible(not compact)

    brand = text("GoldCage", "brand")
    captions.append(brand)
    bar.add(brand)
    version = text("STUDIO  3.5", "edition")
    captions.append(version)
    bar.add(version)
    window.search_button = item("Search   Ctrl K", "search", window.search, "search")
    section = text(tr("WORKSPACE"), "edition")
    captions.append(section)
    bar.add(section)
    window.tabs = [item(name, symbol, lambda i=i: window.page(i))
                   for i, (name, symbol, _) in enumerate(PAGES)]
    for index in (0, 2, 6, 7, 9, 4, 8):
        bar.add(window.tabs[index])
    bar.pack_end(window.tabs[1], False, False, 0)
    bar.pack_end(window.tabs[3], False, False, 0)
    bar.pack_end(window.tabs[5], False, False, 0)
    window.connect("size-allocate", resize)
    return bar


class Trend(Gtk.Image):
    """Plot the recent readings on a fixed 0–100% scale."""
    def __init__(self, color, width=96, height=30, limit=48):
        super().__init__()
        self.color = color
        self.values = []
        self.width, self.height, self.limit = width, height, limit
        self.set_size_request(width, height)
        self.set_halign(Gtk.Align.END)

    def sample(self, value):
        if value is None:
            self.values.clear()
            self.clear()
            return
        self.values.append(max(0, min(1, value)))
        self.values = self.values[-self.limit:]
        width, height = self.width, self.height
        pixels = bytearray(width * height * 4)
        rgb = bytes.fromhex(self.color[1:])
        previous = None
        count = len(self.values)
        for x in range(0 if count > 1 else width - 2, width):
            position = x * (count - 1) / (width - 1)
            i = int(position)
            fraction = self.values[i]
            if i + 1 < count:
                fraction += (self.values[i + 1] - fraction) * (position - i)
            y = height - 2 - round((height - 4) * fraction)
            top, bottom = sorted((previous if previous is not None else y, y))
            for line in range(top - 1, height):
                offset = (line * width + x) * 4
                pixels[offset:offset+3] = rgb
                pixels[offset+3] = 255 if line <= bottom else 38
            previous = y
        self.set_from_pixbuf(GdkPixbuf.Pixbuf.new_from_bytes(
            GLib.Bytes.new(bytes(pixels)), GdkPixbuf.Colorspace.RGB, True, 8, width, height, width * 4))


class Palette(Gtk.Window):
    def __init__(self, owner, commands):
        super().__init__(title=tr("Command palette"), transient_for=owner, modal=True, destroy_with_parent=True)
        self.set_name("studio")
        self.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
        self.set_default_size(min(480, owner.get_size().width - 32),
                              min(420, owner.get_size().height - 32))
        self.set_border_width(14)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.add(box)
        self.query = Gtk.Entry(placeholder_text=tr("Search pages, apps, projects or folders"))
        box.add(self.query)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        box.pack_start(scroll, True, True, 0)
        self.results = Gtk.ListBox()
        self.results.set_activate_on_single_click(True)
        self.results.set_placeholder(text(tr("No results. Try Git or Terminal."), "muted"))
        scroll.add(self.results)
        self.commands = commands
        self.query.connect("changed", self.filter)
        self.query.connect("activate", lambda _: self.run(self.results.get_selected_row()))
        self.results.connect("row-activated", lambda _, row: self.run(row))
        self.connect("key-press-event", self.key)
        self.filter()
        self.show_all()
        self.query.grab_focus()

    def filter(self, *_):
        for child in self.results.get_children():
            child.destroy()
        terms = self.query.get_text().casefold().split()
        for name, keywords, action in self.commands:
            if not all(t in (name + " " + keywords).casefold() for t in terms):
                continue
            row = Gtk.ListBoxRow()
            row.action = action
            caption = text(tr(name))
            caption.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
            row.add(caption)
            self.results.add(row)
        self.results.show_all()
        self.results.select_row(self.results.get_row_at_index(0))

    def run(self, selected):
        if selected:
            action = selected.action
            self.destroy()
            action()

    def key(self, _, event):
        if event.keyval == Gdk.KEY_Escape:
            self.destroy()
            return True
        current = self.results.get_selected_row()
        if current and event.keyval in (Gdk.KEY_Up, Gdk.KEY_Down):
            step = 1 if event.keyval == Gdk.KEY_Down else -1
            target = self.results.get_row_at_index(current.get_index() + step)
            if target:
                self.results.select_row(target)
                target.grab_focus()
                self.query.grab_focus_without_selecting()
            return True
        return False


def releases(file):
    """Parse only the repository's headings and bullets, never render raw markup."""
    import re
    try:
        source = file.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return []
    entries = []
    for raw in source.splitlines():
        if raw.startswith("## "):
            entries.append((raw[3:].strip(), []))
        elif entries and raw.strip():
            clean = re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", raw).replace("`", "")
            entries[-1][1].append(clean)
    return entries


def changelog(entries):
    page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    page.add(text(tr("Release notes"), "title"))
    page.add(text(tr("Included with this desktop · Available offline") if entries else tr("Release notes not found"), "muted"))
    for index, (title, lines) in enumerate(entries):
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=9)
        card.get_style_context().add_class("meters")
        heading = text(title + ("    " + tr("Current version") if index == 0 else ""), "gold")
        card.add(heading)
        for line in lines:
            item = text(line[4:], "appname") if line.startswith("### ") else text(
                "•  " + line.removeprefix("- "), "small")
            item.set_line_wrap(True)
            item.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
            item.set_max_width_chars(62)
            item.set_selectable(True)
            card.add(item)
        page.add(card)
    return page


class Choice(Gtk.Button):
    """Open on completed clicks so the opening release cannot select a row."""
    __gsignals__ = {"changed": (GObject.SignalFlags.RUN_LAST, None, ())}

    def __init__(self, compact=False):
        super().__init__()
        self.active = None
        self.options = []
        self.caption = text(tr("Select"))
        if not compact:
            self.caption.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        line = Gtk.Box(spacing=8)
        line.pack_start(self.caption, True, True, 0)
        line.add(glyph("expand"))
        self.add(line)
        self.popup = Gtk.Popover.new(self)
        self.popup.set_position(Gtk.PositionType.BOTTOM)
        self.popup.set_name("studio")
        self.popup.set_modal(True)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_max_content_height(240)
        scroll.set_propagate_natural_height(True)
        self.popup.add(scroll)
        self.rows = Gtk.ListBox()
        self.rows.set_activate_on_single_click(True)
        self.rows.connect("row-activated", self.choose)
        scroll.add(self.rows)
        self.connect("clicked", self.open_list)
        self.connect("destroy", lambda *_: self.popup.destroy())

    def open_list(self, *_):
        if not self.options:
            return
        self.popup.set_size_request(max(135, self.get_allocated_width()), -1)
        self.popup.show_all()
        self.popup.popup()
        current = self.rows.get_row_at_index(self.active or 0)
        self.rows.select_row(current)
        current.grab_focus()

    def choose(self, _, row):
        index = row.get_index()
        self.popup.popdown()
        self.set_active(index)

    def append(self, key, title):
        self.options.append((key, title))
        caption = text(title)
        caption.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        caption.set_tooltip_text(title)
        self.rows.add(caption)

    def remove_all(self):
        self.popup.popdown()
        self.options.clear()
        self.active = None
        self.caption.set_text("—")
        for row in self.rows.get_children():
            row.destroy()

    def get_active_id(self):
        return self.options[self.active][0] if self.active is not None else None

    def get_active_text(self):
        return self.options[self.active][1] if self.active is not None else None

    def set_active_id(self, key):
        for index, (value, _) in enumerate(self.options):
            if key == value:
                self.set_active(index)
                return True
        return False

    def set_active(self, index):
        if index != self.active and 0 <= index < len(self.options):
            self.active = index
            self.caption.set_text(self.get_active_text())
            self.emit("changed")
