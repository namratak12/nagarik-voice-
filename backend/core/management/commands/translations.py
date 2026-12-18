"""Update and compile the Nepali translation.

    python manage.py translations

1. Collects every text marked for translation: {% translate %} / {% blocktranslate %} in templates,
   and _("...") in Python files.
2. Updates locale/ne/LC_MESSAGES/django.po: new texts are added (empty, to be translated),
   existing translations are kept, texts no longer used are dropped.
3. Compiles django.mo, the file Django reads.

This replaces Django's makemessages/compilemessages, which need the GNU gettext programs
(not installed on most Windows computers). Translate by editing the msgstr lines in django.po,
then run the command again.
"""

import ast
import re
import struct
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils.translation.template import templatize

APPS = ["accounts", "complaints", "core", "dashboards", "departments", "notifications"]
GETTEXT_NAMES = {"_", "gettext", "gettext_lazy"}
HEADER = "Content-Type: text/plain; charset=UTF-8\nLanguage: ne\nPlural-Forms: nplurals=2; plural=(n != 1);\n"
TEMPLATE_CALL = re.compile(r"""\bgettext\(u?(?P<literal>'(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*")\)""")


def po_quote(text):
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def po_unquote(quoted):
    return ast.literal_eval(quoted)


class Command(BaseCommand):
    help = "Collect texts marked for translation, update the Nepali .po file and compile it."

    def add_arguments(self, parser):
        parser.add_argument("--check", action="store_true", help="Only report missing translations; change no files.")

    def handle(self, *args, **options):
        base = Path(settings.BASE_DIR)
        po_path = Path(settings.BACKEND_DIR) / "locale" / "ne" / "LC_MESSAGES" / "django.po"
        found = self.collect(base)  # msgid -> first location
        existing = self.read_po(po_path) if po_path.exists() else {}
        if options["check"]:
            missing = [k for k in found if not existing.get(k)]
            self.stdout.write(f"{len(found)} texts, {len(found) - len(missing)} translated, {len(missing)} missing.")
            return

        po_path.parent.mkdir(parents=True, exist_ok=True)
        lines = ["# Nepali translation of Nagarik Voice. Edit msgstr lines, then run: python manage.py translations",
                 'msgid ""', "msgstr " + po_quote(HEADER), ""]
        for msgid, where in found.items():
            lines += [f"#: {where}", "msgid " + po_quote(msgid), "msgstr " + po_quote(existing.get(msgid, "")), ""]
        po_path.write_text("\n".join(lines), encoding="utf-8")

        translated = {k: existing[k] for k in found if existing.get(k)}
        self.write_mo(po_path.with_suffix(".mo"), translated)
        missing = len(found) - len(translated)
        self.stdout.write(self.style.SUCCESS(f"{len(found)} texts, {len(translated)} translated, {missing} missing."))
        for msgid in [k for k in found if not existing.get(k)][:20]:
            self.stdout.write(f"  missing: {msgid}")

    def collect(self, base):
        found = {}
        for app in APPS:
            for path in sorted((Path(settings.BACKEND_DIR) / app).rglob("*.py")):
                if "migrations" in path.parts or path.name.startswith("test"):
                    continue
                for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in GETTEXT_NAMES
                            and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)):
                        found.setdefault(node.args[0].value, f"{path.relative_to(base).as_posix()}:{node.lineno}")
        for path in sorted((Path(settings.FRONTEND_DIR) / "templates").rglob("*.html")):
            code = templatize(path.read_text(encoding="utf-8"), origin=str(path))
            for match in TEMPLATE_CALL.finditer(code):
                found.setdefault(ast.literal_eval(match["literal"]), path.relative_to(base).as_posix())
        found.pop("", None)
        return found

    @staticmethod
    def read_po(path):
        messages, msgid = {}, None
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith("msgid "):
                msgid = po_unquote(line[6:])
            elif line.startswith("msgstr ") and msgid is not None:
                messages[msgid] = po_unquote(line[7:])
                msgid = None
        messages.pop("", None)
        return messages

    @staticmethod
    def write_mo(path, messages):
        """Write a GNU .mo file (same layout as Python's Tools/i18n/msgfmt.py)."""
        entries = {"": HEADER, **messages}
        keys = sorted(k.encode("utf-8") for k in entries)
        values = {k.encode("utf-8"): v.encode("utf-8") for k, v in entries.items()}
        ids = strs = b""
        offsets = []
        for key in keys:
            offsets.append((len(ids), len(key), len(strs), len(values[key])))
            ids += key + b"\0"
            strs += values[key] + b"\0"
        key_start = 7 * 4 + 16 * len(keys)
        value_start = key_start + len(ids)
        table = []
        for id_offset, id_len, _str_offset, _str_len in offsets:
            table += [id_len, id_offset + key_start]
        for _id_offset, _id_len, str_offset, str_len in offsets:
            table += [str_len, str_offset + value_start]
        header = struct.pack("Iiiiiii", 0x950412DE, 0, len(keys), 7 * 4, 7 * 4 + len(keys) * 8, 0, 0)
        path.write_bytes(header + struct.pack(f"{len(table)}i", *table) + ids + strs)
