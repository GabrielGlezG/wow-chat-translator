"""Overlay flotante en PySide6 con Pestañas, Scroll vertical y Minimizar/Maximizar dentro del juego."""

from __future__ import annotations

from collections import deque
from datetime import datetime
import html
from pathlib import Path
from typing import Any

from PySide6.QtCore import QCoreApplication, QEvent, QObject, QPoint, QRect, Qt, QTimer, Signal, Slot
from PySide6.QtGui import QColor, QFont, QGuiApplication, QMouseEvent, QPainter, QPen
import sys
import threading
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizeGrip,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)
import pyperclip

from src.config import DEFAULT_CONFIG_PATH, load_config, save_config
from src.watcher import ChatMessage
from src.window_tracker import refocus_wow_async
from src.autostart import is_windows_autostart_enabled, set_windows_autostart
from src.addon_installer import is_addon_installed, install_addon_to_wow

CHANNEL_COLORS: dict[str, str] = {
    "grupo": "#A8C8FF",
    "party": "#A8C8FF",
    "líder del grupo": "#76B4FF",
    "party leader": "#76B4FF",
    "banda": "#FF7F00",
    "raid": "#FF7F00",
    "líder de banda": "#FF4800",
    "raid leader": "#FF4800",
    "alerta de banda": "#FF3300",
    "raid warning": "#FF3300",
    "hermandad": "#40FF40",
    "guild": "#40FF40",
    "oficial": "#40C040",
    "officer": "#40C040",
    "campo de batalla": "#FF7F00",
    "battleground": "#FF7F00",
    "susurro": "#FF80FF",
    "whisper": "#FF80FF",
    "decir": "#FFFFFF",
    "say": "#FFFFFF",
    "gritar": "#FF4040",
    "yell": "#FF4040",
    "tú -> en": "#00E5FF",
    "tú -> es": "#00E5FF",
    "you -> es": "#00E5FF",
    "you -> en": "#00E5FF",
    "tú ⇄": "#00E5FF",
}

CHANNEL_FILTER_GROUPS: dict[str, tuple[str, ...]] = {
    "Grupo": ("grupo", "party", "líder del grupo", "party leader"),
    "Susurro": ("susurro", "whisper"),
    "Hermandad": ("hermandad", "guild", "oficial", "officer"),
    "Banda": (
        "banda",
        "raid",
        "líder de banda",
        "raid leader",
        "alerta de banda",
        "raid warning",
        "campo de batalla",
        "battleground",
    ),
    "Decir": ("decir", "say", "gritar", "yell"),
}

CHANNEL_DISPLAY_NAMES: dict[str, dict[str, str]] = {
    "es": {
        "Grupo": "Grupo",
        "Susurro": "Susurro",
        "Hermandad": "Hermandad",
        "Banda": "Banda",
        "Decir": "Decir",
    },
    "en": {
        "Grupo": "Party",
        "Susurro": "Whisper",
        "Hermandad": "Guild",
        "Banda": "Raid",
        "Decir": "Say",
    },
}

QUICK_REPLIES_ES: list[tuple[str, str]] = [
    ("OOM (Sin mana)", "wait a sec, oom"),
    ("RDY (Listo)", "rdy"),
    ("TY GG (Gracias)", "ty for group, gg!"),
    ("LAG (Lagazo)", "sorry, huge lag spike mb"),
    ("NEED (Codicia)", "anyone need this or greed?"),
    ("BRB (Ya vuelvo)", "brb 1 min"),
]

QUICK_REPLIES_EN: list[tuple[str, str]] = [
    ("OOM (No mana)", "esperen sin mana oom"),
    ("RDY (Ready)", "listo rdy"),
    ("TY GG (Thanks)", "gracias por el grupo, gg!"),
    ("LAG (Lag spike)", "lagazo tremendo, mala mia"),
    ("NEED (Greed)", "alguien necesita esto o codicia?"),
    ("BRB (1 min)", "ya vuelvo 1 min brb"),
]

QUICK_REPLIES = QUICK_REPLIES_ES

OPACITY_STEPS = (0, 35, 75, 130, 200)

CHIP_BTN_STYLE = (
    "QPushButton {"
    "  background-color: rgba(26, 38, 56, 220);"
    "  color: #76B4FF;"
    "  border: 1px solid #3F608F;"
    "  border-radius: 4px;"
    "  padding: 2px 5px;"
    "  font-size: 8pt;"
    "  font-weight: bold;"
    "}"
    "QPushButton:hover {"
    "  background-color: rgba(50, 75, 110, 245);"
    "  border-color: #00E5FF;"
    "  color: #FFFFFF;"
    "}"
)

WOW_TAB_BTN_STYLE = (
    "QPushButton {"
    "  background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba(28, 22, 14, 220), stop:1 rgba(12, 9, 6, 240));"
    "  color: #C79C6E;"
    "  border: 1px solid #4A3A22;"
    "  border-bottom: none;"
    "  border-top-left-radius: 4px;"
    "  border-top-right-radius: 4px;"
    "  padding: 2px 10px;"
    "  font-family: 'Friz Quadrata TT', 'Trebuchet MS', 'Segoe UI', Arial, sans-serif;"
    "  font-size: 8.5pt;"
    "  font-weight: bold;"
    "}"
    "QPushButton:hover {"
    "  color: #FFD100;"
    "  border-color: #8C6F34;"
    "  background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba(44, 34, 18, 240), stop:1 rgba(20, 15, 8, 250));"
    "}"
    "QPushButton:checked {"
    "  color: #FFFFFF;"
    "  border: 1px solid #C79C6E;"
    "  border-bottom: 2px solid transparent;"
    "  background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba(50, 38, 18, 250), stop:1 rgba(22, 16, 8, 255));"
    "}"
)

WOW_TAB_BTN_WHISPER_STYLE = (
    "QPushButton {"
    "  background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba(48, 14, 48, 240), stop:1 rgba(24, 8, 24, 250));"
    "  color: #FF80FF;"
    "  border: 1px solid #FF80FF;"
    "  border-bottom: none;"
    "  border-top-left-radius: 4px;"
    "  border-top-right-radius: 4px;"
    "  padding: 2px 10px;"
    "  font-family: 'Friz Quadrata TT', 'Trebuchet MS', 'Segoe UI', Arial, sans-serif;"
    "  font-size: 8.5pt;"
    "  font-weight: bold;"
    "}"
)

WOW_TAB_ACTION_STYLE = (
    "QPushButton {"
    "  background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #2A241C, stop:0.5 #1C1813, stop:1 #12100D);"
    "  color: #C79C6E;"
    "  border: 1px solid #4A3A22;"
    "  border-radius: 3px;"
    "  padding: 1px 6px;"
    "  font-family: 'Friz Quadrata TT', 'Trebuchet MS', 'Segoe UI', Arial, sans-serif;"
    "  font-size: 8pt;"
    "  font-weight: bold;"
    "}"
    "QPushButton:hover {"
    "  color: #FFFFFF;"
    "  border-color: #C79C6E;"
    "  background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #3D3428, stop:0.5 #28221B, stop:1 #1C1813);"
    "}"
    "QPushButton:checked {"
    "  background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #4E3E22, stop:1 #221A0E);"
    "  color: #FFD100;"
    "  border-color: #FFD100;"
    "}"
)

TOP_BTN_STYLE = (
    "QPushButton {"
    "  background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #2A241C, stop:0.5 #1C1813, stop:1 #12100D);"
    "  color: #D1C399;"
    "  border: 1px solid #5A472A;"
    "  border-radius: 3px;"
    "  padding: 2px 8px;"
    "  font-family: 'Friz Quadrata TT', 'Trebuchet MS', 'Segoe UI', Arial, sans-serif;"
    "  font-size: 8.5pt;"
    "  font-weight: bold;"
    "}"
    "QPushButton:hover {"
    "  background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #3D3428, stop:0.5 #28221B, stop:1 #1C1813);"
    "  border-color: #C79C6E;"
    "  color: #FFFFFF;"
    "}"
    "QPushButton:checked {"
    "  background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #4E3E22, stop:1 #221A0E);"
    "  color: #FFD100;"
    "  border-color: #FFD100;"
    "}"
)

TAB_BTN_STYLE = (
    "QPushButton {"
    "  background-color: rgba(20, 24, 34, 200);"
    "  color: #B0BAC9;"
    "  border: 1px solid #394457;"
    "  border-bottom: 2px solid transparent;"
    "  border-radius: 4px;"
    "  padding: 3px 8px;"
    "  font-size: 8.5pt;"
    "  font-weight: bold;"
    "}"
    "QPushButton:hover {"
    "  color: #FFFFFF;"
    "  background-color: rgba(38, 46, 64, 230);"
    "}"
    "QPushButton:checked {"
    "  background-color: rgba(45, 38, 15, 235);"
    "  color: #FFD100;"
    "  border: 1px solid #C9A000;"
    "  border-bottom: 2px solid #FFD100;"
    "}"
)

SCROLL_AREA_STYLE = (
    "QScrollArea { background: transparent; border: none; }"
    "QScrollBar:vertical {"
    "  background: rgba(18, 22, 30, 140);"
    "  width: 8px;"
    "  margin: 0px;"
    "  border-radius: 4px;"
    "}"
    "QScrollBar::handle:vertical {"
    "  background: rgba(255, 209, 0, 160);"
    "  min-height: 22px;"
    "  border-radius: 4px;"
    "}"
    "QScrollBar::handle:vertical:hover {"
    "  background: rgba(255, 209, 0, 230);"
    "}"
    "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {"
    "  height: 0px;"
    "}"
)


def get_channel_color(channel: str) -> str:
    """Devuelve el color hexadecimal estilo WoW para un canal dado."""
    lower = channel.strip().lower()
    for key, color in CHANNEL_COLORS.items():
        if lower == key or lower.startswith(key):
            return color
    return "#FFD100"


def map_channel_to_filter_group(channel: str) -> str | None:
    """Mapea el nombre de un canal a su grupo de filtro principal (Grupo, Susurro, etc.)."""
    lower = channel.strip().lower()
    if any(k in lower for k in ("tú -> en", "tú -> es", "you -> es", "you -> en", "tú ⇄")):
        return None
    for group_name, prefixes in CHANNEL_FILTER_GROUPS.items():
        for prefix in prefixes:
            if lower == prefix or lower.startswith(prefix):
                return group_name
    return None


class ChatOverlay(QWidget):
    """
    Overlay interactivo para World of Warcraft con:
    - Barra superior con botones directos (Leer, ES->EN, Limpiar, Pausar y Minimizar/Maximizar [X]).
    - 3 Pestañas: `Chat` (con Scroll vertical), `Traducir` y `Ajustes`.
    - Modo Minimizado en forma de barra compacta flotante dentro del juego con contador de mensajes nuevos.
    """

    clear_requested = Signal()
    scan_requested = Signal()
    translate_box_requested = Signal()
    pause_toggled = Signal()
    manual_es_en_requested = Signal(str)
    alt_t_toggled = Signal(bool)
    test_message_requested = Signal()
    player_name_changed = Signal(str)
    wow_path_changed = Signal(str)
    translation_mode_changed = Signal(str)
    ui_language_changed = Signal(str)

    def __init__(
        self,
        config: dict[str, Any] | None = None,
        config_path: Path | str = DEFAULT_CONFIG_PATH,
    ) -> None:
        super().__init__()
        self.config_path = Path(config_path)
        self.config = config or load_config(self.config_path)
        overlay_cfg = self.config.get("overlay", {})

        self.translation_mode: str = str(
            self.config.get(
                "translation_mode", overlay_cfg.get("translation_mode", "es_to_en")
            )
        )
        self.ui_language: str = str(
            self.config.get(
                "ui_language", overlay_cfg.get("ui_language", "es")
            )
        ).lower()
        if self.ui_language not in ("es", "en"):
            self.ui_language = "es"

        self.max_messages: int = max(int(overlay_cfg.get("max_messages", 60)), 60)
        self.font_family: str = str(overlay_cfg.get("font_family", "Segoe UI"))
        self.font_size: int = int(overlay_cfg.get("font_size", 11))
        self.bg_opacity: int = int(overlay_cfg.get("background_opacity", 150))
        self.show_original_en: bool = bool(
            overlay_cfg.get("show_original_en", False)
        )
        self.auto_fade_enabled: bool = bool(overlay_cfg.get("auto_fade", True))
        self.auto_fade_seconds: int = int(
            overlay_cfg.get("auto_fade_seconds", 35)
        )
        self.alt_t_enabled: bool = bool(
            overlay_cfg.get("enable_alt_t_hotkey", True)
        )
        self.auto_hide_on_minimize: bool = bool(
            overlay_cfg.get("auto_hide_on_minimize", True)
        )
        self.only_visible_with_wow: bool = bool(
            overlay_cfg.get("only_visible_with_wow", True)
        )
        self.autostart_enabled: bool = is_windows_autostart_enabled()

        default_filters = {k: True for k in CHANNEL_FILTER_GROUPS}
        saved_filters = overlay_cfg.get("enabled_channel_filters", {})
        if isinstance(saved_filters, dict):
            for k in default_filters:
                if k in saved_filters:
                    default_filters[k] = bool(saved_filters[k])
        self.channel_filters: dict[str, bool] = default_filters

        self._messages: deque[ChatMessage] = deque(maxlen=self.max_messages)
        self._move_mode: bool = False
        self._is_minimized_in_game: bool = bool(overlay_cfg.get("start_folded", False))
        self._unread_while_minimized: int = 0
        self._expanded_rect: QRect | None = None
        self._is_faded: bool = False
        self._drag_offset: QPoint | None = None
        self._is_dragging_right: bool = False
        self._is_dragging_left: bool = False
        self._whisper_glow: bool = False

        # Coordenadas desacopladas: posición de la pestaña camuflada vs posición del chat desplegado
        self._tab_x: int = int(overlay_cfg.get("tab_x", overlay_cfg.get("x", 265)))
        self._tab_y: int = int(overlay_cfg.get("tab_y", overlay_cfg.get("y", 835)))
        self._chat_x: int = int(overlay_cfg.get("chat_x", 36))
        self._chat_y: int = int(overlay_cfg.get("chat_y", 835))
        self._chat_w: int = max(int(overlay_cfg.get("chat_w", overlay_cfg.get("width", 450))), 360)
        self._chat_h: int = max(int(overlay_cfg.get("chat_h", overlay_cfg.get("height", 215))), 180)
        self._filter_buttons: dict[str, QPushButton] = {}
        self._tab_buttons: list[QPushButton] = []
        self._text_input_active: bool = False

        self._init_ui(overlay_cfg)

    @property
    def move_mode(self) -> bool:
        """Compatibilidad con tests y alternancia de modo bloqueo."""
        return self._move_mode

    @property
    def is_minimized_in_game(self) -> bool:
        """Indica si el overlay está minimizado como barra compacta dentro del juego."""
        return self._is_minimized_in_game

    @property
    def messages(self) -> list[ChatMessage]:
        """Devuelve la lista actual de mensajes almacenados en el overlay."""
        return list(self._messages)

    def is_channel_group_enabled(self, channel: str) -> bool:
        """Verifica si el canal pertenece a un filtro activo."""
        group = map_channel_to_filter_group(channel)
        if group is None:
            return True
        return self.channel_filters.get(group, True)

    def _init_ui(self, overlay_cfg: dict[str, Any]) -> None:
        self.setWindowTitle("WoW Chat Translator Overlay")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)

        x = int(overlay_cfg.get("x", 36))
        y = int(overlay_cfg.get("y", 835))
        width = max(int(overlay_cfg.get("width", 450)), 360)
        height = max(int(overlay_cfg.get("height", 215)), 180)
        self.setGeometry(x, y, width, height)
        self._expanded_rect = QRect(x, y, width, height)
        self.setMinimumSize(60, 24)

        self.root_layout = QVBoxLayout(self)
        self.root_layout.setContentsMargins(4, 2, 4, 4)
        self.root_layout.setSpacing(2)

        # =====================================================================
        # 1. PESTAÑA DOCKABLE ESTILO WOW (Header unificado idéntico a WoW Chat Tab)
        # =====================================================================
        self.top_tab_bar = QHBoxLayout()
        self.top_tab_bar.setContentsMargins(0, 0, 0, 0)
        self.top_tab_bar.setSpacing(3)

        # Pestañas estilo Blizzard WoW Forever
        self.tab_btn_chat = QPushButton("Traducción")
        self.tab_btn_chat.setFixedHeight(24)
        self.tab_btn_chat.setToolTip("Pestaña de chat: Clic para desplegar / plegar")
        self.tab_btn_chat.setStyleSheet(WOW_TAB_BTN_STYLE)

        self.tab_btn_quick = QPushButton("Traducir")
        self.tab_btn_quick.setFixedHeight(24)
        self.tab_btn_quick.setToolTip("Traductor manual ES->EN y copiado")
        self.tab_btn_quick.setStyleSheet(WOW_TAB_BTN_STYLE)

        self.tab_btn_settings = QPushButton("Ajustes")
        self.tab_btn_settings.setFixedHeight(24)
        self.tab_btn_settings.setToolTip("Filtros de canal y acoplamiento")
        self.tab_btn_settings.setStyleSheet(WOW_TAB_BTN_STYLE)

        self._tab_buttons = [
            self.tab_btn_chat,
            self.tab_btn_quick,
            self.tab_btn_settings,
        ]
        for idx, tbtn in enumerate(self._tab_buttons):
            tbtn.setCheckable(True)
            tbtn.setChecked(idx == 0)
            tbtn.clicked.connect(lambda _=False, i=idx: self._on_tab_clicked(i))
            self.top_tab_bar.addWidget(tbtn)

        self.top_tab_bar.addStretch(1)

        # Selector rápido de modo/dirección de traducción en la barra superior
        self.btn_mode_toggle = QPushButton(self._get_mode_short_label())
        self.btn_mode_toggle.setFixedHeight(22)
        self.btn_mode_toggle.setStyleSheet(WOW_TAB_ACTION_STYLE)
        self.btn_mode_toggle.setToolTip(self._get_mode_tooltip())
        self.btn_mode_toggle.clicked.connect(self._cycle_translation_mode)
        self.top_tab_bar.addWidget(self.btn_mode_toggle)

        # Acciones discretas estilo WoW sin emojis
        self.btn_scan = QPushButton("Leer")
        self.btn_scan.setFixedHeight(22)
        self.btn_scan.setToolTip("Leer chat visible")
        self.btn_scan.setStyleSheet(WOW_TAB_ACTION_STYLE)
        self.btn_scan.clicked.connect(self.scan_requested.emit)
        self.top_tab_bar.addWidget(self.btn_scan)

        self.btn_clear = QPushButton("Limpiar")
        self.btn_clear.setFixedHeight(22)
        self.btn_clear.setToolTip("Limpiar historial de mensajes")
        self.btn_clear.setStyleSheet(WOW_TAB_ACTION_STYLE)
        self.btn_clear.clicked.connect(self.clear_messages)
        self.top_tab_bar.addWidget(self.btn_clear)

        self.btn_minimize = QPushButton("[X]")
        self.btn_minimize.setFixedHeight(22)
        self.btn_minimize.setToolTip("Plegar a pestaña")
        self.btn_minimize.setStyleSheet(WOW_TAB_ACTION_STYLE)
        self.btn_minimize.clicked.connect(self.toggle_minimize_in_game)
        self.top_tab_bar.addWidget(self.btn_minimize)

        self.root_layout.addLayout(self.top_tab_bar)

        # Referencia de compatibilidad
        self.title_label = self.tab_btn_chat

        # =====================================================================
        # 2. CONTENEDOR DE CHAT Y PÁGINAS (Se pliega/despliega bajo la pestaña)
        # =====================================================================
        self.body_container = QWidget(self)
        body_layout = QVBoxLayout(self.body_container)
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(4)

        # Páginas de las Pestañas
        self.pages = QStackedWidget(self.body_container)
        self.pages.addWidget(self._build_chat_tab())
        self.pages.addWidget(self._build_quick_tab())
        self.pages.addWidget(self._build_settings_tab())
        body_layout.addWidget(self.pages, stretch=1)

        # Barra inferior de estado + grip para redimensionar
        bottom_bar = QHBoxLayout()
        bottom_bar.setContentsMargins(0, 0, 0, 0)
        self.status_label = QLabel("")
        self.status_label.setStyleSheet(
            "color: #CCCCCC; font-size: 8.5pt; background: transparent;"
        )
        bottom_bar.addWidget(self.status_label, stretch=1)

        self.size_grip = QSizeGrip(self.body_container)
        self.size_grip.setFixedSize(14, 14)
        bottom_bar.addWidget(
            self.size_grip,
            0,
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignBottom,
        )
        body_layout.addLayout(bottom_bar)

        self.root_layout.addWidget(self.body_container, stretch=1)

        self._status_timer = QTimer(self)
        self._status_timer.setSingleShot(True)
        self._status_timer.timeout.connect(lambda: self.status_label.setText(""))

        self._fade_timer = QTimer(self)
        self._fade_timer.setSingleShot(True)
        self._fade_timer.timeout.connect(self._enter_faded_state)
        self._restart_fade_timer()

        self._apply_window_flags()
        self._render_messages()

        # Configuración anti-robo de foco: ningún botón roba foco de teclado a WoW
        for btn in self.findChildren(QPushButton):
            btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.scroll_area.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        self.quick_input.installEventFilter(self)
        self.edit_player_name.installEventFilter(self)
        self._update_all_ui_texts()

    def _build_chat_tab(self) -> QWidget:
        """Pestaña 1: Historial de chat traducido con Scroll vertical y botones de desplazamiento."""
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(3)

        self.scroll_area = QScrollArea(page)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll_area.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.scroll_area.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        self.scroll_area.setStyleSheet(SCROLL_AREA_STYLE)

        self.chat_label = QLabel()
        self.chat_label.setWordWrap(True)
        self.chat_label.setAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop
        )
        self.chat_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self._apply_chat_font()
        self.chat_label.setStyleSheet(
            "color: #FFFFFF; background: transparent; padding: 2px;"
        )
        shadow_fx = QGraphicsDropShadowEffect(self.chat_label)
        shadow_fx.setBlurRadius(2.5)
        shadow_fx.setColor(QColor(0, 0, 0, 245))
        shadow_fx.setOffset(1.2, 1.2)
        self.chat_label.setGraphicsEffect(shadow_fx)
        self.scroll_area.setWidget(self.chat_label)
        layout.addWidget(self.scroll_area, stretch=1)

        # Mini barra inferior del chat estilo Blizzard WoW Forever
        chat_tools = QHBoxLayout()
        chat_tools.setContentsMargins(2, 1, 2, 1)
        chat_tools.setSpacing(4)

        self.btn_scroll_up = QPushButton("▲")
        self.btn_scroll_up.setFixedWidth(24)
        self.btn_scroll_up.setFixedHeight(22)
        self.btn_scroll_up.setStyleSheet(TOP_BTN_STYLE)
        self.btn_scroll_up.setToolTip("Subir historial")
        self.btn_scroll_up.clicked.connect(lambda: self.scroll_chat_by(-90))
        chat_tools.addWidget(self.btn_scroll_up)

        self.btn_scroll_down = QPushButton("▼")
        self.btn_scroll_down.setFixedWidth(24)
        self.btn_scroll_down.setFixedHeight(22)
        self.btn_scroll_down.setStyleSheet(TOP_BTN_STYLE)
        self.btn_scroll_down.setToolTip("Bajar al final")
        self.btn_scroll_down.clicked.connect(self.scroll_to_bottom)
        chat_tools.addWidget(self.btn_scroll_down)

        chat_tools.addStretch(1)
        layout.addLayout(chat_tools)
        return page

    def _build_quick_tab(self) -> QWidget:
        """Pestaña 2: Traducir y Copiar al portapapeles para WoW."""
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(6)

        # Fila de selección rápida de dirección
        dir_row = QHBoxLayout()
        dir_row.setSpacing(4)
        self.lbl_dir = QLabel("Dirección:")
        self.lbl_dir.setStyleSheet("color: #BBBBBB; font-size: 8.5pt;")
        dir_row.addWidget(self.lbl_dir)

        self.btn_quick_mode_es_en = QPushButton("ES ➔ EN")
        self.btn_quick_mode_es_en.setStyleSheet(TOP_BTN_STYLE)
        self.btn_quick_mode_es_en.setCheckable(True)
        self.btn_quick_mode_es_en.setChecked(self.translation_mode == "es_to_en")
        self.btn_quick_mode_es_en.clicked.connect(lambda: self.set_translation_mode("es_to_en"))
        dir_row.addWidget(self.btn_quick_mode_es_en)

        self.btn_quick_mode_en_es = QPushButton("EN ➔ ES")
        self.btn_quick_mode_en_es.setStyleSheet(TOP_BTN_STYLE)
        self.btn_quick_mode_en_es.setCheckable(True)
        self.btn_quick_mode_en_es.setChecked(self.translation_mode == "en_to_es")
        self.btn_quick_mode_en_es.clicked.connect(lambda: self.set_translation_mode("en_to_es"))
        dir_row.addWidget(self.btn_quick_mode_en_es)

        self.btn_quick_mode_auto = QPushButton("Auto ⇄")
        self.btn_quick_mode_auto.setStyleSheet(TOP_BTN_STYLE)
        self.btn_quick_mode_auto.setCheckable(True)
        self.btn_quick_mode_auto.setChecked(self.translation_mode == "auto")
        self.btn_quick_mode_auto.clicked.connect(lambda: self.set_translation_mode("auto"))
        dir_row.addWidget(self.btn_quick_mode_auto)

        dir_row.addStretch(1)
        layout.addLayout(dir_row)

        self.lbl_quick_hint = QLabel(self._get_quick_hint_text())
        self.lbl_quick_hint.setStyleSheet("color: #C8B383; font-size: 8.5pt; font-weight: bold;")
        layout.addWidget(self.lbl_quick_hint)

        # Caja de entrada estilo EditBox de WoW
        input_row = QHBoxLayout()
        input_row.setSpacing(5)
        self.quick_input = QLineEdit()
        self.quick_input.setPlaceholderText(self._get_quick_placeholder())
        self.quick_input.setStyleSheet(
            "QLineEdit {"
            "  background-color: rgba(0, 0, 0, 200);"
            "  color: #FFFFFF;"
            "  border: 1px solid #5A472A;"
            "  border-radius: 3px;"
            "  padding: 4px 8px;"
            "  font-size: 9pt;"
            "  font-family: 'Friz Quadrata TT', 'Segoe UI', Arial, sans-serif;"
            "}"
            "QLineEdit:focus {"
            "  border: 1px solid #FFD100;"
            "}"
        )
        self.quick_input.returnPressed.connect(self._on_manual_es_en_submit)
        input_row.addWidget(self.quick_input, stretch=1)

        self.btn_send_quick = QPushButton(self._get_quick_button_text())
        self.btn_send_quick.setFixedHeight(26)
        self.btn_send_quick.setStyleSheet(WOW_TAB_BTN_STYLE)
        self.btn_send_quick.setToolTip("Traduce y lo copia al portapapeles para pegar en WoW con Ctrl+V")
        self.btn_send_quick.clicked.connect(self._on_manual_es_en_submit)
        input_row.addWidget(self.btn_send_quick)
        layout.addLayout(input_row)

        # Respuestas rápidas instantáneas
        self.lbl_qr = QLabel("Respuestas Rápidas (1 Clic y Ctrl+V en WoW):")
        self.lbl_qr.setStyleSheet("color: #BBBBBB; font-size: 8pt; font-weight: bold;")
        layout.addWidget(self.lbl_qr)

        self.quick_replies_widget = QWidget()
        self.quick_replies_layout = QHBoxLayout(self.quick_replies_widget)
        self.quick_replies_layout.setContentsMargins(0, 0, 0, 0)
        self.quick_replies_layout.setSpacing(4)
        self._refresh_quick_reply_buttons()
        layout.addWidget(self.quick_replies_widget)

        layout.addStretch(1)
        return page

    def _build_settings_tab(self) -> QWidget:
        """Pestaña 3: Filtros de canales y ajustes visuales."""
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 2, 0, 0)
        layout.setSpacing(5)

        # 1. Selector de Idioma de la Interfaz (UI Language)
        self.lbl_ui_lang = QLabel("Idioma de la Interfaz (UI Language):")
        self.lbl_ui_lang.setStyleSheet("color: #FFD100; font-size: 8.5pt; font-weight: bold;")
        layout.addWidget(self.lbl_ui_lang)

        ui_lang_row = QHBoxLayout()
        ui_lang_row.setSpacing(4)

        self.btn_ui_lang_es = QPushButton("🇪🇸 Español")
        self.btn_ui_lang_es.setCheckable(True)
        self.btn_ui_lang_es.setChecked(self.ui_language == "es")
        self.btn_ui_lang_es.setStyleSheet(TOP_BTN_STYLE)
        self.btn_ui_lang_es.clicked.connect(lambda: self.set_ui_language("es"))
        ui_lang_row.addWidget(self.btn_ui_lang_es)

        self.btn_ui_lang_en = QPushButton("🇬🇧 English")
        self.btn_ui_lang_en.setCheckable(True)
        self.btn_ui_lang_en.setChecked(self.ui_language == "en")
        self.btn_ui_lang_en.setStyleSheet(TOP_BTN_STYLE)
        self.btn_ui_lang_en.clicked.connect(lambda: self.set_ui_language("en"))
        ui_lang_row.addWidget(self.btn_ui_lang_en)

        ui_lang_row.addStretch(1)
        layout.addLayout(ui_lang_row)

        self.lbl_mode = QLabel("Modo de Idioma y Traducción:")
        self.lbl_mode.setStyleSheet("color: #FFD100; font-size: 8.5pt; font-weight: bold;")
        layout.addWidget(self.lbl_mode)

        mode_row = QHBoxLayout()
        mode_row.setSpacing(4)

        self.btn_settings_mode_es_en = QPushButton("ES ➔ EN (Español)")
        self.btn_settings_mode_es_en.setCheckable(True)
        self.btn_settings_mode_es_en.setChecked(self.translation_mode == "es_to_en")
        self.btn_settings_mode_es_en.setStyleSheet(TOP_BTN_STYLE)
        self.btn_settings_mode_es_en.setToolTip(
            "Jugador hispanohablante: traduce mensajes entrantes de inglés a español, y traduce saliente con Alt+T de español a inglés."
        )
        self.btn_settings_mode_es_en.clicked.connect(lambda: self.set_translation_mode("es_to_en"))
        mode_row.addWidget(self.btn_settings_mode_es_en)

        self.btn_settings_mode_en_es = QPushButton("EN ➔ ES (English)")
        self.btn_settings_mode_en_es.setCheckable(True)
        self.btn_settings_mode_en_es.setChecked(self.translation_mode == "en_to_es")
        self.btn_settings_mode_en_es.setStyleSheet(TOP_BTN_STYLE)
        self.btn_settings_mode_en_es.setToolTip(
            "English player: translates incoming Spanish chat to English, and translates outgoing chat with Alt+T from English to Spanish."
        )
        self.btn_settings_mode_en_es.clicked.connect(lambda: self.set_translation_mode("en_to_es"))
        mode_row.addWidget(self.btn_settings_mode_en_es)

        self.btn_settings_mode_auto = QPushButton("Auto ⇄ (Bidireccional)")
        self.btn_settings_mode_auto.setCheckable(True)
        self.btn_settings_mode_auto.setChecked(self.translation_mode == "auto")
        self.btn_settings_mode_auto.setStyleSheet(TOP_BTN_STYLE)
        self.btn_settings_mode_auto.setToolTip(
            "Detección inteligente automática en ambas direcciones."
        )
        self.btn_settings_mode_auto.clicked.connect(lambda: self.set_translation_mode("auto"))
        mode_row.addWidget(self.btn_settings_mode_auto)

        mode_row.addStretch(1)
        layout.addLayout(mode_row)

        self.lbl_channels = QLabel("Canales activos (solo traduce jugadores reales, ignora NPCs):")
        self.lbl_channels.setStyleSheet("color: #BBBBBB; font-size: 8.5pt; font-weight: bold;")
        layout.addWidget(self.lbl_channels)

        chan_row = QHBoxLayout()
        chan_row.setSpacing(4)
        for group_name in CHANNEL_FILTER_GROUPS:
            btn = QPushButton(group_name)
            btn.setCheckable(True)
            btn.setChecked(self.channel_filters.get(group_name, True))
            btn.setStyleSheet(TOP_BTN_STYLE)
            btn.clicked.connect(
                lambda checked, g=group_name: self._on_channel_filter_toggled(
                    g, checked
                )
            )
            self._filter_buttons[group_name] = btn
            chan_row.addWidget(btn)
        layout.addLayout(chan_row)

        self.lbl_appearance = QLabel("Apariencia y Comportamiento:")
        self.lbl_appearance.setStyleSheet("color: #BBBBBB; font-size: 8.5pt; font-weight: bold;")
        layout.addWidget(self.lbl_appearance)

        vis_row = QHBoxLayout()
        vis_row.setSpacing(4)

        self.btn_bilingual = QPushButton("Bilingüe (EN+ES)")
        self.btn_bilingual.setCheckable(True)
        self.btn_bilingual.setChecked(self.show_original_en)
        self.btn_bilingual.setStyleSheet(TOP_BTN_STYLE)
        self.btn_bilingual.clicked.connect(self.toggle_bilingual_mode)
        vis_row.addWidget(self.btn_bilingual)

        self.btn_font_m = QPushButton("A-")
        self.btn_font_m.setStyleSheet(TOP_BTN_STYLE)
        self.btn_font_m.clicked.connect(lambda: self.adjust_font_size(-1))
        vis_row.addWidget(self.btn_font_m)

        self.btn_font_p = QPushButton("A+")
        self.btn_font_p.setStyleSheet(TOP_BTN_STYLE)
        self.btn_font_p.clicked.connect(lambda: self.adjust_font_size(1))
        vis_row.addWidget(self.btn_font_p)

        self.btn_opacity = QPushButton("Fondo")
        self.btn_opacity.setStyleSheet(TOP_BTN_STYLE)
        self.btn_opacity.clicked.connect(self.cycle_background_opacity)
        vis_row.addWidget(self.btn_opacity)

        layout.addLayout(vis_row)

        opt_row2 = QHBoxLayout()
        opt_row2.setSpacing(4)

        self.btn_autofade = QPushButton("Auto-Atenuar (35s)")
        self.btn_autofade.setCheckable(True)
        self.btn_autofade.setChecked(self.auto_fade_enabled)
        self.btn_autofade.setStyleSheet(TOP_BTN_STYLE)
        self.btn_autofade.clicked.connect(self.toggle_auto_fade)
        opt_row2.addWidget(self.btn_autofade)

        self.btn_alt_t = QPushButton(
            f"Atajo Alt+T: {'ON' if self.alt_t_enabled else 'OFF'}"
        )
        self.btn_alt_t.setCheckable(True)
        self.btn_alt_t.setChecked(self.alt_t_enabled)
        self.btn_alt_t.setToolTip(
            "Activa o desactiva el atajo Alt+T por si prefieres usar solo los botones del Overlay"
        )
        self.btn_alt_t.setStyleSheet(TOP_BTN_STYLE)
        self.btn_alt_t.clicked.connect(self._on_toggle_alt_t)
        opt_row2.addWidget(self.btn_alt_t)

        opt_row2.addStretch(1)
        layout.addLayout(opt_row2)

        self.lbl_game = QLabel("Configuración de WoW (Cero Configuración):")
        self.lbl_game.setStyleSheet("color: #BBBBBB; font-size: 8.5pt; font-weight: bold;")
        layout.addWidget(self.lbl_game)

        # Fila de Personaje
        player_row = QHBoxLayout()
        player_row.setSpacing(4)
        self.lbl_p = QLabel("Personaje:")
        self.lbl_p.setStyleSheet("color: #FFD100; font-size: 8.5pt;")
        self.edit_player_name = QLineEdit()
        self.edit_player_name.setPlaceholderText("Nombre de tu personaje (ej. Aptinstall)")
        self.edit_player_name.setText(str(self.config.get("player_name", "")))
        self.edit_player_name.setStyleSheet(
            "background-color: rgba(18, 24, 38, 220); color: #FFFFFF; "
            "border: 1px solid #4F5D75; border-radius: 4px; padding: 2px 6px; font-size: 8.5pt;"
        )
        self.edit_player_name.returnPressed.connect(self._on_save_player_name)
        self.btn_save_p = QPushButton("Guardar")
        self.btn_save_p.setStyleSheet(TOP_BTN_STYLE)
        self.btn_save_p.clicked.connect(self._on_save_player_name)
        player_row.addWidget(self.lbl_p)
        player_row.addWidget(self.edit_player_name, stretch=1)
        player_row.addWidget(self.btn_save_p)
        layout.addLayout(player_row)

        # Fila de Carpeta de WoW
        folder_row = QHBoxLayout()
        folder_row.setSpacing(4)
        self.lbl_f = QLabel("Carpeta WoW:")
        self.lbl_f.setStyleSheet("color: #BBBBBB; font-size: 8.5pt;")
        self.lbl_path_display = QLabel()
        curr_p = Path(self.config.get("wow_chat_log_path", ""))
        try:
            folder_name = curr_p.parent.parent.name if curr_p.parent.parent.name else curr_p.parent.name
        except Exception:
            folder_name = "Detectada"
        self.lbl_path_display.setText(f"{folder_name or 'Detectada'} (Logs/WoWChatLog.txt)")
        self.lbl_path_display.setStyleSheet("color: #88B04B; font-size: 8pt;")
        self.lbl_path_display.setToolTip(str(curr_p))
        self.btn_browse = QPushButton("Cambiar...")
        self.btn_browse.setStyleSheet(TOP_BTN_STYLE)
        self.btn_browse.clicked.connect(self._on_browse_wow_folder)
        folder_row.addWidget(self.lbl_f)
        folder_row.addWidget(self.lbl_path_display, stretch=1)
        folder_row.addWidget(self.btn_browse)
        layout.addLayout(folder_row)

        # Fila de Addon ForeverChatLogger
        addon_row = QHBoxLayout()
        addon_row.setSpacing(4)
        self.lbl_a = QLabel("Addon WoW:")
        self.lbl_a.setStyleSheet("color: #BBBBBB; font-size: 8.5pt;")
        self.lbl_addon_status = QLabel()
        self._update_addon_status_label()
        self.btn_sync_addon = QPushButton("Sincronizar Addon")
        self.btn_sync_addon.setStyleSheet(TOP_BTN_STYLE)
        self.btn_sync_addon.setToolTip(
            "Copia o actualiza el addon ForeverChatLogger directamente en Interface/AddOns/"
        )
        self.btn_sync_addon.clicked.connect(self._on_sync_addon)
        addon_row.addWidget(self.lbl_a)
        addon_row.addWidget(self.lbl_addon_status, stretch=1)
        addon_row.addWidget(self.btn_sync_addon)
        layout.addLayout(addon_row)

        self.lbl_anchor = QLabel("Anclaje a WoW (Ocultación Inteligente):")
        self.lbl_anchor.setStyleSheet("color: #BBBBBB; font-size: 8.5pt; font-weight: bold;")
        layout.addWidget(self.lbl_anchor)

        anchor_row = QHBoxLayout()
        anchor_row.setSpacing(4)
        self.btn_auto_hide = QPushButton(
            f"Ocultar al minimizar: {'ON' if self.auto_hide_on_minimize else 'OFF'}"
        )
        self.btn_auto_hide.setCheckable(True)
        self.btn_auto_hide.setChecked(self.auto_hide_on_minimize)
        self.btn_auto_hide.setToolTip(
            "Oculta el overlay cuando WoW se minimiza a la barra de tareas y lo restaura al volver"
        )
        self.btn_auto_hide.setStyleSheet(TOP_BTN_STYLE)
        self.btn_auto_hide.clicked.connect(self._on_toggle_auto_hide)
        anchor_row.addWidget(self.btn_auto_hide)

        self.btn_only_wow = QPushButton(
            f"Solo con WoW activo: {'ON' if self.only_visible_with_wow else 'OFF'}"
        )
        self.btn_only_wow.setCheckable(True)
        self.btn_only_wow.setChecked(self.only_visible_with_wow)
        self.btn_only_wow.setToolTip(
            "Mantiene el overlay estrictamente dentro de WoW (se oculta al cambiar a Chrome/escritorio)"
        )
        self.btn_only_wow.setStyleSheet(TOP_BTN_STYLE)
        self.btn_only_wow.clicked.connect(self._on_toggle_only_wow)
        anchor_row.addWidget(self.btn_only_wow)

        self.btn_autostart = QPushButton(
            f"Iniciar con Windows: {'ON' if self.autostart_enabled else 'OFF'}"
        )
        self.btn_autostart.setCheckable(True)
        self.btn_autostart.setChecked(self.autostart_enabled)
        self.btn_autostart.setToolTip(
            "Inicia el traductor silenciosamente en segundo plano al encender la PC. Aparece automáticamente cuando abres WoW."
        )
        self.btn_autostart.setStyleSheet(TOP_BTN_STYLE)
        self.btn_autostart.clicked.connect(self._on_toggle_autostart)
        anchor_row.addWidget(self.btn_autostart)

        anchor_row.addStretch(1)
        layout.addLayout(anchor_row)

        snap_row = QHBoxLayout()
        snap_row.setSpacing(4)
        self.btn_snap = QPushButton("Auto-Acoplar")
        self.btn_snap.setStyleSheet(TOP_BTN_STYLE)
        self.btn_snap.setToolTip("Detecta la posición de WoW y acopla el overlay automáticamente sobre el chat estándar del juego")
        self.btn_snap.clicked.connect(self.auto_snap_to_wow)
        snap_row.addWidget(self.btn_snap)

        self.btn_free = QPushButton("Posición Libre")
        self.btn_free.setStyleSheet(TOP_BTN_STYLE)
        self.btn_free.setToolTip("Mueve el overlay al área libre media-izquierda para que no tape tus barras o habilidades")
        self.btn_free.clicked.connect(self.reset_to_free_position)
        snap_row.addWidget(self.btn_free)

        layout.addLayout(snap_row)

        layout.addStretch(1)
        return page

    def _update_addon_status_label(self) -> None:
        """Actualiza el indicador visual del addon en la pestaña de ajustes."""
        try:
            installed = is_addon_installed(custom_log_path=self.config.get("wow_chat_log_path", ""))
            if installed:
                txt = "Installed ✓" if self.ui_language == "en" else "Instalado ✓"
                self.lbl_addon_status.setText(txt)
                self.lbl_addon_status.setStyleSheet("color: #88B04B; font-size: 8pt; font-weight: bold;")
            else:
                txt = "Not detected ✗" if self.ui_language == "en" else "No detectado ✗"
                self.lbl_addon_status.setText(txt)
                self.lbl_addon_status.setStyleSheet("color: #E24A4A; font-size: 8pt; font-weight: bold;")
        except Exception:
            txt = "Unknown" if self.ui_language == "en" else "Desconocido"
            self.lbl_addon_status.setText(txt)
            self.lbl_addon_status.setStyleSheet("color: #888888; font-size: 8pt;")

    @Slot()
    def _on_sync_addon(self) -> None:
        """Instala o sincroniza el addon ForeverChatLogger en WoW con 1 solo clic."""
        ok, msg = install_addon_to_wow(custom_log_path=self.config.get("wow_chat_log_path", ""))
        self._update_addon_status_label()
        self.show_status_notice(msg)

    @Slot(bool)
    def _on_toggle_auto_hide(self, checked: bool) -> None:
        self.auto_hide_on_minimize = checked
        self.btn_auto_hide.setText(f"Ocultar al minimizar: {'ON' if checked else 'OFF'}")
        self.save_geometry_to_config()
        self.show_status_notice(
            f"Ocultar al minimizar {'activado' if checked else 'desactivado'}"
        )

    @Slot(bool)
    def _on_toggle_only_wow(self, checked: bool) -> None:
        self.only_visible_with_wow = checked
        self.btn_only_wow.setText(f"Solo con WoW activo: {'ON' if checked else 'OFF'}")
        self.save_geometry_to_config()
        self.show_status_notice(
            f"Anclaje exclusivo a WoW {'activado' if checked else 'desactivado'}"
        )

    @Slot(bool)
    def _on_toggle_autostart(self, checked: bool) -> None:
        self.autostart_enabled = checked
        success = set_windows_autostart(checked)
        self.btn_autostart.setText(f"Iniciar con Windows: {'ON' if checked else 'OFF'}")
        if success:
            state_txt = "activado (se iniciará en segundo plano con tu PC)" if checked else "desactivado"
            self.show_status_notice(f"Inicio automático {state_txt}")
        else:
            self.show_status_notice("No se pudo modificar el registro de inicio de Windows.")

    def on_wow_window_moved(self, dx: int, dy: int, wow_rect: tuple[int, int, int, int]) -> None:
        """Desplaza el overlay en sincronía cuando la ventana de WoW se mueve en pantalla."""
        if dx == 0 and dy == 0:
            return
        self._tab_x += dx
        self._tab_y += dy
        self._chat_x += dx
        self._chat_y += dy
        if self._is_minimized_in_game:
            self.move(self._tab_x, self._tab_y)
        else:
            self.move(self._chat_x, self._chat_y)
            self._expanded_rect = self.geometry()

    @Slot()
    def _on_save_player_name(self) -> None:
        name = self.edit_player_name.text().strip()
        self.set_allow_text_input(False)
        self.config["player_name"] = name
        try:
            save_config(self.config, self.config_path)
        except Exception:
            pass
        self.player_name_changed.emit(name)
        self.show_status_notice(f"Personaje guardado: {name or 'Todos'}")
        refocus_wow_async()

    @Slot()
    def _on_browse_wow_folder(self) -> None:
        curr_p = Path(self.config.get("wow_chat_log_path", ""))
        init_dir = str(curr_p.parent.parent) if curr_p.parent.parent.exists() else "C:/"
        dir_path = QFileDialog.getExistingDirectory(
            self,
            "Seleccionar carpeta de instalación de World of Warcraft",
            init_dir,
        )
        if dir_path:
            chosen = Path(dir_path)
            log_file = chosen / "Logs" / "WoWChatLog.txt"
            log_file.parent.mkdir(parents=True, exist_ok=True)
            self.config["wow_chat_log_path"] = str(log_file).replace("\\", "/")
            try:
                save_config(self.config, self.config_path)
            except Exception:
                pass
            self.wow_path_changed.emit(str(log_file))
            self.lbl_path_display.setText(f"{chosen.name} (Logs/WoWChatLog.txt)")
            self.lbl_path_display.setToolTip(str(log_file))
            self._update_addon_status_label()
            self.show_status_notice(f"Carpeta de WoW: {chosen.name}")

    def _on_tab_clicked(self, index: int) -> None:
        """Comportamiento idéntico a pestaña de WoW: clic en activa pliega/despliega."""
        if self._is_minimized_in_game:
            self.toggle_minimize_in_game()
            self.switch_tab(index)
            return

        if self.pages.currentIndex() == index and index == 0:
            # Hacer clic en la pestaña activa pliega el chat para ver el chat nativo de WoW
            self.toggle_minimize_in_game()
        else:
            self.switch_tab(index)

    def switch_tab(self, index: int) -> None:
        """Cambia entre las pestañas del Overlay."""
        if index == 0:
            self.set_allow_text_input(False)
        self.pages.setCurrentIndex(index)
        for idx, btn in enumerate(self._tab_buttons):
            btn.setChecked(idx == index)

    def scroll_chat_by(self, delta_px: int) -> None:
        """Desplaza verticalmente el área de mensajes."""
        vbar = self.scroll_area.verticalScrollBar()
        vbar.setValue(vbar.value() + delta_px)

    @Slot()
    def scroll_to_bottom(self) -> None:
        """Desplaza el área de mensajes hasta el mensaje más reciente."""
        vbar = self.scroll_area.verticalScrollBar()
        vbar.setValue(vbar.maximum())

    @Slot()
    def toggle_minimize_in_game(self) -> None:
        """Alterna entre la pestaña camuflada nativa de WoW y el chat desplegado."""
        if not self._is_minimized_in_game:
            # 1. Guardar posición y tamaño actuales del chat desplegado
            self._chat_x = self.x()
            self._chat_y = self.y()
            self._chat_w = self.width()
            self._chat_h = self.height()
            self._expanded_rect = QRect(self._chat_x, self._chat_y, self._chat_w, self._chat_h)

            self._is_minimized_in_game = True

            # 2. Ocultar todos los botones secundarios y el cuerpo del chat
            self.body_container.setVisible(False)
            if hasattr(self, "btn_drag"):
                self.btn_drag.setVisible(False)
            if hasattr(self, "btn_mode_toggle"):
                self.btn_mode_toggle.setVisible(False)
            self.tab_btn_quick.setVisible(False)
            self.tab_btn_settings.setVisible(False)
            self.btn_scan.setVisible(False)
            self.btn_clear.setVisible(False)
            self.btn_minimize.setVisible(False)

            # 3. Eliminar márgenes y acotar dimensiones al tamaño exacto de la pestaña
            self.root_layout.setContentsMargins(0, 0, 0, 0)
            self.setMinimumSize(60, 22)
            self.setMaximumSize(180, 28)

            # 4. Actualizar título y estilo de la pestaña
            self._update_minimized_title()

            # 5. Mover a la posición de estacionamiento de la pestaña
            tab_w = max(self.tab_btn_chat.sizeHint().width() + 14, 98)
            self.move(self._tab_x, self._tab_y)
            self.resize(tab_w, 24)
        else:
            # 1. Guardar la posición donde el usuario dejó la pestaña
            self._tab_x = self.x()
            self._tab_y = self.y()

            self._is_minimized_in_game = False
            self._unread_while_minimized = 0
            self._update_minimized_title()

            # 2. Restaurar restricciones de tamaño y márgenes
            self.setMaximumSize(16777215, 16777215)
            self.setMinimumSize(320, 160)
            self.root_layout.setContentsMargins(4, 2, 4, 4)

            # 3. Mostrar elementos del chat desplegado
            self.body_container.setVisible(True)
            if hasattr(self, "btn_drag"):
                self.btn_drag.setVisible(True)
            if hasattr(self, "btn_mode_toggle"):
                self.btn_mode_toggle.setVisible(True)
            self.tab_btn_quick.setVisible(True)
            self.tab_btn_settings.setVisible(True)
            self.btn_scan.setVisible(True)
            self.btn_clear.setVisible(True)
            self.btn_minimize.setVisible(True)
            self.btn_minimize.setText("[X]")

            # 4. Mover a la posición del chat desplegado
            self.move(self._chat_x, self._chat_y)
            self.resize(self._chat_w, self._chat_h)
            QTimer.singleShot(20, self.scroll_to_bottom)

        self.save_geometry_to_config()
        self.update()
        refocus_wow_async()

    def _update_minimized_title(self) -> None:
        base_title = "Translation" if self.ui_language == "en" else "Traducción"
        if not self._is_minimized_in_game:
            self.tab_btn_chat.setText(base_title)
            self.tab_btn_chat.setChecked(self.pages.currentIndex() == 0)
        else:
            self.tab_btn_chat.setChecked(False)
            if self._unread_while_minimized > 0:
                self.tab_btn_chat.setText(
                    f"{base_title} ({self._unread_while_minimized})"
                )
            else:
                self.tab_btn_chat.setText(base_title)
            if self.isVisible():
                w = max(self.tab_btn_chat.sizeHint().width() + 14, 98)
                self.resize(w, 24)

    def _on_manual_es_en_submit(self) -> None:
        text = self.quick_input.text().strip()
        if not text:
            return
        self.quick_input.clear()
        self.set_allow_text_input(False)
        self.manual_es_en_requested.emit(text)
        self.switch_tab(0)
        refocus_wow_async()

    def _on_toggle_alt_t(self, checked: bool) -> None:
        self.alt_t_enabled = checked
        prefix = "Alt+T Hotkey" if self.ui_language == "en" else "Atajo Alt+T"
        self.btn_alt_t.setText(f"{prefix}: {'ON' if checked else 'OFF'}")
        self.save_geometry_to_config()
        self.alt_t_toggled.emit(checked)
        notice = (
            f"Alt+T hotkey {'enabled' if checked else 'disabled'}"
            if self.ui_language == "en"
            else f"Atajo Alt+T {'activado' if checked else 'desactivado'}"
        )
        self.show_status_notice(notice)

    def set_paused_ui(self, paused: bool) -> None:
        """Actualiza el icono del botón de pausa en la barra superior."""
        self.btn_pause.setChecked(paused)
        self.btn_pause.setText("▶️" if paused else "⏸")

    def _apply_chat_font(self) -> None:
        font = QFont(self.font_family, self.font_size)
        font.setBold(True)
        self.chat_label.setFont(font)

    def _restart_fade_timer(self) -> None:
        if self._is_faded:
            self._is_faded = False
            self.update()
        self._fade_timer.stop()
        if self.auto_fade_enabled:
            self._fade_timer.start(self.auto_fade_seconds * 1000)

    @Slot()
    def _enter_faded_state(self) -> None:
        if self.auto_fade_enabled:
            self._is_faded = True
            self.update()

    def _apply_window_flags(self) -> None:
        flags = (
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.show()

        if sys.platform == "win32":
            try:
                import ctypes
                user32 = ctypes.windll.user32
                hwnd = int(self.winId())
                GWL_EXSTYLE = -20
                WS_EX_NOACTIVATE = 0x08000000
                cur = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
                user32.SetWindowLongW(hwnd, GWL_EXSTYLE, cur | WS_EX_NOACTIVATE)
            except Exception:
                pass

    def set_allow_text_input(self, allow: bool) -> None:
        """Permite o bloquea la activación de la ventana para escribir en cajas de texto."""
        self._text_input_active = allow
        if sys.platform != "win32":
            return
        try:
            import ctypes
            user32 = ctypes.windll.user32
            hwnd = int(self.winId())
            GWL_EXSTYLE = -20
            WS_EX_NOACTIVATE = 0x08000000
            cur = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            if allow:
                user32.SetWindowLongW(hwnd, GWL_EXSTYLE, cur & ~WS_EX_NOACTIVATE)
                user32.SetForegroundWindow(hwnd)
                self.activateWindow()
            else:
                user32.SetWindowLongW(hwnd, GWL_EXSTYLE, cur | WS_EX_NOACTIVATE)
        except Exception:
            pass

    def nativeEvent(self, eventType: QByteArray | bytes, message: int) -> tuple[bool, int]:  # noqa: N802
        """
        Intercepta WM_MOUSEACTIVATE para no robar el foco a WoW al hacer clic en pestañas, botones o chat.
        Permite manipular completamente el overlay (cambiar pestañas, plegar/desplegar, scrollear y hacer clics)
        sin cortar el movimiento (WASD) ni interrumpir acciones en curso dentro de World of Warcraft.
        """
        if sys.platform == "win32" and eventType in (b"windows_generic_MSG", "windows_generic_MSG"):
            try:
                import ctypes
                from ctypes import wintypes
                msg = wintypes.MSG.from_address(message.__int__())
                if msg.message == 0x0021:  # WM_MOUSEACTIVATE
                    if not getattr(self, "_text_input_active", False):
                        # MA_NOACTIVATE = 3: Permite interacción y clics sin activar ventana (WoW conserva el foco total)
                        return True, 3
                    else:
                        # MA_ACTIVATE = 1: Permite activación cuando el usuario hace clic para escribir texto
                        return True, 1
            except Exception:
                pass
        return super().nativeEvent(eventType, message)

    @Slot(object)
    def add_message(self, msg: ChatMessage) -> None:
        """Agrega un nuevo mensaje traducido si su canal está activo y hace scroll al final."""
        if not self.is_channel_group_enabled(msg.channel):
            return
        msg_with_ts = msg
        if not msg.timestamp:
            msg_with_ts = ChatMessage(
                timestamp=datetime.now().strftime("%H:%M"),
                channel=msg.channel,
                sender=msg.sender,
                original_text=msg.original_text,
                translated_text=msg.translated_text,
            )
        self._messages.append(msg_with_ts)
        if msg.channel.lower() in ("susurro", "whisper"):
            self._trigger_whisper_alert(msg.sender)
        if self._is_minimized_in_game:
            self._unread_while_minimized += 1
            self._update_minimized_title()
        self._restart_fade_timer()
        self._render_messages()
        QTimer.singleShot(15, self.scroll_to_bottom)

    @Slot(str, str)
    def add_outgoing_translation(self, original_text: str, translated_text: str) -> None:
        """Muestra la traducción saliente en el overlay para confirmación visual."""
        mode = getattr(self, "translation_mode", "es_to_en")
        chan = (
            "Tú -> EN"
            if mode == "es_to_en"
            else ("You -> ES" if mode == "en_to_es" else "Tú ⇄")
        )
        msg = ChatMessage(
            timestamp=datetime.now().strftime("%H:%M"),
            channel=chan,
            sender="Chat",
            original_text=original_text,
            translated_text=translated_text,
        )
        self._messages.append(msg)
        self._restart_fade_timer()
        self._render_messages()
        QTimer.singleShot(15, self.scroll_to_bottom)

    @Slot()
    def clear_messages(self) -> None:
        """Limpia todos los mensajes actuales del overlay."""
        self._messages.clear()
        self._unread_while_minimized = 0
        self._update_minimized_title()
        self._restart_fade_timer()
        self._render_messages()
        self.show_status_notice("Historial limpio")
        self.clear_requested.emit()

    def _get_mode_short_label(self) -> str:
        if self.translation_mode == "en_to_es":
            return "EN ➔ ES"
        elif self.translation_mode == "auto":
            return "Auto ⇄"
        return "ES ➔ EN"

    def _get_mode_tooltip(self) -> str:
        is_en = self.ui_language == "en"
        if self.translation_mode == "en_to_es":
            return (
                "Mode: EN ➔ ES (English speaker). Click to switch."
                if is_en
                else "Modo: EN ➔ ES (Jugador angloparlante). Clic para alternar."
            )
        elif self.translation_mode == "auto":
            return (
                "Mode: Auto ⇄ (Smart bidirectional). Click to switch."
                if is_en
                else "Modo: Auto ⇄ (Bidireccional inteligente). Clic para alternar."
            )
        return (
            "Mode: ES ➔ EN (Spanish speaker). Click to switch."
            if is_en
            else "Modo: ES ➔ EN (Jugador hispanohablante). Clic para alternar."
        )

    def _get_quick_hint_text(self) -> str:
        is_en = self.ui_language == "en"
        if self.translation_mode == "en_to_es":
            return (
                "Type in English to translate to gamer Spanish (Ctrl+V in WoW):"
                if is_en
                else "Escribe en inglés para traducir a español gamer (Ctrl+V en WoW):"
            )
        elif self.translation_mode == "auto":
            return (
                "Auto-detection (ES ⇄ EN) to translate and copy:"
                if is_en
                else "Detección automática (ES ⇄ EN) para traducir y copiar:"
            )
        return (
            "Type in Spanish to translate to gamer English (Ctrl+V in WoW):"
            if is_en
            else "Escribe en español para traducir a inglés gamer y copiarlo (Ctrl+V en WoW):"
        )

    def _get_quick_placeholder(self) -> str:
        is_en = self.ui_language == "en"
        if self.translation_mode == "en_to_es":
            return "Ex: wait a sec, healer oom don't pull..."
        elif self.translation_mode == "auto":
            return "Type in Spanish or English..." if is_en else "Escribe en español o inglés..."
        return "Ex: wait a sec, don't pull yet..." if is_en else "Ej: no jalen todavía, esperen un segundo..."

    def _get_quick_button_text(self) -> str:
        is_en = self.ui_language == "en"
        if self.translation_mode == "en_to_es":
            return "Translate EN ➔ ES" if is_en else "Traducir EN ➔ ES"
        elif self.translation_mode == "auto":
            return "Translate & Copy" if is_en else "Traducir y Copiar"
        return "Translate ES ➔ EN" if is_en else "Traducir ES ➔ EN"

    def _refresh_quick_reply_buttons(self) -> None:
        if not hasattr(self, "quick_replies_layout"):
            return
        while self.quick_replies_layout.count():
            item = self.quick_replies_layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

        replies = (
            QUICK_REPLIES_EN
            if self.translation_mode == "en_to_es"
            else QUICK_REPLIES_ES
        )
        for label, phrase in replies:
            btn = QPushButton(label.split()[0])
            btn.setFixedHeight(22)
            btn.setStyleSheet(CHIP_BTN_STYLE)
            btn.setToolTip(f"{label} -> '{phrase}'")
            btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            btn.clicked.connect(
                lambda _, l=label, p=phrase: self._on_quick_reply_clicked(l, p)
            )
            self.quick_replies_layout.addWidget(btn)
        self.quick_replies_layout.addStretch(1)

    def _on_quick_reply_clicked(self, label: str, phrase: str) -> None:
        try:
            pyperclip.copy(phrase)
        except Exception:
            pass
        chan = (
            "Tú -> EN"
            if self.translation_mode == "es_to_en"
            else ("You -> ES" if self.translation_mode == "en_to_es" else "Tú ⇄")
        )
        msg = ChatMessage(
            timestamp=datetime.now().strftime("%H:%M"),
            channel=chan,
            sender="Rápida",
            original_text=label,
            translated_text=phrase,
        )
        self._messages.append(msg)
        self._restart_fade_timer()
        self._render_messages()
        QTimer.singleShot(15, self.scroll_to_bottom)
        self.show_status_notice(f'Copiado: "{phrase}" (Ctrl+V en WoW)')
        self.switch_tab(0)
        refocus_wow_async()

    @Slot()
    def _cycle_translation_mode(self) -> None:
        """Cicla entre es_to_en -> en_to_es -> auto -> es_to_en."""
        cycle = {"es_to_en": "en_to_es", "en_to_es": "auto", "auto": "es_to_en"}
        next_mode = cycle.get(self.translation_mode, "es_to_en")
        self.set_translation_mode(next_mode)

    @Slot(str)
    def set_translation_mode(self, mode: str) -> None:
        """Actualiza el modo de traducción ('es_to_en', 'en_to_es', 'auto') y sincroniza la UI."""
        if mode not in ("es_to_en", "en_to_es", "auto"):
            mode = "es_to_en"
        self.translation_mode = mode
        self.config["translation_mode"] = mode
        if "overlay" in self.config and isinstance(self.config["overlay"], dict):
            self.config["overlay"]["translation_mode"] = mode

        # Actualizar botón superior
        if hasattr(self, "btn_mode_toggle"):
            self.btn_mode_toggle.setText(self._get_mode_short_label())
            self.btn_mode_toggle.setToolTip(self._get_mode_tooltip())

        # Actualizar botones en Pestaña Ajustes
        if hasattr(self, "btn_settings_mode_es_en"):
            self.btn_settings_mode_es_en.setChecked(mode == "es_to_en")
            self.btn_settings_mode_en_es.setChecked(mode == "en_to_es")
            self.btn_settings_mode_auto.setChecked(mode == "auto")

        # Actualizar botones en Pestaña Rápida
        if hasattr(self, "btn_quick_mode_es_en"):
            self.btn_quick_mode_es_en.setChecked(mode == "es_to_en")
            self.btn_quick_mode_en_es.setChecked(mode == "en_to_es")
            self.btn_quick_mode_auto.setChecked(mode == "auto")

        # Actualizar textos de la pestaña rápida
        if hasattr(self, "lbl_quick_hint"):
            self.lbl_quick_hint.setText(self._get_quick_hint_text())
            self.quick_input.setPlaceholderText(self._get_quick_placeholder())
            self.btn_send_quick.setText(self._get_quick_button_text())

        # Actualizar respuestas rápidas
        self._refresh_quick_reply_buttons()

        self.save_geometry_to_config()
        self._render_messages()
        self.translation_mode_changed.emit(mode)
        mode_desc = (
            "ES ➔ EN (Español)"
            if mode == "es_to_en"
            else ("EN ➔ ES (English)" if mode == "en_to_es" else "Auto ⇄ (Bidireccional)")
        )
        self.show_status_notice(f"Modo de traducción: {mode_desc}")

    @Slot(str)
    def set_ui_language(self, lang: str) -> None:
        """Cambia el idioma de la interfaz del overlay ('es' o 'en') y sincroniza la UI."""
        if lang not in ("es", "en"):
            lang = "es"
        self.ui_language = lang
        self.config["ui_language"] = lang
        if "overlay" in self.config and isinstance(self.config["overlay"], dict):
            self.config["overlay"]["ui_language"] = lang
        self.save_geometry_to_config()
        self._update_all_ui_texts()
        self.ui_language_changed.emit(lang)
        notice = (
            "UI language set to English"
            if lang == "en"
            else "Idioma de la interfaz cambiado a Español"
        )
        self.show_status_notice(notice)

    def _update_all_ui_texts(self) -> None:
        """Actualiza todos los textos y tooltips de la interfaz al idioma seleccionado (ES/EN)."""
        is_en = self.ui_language == "en"

        # 1. Pestañas y Header superior
        if hasattr(self, "tab_btn_chat"):
            self.tab_btn_chat.setText("Translation" if is_en else "Traducción")
            self.tab_btn_chat.setToolTip(
                "Chat tab: Click to expand / collapse"
                if is_en
                else "Pestaña de chat: Clic para desplegar / plegar"
            )
        if hasattr(self, "tab_btn_quick"):
            self.tab_btn_quick.setText("Translate" if is_en else "Traducir")
            self.tab_btn_quick.setToolTip(
                "Manual translator and clipboard copy"
                if is_en
                else "Traductor manual y copiado"
            )
        if hasattr(self, "tab_btn_settings"):
            self.tab_btn_settings.setText("Settings" if is_en else "Ajustes")
            self.tab_btn_settings.setToolTip(
                "Channel filters and settings"
                if is_en
                else "Filtros de canal y acoplamiento"
            )

        if hasattr(self, "btn_scan"):
            self.btn_scan.setText("Scan" if is_en else "Leer")
            self.btn_scan.setToolTip("Scan visible chat" if is_en else "Leer chat visible")
        if hasattr(self, "btn_clear"):
            self.btn_clear.setText("Clear" if is_en else "Limpiar")
            self.btn_clear.setToolTip("Clear message history" if is_en else "Limpiar historial de mensajes")
        if hasattr(self, "btn_minimize"):
            self.btn_minimize.setToolTip("Collapse to tab" if is_en else "Plegar a pestaña")
        if hasattr(self, "btn_mode_toggle"):
            self.btn_mode_toggle.setText(self._get_mode_short_label())
            self.btn_mode_toggle.setToolTip(self._get_mode_tooltip())

        # 2. Pestaña Chat
        if hasattr(self, "btn_scroll_up"):
            self.btn_scroll_up.setToolTip("Scroll up" if is_en else "Subir historial")
        if hasattr(self, "btn_scroll_down"):
            self.btn_scroll_down.setToolTip("Scroll to bottom" if is_en else "Bajar al final")

        # 3. Pestaña Rápida / Escribir
        if hasattr(self, "lbl_dir"):
            self.lbl_dir.setText("Direction:" if is_en else "Dirección:")
        if hasattr(self, "lbl_quick_hint"):
            self.lbl_quick_hint.setText(self._get_quick_hint_text())
        if hasattr(self, "quick_input"):
            self.quick_input.setPlaceholderText(self._get_quick_placeholder())
        if hasattr(self, "btn_send_quick"):
            self.btn_send_quick.setText(self._get_quick_button_text())
            self.btn_send_quick.setToolTip(
                "Translates and copies to clipboard to paste in WoW with Ctrl+V"
                if is_en
                else "Traduce y lo copia al portapapeles para pegar en WoW con Ctrl+V"
            )
        if hasattr(self, "lbl_qr"):
            self.lbl_qr.setText(
                "Quick Replies (1 Click and Ctrl+V in WoW):"
                if is_en
                else "Respuestas Rápidas (1 Clic y Ctrl+V en WoW):"
            )

        # 4. Pestaña Ajustes
        # Idioma UI
        if hasattr(self, "lbl_ui_lang"):
            self.lbl_ui_lang.setText("UI Language / Idioma de la Interfaz:")
        if hasattr(self, "btn_ui_lang_es"):
            self.btn_ui_lang_es.setChecked(not is_en)
        if hasattr(self, "btn_ui_lang_en"):
            self.btn_ui_lang_en.setChecked(is_en)

        # Modo traducción
        if hasattr(self, "lbl_mode"):
            self.lbl_mode.setText("Translation & Language Mode:" if is_en else "Modo de Idioma y Traducción:")
        if hasattr(self, "btn_settings_mode_es_en"):
            self.btn_settings_mode_es_en.setText("ES ➔ EN (Spanish speaker)" if is_en else "ES ➔ EN (Español)")
            self.btn_settings_mode_es_en.setToolTip(
                "Spanish-speaking player: translates incoming English chat to Spanish, and translates outgoing chat with Alt+T from Spanish to English."
                if is_en
                else "Jugador hispanohablante: traduce mensajes entrantes de inglés a español, y traduce saliente con Alt+T de español a inglés."
            )
        if hasattr(self, "btn_settings_mode_en_es"):
            self.btn_settings_mode_en_es.setText("EN ➔ ES (English speaker)" if is_en else "EN ➔ ES (English)")
            self.btn_settings_mode_en_es.setToolTip(
                "English player: translates incoming Spanish chat to English, and translates outgoing chat with Alt+T from English to Spanish."
                if is_en
                else "English player: translates incoming Spanish chat to English, and translates outgoing chat with Alt+T from English to Spanish."
            )
        if hasattr(self, "btn_settings_mode_auto"):
            self.btn_settings_mode_auto.setText("Auto ⇄ (Bidirectional)" if is_en else "Auto ⇄ (Bidireccional)")
            self.btn_settings_mode_auto.setToolTip(
                "Automatic language detection in both directions."
                if is_en
                else "Detección inteligente automática en ambas direcciones."
            )

        # Canales
        if hasattr(self, "lbl_channels"):
            self.lbl_channels.setText(
                "Active channels (only translates real players, ignores NPCs):"
                if is_en
                else "Canales activos (solo traduce jugadores reales, ignora NPCs):"
            )
        for group_name, btn in self._filter_buttons.items():
            btn.setText(CHANNEL_DISPLAY_NAMES.get(self.ui_language, {}).get(group_name, group_name))

        # Apariencia y Comportamiento
        if hasattr(self, "lbl_appearance"):
            self.lbl_appearance.setText("Appearance & Behavior:" if is_en else "Apariencia y Comportamiento:")
        if hasattr(self, "btn_bilingual"):
            self.btn_bilingual.setText("Bilingual (EN+ES)" if is_en else "Bilingüe (EN+ES)")
        if hasattr(self, "btn_opacity"):
            self.btn_opacity.setText("Background" if is_en else "Fondo")
        if hasattr(self, "btn_autofade"):
            self.btn_autofade.setText("Auto-Fade (35s)" if is_en else "Auto-Atenuar (35s)")
        if hasattr(self, "btn_alt_t"):
            self.btn_alt_t.setText(
                f"{'Alt+T Hotkey' if is_en else 'Atajo Alt+T'}: {'ON' if self.alt_t_enabled else 'OFF'}"
            )
            self.btn_alt_t.setToolTip(
                "Enable or disable the Alt+T hotkey if you prefer to use only Overlay buttons"
                if is_en
                else "Activa o desactiva el atajo Alt+T por si prefieres usar solo los botones del Overlay"
            )

        # Configuración WoW
        if hasattr(self, "lbl_game"):
            self.lbl_game.setText("WoW Configuration (Zero Configuration):" if is_en else "Configuración de WoW (Cero Configuración):")
        if hasattr(self, "lbl_p"):
            self.lbl_p.setText("Character:" if is_en else "Personaje:")
        if hasattr(self, "edit_player_name"):
            self.edit_player_name.setPlaceholderText(
                "Your character name (e.g. Aptinstall)"
                if is_en
                else "Nombre de tu personaje (ej. Aptinstall)"
            )
        if hasattr(self, "btn_save_p"):
            self.btn_save_p.setText("Save" if is_en else "Guardar")
        if hasattr(self, "lbl_f"):
            self.lbl_f.setText("WoW Folder:" if is_en else "Carpeta WoW:")
        if hasattr(self, "btn_browse"):
            self.btn_browse.setText("Browse..." if is_en else "Cambiar...")
        if hasattr(self, "lbl_a"):
            self.lbl_a.setText("WoW Addon:" if is_en else "Addon WoW:")
        if hasattr(self, "btn_sync_addon"):
            self.btn_sync_addon.setText("Sync Addon" if is_en else "Sincronizar Addon")
            self.btn_sync_addon.setToolTip(
                "Copies or updates ForeverChatLogger addon directly to Interface/AddOns/"
                if is_en
                else "Copia o actualiza el addon ForeverChatLogger directamente en Interface/AddOns/"
            )
        self._update_addon_status_label()

        # Anclaje
        if hasattr(self, "lbl_anchor"):
            self.lbl_anchor.setText("WoW Docking (Intelligent Hiding):" if is_en else "Anclaje a WoW (Ocultación Inteligente):")
        if hasattr(self, "btn_auto_hide"):
            self.btn_auto_hide.setText(
                f"{'Hide on minimize' if is_en else 'Ocultar al minimizar'}: {'ON' if self.auto_hide_on_minimize else 'OFF'}"
            )
            self.btn_auto_hide.setToolTip(
                "Hides overlay when WoW is minimized to taskbar and restores it on focus"
                if is_en
                else "Oculta el overlay cuando WoW se minimiza a la barra de tareas y lo restaura al volver"
            )
        if hasattr(self, "btn_only_wow"):
            self.btn_only_wow.setText(
                f"{'Only with WoW active' if is_en else 'Solo con WoW activo'}: {'ON' if self.only_visible_with_wow else 'OFF'}"
            )
            self.btn_only_wow.setToolTip(
                "Keeps overlay strictly inside WoW (hides when switching to Chrome/desktop)"
                if is_en
                else "Mantiene el overlay estrictamente dentro de WoW (se oculta al cambiar a Chrome/escritorio)"
            )
        if hasattr(self, "btn_autostart"):
            self.btn_autostart.setText(
                f"{'Start with Windows' if is_en else 'Iniciar con Windows'}: {'ON' if self.autostart_enabled else 'OFF'}"
            )
            self.btn_autostart.setToolTip(
                "Silently starts translator in background on Windows boot. Appears automatically when opening WoW."
                if is_en
                else "Inicia el traductor silenciosamente en segundo plano al encender la PC. Aparece automáticamente cuando abres WoW."
            )
        if hasattr(self, "btn_snap"):
            self.btn_snap.setText("Auto-Snap" if is_en else "Auto-Acoplar")
            self.btn_snap.setToolTip(
                "Detects WoW position and snaps overlay automatically over the standard in-game chat"
                if is_en
                else "Detecta la posición de WoW y acopla el overlay automáticamente sobre el chat estándar del juego"
            )
        if hasattr(self, "btn_free"):
            self.btn_free.setText("Free Position" if is_en else "Posición Libre")
            self.btn_free.setToolTip(
                "Moves overlay to middle-left free area so it doesn't cover action bars or skills"
                if is_en
                else "Mueve el overlay al área libre media-izquierda para que no tape tus barras o habilidades"
            )

        self._update_minimized_title()
        self._refresh_quick_reply_buttons()
        self._render_messages()

    @Slot()
    def toggle_bilingual_mode(self) -> None:
        """Alterna entre ver solo español o ver traducción + original en inglés."""
        self.show_original_en = not self.show_original_en
        self.btn_bilingual.setChecked(self.show_original_en)
        self.save_geometry_to_config()
        self._render_messages()
        mode_txt = "Bilingüe (EN+ES)" if self.show_original_en else "Solo Español (ES)"
        self.show_status_notice(f"Modo de vista: {mode_txt}")

    def adjust_font_size(self, delta: int) -> None:
        """Ajusta el tamaño de fuente entre 8pt y 18pt en vivo."""
        self.font_size = max(8, min(18, self.font_size + delta))
        self._apply_chat_font()
        self.save_geometry_to_config()
        self._render_messages()
        self.show_status_notice(f"Tamaño de letra: {self.font_size}pt")

    @Slot()
    def cycle_background_opacity(self) -> None:
        """Alterna entre los niveles de opacidad del fondo."""
        current_idx = 0
        for idx, val in enumerate(OPACITY_STEPS):
            if self.bg_opacity <= val:
                current_idx = idx
                break
        next_idx = (current_idx + 1) % len(OPACITY_STEPS)
        self.bg_opacity = OPACITY_STEPS[next_idx]
        self._is_faded = False
        self.save_geometry_to_config()
        self.update()
        if self.bg_opacity == 0:
            self.show_status_notice("Modo Fantasma (Fondo 0%)")
        else:
            pct = int((self.bg_opacity / 255.0) * 100)
            self.show_status_notice(f"Opacidad del fondo: {pct}%")

    @Slot()
    def toggle_auto_fade(self) -> None:
        """Activa o desactiva la atenuación automática por inactividad."""
        self.auto_fade_enabled = not self.auto_fade_enabled
        self.btn_autofade.setChecked(self.auto_fade_enabled)
        self.save_geometry_to_config()
        self._restart_fade_timer()
        state = "ACTIVO (35s)" if self.auto_fade_enabled else "DESACTIVADO"
        self.show_status_notice(f"Auto-Atenuar: {state}")

    def _on_channel_filter_toggled(self, group_name: str, checked: bool) -> None:
        self.channel_filters[group_name] = checked
        self.save_geometry_to_config()
        self._render_messages()
        state = "visible" if checked else "oculto"
        self.show_status_notice(f"Filtro [{group_name}]: {state}")

    def copy_quick_reply(self, phrase: str) -> None:
        """Copia una respuesta rápida en inglés gamer al portapapeles."""
        try:
            pyperclip.copy(phrase)
            self.show_status_notice(
                f'Copiado al portapapeles: "{phrase}"'
            )
        except Exception as exc:
            self.show_status_notice(f"Error copiando respuesta rápida: {exc}")

    @Slot()
    def copy_last_message(self) -> None:
        """Copia el nombre del último jugador y su mensaje al portapapeles."""
        if not self._messages:
            self.show_status_notice("No hay mensajes para copiar.")
            return
        last = self._messages[-1]
        text_to_copy = f"{last.sender}: {last.translated_text or last.original_text}"
        try:
            pyperclip.copy(text_to_copy)
            self.show_status_notice(f"Copiado: {text_to_copy[:48]}")
            refocus_wow_async()
        except Exception as exc:
            self.show_status_notice(f"Error al copiar: {exc}")

    @Slot(str)
    def show_status_notice(self, notice: str, duration_ms: int = 3800) -> None:
        """Muestra un aviso discreto en la barra inferior del overlay sin bloquear."""
        self.status_label.setText(notice)
        if duration_ms > 0:
            self._status_timer.start(duration_ms)

    @Slot()
    def toggle_move_mode(self) -> bool:
        """Alterna estado de edición/movimiento y persiste configuración."""
        self._move_mode = not self._move_mode
        self.save_geometry_to_config()
        self.update()
        return self._move_mode

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # noqa: N802
        """Permite mover el overlay manteniendo Clic Derecho en cualquier parte o Clic Derecho."""
        # Activación inteligente de foco solo al hacer clic dentro de cajas de texto
        if watched in (getattr(self, "quick_input", None), getattr(self, "edit_player_name", None)):
            if event.type() == QEvent.Type.MouseButtonPress:
                self.set_allow_text_input(True)
            elif event.type() == QEvent.Type.FocusOut:
                self.set_allow_text_input(False)
                refocus_wow_async()

        if event.type() == QEvent.Type.MouseButtonPress:
            mouse_event: QMouseEvent = event
            if mouse_event.button() == Qt.MouseButton.RightButton:
                self._is_dragging_right = True
                self._drag_offset = (
                    mouse_event.globalPosition().toPoint() - self.frameGeometry().topLeft()
                )
                return True
            elif mouse_event.button() == Qt.MouseButton.LeftButton and hasattr(self, "btn_drag") and watched == self.btn_drag:
                self._is_dragging_left = True
                self._drag_offset = (
                    mouse_event.globalPosition().toPoint() - self.frameGeometry().topLeft()
                )
                return True

        elif event.type() == QEvent.Type.MouseMove:
            mouse_event: QMouseEvent = event
            if (self._is_dragging_right and (mouse_event.buttons() & Qt.MouseButton.RightButton)) or \
               (self._is_dragging_left and (mouse_event.buttons() & Qt.MouseButton.LeftButton)):
                if self._drag_offset is not None:
                    self.move(mouse_event.globalPosition().toPoint() - self._drag_offset)
                return True

        elif event.type() == QEvent.Type.MouseButtonRelease:
            mouse_event: QMouseEvent = event
            if (mouse_event.button() == Qt.MouseButton.RightButton and self._is_dragging_right) or \
               (mouse_event.button() == Qt.MouseButton.LeftButton and self._is_dragging_left):
                self._is_dragging_right = False
                self._is_dragging_left = False
                self._drag_offset = None
                if self._is_minimized_in_game:
                    self._tab_x = self.x()
                    self._tab_y = self.y()
                    desc = "Pestaña"
                else:
                    self._chat_x = self.x()
                    self._chat_y = self.y()
                    self._chat_w = self.width()
                    self._chat_h = self.height()
                    self._expanded_rect = self.geometry()
                    desc = "Chat"
                self.save_geometry_to_config()
                self.show_status_notice(f"Posición {desc} guardada: [{self.x()}, {self.y()}]")
                refocus_wow_async()
                return True

        return super().eventFilter(watched, event)

    @Slot()
    def reset_to_free_position(self) -> None:
        """Mueve el overlay a una posición libre que no estorba la interfaz del juego."""
        screen = QGuiApplication.primaryScreen()
        sw, sh = (screen.geometry().width(), screen.geometry().height()) if screen else (1920, 1080)
        x = max(int(sw * 0.03), 45)
        y = max(int(sh * 0.32), 340)
        w = 440
        h = 220
        if self._is_minimized_in_game:
            self._is_minimized_in_game = False
            self.body_container.setVisible(True)
            self.btn_scan.setVisible(True)
            self.btn_clear.setVisible(True)
            if hasattr(self, "btn_mode_toggle"):
                self.btn_mode_toggle.setVisible(True)
            self.btn_minimize.setText("[X]")
            self._update_minimized_title()

        self.move(x, y)
        self.resize(w, h)
        self._expanded_rect = self.geometry()
        self.save_geometry_to_config()
        self.show_status_notice(f"Posición libre activa: [{x}, {y}]. Arrástralo libremente con Clic Derecho.")

    @Slot()
    def auto_snap_to_wow(self) -> None:
        """Acopla automáticamente el overlay sobre el chat de WoW o la esquina inferior izquierda."""
        wow_rect = None
        try:
            from src.window_tracker import WoWWindowTracker
            tracker = WoWWindowTracker()
            state = tracker.get_state()
            if state.rect:
                wow_rect = state.rect
        except Exception as exc:
            pass

        screen = QGuiApplication.primaryScreen()
        if wow_rect:
            left, top, right, bottom = wow_rect
            total_w = right - left
            total_h = bottom - top
            # 1. Marco de chat desplegado (esquina inferior izquierda)
            self._chat_w = min(max(int(total_w * 0.25), 420), 480)
            self._chat_h = min(max(int(total_h * 0.21), 190), 230)
            self._chat_x = left + max(int(total_w * 0.019), 36)
            self._chat_y = bottom - self._chat_h - max(int(total_h * 0.042), 42)

            # 2. Posición de la pestaña camuflada (justo al lado de [General] y [Registro de combate])
            self._tab_x = self._chat_x + 230
            self._tab_y = self._chat_y
            origin_desc = f"WoW ({total_w}x{total_h})"
        elif screen:
            geom = screen.geometry()
            sw, sh = geom.width(), geom.height()
            self._chat_w = 440
            self._chat_h = 210
            self._chat_x = 36
            self._chat_y = sh - 255
            self._tab_x = 266
            self._tab_y = self._chat_y
            origin_desc = f"Pantalla ({sw}x{sh})"
        else:
            self._chat_w, self._chat_h = 440, 210
            self._chat_x, self._chat_y = 36, 835
            self._tab_x, self._tab_y = 266, 835
            origin_desc = "Estándar"

        # Plegar automáticamente a la pestaña para camuflaje inmediato en WoW
        if not self._is_minimized_in_game:
            self.toggle_minimize_in_game()
        else:
            self.move(self._tab_x, self._tab_y)
            w = max(self.tab_btn_chat.sizeHint().width() + 14, 98)
            self.resize(w, 24)

        self.save_geometry_to_config()
        self.show_status_notice(f"Pestaña acoplada en {origin_desc}: [{self._tab_x}, {self._tab_y}]")

    def _trigger_whisper_alert(self, sender: str = "") -> None:
        """Emite un destello morado suave (#FF80FF) al recibir un susurro de WoW."""
        self._whisper_glow = True
        self.tab_btn_chat.setStyleSheet(WOW_TAB_BTN_WHISPER_STYLE)
        self.update()

        def _beep() -> None:
            try:
                import winsound
                winsound.MessageBeep(winsound.MB_ICONASTERISK)
            except Exception:
                pass

        threading.Thread(target=_beep, daemon=True).start()
        QTimer.singleShot(2400, self._clear_whisper_alert)

    @Slot()
    def _clear_whisper_alert(self) -> None:
        self._whisper_glow = False
        self.tab_btn_chat.setStyleSheet(WOW_TAB_BTN_STYLE)
        self.update()

    def save_geometry_to_config(self) -> None:
        """Guarda geometría y preferencias visuales actuales del overlay en config.json."""
        rect = (
            self._expanded_rect
            if (self._is_minimized_in_game and self._expanded_rect is not None)
            else self.geometry()
        )
        current_disk_cfg = load_config(self.config_path)
        overlay_cfg = current_disk_cfg.setdefault("overlay", {})
        overlay_cfg["x"] = self.geometry().x()
        overlay_cfg["y"] = self.geometry().y()
        overlay_cfg["width"] = rect.width()
        overlay_cfg["height"] = rect.height()
        overlay_cfg["font_size"] = self.font_size
        overlay_cfg["background_opacity"] = self.bg_opacity
        overlay_cfg["show_original_en"] = self.show_original_en
        overlay_cfg["auto_fade"] = self.auto_fade_enabled
        overlay_cfg["enable_alt_t_hotkey"] = self.alt_t_enabled
        overlay_cfg["auto_hide_on_minimize"] = self.auto_hide_on_minimize
        overlay_cfg["only_visible_with_wow"] = self.only_visible_with_wow
        overlay_cfg["enabled_channel_filters"] = dict(self.channel_filters)
        current_disk_cfg["translation_mode"] = self.translation_mode
        overlay_cfg["translation_mode"] = self.translation_mode
        self.config["translation_mode"] = self.translation_mode
        current_disk_cfg["ui_language"] = self.ui_language
        overlay_cfg["ui_language"] = self.ui_language
        self.config["ui_language"] = self.ui_language
        self.config["overlay"] = overlay_cfg
        save_config(current_disk_cfg, self.config_path)

    def _render_messages(self) -> None:
        visible_msgs = [
            m
            for m in self._messages
            if self.is_channel_group_enabled(m.channel)
        ]
        if not visible_msgs:
            if self.ui_language == "en":
                if self.translation_mode == "en_to_es":
                    waiting_hint = "[Waiting for Spanish player messages... / Esperando mensajes en español...]"
                elif self.translation_mode == "auto":
                    waiting_hint = "[Waiting for chat messages (Auto ⇄)...]"
                else:
                    waiting_hint = "[Waiting for English player messages... Use top buttons or tabs]"
            else:
                if self.translation_mode == "en_to_es":
                    waiting_hint = "[Esperando mensajes de jugadores en español...]"
                elif self.translation_mode == "auto":
                    waiting_hint = "[Esperando mensajes de chat (Auto ⇄)...]"
                else:
                    waiting_hint = "[Esperando mensajes de jugadores en inglés... Usa los botones de arriba o las pestañas]"
            self.chat_label.setText(
                f'<span style="color: #888888; font-style: italic;">{waiting_hint}</span>'
            )
            return

        html_lines: list[str] = []
        for msg in visible_msgs:
            color = get_channel_color(msg.channel)
            chan_esc = html.escape(msg.channel)
            sender_esc = html.escape(msg.sender)
            trans_esc = html.escape(msg.translated_text or msg.original_text)

            short_ts = ""
            if msg.timestamp:
                parts = msg.timestamp.split()
                time_part = parts[-1].split(".")[0] if parts else msg.timestamp
                short_ts = (
                    f'<span style="color: #888888; font-size: 8pt;">'
                    f"[{html.escape(time_part[:5])}] </span>"
                )

            orig_suffix = ""
            if (
                self.show_original_en
                and msg.original_text
                and msg.original_text.strip().lower()
                != (msg.translated_text or "").strip().lower()
            ):
                orig_esc = html.escape(msg.original_text)
                orig_suffix = (
                    f' <span style="color: #9AA5B4; font-size: 8.5pt; font-style: italic;">'
                    f"({orig_esc})</span>"
                )

            chan_lower = msg.channel.strip().lower()
            # Formato idéntico al chat de World of Warcraft Forever (3.3.5a)
            if chan_lower in ("susurro", "whisper"):
                prefix = f'<span style="color: {color}; font-weight: bold;">{sender_esc} te susurra:</span> '
            elif chan_lower in ("decir", "say"):
                prefix = f'<span style="color: {color}; font-weight: bold;">{sender_esc} dice:</span> '
            elif chan_lower in ("tú -> en", "tú -> es", "you -> es", "you -> en", "tú ⇄"):
                prefix = f'<span style="color: #00E5FF; font-weight: bold;">[{chan_esc}] [{sender_esc}]:</span> '
            elif chan_lower in ("grupo", "party"):
                prefix = f'<span style="color: {color}; font-weight: bold;">[Grupo] [{sender_esc}]:</span> '
            elif chan_lower in ("líder del grupo", "party leader"):
                prefix = f'<span style="color: {color}; font-weight: bold;">[Líder] [{sender_esc}]:</span> '
            elif chan_lower in ("banda", "raid"):
                prefix = f'<span style="color: {color}; font-weight: bold;">[Banda] [{sender_esc}]:</span> '
            elif chan_lower in ("líder de banda", "raid leader"):
                prefix = f'<span style="color: {color}; font-weight: bold;">[Líder de banda] [{sender_esc}]:</span> '
            elif chan_lower in ("alerta de banda", "raid warning"):
                prefix = f'<span style="color: {color}; font-weight: bold;">[Alerta de banda] [{sender_esc}]:</span> '
            elif chan_lower in ("hermandad", "guild"):
                prefix = f'<span style="color: {color}; font-weight: bold;">[Hermandad] [{sender_esc}]:</span> '
            elif chan_lower in ("oficial", "officer"):
                prefix = f'<span style="color: {color}; font-weight: bold;">[Oficial] [{sender_esc}]:</span> '
            else:
                prefix = f'<span style="color: {color}; font-weight: bold;">[{chan_esc}] [{sender_esc}]:</span> '

            # En World of Warcraft Forever, el texto del mensaje tiene el color oficial del canal
            line_html = (
                f'<div style="margin-bottom: 2px; line-height: 1.25; text-shadow: 1px 1px 0px #000000;">'
                f"{short_ts}{prefix}"
                f'<span style="color: {color};">{trans_esc}</span>'
                f"{orig_suffix}"
                f"</div>"
            )
            html_lines.append(line_html)

        self.chat_label.setText("".join(html_lines))

    def paintEvent(self, event: Any) -> None:  # noqa: N802
        """Dibuja el marco del chat desplegado; en modo pestaña plegada es 100% invisible para camuflaje total."""
        if self._is_minimized_in_game:
            # En modo pestaña, NO dibujamos ningún fondo ni borde de ventana.
            # Solo flota el botón nativo de la pestaña sobre el marco de chat de WoW.
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        is_ghost = (self.bg_opacity == 0)
        effective_opacity = (
            0
            if is_ghost
            else (
                max(20, int(self.bg_opacity * 0.4))
                if self._is_faded
                else self.bg_opacity
            )
        )
        # Fondo oscuro translúcido idéntico a ChatFrame1 de WoW Forever
        bg_color = QColor(0, 0, 0, effective_opacity)
        painter.setBrush(bg_color)

        if self._whisper_glow:
            border_color = QColor("#FF80FF")
            pen = QPen(border_color, 1.5, Qt.PenStyle.SolidLine)
        elif is_ghost:
            pen = Qt.PenStyle.NoPen
        else:
            # Borde sutil casi invisible idéntico al marco de chat de WoW 3.3.5a
            border_color = QColor(0, 0, 0, 160)
            pen = QPen(border_color, 1, Qt.PenStyle.SolidLine)

        painter.setPen(pen)
        painter.drawRect(self.rect().adjusted(0, 0, -1, -1))

        # Línea de separación sutil bajo las pestañas estilo Blizzard
        if not is_ghost:
            painter.setPen(QPen(QColor(60, 48, 25, 140), 1))
            painter.drawLine(0, 26, self.width(), 26)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() in (Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton):
            self._drag_offset = (
                event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            )
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if (
            self._drag_offset is not None
            and (event.buttons() & (Qt.MouseButton.LeftButton | Qt.MouseButton.RightButton))
        ):
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() in (Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton):
            self._drag_offset = None
            if not self._is_minimized_in_game:
                self._expanded_rect = self.geometry()
            self.save_geometry_to_config()
            self.show_status_notice(f"Posición guardada: [{self.x()}, {self.y()}]")
        super().mouseReleaseEvent(event)
