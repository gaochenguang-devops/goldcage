"""Navigation, overview and keyboard command palette for GoldCage Studio."""
from gi.repository import Gdk, GdkPixbuf, GLib, GObject, Gtk, Pango

PAGES = (
    ("工作台", "go-home-symbolic", "home dashboard"),
    ("桌面设置", "document-properties-symbolic", "settings theme"),
    ("项目", "folder-symbolic", "projects git worktree 工作树"),
    ("更新中心", "view-refresh-symbolic", "updates"),
    ("本地服务", "network-server-symbolic", "ports services tcp"),
    ("更新记录", "text-x-generic-symbolic", "changelog releases 新功能 版本历史"),
)


def glyph(name):
    return Gtk.Image.new_from_icon_name(name, Gtk.IconSize.BUTTON)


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
        caption = text(name)
        captions.append(caption)
        line.add(caption)
        control = Gtk.Button()
        control.add(line)
        control.get_style_context().add_class(style)
        control.set_tooltip_text(name)
        control.get_accessible().set_name(name)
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
    window.search_button = item("搜索   Ctrl K", "edit-find-symbolic", window.search, "search")
    section = text("工作空间", "edition")
    captions.append(section)
    bar.add(section)
    window.tabs = [item(name, symbol, lambda i=i: window.page(i))
                   for i, (name, symbol, _) in enumerate(PAGES)]
    for index in (0, 2, 4):
        bar.add(window.tabs[index])
    bar.pack_end(window.tabs[1], False, False, 0)
    bar.pack_end(window.tabs[3], False, False, 0)
    bar.pack_end(window.tabs[5], False, False, 0)
    window.connect("size-allocate", resize)
    return bar


class Trend(Gtk.Image):
    """Plot the last 48 readings on a fixed 0–100% scale."""
    def __init__(self, color):
        super().__init__()
        self.color = color
        self.values = []
        self.set_size_request(96, 30)
        self.set_halign(Gtk.Align.END)

    def sample(self, value):
        if value is None:
            self.values.clear()
            self.clear()
            return
        self.values.append(max(0, min(1, value)))
        self.values = self.values[-48:]
        pixels = bytearray(96 * 30 * 4)
        rgb = bytes.fromhex(self.color[1:])
        previous = None
        count = len(self.values)
        for x in range(0 if count > 1 else 94, 96):
            position = x * (count - 1) / 95
            i = int(position)
            fraction = self.values[i]
            if i + 1 < count:
                fraction += (self.values[i + 1] - fraction) * (position - i)
            y = 28 - round(26 * fraction)
            top, bottom = sorted((previous if previous is not None else y, y))
            for line in range(top - 1, 30):
                offset = (line * 96 + x) * 4
                pixels[offset:offset+3] = rgb
                pixels[offset+3] = 255 if line <= bottom else 38
            previous = y
        self.set_from_pixbuf(GdkPixbuf.Pixbuf.new_from_bytes(
            GLib.Bytes.new(bytes(pixels)), GdkPixbuf.Colorspace.RGB, True, 8, 96, 30, 384))


class Palette(Gtk.Window):
    def __init__(self, owner, commands):
        super().__init__(title="搜索命令", transient_for=owner, modal=True, destroy_with_parent=True)
        self.set_name("studio")
        self.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
        self.set_default_size(min(480, owner.get_size().width - 32),
                              min(420, owner.get_size().height - 32))
        self.set_border_width(14)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.add(box)
        self.query = Gtk.Entry(placeholder_text="搜索页面、应用、项目或目录")
        box.add(self.query)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        box.pack_start(scroll, True, True, 0)
        self.results = Gtk.ListBox()
        self.results.set_activate_on_single_click(True)
        self.results.set_placeholder(text("没有匹配项，试试 Git 或终端", "muted"))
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
            caption = text(name)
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
    page.add(text("更新记录", "title"))
    page.add(text("随当前桌面镜像提供 · 离线可读" if entries else "未找到更新记录", "muted"))
    for index, (title, lines) in enumerate(entries):
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=9)
        card.get_style_context().add_class("meters")
        heading = text(title + ("    当前版本" if index == 0 else ""), "gold")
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
        self.caption = text("请选择")
        if not compact:
            self.caption.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        line = Gtk.Box(spacing=8)
        line.pack_start(self.caption, True, True, 0)
        line.add(glyph("pan-down-symbolic"))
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
