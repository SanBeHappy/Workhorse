"""《罗小黑战记 2》意向的窗口预览：只画卡片本体，不带角色。

四套方向分别取电影里的视觉符号：
  1 灵质空间 —— 青绿灵光、水墨留白、漂浮光点
  2 流石会馆 —— 榫卯结构、飞檐曲线、符咒金线、灯笼暖光
  3 粤东会馆 —— 宣纸米白、朱红印章、早茶暖雾
  4 都市灵质 —— 霓虹青绿、HUD 边框、网格底纹

图形全部自绘，不含官方素材。用法：
    QT_QPA_PLATFORM=offscreen .venv\\Scripts\\python.exe tools/preview_window.py out.png
"""

from __future__ import annotations

import math
import sys

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QImage, QLinearGradient, QPainter, QPainterPath, QPen

CARD_W, CARD_H = 304, 192
SCALE = 2                      # 出图放大 2 倍，看细节


def ui_font() -> str:
    family = getattr(ui_font, "_f", None)
    if family:
        return family
    for path in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf"):
        try:
            ids = QFontDatabase.addApplicationFont(path)
            names = QFontDatabase.applicationFontFamilies(ids) if ids else []
            if names:
                ui_font._f = names[0]
                return names[0]
        except Exception:
            continue
    ui_font._f = "Microsoft YaHei"
    return ui_font._f


class Look:
    def __init__(self, key, name, note, bg1, bg2, card, border, hi, mid, low, accent, accent2):
        self.key, self.name, self.note = key, name, note
        self.bg1, self.bg2 = QColor(bg1), QColor(bg2)
        self.card, self.border = QColor(card), QColor(border)
        self.hi, self.mid, self.low = QColor(hi), QColor(mid), QColor(low)
        self.accent, self.accent2 = QColor(accent), QColor(accent2)


SPIRIT = Look(
    "spirit", "灵质空间", "青绿灵光 · 水墨留白",
    "#0A1F1D", "#050D0C", "#0C2422", "#2F7F6F",
    "#E8FBF4", "#8FC9BC", "#5C8E86", "#6FE3B6", "#E8C25A",
)
HALL = Look(
    "hall", "流石会馆", "榫卯飞檐 · 符咒金线",
    "#1B140F", "#0D0907", "#241B13", "#6B4B2E",
    "#F5E3C8", "#C3A582", "#8A7256", "#D9A05B", "#5E9C86",
)
TEAHOUSE = Look(
    "tea", "粤东会馆", "宣纸米白 · 朱红印章",
    "#F2EADA", "#E7DCC6", "#FBF6EA", "#C7B79A",
    "#2C2A26", "#6D6555", "#A09480", "#B4462F", "#3E6B52",
)
NEON = Look(
    "neon", "都市灵质", "霓虹青绿 · HUD 边框",
    "#0A0E18", "#060910", "#101826", "#2AE0C8",
    "#DDFBF5", "#86B7C4", "#5A7E8C", "#2AE0C8", "#FF5FA2",
)


def heart(p: QPainter, x: float, y: float, size: float, color: QColor, filled: bool):
    path = QPainterPath()
    path.moveTo(x, y + size * 0.35)
    path.cubicTo(x - size * 0.55, y - size * 0.1, x - size * 0.3, y - size * 0.55, x, y - size * 0.2)
    path.cubicTo(x + size * 0.3, y - size * 0.55, x + size * 0.55, y - size * 0.1, x, y + size * 0.35)
    p.setPen(QPen(color, 1.2))
    p.setBrush(color if filled else Qt.BrushStyle.NoBrush)
    p.drawPath(path)


def brush_stroke(p: QPainter, rect: QRectF, color: QColor, progress: float):
    """毛笔味儿的进度条：起笔重、收笔挑。"""
    y = rect.center().y()
    path = QPainterPath()
    path.moveTo(rect.left(), y + 1)
    path.quadTo(rect.left() + rect.width() * 0.45, y - 2.2, rect.left() + rect.width() * progress, y + 0.6)
    pen = QPen(color, 3.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    p.drawPath(path)


# ---------------------------------------------------------------- 背景与框


def paint_background(p: QPainter, look: Look):
    grad = QLinearGradient(0, 0, CARD_W * 0.6, CARD_H)
    grad.setColorAt(0, look.bg1)
    grad.setColorAt(1, look.bg2)
    p.fillRect(QRectF(0, 0, CARD_W, CARD_H), grad)

    if look.key == "spirit":
        p.setPen(Qt.PenStyle.NoPen)
        for i in range(90):
            x = (i * 47) % CARD_W
            y = (i * 83) % CARD_H
            alpha = 12 + (i * 5) % 26
            p.setBrush(QColor(look.accent.red(), look.accent.green(), look.accent.blue(), alpha))
            p.drawEllipse(QRectF(x, y, 1.6, 1.6))
        # 水墨晕染
        for cx, cy, r, a in ((44, 150, 46, 16), (250, 46, 54, 12), (160, 182, 40, 10)):
            g = QColor(look.accent.red(), look.accent.green(), look.accent.blue(), a)
            p.setBrush(g)
            p.drawEllipse(QPointF(cx, cy), r, r * 0.62)
    elif look.key == "hall":
        p.setPen(QPen(QColor(255, 214, 160, 10), 1))
        for i in range(18):
            x = 6 + i * 17
            p.drawLine(QPointF(x, 0), QPointF(x - 4, CARD_H))
        # 灯笼暖光
        for cx, cy in ((150, 96), (58, 150)):
            g = QColor(255, 170, 90, 22)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(g)
            p.drawEllipse(QPointF(cx, cy), 30, 30)
    elif look.key == "tea":
        p.setPen(QPen(QColor(120, 104, 78, 14), 1))
        for i in range(14):
            y = 8 + i * 14
            p.drawLine(QPointF(0, y), QPointF(CARD_W, y + (i % 3) - 1))
    else:
        p.setPen(QPen(QColor(42, 224, 200, 12), 1))
        for x in range(0, CARD_W, 22):
            p.drawLine(QPointF(x, 0), QPointF(x, CARD_H))
        for y in range(0, CARD_H, 22):
            p.drawLine(QPointF(0, y), QPointF(CARD_W, y))


def paint_frame(p: QPainter, look: Look, card: QRectF):
    """四种框：灵光笔触 / 木质双线 / 宣纸双框 / 霓虹 HUD。"""
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setBrush(Qt.BrushStyle.NoBrush)

    if look.key == "spirit":
        p.setPen(QPen(QColor(31, 96, 84, 220), 1.2))
        p.setBrush(QColor(12, 36, 34, 235))
        p.drawRoundedRect(card, 14, 14)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(111, 227, 182, 80), 2.6))
        p.drawRoundedRect(card.adjusted(3, 3, -3, -3), 11, 11)
        for cx, cy, dx in ((card.left() + 14, card.top() + 15, 1),
                           (card.right() - 14, card.top() + 15, -1)):
            p.setPen(QPen(QColor(111, 227, 182, 170), 1.7))
            p.drawLine(QPointF(cx, cy), QPointF(cx + 10 * dx, cy + 1.2))
            p.drawLine(QPointF(cx, cy), QPointF(cx + 1.2 * dx, cy + 10))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(232, 194, 90, 170))
            p.drawEllipse(QPointF(cx + 5 * dx, cy + 5), 1.2, 1.2)

    elif look.key == "hall":
        p.setPen(QPen(QColor(107, 75, 46), 1.4))
        p.setBrush(QColor(36, 27, 19, 240))
        p.drawRoundedRect(card, 10, 10)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(217, 160, 91, 70), 1))
        p.drawRoundedRect(card.adjusted(5, 5, -5, -5), 7, 7)
        for cx, cy, sx, sy in (
            (card.left() + 16, card.top() + 16, 1, 1),
            (card.right() - 16, card.top() + 16, -1, 1),
            (card.left() + 16, card.bottom() - 16, 1, -1),
            (card.right() - 16, card.bottom() - 16, -1, -1),
        ):
            p.setPen(QPen(QColor(217, 160, 91, 150), 1.4))
            p.drawLine(QPointF(cx, cy), QPointF(cx + 10 * sx, cy))
            p.drawLine(QPointF(cx + 10 * sx, cy), QPointF(cx + 10 * sx, cy + 10 * sy))

    elif look.key == "tea":
        p.setPen(QPen(QColor(199, 183, 154), 1.2))
        p.setBrush(QColor(251, 246, 234))
        p.drawRoundedRect(card, 8, 8)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(180, 70, 47, 80), 1))
        p.drawRoundedRect(card.adjusted(4, 4, -4, -4), 5, 5)
        seal = QRectF(card.right() - 34, card.bottom() - 34, 22, 22)
        p.setPen(QPen(QColor(180, 70, 47, 210), 1.4))
        p.setBrush(QColor(180, 70, 47, 16))
        p.drawRect(seal)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(180, 70, 47, 190), 1.2))
        p.drawLine(QPointF(seal.center().x(), seal.top() + 4), QPointF(seal.center().x(), seal.bottom() - 4))
        p.drawLine(QPointF(seal.left() + 4, seal.center().y()), QPointF(seal.right() - 4, seal.center().y()))

    else:
        p.setPen(QPen(QColor(42, 224, 200, 150), 1.3))
        p.setBrush(QColor(16, 24, 38, 240))
        p.drawRoundedRect(card, 6, 6)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(42, 224, 200, 55), 4))
        p.drawRoundedRect(card.adjusted(2, 2, -2, -2), 5, 5)
        p.setPen(QPen(QColor(42, 224, 200, 200), 1.6))
        for cx, cy, sx, sy in (
            (card.left() + 14, card.top() + 14, 1, 1),
            (card.right() - 14, card.top() + 14, -1, 1),
            (card.left() + 14, card.bottom() - 14, 1, -1),
            (card.right() - 14, card.bottom() - 14, -1, -1),
        ):
            p.drawLine(QPointF(cx, cy), QPointF(cx + 12 * sx, cy))
            p.drawLine(QPointF(cx, cy), QPointF(cx, cy + 12 * sy))


def paint_content(p: QPainter, look: Look, card: QRectF):
    left = card.left() + 26
    top = card.top() + 20
    family = ui_font()

    f_small = QFont(family)
    f_small.setPixelSize(11)
    f_time = QFont("Consolas") if look.key in ("neon", "spirit") else QFont(family)
    f_time.setPixelSize(34)
    f_time.setWeight(QFont.Weight.DemiBold)

    p.setFont(f_small)
    p.setPen(look.mid)
    p.drawText(QPointF(left, top + 8), "周五 · 11月27日")

    # 天气
    cloud_c = QPointF(card.right() - 62, top + 2)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(look.mid.red(), look.mid.green(), look.mid.blue(), 170))
    p.drawEllipse(QPointF(cloud_c.x() - 6, cloud_c.y() + 2), 4.4, 4.4)
    p.drawEllipse(QPointF(cloud_c.x(), cloud_c.y() - 1), 6.0, 6.0)
    p.drawEllipse(QPointF(cloud_c.x() + 6, cloud_c.y() + 2), 4.4, 4.4)
    p.drawRoundedRect(QRectF(cloud_c.x() - 10, cloud_c.y() + 2, 20, 4), 2, 2)
    p.setPen(look.mid)
    p.drawText(QRectF(card.right() - 50, top - 9, 44, 18),
               int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), "28°")

    # 说明
    p.setFont(f_small)
    p.setPen(QColor(look.mid.red(), look.mid.green(), look.mid.blue(), 210))
    p.drawText(QPointF(left, top + 34), "距离下班")

    # 时间
    p.setFont(f_time)
    p.setPen(look.hi)
    p.drawText(QPointF(left - 2, top + 72), "03:21:11")

    # 爱心
    hy = top + 94
    for i in range(5):
        heart(p, left + 7 + i * 20, hy, 14, look.accent if i < 4 else look.low, i < 4)
    p.setFont(f_small)
    p.setPen(look.mid)
    p.drawText(QPointF(left + 108, hy + 4), "剩 1 小时 12 分")

    # 久坐
    sy = hy + 24
    p.setPen(look.low)
    p.drawText(QPointF(left, sy + 4), "久坐")
    bar = QRectF(left + 34, sy - 3, 150, 6)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(look.low.red(), look.low.green(), look.low.blue(), 55))
    p.drawRoundedRect(bar, 3, 3)
    if look.key == "spirit":
        brush_stroke(p, bar, look.accent, 0.4)
    else:
        p.setBrush(look.accent)
        p.drawRoundedRect(QRectF(bar.left(), bar.top(), bar.width() * 0.4, bar.height()), 3, 3)
    p.setPen(look.mid)
    p.drawText(QPointF(left + 192, sy + 4), "18/45")

    # 水杯
    cup = QRectF(card.right() - 50, sy - 36, 24, 30)
    p.setPen(QPen(look.accent, 1.6))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRoundedRect(QRectF(cup.left(), cup.top(), cup.width(), cup.height() - 4), 3, 3)
    p.drawArc(QRectF(cup.right() - 5, cup.top() + 7, 13, 13), -90 * 16, 180 * 16)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(look.accent.red(), look.accent.green(), look.accent.blue(), 70))
    p.drawRoundedRect(QRectF(cup.left() + 2, cup.top() + 13, cup.width() - 4,
                             cup.height() - 19), 2, 2)


def render(look: Look) -> QImage:
    img = QImage(int(CARD_W * SCALE), int(CARD_H * SCALE), QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.scale(SCALE, SCALE)
    paint_background(p, look)
    card = QRectF(10, 10, CARD_W - 20, CARD_H - 20)
    paint_frame(p, look, card)
    paint_content(p, look, card)
    p.end()
    return img


def sheet(looks: list[Look], path: str):
    cols, pad, gap, label_h = 2, 30, 26, 58
    tile_w = CARD_W * SCALE
    tile_h = CARD_H * SCALE
    w = pad * 2 + cols * tile_w + (cols - 1) * gap
    rows = math.ceil(len(looks) / cols)
    h = pad * 2 + rows * (tile_h + label_h) + (rows - 1) * gap
    canvas = QImage(w, h, QImage.Format_RGB32)
    canvas.fill(QColor("#080A0E"))
    p = QPainter(canvas)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    name_font = QFont(ui_font())
    name_font.setPixelSize(20)
    name_font.setWeight(QFont.Weight.DemiBold)
    note_font = QFont(ui_font())
    note_font.setPixelSize(15)
    for i, look in enumerate(looks):
        row, col = divmod(i, cols)
        x = pad + col * (tile_w + gap)
        y = pad + row * (tile_h + label_h + gap)
        p.drawImage(x, y, render(look))
        p.setFont(name_font)
        p.setPen(QColor("#E9EDF2"))
        p.drawText(QRectF(x, y + tile_h + 8, tile_w, 24),
                   int(Qt.AlignmentFlag.AlignHCenter), f"{i + 1}. {look.name}")
        p.setFont(note_font)
        p.setPen(QColor("#8B95A5"))
        p.drawText(QRectF(x, y + tile_h + 34, tile_w, 20),
                   int(Qt.AlignmentFlag.AlignHCenter), look.note)
    p.end()
    canvas.save(path)


if __name__ == "__main__":
    from PySide6.QtGui import QGuiApplication

    app = QGuiApplication(sys.argv[:1])
    out = sys.argv[1] if len(sys.argv) > 1 else "preview_window.png"
    sheet([SPIRIT, HALL, TEAHOUSE, NEON], out)
    print("saved", out)
