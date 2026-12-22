"""Scelta del video per il Confronto: filtri per atleta e alzata, elenco raggruppato con miniature."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

from PySide6.QtCore import QSettings, QSize, Qt, Signal
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QHBoxLayout, QLabel, QLineEdit, QTreeWidget, QTreeWidgetItem,
                               QVBoxLayout, QWidget)

from kinemetra.catalog.entry import load_text
from kinemetra.ui import thumbs
from kinemetra.ui.kit import Chip, FlowLayout

GROUPS = (("athlete", "Atleta"), ("lift", "Alzata"), ("date", "Data"))


@dataclass
class Choice:
    """Un video del catalogo da proporre."""

    path: str
    title: str
    analyzed: bool
    folder: Path | None = None
    athlete: str = ""
    lift: str = ""
    day: date | None = None
    load_kg: float | None = None
    reps: int = 0


def day_label(day: date | None) -> str:
    return day.strftime("%d/%m/%Y") if day else "Senza data"


def leaf_text(c: Choice, by: str) -> str:
    """Due righe: cio' che i titoli dei gruppi non dicono gia', poi rep o stato."""
    first = [c.lift] if by == "date" else [day_label(c.day)]
    if c.load_kg is not None:
        first.append(f"{load_text(c.load_kg)} kg")
    state = "da analizzare" if not c.analyzed else f"{c.reps} rep" if c.reps else "nessuna rep"
    return " · ".join(p for p in first if p) + "\n" + state


def group_choices(choices: list[Choice], by: str) -> list[tuple[str, list[tuple[str, list[Choice]]]]]:
    """[(gruppo, [(sottogruppo, video)])]: atleta>alzata, alzata>atleta o data>atleta; date recenti prima."""
    keys = {"athlete": (lambda c: c.athlete, lambda c: c.lift), "lift": (lambda c: c.lift, lambda c: c.athlete),
            "date": (lambda c: day_label(c.day), lambda c: c.athlete)}[by]
    recent = sorted(choices, key=lambda c: c.day or date.min, reverse=True)
    tree: dict[str, dict[str, list[Choice]]] = {}
    names: dict[str, str] = {}                      # «Squat» e «squat» sono lo stesso gruppo
    for c in recent:
        top, sub = (names.setdefault(f(c).casefold(), f(c)) for f in keys)
        tree.setdefault(top, {}).setdefault(sub, []).append(c)
    tops = list(tree) if by == "date" else sorted(tree, key=str.casefold)
    return [(t, [(s, tree[t][s]) for s in sorted(tree[t], key=str.casefold)]) for t in tops]


class _ChipFilter(QWidget):
    """Riga di scelte esclusive con il numero di video; "" = tutti."""

    changed = Signal()

    def __init__(self, label: str, every: str, parent=None) -> None:
        super().__init__(parent)
        self.every, self.value = every, ""
        self.chips: dict[str, Chip] = {}
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        name = QLabel(label)
        name.setObjectName("Muted")
        name.setFixedWidth(64)
        lay.addWidget(name, 0, Qt.AlignmentFlag.AlignTop)
        box = QWidget()
        self._flow = FlowLayout(gap=4)
        box.setLayout(self._flow)
        lay.addWidget(box, 1)

    def set_values(self, values: list[str]) -> None:
        for chip in self.chips.values():
            self._flow.removeWidget(chip)
            chip.hide()
            chip.deleteLater()
        counts: dict[str, int] = {}
        names: dict[str, str] = {}
        for v in values:
            key = names.setdefault(v.casefold(), v)
            counts[key] = counts.get(key, 0) + 1
        self.chips = {}
        for key, text in [("", self.every)] + [(k, f"{k}  {counts[k]}") for k in sorted(counts, key=str.casefold)]:
            chip = self.chips[key] = Chip(text)
            chip.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            chip.clicked.connect(lambda _c=False, k=key: self.pick(k))
            self._flow.addWidget(chip)
        self.pick(names.get(self.value.casefold(), ""))

    def pick(self, key: str) -> None:
        self.value = key if key in self.chips else ""
        for k, chip in self.chips.items():
            chip.setChecked(k == self.value)
        self.changed.emit()


class VideoPicker(QWidget):
    chosen = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.choices: list[Choice] = []
        self._leaves: dict[str, QTreeWidgetItem] = {}
        self._images: dict[str, QIcon] = {}
        self._touched = False                       # l'utente ha scelto un'alzata a mano
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Cerca atleta, alzata, data, carico…")
        self.search.setClearButtonEnabled(True)
        lay.addWidget(self.search)
        self.athletes = _ChipFilter("Atleta", "Tutti")
        self.lifts = _ChipFilter("Alzata", "Tutte")
        lay.addWidget(self.athletes)
        lay.addWidget(self.lifts)
        row = QHBoxLayout()
        row.setSpacing(4)
        name = QLabel("Raggruppa")
        name.setObjectName("Muted")
        name.setFixedWidth(64)
        row.addWidget(name)
        saved = str(QSettings("Kinemetra", "Kinemetra").value("duel/group", "athlete"))
        self.group = saved if saved in dict(GROUPS) else "athlete"
        self.group_chips: dict[str, Chip] = {}
        for key, text in GROUPS:
            chip = self.group_chips[key] = Chip(text, checked=key == self.group)
            chip.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            chip.clicked.connect(lambda _c=False, k=key: self.set_group(k))
            row.addWidget(chip)
        row.addStretch(1)
        lay.addLayout(row)
        self.tree = QTreeWidget()
        self.tree.setObjectName("DuelTree")
        self.tree.setHeaderHidden(True)
        self.tree.setIconSize(QSize(96, 54))
        self.tree.setIndentation(14)
        self.tree.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.tree.setExpandsOnDoubleClick(False)
        self.tree.itemClicked.connect(self._clicked)
        self.tree.itemActivated.connect(self._activated)
        lay.addWidget(self.tree, 1)
        self.search.textChanged.connect(lambda _t: self._fill())
        self.athletes.changed.connect(self._fill)
        self.lifts.changed.connect(self._fill)
        self.lifts.changed.connect(self._remember_lift)
        thumbs.shared().ready.connect(self._thumb)

    def set_choices(self, choices: list[Choice]) -> None:
        self.choices = choices
        touched = self._touched
        self.athletes.set_values([c.athlete for c in choices])
        self.lifts.set_values([c.lift for c in choices])
        self._touched = touched
        for c in choices:
            if c.folder is not None and c.path not in self._images:
                thumbs.shared().request(c.path, Path(c.path), c.folder / thumbs.NAME)

    def set_group(self, key: str) -> None:
        self.group = key
        for k, chip in self.group_chips.items():
            chip.setChecked(k == key)
        QSettings("Kinemetra", "Kinemetra").setValue("duel/group", key)
        self._fill()

    def suggest_lift(self, lift: str) -> None:
        """Parte dalla stessa alzata dell'altro lato, se l'utente non ha gia' scelto."""
        if not self._touched:
            match = next((k for k in self.lifts.chips if k.casefold() == lift.casefold()), "")
            self.lifts.pick(match)
            self._touched = False

    def _remember_lift(self) -> None:
        self._touched = self.lifts.value != ""

    def shown(self) -> list[Choice]:
        athlete, lift = self.athletes.value.casefold(), self.lifts.value.casefold()
        words = self.search.text().casefold().split()
        out = []
        for c in self.choices:
            hay = f"{c.title} {c.athlete} {c.lift} {day_label(c.day)} {load_text(c.load_kg)}kg".casefold()
            if (not athlete or c.athlete.casefold() == athlete) and (not lift or c.lift.casefold() == lift) \
                    and all(w in hay for w in words):
                out.append(c)
        return out

    def _fill(self) -> None:
        self.tree.clear()
        self._leaves = {}
        for top, subs in group_choices(self.shown(), self.group):
            head = self._header(self.tree, f"{top}  ·  {sum(len(v) for _, v in subs)}")
            font = head.font(0)
            font.setBold(True)
            head.setFont(0, font)
            for sub, videos in subs:
                node = self._header(head, sub)
                for c in videos:
                    item = QTreeWidgetItem(node, [leaf_text(c, self.group)])
                    item.setData(0, Qt.ItemDataRole.UserRole, c.path)
                    item.setSizeHint(0, QSize(0, 60))
                    item.setToolTip(0, c.title)
                    if c.path in self._images:
                        item.setIcon(0, self._images[c.path])
                    if not c.analyzed:
                        item.setFlags(Qt.ItemFlag.NoItemFlags)
                    self._leaves[c.path] = item
        if not self._leaves:
            text = "Nessun video con questi filtri." if self.choices else "Nessun video nel catalogo."
            QTreeWidgetItem(self.tree, [text]).setFlags(Qt.ItemFlag.NoItemFlags)
        self.tree.expandAll()

    @staticmethod
    def _header(parent, text: str) -> QTreeWidgetItem:
        item = QTreeWidgetItem(parent, [text])
        item.setFlags(Qt.ItemFlag.ItemIsEnabled)
        return item

    def _thumb(self, key: str, image) -> None:
        if image.isNull():
            return
        self._images[key] = QIcon(QPixmap.fromImage(image))
        if key in self._leaves:
            self._leaves[key].setIcon(0, self._images[key])

    def _clicked(self, item: QTreeWidgetItem) -> None:
        if item.childCount():
            item.setExpanded(not item.isExpanded())
        else:
            self._activated(item)

    def _activated(self, item: QTreeWidgetItem) -> None:
        path = item.data(0, Qt.ItemDataRole.UserRole)
        if path and item.flags() & Qt.ItemFlag.ItemIsEnabled:
            self.chosen.emit(path)
