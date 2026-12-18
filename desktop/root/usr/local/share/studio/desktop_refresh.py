"""Add a desktop refresh action without replacing existing Thunar actions."""
from pathlib import Path
from tempfile import NamedTemporaryFile
import xml.etree.ElementTree as ET

ACTION = """<action>
    <icon>view-refresh</icon>
    <name>Refresh</name>
    <unique-id>goldcage-refresh-desktop</unique-id>
    <command>xfdesktop --reload</command>
    <description>Reload desktop icons and settings</description>
    <patterns>Desktop</patterns>
    <directories/>
</action>"""


def install():
    path = Path.home() / ".config/Thunar/uca.xml"
    source = path if path.exists() else Path("/etc/xdg/Thunar/uca.xml")
    xml = source.read_text(encoding="utf-8")
    root = ET.fromstring(xml, parser=ET.XMLParser(target=ET.TreeBuilder(insert_comments=True)))
    if root.tag != "actions" or path.is_symlink():
        raise ValueError(f"Unexpected Thunar configuration: {path}")
    action = root.find("./action[unique-id='goldcage-refresh-desktop']")
    if action is not None:
        # Upgrade the previous label without touching other custom actions.
        defaults = ET.fromstring(ACTION)
        changed = False
        for tag, old in (("name", "刷新"), ("description", "重新加载桌面图标和设置")):
            if action.findtext(tag) == old:
                action.find(tag).text = defaults.findtext(tag)
                changed = True
        if not changed:
            return
        xml = ET.tostring(root, encoding="unicode", xml_declaration=True)
    elif "<actions>" in xml:
        xml = xml.replace("<actions>", "<actions>\n" + ACTION, 1)
    else:
        root.insert(0, ET.fromstring(ACTION))
        xml = ET.tostring(root, encoding="unicode")
    ET.fromstring(xml)
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as tmp:
        tmp.write(xml)
    Path(tmp.name).replace(path)


if __name__ == "__main__":
    install()
