#!/usr/bin/env python3
"""Print the plain text of a .docx file. Usage: python .claude/scripts/read_docx.py file.docx"""
import html
import re
import sys
import zipfile


def main():
    if len(sys.argv) != 2 or not sys.argv[1].lower().endswith(".docx"):
        print("Usage: read_docx.py <file.docx>", file=sys.stderr)
        sys.exit(1)
    try:
        xml = zipfile.ZipFile(sys.argv[1]).read("word/document.xml").decode("utf-8")
    except (OSError, KeyError, zipfile.BadZipFile) as exc:
        print(f"Could not read document: {exc}", file=sys.stderr)
        sys.exit(1)
    xml = xml.replace("</w:p>", "\n").replace("<w:tab/>", "\t")
    print(html.unescape(re.sub(r"<[^>]+>", "", xml)))


if __name__ == "__main__":
    main()
