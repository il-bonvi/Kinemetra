"""L'unico stylesheet dell'app, generato dai token. Nessun colore scritto a mano altrove."""

from __future__ import annotations

from string import Template

from kinemetra.ui.theme.tokens import Tokens, mix

_QSS = Template("""
* { font-family: $font; font-size: ${fs_m}px; }
QToolTip { background: $superficie; color: $testo; border: 1px solid $linea_forte; padding: 4px 6px; }
QMainWindow, QDialog { background: $bg; }

QMenuBar { background: $bg; border-bottom: 1px solid $linea; }
QMenuBar::item { background: transparent; padding: 4px 10px; }
QMenuBar::item:selected { background: $hover; }
QMenu { background: $superficie; border: 1px solid $linea_forte; padding: 4px 0; }
QMenu::item { padding: 5px 24px 5px 24px; }
QMenu::item:selected { background: $hover; color: $testo; }
QMenu::item:disabled { color: $testo_3; }
QMenu::separator { height: 1px; background: $linea; margin: 4px 0; }

QPushButton { background: $superficie; color: $testo; border: 1px solid $linea_forte;
              border-radius: ${r_m}px; padding: 4px 10px; min-height: 18px; }
QPushButton:hover { background: $hover; }
QPushButton:pressed { background: $press; }
QPushButton:checked { background: $sel; border-color: $accento; }
QPushButton:focus { border-color: $accento; }
QPushButton:disabled { color: $testo_3; border-color: $linea; background: $superficie; }
QPushButton[variant="primary"] { background: $accento; color: $su_accento; border-color: $accento; font-weight: 600; }
QPushButton[variant="primary"]:hover { background: $accento_hover; border-color: $accento_hover; }
QPushButton[variant="primary"]:pressed { background: $accento_press; }
QPushButton[variant="primary"]:disabled { background: $linea; color: $testo_3; border-color: $linea; }
QPushButton[variant="ghost"] { background: transparent; border-color: transparent; }
QPushButton[variant="ghost"]:hover { background: $hover; }
QPushButton[variant="icon"] { background: transparent; border-color: transparent; padding: 0;
                              min-width: 28px; max-width: 28px; min-height: 28px; max-height: 28px; }
QPushButton[variant="icon"]:hover { background: $hover; }

QToolButton { background: transparent; border: 1px solid transparent; border-radius: ${r_m}px; padding: 3px 6px; }
QToolButton:hover { background: $hover; }
QToolButton:pressed, QToolButton:checked { background: $sel; }
QToolButton#SectionHead { border: none; border-bottom: 1px solid $linea; border-radius: 0;
                          font-weight: 600; padding: 6px 2px; text-align: left; }
QToolButton#SectionHead:checked { background: transparent; }
QToolButton#SectionHead:hover { background: transparent; color: $accento; }

QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox, QDoubleSpinBox, QDateEdit, QComboBox {
    background: $incavo; color: $testo; border: 1px solid $linea_forte; border-radius: ${r_s}px;
    padding: 3px 6px; min-height: 18px; selection-background-color: $accento; selection-color: $su_accento; }
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus,
QDateEdit:focus, QComboBox:focus { border-color: $accento; }
QLineEdit:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled, QComboBox:disabled {
    color: $testo_3; border-color: $linea; }
QSpinBox::up-button, QDoubleSpinBox::up-button, QSpinBox::down-button, QDoubleSpinBox::down-button {
    subcontrol-origin: border; width: 16px; border: none; background: transparent; }
QSpinBox::up-button, QDoubleSpinBox::up-button { subcontrol-position: top right; }
QSpinBox::down-button, QDoubleSpinBox::down-button { subcontrol-position: bottom right; }
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow { image: $arrow_up; width: 8px; height: 8px; }
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow { image: $arrow_down; width: 8px; height: 8px; }
QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover,
QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover { background: $hover; }
QComboBox QAbstractItemView { background: $superficie; border: 1px solid $linea_forte; outline: 0;
                              selection-background-color: $sel; selection-color: $testo; }

QCheckBox::indicator { width: 14px; height: 14px; border: 1px solid $linea_forte;
                       border-radius: ${r_s}px; background: $incavo; }
QCheckBox::indicator:hover { border-color: $testo_3; }
QCheckBox::indicator:checked { background: $accento; border-color: $accento; image: $check; }
QCheckBox::indicator:disabled { border-color: $linea; }
QAbstractItemView { background: $incavo; alternate-background-color: $superficie; border: 1px solid $linea;
                    gridline-color: $linea; outline: 0; selection-background-color: $sel; selection-color: $testo; }
QHeaderView::section { background: $superficie; color: $testo_2; font-weight: 500; border: none;
                       border-right: 1px solid $linea; border-bottom: 1px solid $linea; padding: 4px 6px; }
QTableCornerButton::section { background: $superficie; border: none; }

QScrollBar:vertical { background: transparent; width: 10px; margin: 0; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 0; }
QScrollBar::handle:vertical { background: $linea_forte; border-radius: ${r_s}px; min-height: 24px; margin: 2px; }
QScrollBar::handle:horizontal { background: $linea_forte; border-radius: ${r_s}px; min-width: 24px; margin: 2px; }
QScrollBar::handle:hover { background: $testo_3; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; border: none; background: none; }
QScrollBar::add-page, QScrollBar::sub-page { background: none; }

QTabWidget::pane { border: 1px solid $linea; border-radius: 0; top: -1px; }
QTabBar::tab { background: transparent; color: $testo_2; padding: 6px 8px; border: none;
               border-bottom: 2px solid transparent; }
QTabBar::tab:hover:!selected { color: $testo; }
QTabBar::tab:selected { color: $testo; border-bottom-color: $accento; }

QGroupBox { border: 1px solid $linea; border-radius: ${r_m}px; margin-top: 14px; padding-top: 6px; }
QGroupBox::title { subcontrol-origin: margin; left: 8px; padding: 0 4px; color: $testo_2; }

QSlider::groove:horizontal { height: 2px; background: $linea_forte; }
QSlider::sub-page:horizontal { background: $accento; }
QSlider::handle:horizontal { background: $testo; width: 10px; height: 14px; margin: -6px 0; border-radius: ${r_s}px; }
QSlider::handle:horizontal:hover { background: $accento; }

QProgressBar { background: $incavo; border: 1px solid $linea; border-radius: ${r_s}px; text-align: center; }
QProgressBar::chunk { background: $accento; border-radius: ${r_s}px; }

QSplitter::handle { background: $bg; }
QSplitter::handle:hover { background: $linea_forte; }
QStatusBar { color: $testo_2; border-top: 1px solid $linea; }
QStatusBar::item { border: none; }

QFrame#Panel { background: $superficie; border: 1px solid $linea; border-radius: ${r_m}px; }
QLabel#PanelTitle { color: $testo; font-size: ${fs_l}px; font-weight: 600; }
QLabel#FieldLabel { color: $testo_2; font-size: ${fs_s}px; }
QLineEdit#FieldEdit { padding: 15px 8px 3px 8px; min-height: 22px; }

QPushButton[variant="chip"] { background: transparent; color: $testo_2; border: 1px solid $linea_forte;
                              border-radius: ${r_s}px; padding: 2px 8px; min-height: 16px; font-size: ${fs_s}px; }
QPushButton[variant="chip"]:hover { background: $hover; color: $testo; }
QPushButton[variant="chip"]:checked { background: $sel; color: $testo; border-color: $accento; }

QLabel#Hud { background: rgba(20,19,18,170); color: #ebe6dc; border-radius: ${r_s}px; padding: 4px 8px; }
QFrame#ContextBar { background: $superficie; border: 1px solid $linea_forte; border-radius: ${r_l}px; }
QLabel#Warn { color: $attenzione; }
QLabel[step="done"] { color: $ok; }
QLabel[step="review"] { color: $attenzione; }
QFrame#Palette { background: $superficie; border: 1px solid $linea_forte; border-radius: ${r_l}px; }
QFrame#Palette QListWidget { border: none; background: transparent; }
QFrame#ToolRail { background: $bg; border-right: 1px solid $linea; }
QFrame#ToolRail QPushButton { padding: 0; border-radius: ${r_m}px; min-width: 46px; max-width: 46px;
                              min-height: 46px; max-height: 46px; }
QFrame#ToolRail QPushButton:checked { background: $sel; border-color: $accento; }
QFrame#TopBar { background: $bg; border-bottom: 1px solid $linea; }
QFrame#Band { background: $bg; border-top: 1px solid $linea; }
QFrame#SidePanel { background: $bg; border-left: 1px solid $linea; }
QFrame#ImportBar { background: $superficie; border-top: 1px solid $linea_forte; }
QFrame#Banner { background: $superficie; border: 1px solid $linea; border-radius: ${r_m}px; }
QPushButton#CompareHero { min-height: 52px; font-size: 16px; font-weight: 600; border: 1px solid $accento;
    background: $sel; text-align: left; padding-left: 18px; }
QPushButton#CompareHero:hover { background: $hover; }
QLabel#Muted { color: $testo_2; font-size: ${fs_s}px; }
QLabel#Tag { color: $accento; font-size: ${fs_s}px; font-weight: 600; padding: 0 2px; }
QLabel#GroupHead { color: $testo; font-size: ${fs_l}px; font-weight: 600; }
QLabel#EmptyTitle { color: $testo; font-size: ${fs_xl}px; font-weight: 500; }
QLabel#RowThumb { background: $incavo; border: 1px solid $linea; }
QLabel#RowError { color: $ritardo; font-size: ${fs_s}px; }
QListWidget#AthleteList { background: $superficie; border: 1px solid $linea; border-radius: ${r_m}px; padding: 4px; }
QListWidget#AthleteList::item { padding: 6px 8px; border-radius: ${r_s}px; }
QListWidget#AthleteList::item:hover { background: $hover; }
QListWidget#AthleteList::item:selected { background: $sel; color: $testo; }
QTreeWidget#DuelTree { background: $superficie; border: 1px solid $linea; border-radius: ${r_m}px; padding: 4px; }
QTreeWidget#DuelTree::item { padding: 3px 6px; }
QTreeWidget#DuelTree::item:hover { background: $hover; }
QTreeWidget#DuelTree::item:selected { background: $sel; color: $testo; }
QCompleter QAbstractItemView, QListView { selection-background-color: $sel; }
""")


def derived(t: Tokens) -> dict[str, str]:
    """Colori calcolati dai token: hover, premuto, selezione, accento attivo."""
    return {"hover": mix(t.superficie, t.testo, 0.07), "press": mix(t.superficie, t.testo, 0.12),
            "sel": mix(t.incavo, t.accento, 0.38), "accento_hover": mix(t.accento, t.testo, 0.12),
            "accento_press": mix(t.accento, t.bg, 0.2)}


def build(t: Tokens, icons: dict[str, str] | None = None) -> str:
    """`icons`: percorsi delle frecce (`arrow_up`, `arrow_down`); senza, le frecce degli spinbox non si disegnano."""
    icons = {"arrow_up": "none", "arrow_down": "none", "check": "none", **{k: f"url({v})" for k, v in (icons or {}).items()}}
    values = {k: v for k, v in vars(t).items() if k != "font_ui"} | icons
    values["font"] = ", ".join(f'"{f}"' if " " in f else f for f in t.font_ui)
    return _QSS.substitute(**values, **derived(t))
