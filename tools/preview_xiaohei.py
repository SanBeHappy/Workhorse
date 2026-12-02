"""罗小黑风格卡片预览：三套皮肤各画一张 320 宽的卡片，拼成对比图。

只用于选型预览，图形全部是自绘矢量剪影（不打包官方素材）。
"""

from __future__ import annotations

import math
import sys

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QBrush,
)

W, H = 320, 360
CARD_TOP = 150


def _ui_font_family() -> str:
    """离屏渲染没有默认中文字体，显式挂上系统字体，否则全是豆腐块。"""
    from PySide6.QtGui import QFontDatabase

    cached = getattr(_ui_font_family, "_family", None)
    if cached:
        return cached
    family = ""
    for path in (
        r"C://Windows//Fonts//msyh.ttc",
        r"C://Windows//Fonts//msyhbd.ttc",
        r"C://Windows//Fonts//simhei.ttf",
    ):
        try:
            ids = QFontDatabase.addApplicationFont(path)
            if ids:
                names = QFontDatabase.applicationFontFamilies(ids)
                if names:
                    family = names[0]
                    break
        except Exception:
            continue
    _ui_font_family._family = family or "Microsoft YaHei"
    return _ui_font_family._family


class Palette:
    def __init__(self, key, name, bg, card, border, hi, mid, low, accent, glow=None):
        self.key = key
        self.name = name
        self.bg = QColor(bg)
        self.card = QColor(card)
        self.border = QColor(border)
        self.hi = QColor(hi)
        self.mid = QColor(mid)
        self.low = QColor(low)
        self.accent = QColor(accent)
        self.glow = QColor(glow) if glow else None


INK = Palette(
    "ink", "深夜水墨",
    bg="#14181F", card="#1B2129", border="#39434F",
    hi="#EDF1F4", mid="#A7B2BE", low="#6C7783", accent="#E8C25A",
)
PAPER = Palette(
    "paper", "宣纸森系",
    bg="#F2EDE2", card="#FBF7EE", border="#CFC5AE",
    hi="#2B2A27", mid="#6B6558", low="#9C9483", accent="#2F5D50",
)
SPIRIT = Palette(
    "spirit", "灵质空间",
    bg="#0C161D", card="#122430", border="#3E7F86",
    hi="#DEF4F2", mid="#8FB9BC", low="#5C8489", accent="#7BE3DC", glow="#3FD3C8",
)


def draw_cat(p: QPainter, cx: float, base_y: float, scale: float, pal: Palette, alpha=255):
    """坐着的黑猫剪影：身体 + 头 + 耳朵 + 大眼 + 卷尾。"""
    p.save()
    p.translate(cx, base_y)
    p.scale(scale, scale)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    if pal.key == "paper":
        body_color = QColor(34, 32, 30, alpha)
        rim = QColor(0, 0, 0, 0)
    else:
        body_color = QColor(10, 12, 16, alpha)
        rim = QColor(180, 205, 215, 46)      # 暗底上给一圈微光，猫不至于糊掉

    # 尾巴（先画，压在身体后面）
    tail = QPainterPath()
    tail.moveTo(22, -16)
    tail.cubicTo(52, -24, 56, -56, 36, -66)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(body_color, 11, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawPath(tail)

    # 身体：上窄下宽的坐姿
    body = QPainterPath()
    body.moveTo(-23, 2)
    body.cubicTo(-30, -32, -23, -58, -11, -68)
    body.lineTo(11, -68)
    body.cubicTo(23, -58, 30, -32, 23, 2)
    body.closeSubpath()

    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(body_color))
    p.drawPath(body)

    # 头
    head_c = QPointF(0, -92)
    head_r = 31
    p.drawEllipse(head_c, head_r, head_r * 0.94)

    # 耳朵
    for sign in (-1, 1):
        ear = QPainterPath()
        ear.moveTo(sign * 26, -108)
        ear.lineTo(sign * 31, -132)
        ear.lineTo(sign * 7, -117)
        ear.closeSubpath()
        p.drawPath(ear)

    if rim.alpha():
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(rim, 1.6))
        p.drawPath(body)
        p.drawEllipse(head_c, head_r, head_r * 0.94)

    # 眼睛：金色大眼 + 竖瞳 + 高光
    for sign in (-1, 1):
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(240, 197, 74))
        p.drawEllipse(QPointF(sign * 12, -92), 9, 11)
        p.setBrush(QColor(24, 20, 16))
        p.drawEllipse(QPointF(sign * 12, -92), 3.4, 6.4)
        p.setBrush(QColor(255, 255, 255, 230))
        p.drawEllipse(QPointF(sign * 12 - 3, -96), 2.4, 2.6)

    # 胡须
    p.setPen(QPen(QColor(255, 255, 255, 60), 1.3))
    for sign in (-1, 1):
        for dy in (-4, 3):
            p.drawLine(QPointF(sign * 20, -84 + dy), QPointF(sign * 42, -88 + dy))
    p.restore()


def draw_heart(p: QPainter, x: float, y: float, size: float, color: QColor, filled: bool):
    path = QPainterPath()
    path.moveTo(x, y + size * 0.35)
    path.cubicTo(x - size * 0.55, y - size * 0.1, x - size * 0.3, y - size * 0.55, x, y - size * 0.2)
    path.cubicTo(x + size * 0.3, y - size * 0.55, x + size * 0.55, y - size * 0.1, x, y + size * 0.35)
    p.setPen(QPen(color, 1.2))
    p.setBrush(QBrush(color) if filled else Qt.BrushStyle.NoBrush)
    p.drawPath(path)


def draw_card(p: QPainter, pal: Palette):
    # 背景
    p.fillRect(QRectF(0, 0, W, H), pal.bg)
    if pal.key == "ink":
        # 宣纸颗粒 + 一轮淡月
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(232, 236, 240, 8))
        for i in range(180):
            x = (i * 73) % W
            y = (i * 137) % H
            p.drawEllipse(QRectF(x, y, 1.6, 1.6))
        p.setBrush(QColor(232, 236, 240, 14))
        p.drawEllipse(QRectF(228, 34, 58, 58))
    elif pal.key == "paper":
        p.setPen(QPen(QColor(120, 110, 92, 16), 1))
        for i in range(26):
            y = 8 + i * 16
            p.drawLine(QPointF(14, y), QPointF(W - 14, y + (i % 3) - 1))
    else:
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(Qt.PenStyle.NoPen)
        for i in range(60):
            x = (i * 53) % W
            y = (i * 97) % (H - 40)
            a = 26 + (i * 7) % 40
            p.setBrush(QColor(pal.accent.red(), pal.accent.green(), pal.accent.blue(), a))
            p.drawEllipse(QRectF(x, y, 2.2, 2.2))

    # 角色
    draw_cat(p, W / 2, CARD_TOP - 2, 0.92, pal)

    card = QRectF(10, CARD_TOP, W - 20, H - CARD_TOP - 14)

    # 卡片底 + 边框
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setPen(QPen(pal.border, 1))
    p.setBrush(pal.card)
    p.drawRoundedRect(card, 14, 14)

    if pal.key == "spirit" and pal.glow:
        # 内发光边
        p.setPen(QPen(QColor(pal.glow.red(), pal.glow.green(), pal.glow.blue(), 70), 3))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(card.adjusted(3, 3, -3, -3), 11, 11)
    if pal.key == "ink":
        # 手绘墨线：四角小笔触
        p.setPen(QPen(QColor(pal.accent.red(), pal.accent.green(), pal.accent.blue(), 120), 1.6))
        for (cx, cy, dx, dy) in (
            (card.left() + 10, card.top() + 10, 1, 1),
            (card.right() - 10, card.top() + 10, -1, 1),
            (card.left() + 10, card.bottom() - 10, 1, -1),
            (card.right() - 10, card.bottom() - 10, -1, -1),
        ):
            p.drawLine(QPointF(cx, cy), QPointF(cx + 14 * dx, cy + 3 * dy))
            p.drawLine(QPointF(cx, cy), QPointF(cx + 3 * dx, cy + 14 * dy))

    left = card.left() + 20
    top = card.top() + 16

    family = _ui_font_family()
    f_date = QFont(family)
    f_date.setPixelSize(11)
    f_small = QFont(family)
    f_small.setPixelSize(11)
    f_time = QFont("Consolas")
    f_time.setPixelSize(34)
    f_time.setWeight(QFont.Weight.DemiBold)

    # 日期行
    p.setFont(f_date)
    p.setPen(pal.mid)
    p.drawText(QPointF(left, top + 9), "周五 · 11月27日")

    # 天气（右上）
    cloud_c = QPointF(card.right() - 72, top + 3)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(pal.mid.red(), pal.mid.green(), pal.mid.blue(), 170))
    p.drawEllipse(QPointF(cloud_c.x() - 6, cloud_c.y() + 2), 4.4, 4.4)
    p.drawEllipse(QPointF(cloud_c.x(), cloud_c.y() - 1), 6.0, 6.0)
    p.drawEllipse(QPointF(cloud_c.x() + 6, cloud_c.y() + 2), 4.4, 4.4)
    p.drawRoundedRect(QRectF(cloud_c.x() - 10, cloud_c.y() + 2, 20, 4), 2, 2)
    p.setFont(f_small)
    p.drawText(QRectF(card.right() - 60, top - 8, 40, 18),
               int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), "14°")

    # 说明
    p.setFont(f_small)
    p.setPen(pal.low)
    p.drawText(QPointF(left, top + 36), "距离下班")

    # 时间
    p.setFont(f_time)
    p.setPen(pal.hi)
    p.drawText(QPointF(left - 2, top + 74), "03:21:11")

    # 爱心
    p.setFont(f_small)
    hy = top + 96
    for i in range(5):
        draw_heart(p, left + 7 + i * 20, hy, 14, pal.accent if i < 4 else pal.low, i < 4)
    p.setPen(pal.mid)
    p.drawText(QPointF(left + 108, hy + 4), "剩 1 小时 12 分")

    # 久坐
    sy = hy + 26
    p.setPen(pal.low)
    p.drawText(QPointF(left, sy + 4), "久坐")
    bar = QRectF(left + 34, sy - 3, 150, 6)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(pal.low.red(), pal.low.green(), pal.low.blue(), 60))
    p.drawRoundedRect(bar, 3, 3)
    p.setBrush(pal.accent)
    p.drawRoundedRect(QRectF(bar.left(), bar.top(), bar.width() * 0.4, bar.height()), 3, 3)
    p.setPen(pal.mid)
    p.drawText(QPointF(left + 192, sy + 4), "18/45")

    # 水杯（右侧）
    cup = QRectF(card.right() - 58, sy - 36, 26, 32)
    p.setPen(QPen(pal.accent, 1.6))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRoundedRect(QRectF(cup.left(), cup.top(), cup.width(), cup.height() - 4), 3, 3)
    p.drawArc(QRectF(cup.right() - 5, cup.top() + 8, 14, 14), -90 * 16, 180 * 16)
    # 水位
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(pal.accent.red(), pal.accent.green(), pal.accent.blue(), 70))
    p.drawRoundedRect(QRectF(cup.left() + 2, cup.top() + 15, cup.width() - 4,
                             cup.height() - 21), 2, 2)


def render(pal: Palette) -> QImage:
    img = QImage(W, H, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    draw_card(p, pal)
    p.end()
    return img


def sheet(pals: list[Palette], path: str) -> None:
    pad, gap, label_h = 26, 26, 46
    w = pad * 2 + len(pals) * W + (len(pals) - 1) * gap
    h = pad * 2 + H + label_h
    canvas = QImage(w, h, QImage.Format_RGB32)
    canvas.fill(QColor("#0A0C10"))
    p = QPainter(canvas)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    name_font = QFont(_ui_font_family())
    name_font.setPixelSize(15)
    name_font.setWeight(QFont.Weight.DemiBold)
    for i, pal in enumerate(pals):
        x = pad + i * (W + gap)
        p.drawImage(x, pad, render(pal))
        p.setFont(name_font)
        p.setPen(QColor("#E9EDF2"))
        p.drawText(QRectF(x, pad + H + 12, W, 20),
                   int(Qt.AlignmentFlag.AlignHCenter), f"{i + 1}. {pal.name}")
    p.end()
    canvas.save(path)


if __name__ == "__main__":
    from PySide6.QtGui import QGuiApplication

    app = QGuiApplication(sys.argv[:1])   # 没有它，QImage 画字会直接崩
    out = sys.argv[1] if len(sys.argv) > 1 else "preview_xiaohei.png"
    sheet([INK, PAPER, SPIRIT], out)
    print("saved", out)
