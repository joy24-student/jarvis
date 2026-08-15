"""
TablerIcon Manager using pytablericons library.
Provides PyQT6 QIcon and QPixmap helper functions for over 5,000 Tabler outline and filled icons.
"""

from io import BytesIO
from typing import Dict, Union, Optional

from PyQt6.QtGui import QIcon, QImage, QPixmap
from pytablericons import TablerIcons, OutlineIcon, FilledIcon

# Common string alias mapping to OutlineIcon enums
ICON_MAP: Dict[str, Union[OutlineIcon, FilledIcon]] = {
    "home": OutlineIcon.HOME,
    "settings": OutlineIcon.SETTINGS,
    "play": OutlineIcon.PLAYER_PLAY,
    "stop": OutlineIcon.PLAYER_STOP,
    "record": OutlineIcon.PLAYER_RECORD,
    "pause": OutlineIcon.PLAYER_PAUSE,
    "skip": OutlineIcon.PLAYER_SKIP_FORWARD,
    "refresh": OutlineIcon.REFRESH,
    "trash": OutlineIcon.TRASH,
    "delete": OutlineIcon.TRASH,
    "plus": OutlineIcon.PLUS,
    "add": OutlineIcon.PLUS,
    "minus": OutlineIcon.MINUS,
    "x": OutlineIcon.X,
    "close": OutlineIcon.X,
    "check": OutlineIcon.CHECK,
    "edit": OutlineIcon.PENCIL,
    "robot": OutlineIcon.ROBOT,
    "brain": OutlineIcon.BRAIN,
    "bolt": OutlineIcon.BOLT,
    "trigger": OutlineIcon.BOLT,
    "folder": OutlineIcon.FOLDER,
    "file": OutlineIcon.FILE,
    "database": OutlineIcon.DATABASE,
    "terminal": OutlineIcon.TERMINAL_2,
    "console": OutlineIcon.TERMINAL_2,
    "log": OutlineIcon.TERMINAL_2,
    "network": OutlineIcon.WORLD,
    "world": OutlineIcon.WORLD,
    "link": OutlineIcon.LINK,
    "branch": OutlineIcon.GIT_BRANCH,
    "logic": OutlineIcon.GIT_BRANCH,
    "sun": OutlineIcon.SUN,
    "moon": OutlineIcon.MOON,
    "palette": OutlineIcon.PALETTE,
    "theme": OutlineIcon.PALETTE,
    "mood": OutlineIcon.MOOD_HAPPY,
    "microphone": OutlineIcon.MICROPHONE,
    "mic_off": OutlineIcon.MICROPHONE_OFF,
    "clock": OutlineIcon.CLOCK,
    "timeline": OutlineIcon.TIMELINE,
    "save": OutlineIcon.DEVICE_FLOPPY,
    "floppy": OutlineIcon.DEVICE_FLOPPY,
    "template": OutlineIcon.TEMPLATE,
    "search": OutlineIcon.SEARCH,
    "chevron_right": OutlineIcon.CHEVRON_RIGHT,
    "chevron_left": OutlineIcon.CHEVRON_LEFT,
    "sparkles": OutlineIcon.SPARKLES,
    "flame": OutlineIcon.FLAME,
    "lightbulb": OutlineIcon.BULB,
}


class TablerIcon:
    """Central icon resolver for Tabler Icons in PyQt6."""
    
    _cache: Dict[str, QIcon] = {}

    @classmethod
    def _resolve_enum(cls, key: Union[str, OutlineIcon, FilledIcon]) -> Optional[Union[OutlineIcon, FilledIcon]]:
        if isinstance(key, (OutlineIcon, FilledIcon)):
            return key
        if isinstance(key, str):
            lower_k = key.lower().strip()
            if lower_k in ICON_MAP:
                return ICON_MAP[lower_k]
            # Try matching OutlineIcon attribute name directly (e.g. "PLAYER_PLAY")
            upper_k = key.upper().strip().replace(" ", "_")
            if hasattr(OutlineIcon, upper_k):
                return getattr(OutlineIcon, upper_k)
            if hasattr(FilledIcon, upper_k):
                return getattr(FilledIcon, upper_k)
        return OutlineIcon.HELP_CIRCLE

    @classmethod
    def get_icon(cls, icon_key: Union[str, OutlineIcon, FilledIcon], size: int = 24, color: str = "#00d4ff") -> QIcon:
        cache_key = f"{icon_key}_{size}_{color}"
        if cache_key in cls._cache:
            return cls._cache[cache_key]

        enum_val = cls._resolve_enum(icon_key)
        try:
            pil_img = TablerIcons.load(enum_val, size=size, color=color)
            buf = BytesIO()
            pil_img.save(buf, format="PNG")
            qimg = QImage.fromData(buf.getvalue())
            qicon = QIcon(QPixmap.fromImage(qimg))
            cls._cache[cache_key] = qicon
            return qicon
        except Exception:
            return QIcon()

    @classmethod
    def get_pixmap(cls, icon_key: Union[str, OutlineIcon, FilledIcon], size: int = 24, color: str = "#00d4ff") -> QPixmap:
        enum_val = cls._resolve_enum(icon_key)
        try:
            pil_img = TablerIcons.load(enum_val, size=size, color=color)
            buf = BytesIO()
            pil_img.save(buf, format="PNG")
            qimg = QImage.fromData(buf.getvalue())
            return QPixmap.fromImage(qimg)
        except Exception:
            return QPixmap()
