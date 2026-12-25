"""Curses screens for choosing the template and the styles."""

import curses
from pathlib import Path

from . import settings as store
from . import styles
from .elements import ELEMENTS

ENTER = ("\n", "\r", curses.KEY_ENTER)
BACKSPACE = ("\x7f", "\b", curses.KEY_BACKSPACE)
ESC = "\x1b"


def _put(screen, row, text, attr=0):
    height, width = screen.getmaxyx()
    if 0 <= row < height:
        try:
            screen.addnstr(row, 0, text, max(width - 1, 0), attr)
        except curses.error:
            pass


def _menu(screen, header, rows, selected, footer):
    """Draw a scrolling list with a highlighted row."""
    screen.erase()
    height = screen.getmaxyx()[0]
    for i, line in enumerate(header):
        _put(screen, i, line, curses.A_BOLD)
    space = max(height - len(header) - len(footer), 1)
    top = max(0, min(selected - space // 2, len(rows) - space))
    for i, line in enumerate(rows[top:top + space]):
        attr = curses.A_REVERSE if top + i == selected else 0
        _put(screen, len(header) + i, line, attr)
    for i, line in enumerate(footer):
        _put(screen, height - len(footer) + i, line, curses.A_DIM)
    screen.refresh()


def _move(key, selected, count):
    step = {curses.KEY_UP: -1, curses.KEY_DOWN: 1,
            curses.KEY_PPAGE: -10, curses.KEY_NPAGE: 10}.get(key, 0)
    return max(0, min(selected + step, count - 1))


def _ask(screen, prompt):
    text = ""
    while True:
        screen.erase()
        _put(screen, 0, prompt, curses.A_BOLD)
        _put(screen, 1, "> " + text[-(screen.getmaxyx()[1] - 4):])
        _put(screen, 3, "Enter: ok   Esc: cancel", curses.A_DIM)
        key = screen.get_wch()
        if key in ENTER:
            return text.strip()
        if key == ESC:
            return ""
        if key in BACKSPACE:
            text = text[:-1]
        elif isinstance(key, str) and key.isprintable():
            text += key


def _pick(screen, element, available):
    """Choose a style of the right type; typing filters the list."""
    query, selected = "", 0
    while True:
        matches = [s for s in available if s.type == element.kind
                   and all(word in f"{s.name} {s.id}".lower()
                           for word in query.lower().split())]
        selected = max(0, min(selected, len(matches) - 1))
        _menu(screen, [element.label, f"Search: {query}"],
              [f"{s.name}  [{s.id}]" for s in matches] or ["(no match)"],
              selected, ["Enter: choose   Esc: back"])
        key = screen.get_wch()
        if key == ESC:
            return None
        if key in ENTER and matches:
            return matches[selected]
        if key in BACKSPACE:
            query = query[:-1]
        elif isinstance(key, str) and key.isprintable():
            query, selected = query + key, 0
        else:
            selected = _move(key, selected, len(matches))


def _template(screen):
    """Ask until a readable template is given: (path, styles) or None."""
    prompt = "Path of the template (.dotx / .docx):"
    while True:
        answer = _ask(screen, prompt)
        if not answer:
            return None
        path = Path(answer.strip("'\"")).expanduser().resolve()
        try:
            return str(path), styles.load(path)
        except styles.TemplateError:
            prompt = "Cannot read that file. Template path:"


def _run(screen, config, path):
    try:
        curses.curs_set(0)
    except curses.error:
        pass
    screen.keypad(True)

    available = []
    if config.template:
        try:
            available = styles.load(config.template)
        except styles.TemplateError:
            pass
    if not available:
        loaded = _template(screen)
        if not loaded:
            return
        config.template, available = loaded

    selected, dirty, message = 0, False, ""
    while True:
        rows = []
        for element in ELEMENTS:
            saved = config.styles.get(element.key)
            if not saved:
                value = "-"
            elif styles.resolve(saved, available, element.kind):
                value = f"{saved['name']} [{saved['id']}]"
            else:
                value = f"MISSING: {saved['name']}"
            rows.append(f"{element.label:<20} {value}")
        _menu(screen,
              [f"Template: {Path(config.template).name}",
               f"Direction: {config.direction}" + ("  *unsaved" if dirty else "")],
              rows, selected,
              [message or "Enter: style  d: default",
               "t: template  r: rtl/ltr  s: save  q: quit"])

        key = screen.get_wch()
        element, message = ELEMENTS[selected], ""
        if key in ENTER:
            style = _pick(screen, element, available)
            if style:
                config.styles[element.key] = {"id": style.id, "name": style.name}
                dirty = True
        elif key == "d":
            dirty = bool(config.styles.pop(element.key, None)) or dirty
        elif key == "t":
            loaded = _template(screen)
            if loaded:
                config.template, available = loaded
                dirty = True
        elif key == "r":
            index = store.DIRECTIONS.index(config.direction)
            config.direction = store.DIRECTIONS[(index + 1) % 3]
            dirty = True
        elif key == "s":
            store.save(config, path)
            dirty, message = False, "Saved."
        elif key == "q":
            if not dirty:
                return
            _menu(screen, ["Unsaved changes."], ["y: save and quit",
                  "n: quit without saving", "other: go back"], -1, [])
            answer = screen.get_wch()
            if answer == "y":
                store.save(config, path)
            if answer in ("y", "n"):
                return
        else:
            selected = _move(key, selected, len(ELEMENTS))


def run(config, path):
    import os
    os.environ.setdefault("ESCDELAY", "25")
    curses.wrapper(_run, config, path)
