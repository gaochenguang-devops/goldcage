"""Git operations for Studio's selected local repository."""
import os
from pathlib import Path
import re
import subprocess
from studio_i18n import tr


def run(path, *args, network=False):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_TERMINAL_PROMPT="0", GIT_LITERAL_PATHSPECS="1" if args[0] in ("add", "reset", "diff") else "0", GIT_NO_LAZY_FETCH="1",
               GIT_SSH_COMMAND="ssh -o BatchMode=yes", GIT_EDITOR="true")
    try:
        result = subprocess.run(["/usr/bin/git", "--no-pager", "-c", "color.ui=false",
                                 "-c", "protocol.ext.allow=never", *args], cwd=path, env=env,
                                stdin=subprocess.DEVNULL, capture_output=True, timeout=180 if network else 30)
    except subprocess.TimeoutExpired:
        raise ValueError(tr("Git timed out. Refresh before retrying.")) from None
    if result.returncode:
        message = result.stderr.decode(errors="replace") or result.stdout.decode(errors="replace")
        raise ValueError(re.sub(r"(https?://)[^/\s]+@", r"\1***@", message.strip())[-800:] or tr("Git command failed"))
    return result.stdout.decode(errors="replace")


def clone(url, destination):
    folder = Path(destination)
    if not (url.startswith(("https://", "ssh://", "/")) or re.fullmatch(r"[\w.-]+@[\w.-]+:.+", url)):
        raise ValueError(tr("Use HTTPS, SSH or an absolute local path."))
    if url.startswith("https://") and "@" in url[8:].split("/")[0]:
        raise ValueError(tr("Use a credential helper instead of embedding credentials."))
    if not folder.is_absolute() or os.path.lexists(folder) or not folder.parent.is_dir():
        raise ValueError(tr("Choose a new absolute folder under an existing directory."))
    run(folder.parent, "clone", "--", url, str(folder), network=True)
    return str(folder)


def changes(path):
    raw = run(path, "status", "--porcelain=v1", "-z", "--no-renames", "-uall")
    return [(item[:2], item[3:]) for item in raw.split("\0") if item]


def staged(path):
    return [name for code, name in changes(path) if code[0] not in " ?!"]


def stage(path, name):
    return run(path, "add", "--", name)


def unstage(path, name):
    return run(path, "reset", "-q", "--", name)


def commit(path, message, expected):
    if not message.strip() or not expected or staged(path) != expected:
        raise ValueError(tr("Check the staged files and commit message."))
    return run(path, "commit", "-m", message)


def diff(path, name, cached):
    flags = ["--cached"] if cached else []
    return run(path, "diff", "--no-ext-diff", "--no-textconv", "--no-renames", *flags, "--", name)


def history(path):
    return run(path, "log", "-50", "--format=%h  %ad  %an  %s", "--date=short")


def sync(path, action, branch):
    if action == "fetch":
        return run(path, "fetch", "--tags", "origin", network=True)
    if not branch or run(path, "branch", "--show-current").strip() != branch:
        raise ValueError(tr("Select a local branch and refresh."))
    if action == "pull":
        if changes(path):
            raise ValueError(tr("Commit or stash changes before pulling."))
        return run(path, "pull", "--no-autostash", "--ff-only", "--no-rebase", "origin", "refs/heads/" + branch, network=True)
    if action == "push":
        ref = "refs/heads/" + branch
        return run(path, "push", "--no-follow-tags", "-u", "origin", ref + ":" + ref, network=True)
    raise ValueError(action)


def stash(path):
    return run(path, "stash", "push", "-u", "-m", "GoldCage Studio")


def stashes(path):
    return [line.split(" ", 1) for line in run(path, "stash", "list", "--format=%H %gd %s").splitlines()]


def apply_stash(path, oid):
    if changes(path) or oid not in dict(stashes(path)):
        raise ValueError(tr("Apply a saved stash to a clean working tree."))
    return run(path, "stash", "apply", "--index", oid)


def open_center(window):
    from gi.repository import Gtk, GLib
    import threading
    import studio_projects
    from studio_shell import Choice

    dialog = Gtk.Dialog(title=tr("Git Center"), transient_for=window, modal=True)
    dialog.set_name("studio")
    dialog.set_default_size(min(920, window.get_size()[0]), min(650, window.get_size()[1]))
    body = dialog.get_content_area()
    body.set_border_width(14)
    body.set_spacing(9)
    path = window.paths.get_active_id()
    branch = ""
    files = {}
    pending = []
    busy = False

    def line():
        box = Gtk.Box(spacing=7)
        body.add(box)
        return box

    def put(box, widget):
        box.pack_start(widget, True, True, 0)
        return widget

    def button(box, title, fn):
        control = Gtk.Button(label=tr(title))
        control.connect("clicked", lambda _: fn())
        box.add(control)
        return control

    def prompt(title, message, fields=()):
        d = Gtk.Dialog(title=tr(title), transient_for=dialog, modal=True)
        d.set_name("studio")
        d.add_buttons(tr("Cancel"), Gtk.ResponseType.CANCEL, tr(title), Gtk.ResponseType.OK)
        area = d.get_content_area()
        area.set_border_width(16)
        area.set_spacing(8)
        info = Gtk.Label(label=message, wrap=True, selectable=True, max_width_chars=62)
        scroll = Gtk.ScrolledWindow()
        scroll.set_min_content_width(420)
        scroll.set_max_content_height(240)
        scroll.set_propagate_natural_height(True)
        scroll.add(info)
        area.add(scroll)
        entries = []
        for hint in fields:
            entries.append(Gtk.Entry(placeholder_text=tr(hint)))
            area.add(entries[-1])
        d.show_all()
        ok = d.run() == Gtk.ResponseType.OK
        result = [entry.get_text().strip() for entry in entries]
        d.destroy()
        return result if ok else None

    def show(value):
        output.get_buffer().set_text(value[:120000] + (" …" if len(value) > 120000 else ""))

    def execute(task, done=None):
        nonlocal busy
        if busy:
            return
        busy = True
        body.set_sensitive(False)
        show(tr("Working…"))

        def finish(value, error):
            nonlocal busy
            busy = False
            body.set_sensitive(True)
            if error:
                show(error)
            elif done:
                done(value)
            else:
                show(value or tr("Done"))

        def worker():
            try:
                value = task()
            except Exception as exc:
                GLib.idle_add(finish, None, str(exc) or tr("Git command failed"))
            else:
                GLib.idle_add(finish, value, None)
        threading.Thread(target=worker, daemon=True).start()

    def refresh(message=""):
        nonlocal pending, files
        pending, files = [], {}
        chooser.remove_all()
        stash_choice.remove_all()
        for box in controls:
            box.set_sensitive(False)

        def read():
            if not path:
                raise ValueError(tr("Select project"))
            root = run(path, "rev-parse", "--show-toplevel").rstrip("\n")
            return (root, run(root, "branch", "--show-current").strip(),
                    studio_projects.git_summary(root), changes(root), stashes(root))

        def loaded(data):
            nonlocal path, branch, pending, files
            path, branch, summary, items, saved = data
            heading.set_text(summary + "  ·  " + path)
            files = {name: code for code, name in items}
            pending = [name for name, code in files.items() if code[0] not in " ?!"]
            for name, code in files.items():
                chooser.append(name, code + "   " + repr(name)[1:-1])
            for oid, title in saved:
                stash_choice.append(oid, title)
            if items:
                chooser.set_active(0)
            if saved:
                stash_choice.set_active(0)
            for box in controls:
                box.set_sensitive(True)
            filebar.set_sensitive(bool(items))
            save.set_sensitive(bool(items))
            restore.set_sensitive(bool(saved))
            commit_button.set_sensitive(bool(pending))
            show((message or tr("Changes")) + "\n\n" + tr("Staged files") + f" ({len(pending)})\n" +
                 "\n".join(map(repr, pending)) + "\n\n" + tr("Working tree") + "\n" +
                 "\n".join(code + "  " + repr(name) for name, code in files.items()))
        execute(read, loaded)

    def do_clone():
        values = prompt("Clone", tr("Use HTTPS, SSH or an absolute local path."),
                        ("Repository URL", "New folder · Must not exist yet"))
        if values is None:
            return
        def cloned(folder):
            nonlocal path
            path = folder
            window.remember(path)
            refresh()
        execute(lambda: clone(*values), cloned)

    def update(fn):
        execute(fn, lambda result: refresh(result or tr("Done")))

    def edit_index(fn):
        name = chooser.get_active_id()
        update(lambda: fn(path, name))

    def inspect_file(cached):
        name = chooser.get_active_id()
        if files[name] == "??":
            show(tr("Untracked file. Stage it to review the diff before committing."))
            return
        execute(lambda: diff(path, name, cached) or tr("No changes in this view."))

    def do_commit():
        text = entry.get_text().strip()
        if not text:
            show(tr("Check the staged files and commit message."))
            return
        if prompt("Commit", text + "\n\n" + tr("Staged files") + "\n" + "\n".join(map(repr, pending))) is not None:
            def committed(result):
                entry.set_text("")
                refresh(result)
            execute(lambda: commit(path, text, pending), committed)

    def remote(action):
        if action != "fetch" and not branch:
            show(tr("Select a local branch and refresh."))
            return
        if action == "fetch":
            update(lambda: sync(path, action, branch))
            return

        def confirm(urls):
            safe = re.sub(r"(https?://)[^/\s]+@", r"\1***@", urls.strip())
            show(tr("Changes") + " · " + branch)
            if prompt(action.capitalize(), path + "\norigin / " + branch + "\n" + safe) is not None:
                update(lambda: sync(path, action, branch))
        flags = ["--push"] if action == "push" else []
        execute(lambda: run(path, "remote", "get-url", *flags, "--all", "origin"), confirm)

    def do_stash():
        if prompt("Stash", tr("Save tracked and untracked changes and clean the working tree?")) is not None:
            update(lambda: stash(path))

    def apply():
        oid = stash_choice.get_active_id()
        if prompt("Apply stash", stash_choice.get_active_text()) is not None:
            update(lambda: apply_stash(path, oid))

    top = line()
    heading = put(top, Gtk.Label(label=path or "", xalign=0, ellipsize=3))
    button(top, "Clone", do_clone)
    button(top, "Refresh", refresh)
    remote_bar = line()
    button(remote_bar, "History", lambda: execute(lambda: history(path)))
    for action in ("fetch", "pull", "push"):
        button(remote_bar, action.capitalize(), lambda a=action: remote(a))
    filebar = line()
    chooser = put(filebar, Choice())
    button(filebar, "Diff", lambda: inspect_file(False))
    button(filebar, "Staged diff", lambda: inspect_file(True))
    button(filebar, "Stage", lambda: edit_index(stage))
    button(filebar, "Unstage", lambda: edit_index(unstage))
    output = Gtk.TextView(editable=False, monospace=True, wrap_mode=Gtk.WrapMode.WORD_CHAR,
                          left_margin=10, right_margin=10, top_margin=10)
    output.get_style_context().add_class("git-output")
    put(body, Gtk.ScrolledWindow()).add(output)
    bottom = line()
    entry = put(bottom, Gtk.Entry(placeholder_text=tr("Commit message")))
    commit_button = button(bottom, "Commit", do_commit)
    shelf = line()
    save = button(shelf, "Stash", do_stash)
    stash_choice = put(shelf, Choice())
    restore = button(shelf, "Apply stash", apply)
    controls = (remote_bar, filebar, bottom, shelf)
    dialog.connect("delete-event", lambda *_: busy)
    dialog.show_all()
    refresh()
    while True:
        dialog.run()
        if not busy:
            break
    dialog.destroy()
    window.project_changed()
