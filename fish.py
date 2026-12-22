"""DeepSeek「蓝色大肥鱼」Q 版形象（多帧图片驱动版）。

素材位于 assets/char/，每个槽位是一组帧：
- `{key}.png` 首帧、`{key}_f2/_f3…` 段内后续帧、`{key}_b.png` 紧跟其后的补间帧
- 播放序列由 `char_theme.chain(key)` 按序给出（见 char_theme 多帧解析）

角色不是独立窗口——由 MainCard 在自绘时先画角色、再画卡片，
于是角色的下半身被卡片自然挡住，形成「从窗口后面抱住窗口」的效果。
"""

from __future__ import annotations

import math
import random
import sys
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPixmap

import char_theme

# ---------------------------------------------------------------- 资源

CHAR_BOX = 188.0          # 角色绘制方框边长（素材是正方形）
CHAR_TOP = 2.0            # 方框在窗口里的顶部 y

IDLE_EXPR = "14_cheek"      # 平常就趴在窗口上托腮

# 长按拎起：按住 3 秒，随机给一张「被拎起来」的表情
LIFT_FRAMES = (
    "19_shock",     # 炸毛：刚被拎起来
    "20_struggle",  # 挣扎：拎在半空乱蹬
    "21_angry",     # 恼火：抱臂鼓腮
    "22_blank",     # 发呆：放弃挣扎
)
LIFT_HOLD = 3.0
LIFT_STEP = 0.4          # 情绪线每帧 0.4 秒（19 → … → 22，约 3.6 秒走到发呆）
LIFT_SWAY_STEP = 0.55    # 到发呆后：22_blank ↔ 22_blank_f2 来回

# 久坐提醒：第 1/2/3+ 次分别用不同表情，每次都停 3 秒
SIT_EXPRS = ("05_wave", "01_angry", "02_confused")
SIT_HOLD = 3.0

# 待机表情：随时间递进，鼠标移上来打断一次
IDLE_SOFT_EXPR = "18_lean"     # 5 分钟没人理
IDLE_LONG_EXPR = "16_nap"      # 20 分钟没人理
HOVER_EXPR = "17_wow"          # 鼠标移到角色身上
IDLE_SOFT_AFTER = 300.0        # 5 分钟
IDLE_LONG_AFTER = 1200.0       # 20 分钟
HOVER_HOLD = 5.0               # 鼠标停留时显示 5 秒，然后重新开始

# 多帧：每个槽位的播放序列由 char_theme.chain(key) 给出（槽位内 _f2/_f3 + 紧随的 _b 补间）
IDLE_STEP = {"14_cheek": 0.9, "18_lean": 0.9, "16_nap": 1.1}   # 待机三组每帧时长
HOVER_STEP = 0.4           # 17_wow 三帧

SIT_STEP = {"05_wave": 0.3, "01_angry": 0.34, "02_confused": 0.45}
LAUGH_STEP = 0.45          # 06_laugh 四帧：站举 → 腾空 → 蹲下 → 站起

MEAL_EARLY = ("31_cook", "32_scoop", "33_serve")     # 开锅 → 盛饭 → 捧盆
MEAL_LATE = ("34_feast", "35_eat", "36_full")        # 端盆 → 开吃 → 吃饱
MEAL_EARLY_STEP = 1.2      # 前段 6 帧（含补间）一轮 7.2 秒
MEAL_LATE_STEP = 0.95      # 后段 6 帧一轮 5.7 秒
MEAL_SWITCH = 120.0        # 午休开始 2 分钟后切换

DRINK_FRAMES = (
    "37_hold_cup",
    "38_raise",
    "39_sip",
    "40_gulp",
    "41_ahh",
    "42_done",
)
DRINK_STEP = 0.27      # 连补间共 11 帧，一轮约 3 秒

DURATION = {
    "hop": LAUGH_STEP * 4,
    "wave": 2.6,
    "lift": LIFT_HOLD,
    "drink": DRINK_STEP * 11,
}

# 个别帧需要整体偏移，免得关键部位被卡片切掉
EXPR_OFFSET = {
    "09_faceplant": -20.0,   # 趴地时把脸抬出来
    "08_tumble": -6.0,
}

# 拖动时间线：07 只有 F1（原地停 1.4s）→ 前扑 → 08 越倒越平 → 俯冲 → 09 落地停住
DRAG_FRAMES = ("07_stumble", "08_tumble", "09_faceplant")
DRAG_TIMELINE = (
    (0.0, "07_stumble"),
    (1.4, "07_stumble_b"),
    (1.7, "08_tumble"),
    (2.0, "08_tumble_f2"),
    (2.3, "08_tumble_f3"),
    (2.9, "08_tumble_b"),
    (3.2, "09_faceplant"),
    (3.6, "09_faceplant_f2"),
    (4.0, "09_faceplant_f3"),
)
DRAG_TAIL_KEY = "09_faceplant"   # 落到这一段就停在原地 5 秒
DRAG_HOLD = 5.0


def _heart_path(size: float) -> QPainterPath:
    path = QPainterPath()
    path.moveTo(0, size * 0.42)
    path.cubicTo(-size * 0.62, -size * 0.1, -size * 0.34, -size * 0.62, 0, -size * 0.22)
    path.cubicTo(size * 0.34, -size * 0.62, size * 0.62, -size * 0.1, 0, size * 0.42)
    return path


@dataclass
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    life: float
    total: float
    kind: str
    size: float
    spin: float = 0.0


class FishState:
    """小肥鱼状态机：表情、动作变换、拖拽反应、粒子。"""

    def __init__(self, theme_id: str = char_theme.BUILTIN_ID) -> None:
        self.theme_id = char_theme.BUILTIN_ID
        self.frames: dict[str, QPixmap] = {}
        self.idle_expr = IDLE_EXPR
        self.expr = IDLE_EXPR
        self.t = 0.0
        self.action: str | None = None
        self.action_start = 0.0
        self.action_duration = 1.0
        self.action_seq: list[str] = []
        self.action_step = 0.2
        self.action_loop = False
        self.particles: list[Particle] = []
        self.happy = 0.0

        self.meal = False
        self.meal_start = 0.0
        self.dragging = False
        self.drag_t = 0.0
        self._idle_since = 0.0        # 这轮待机从什么时候开始算
        self._hover_until = 0.0       # 鼠标停留表情到期时间
        self._hover_since = 0.0       # 鼠标停留从什么时候开始
        self._drag_hold_until = 0.0   # 拖飞帧的 5 秒停留到期时间
        self._lifting = False         # 被拎在手里（松手才放下来）
        self._lift_start = 0.0        # 被拎起来的起点（情绪线按这个走帧）
        self.use_theme(theme_id)

    def use_theme(self, theme_id: str) -> None:
        """切换角色主题。帧集换了，正在播放的动作作废。"""
        frames = char_theme.load_frames(theme_id)
        if not frames:                 # 素材全丢时保留旧图，别黑屏
            return
        self.theme_id = char_theme.resolve(theme_id)
        self.frames = frames

        self.action = None             # 播到一半的动作作废，避免帧映射错位
        self.happy = 0.0
        self.particles.clear()
        # dragging 不动：卡片那边 _drag_offset 还在，擅自复位会状态错步

        if self.idle_expr not in frames:
            self.idle_expr = IDLE_EXPR if IDLE_EXPR in frames else next(iter(frames), "")
        if not self.dragging:
            self.expr = self._meal_frame() if self.meal else self.idle_expr

    # ------------------------------------------------------------ 驱动

    def tick(self, dt: float) -> None:
        self.t += dt

        # 动作（久坐提醒 / 下班蹦跳 / 喝水）：按帧序列播放
        if self.action:
            elapsed = self.t - self.action_start
            if self.action_seq:
                index = int(elapsed / max(0.01, self.action_step))
                if self.action_loop:
                    index %= len(self.action_seq)
                else:
                    index = min(len(self.action_seq) - 1, index)
                self.expr = self.action_seq[index]
            if elapsed >= self.action_duration:
                self.action = None

        # 被拎起：情绪线按时间走帧（炸毛 → 挣扎 → 恼火 → 发呆，之后发呆两帧来回）
        if self._lifting:
            self.expr = self._lift_frame(self.t - self._lift_start)

        if self.happy > 0:
            self.happy = max(0.0, self.happy - dt * 1.2)

        # 鼠标停留：显示 5 秒，到点后重新开始一轮待机
        if self._hover_until:
            if self.t < self._hover_until:
                if not self.action and not self.dragging:
                    self.expr = self._cycle(HOVER_EXPR, self.t - self._hover_since, HOVER_STEP)
            else:
                self._hover_until = 0.0
                self._idle_since = self.t

        # 拖飞帧：窗口停下 5 秒后回待机
        if self._drag_hold_until and not self.dragging and self.t >= self._drag_hold_until:
            self._drag_hold_until = 0.0
            self._idle_since = self.t

        if not self.action and not self.dragging and not self._hover_until and not self._lifting:
            if not self._drag_hold_until:
                self.expr = self._meal_frame() if self.meal else self._idle_frame()

        alive: list[Particle] = []
        for p in self.particles:
            p.life -= dt
            if p.life <= 0:
                continue
            if p.kind == "drop":
                p.vy += 210 * dt
                p.vx *= 0.985
            elif p.kind == "heart":
                p.vx *= 0.97
                p.vy *= 0.985
            p.x += p.vx * dt
            p.y += p.vy * dt
            alive.append(p)
        self.particles = alive

    def _idle_frame(self) -> str:
        """待机表情随时间递进：14 → 18（5 分钟）→ 16（20 分钟），各自循环播帧。"""
        waited = self.t - self._idle_since
        if waited >= IDLE_LONG_AFTER:
            key = IDLE_LONG_EXPR
        elif waited >= IDLE_SOFT_AFTER:
            key = IDLE_SOFT_EXPR
        else:
            key = IDLE_EXPR
        return self._cycle(key, self.t, IDLE_STEP.get(key, 0.6))

    # ------------------------------------------------------------ 多帧

    def _seq(self, key: str) -> list[str]:
        """槽位可播放的帧序列（槽位内 _f2/_f3 + 紧随的 _b 补间），只留已加载的。"""
        return [name for name in char_theme.chain(key) if name in self.frames]

    def _chain_all(self, keys) -> list[str]:
        out: list[str] = []
        for key in keys:
            out.extend(self._seq(key))
        return out

    def _cycle(self, key: str, elapsed: float, step: float) -> str:
        seq = self._seq(key) or [key]
        return seq[int(elapsed / max(0.01, step)) % len(seq)]

    def _drag_frame(self, elapsed: float) -> str:
        """拖动时间线：07 单帧 → 前扑 → 08 三帧 → 俯冲 → 09 三帧（停在最后）。"""
        frame = DRAG_TIMELINE[0][1]
        for at, name in DRAG_TIMELINE:
            if elapsed >= at and name in self.frames:
                frame = name
        return frame

    def hover_start(self) -> None:
        """光标刚移到角色身上：亮一下表情 17，停留 5 秒。"""
        if self.dragging or self._lifting:
            return
        self._hover_until = self.t + HOVER_HOLD
        self._hover_since = self.t
        self._drag_hold_until = 0.0
        self.expr = HOVER_EXPR

    def set_look(self, dx: float, dy: float) -> None:
        """素材表情固定，保留接口但不再使用。"""

    # ------------------------------------------------------------ 拖拽

    def begin_drag(self) -> None:
        self.dragging = True
        self.drag_t = 0.0
        self.action = None
        self._hover_until = 0.0
        self._drag_hold_until = 0.0
        self.expr = self._drag_frame(0.0)

    def drag_step(self, dx: float, dy: float, dt: float) -> None:
        if not self.dragging:
            return
        # 按拖动时长沿时间线切帧：07 单帧 → 前扑 → 08 三帧 → 俯冲 → 09 三帧，跟手速无关
        self.drag_t += dt
        self.expr = self._drag_frame(self.drag_t)

    def end_drag(self) -> None:
        if not self.dragging:
            return
        self.meal = False
        self.meal_start = 0.0
        self.dragging = False
        # 停在拖飞段：5 秒内窗口不再动就回待机（拖得短就直接回去）
        if self.expr in self._seq(DRAG_TAIL_KEY):
            self._drag_hold_until = self.t + DRAG_HOLD
        else:
            self._idle_since = self.t

    def set_meal(self, active: bool) -> None:
        """午休时段：开始吃饭。"""
        if active and not self.meal:
            self.meal_start = self.t
        self.meal = active

    def _meal_frame(self) -> str:
        elapsed = self.t - self.meal_start
        if elapsed < MEAL_SWITCH:
            seq = self._chain_all(MEAL_EARLY)
            step = MEAL_EARLY_STEP
        else:
            seq = self._chain_all(MEAL_LATE)
            step = MEAL_LATE_STEP
            elapsed -= MEAL_SWITCH
        if not seq:
            return self.expr
        return seq[int(elapsed / max(0.01, step)) % len(seq)]

    def lift(self) -> None:
        """长按 3 秒：被拎起来 —— 从炸毛演到发呆（11 帧情绪线），松手才放下。"""
        if self.dragging:
            return
        self.action = None
        self._lifting = True
        self._lift_start = self.t
        self._hover_until = 0.0
        self.expr = self._lift_frame(0.0)

    def _lift_frame(self, elapsed: float) -> str:
        """被拎起的情绪线：19 → 19_f2 → 19_b → 20 → … → 22，之后 22_blank ↔ 22_blank_f2 来回。"""
        seq = self._chain_all(LIFT_FRAMES)
        if not seq:
            return self.expr
        intro = max(0, len(seq) - 2)
        cut = intro * LIFT_STEP
        if intro and elapsed < cut:
            return seq[min(int(elapsed / LIFT_STEP + 1e-6), intro - 1)]
        tail = seq[-2:]
        return tail[int(max(0.0, elapsed - cut) / LIFT_SWAY_STEP + 1e-6) % len(tail)]

    def lift_release(self) -> None:
        """松手：放下来，回到待机（重新计时）。"""
        if not self._lifting:
            return
        self._lifting = False
        self._idle_since = self.t
        self.expr = self._meal_frame() if self.meal else IDLE_EXPR

    def sit_remind(self, count: int = 1) -> None:
        """久坐提醒：第 1 次招手，第 2 次生气，第 3 次之后一脸懵。"""
        index = max(0, min(len(SIT_EXPRS) - 1, int(count) - 1))
        key = SIT_EXPRS[index]
        self._start_action("wave", self._seq(key), SIT_STEP.get(key, 0.2), True, SIT_HOLD)

    def react(self, kind: str) -> None:
        """外部事件让角色做个反应：sit=起身提醒，drink=喝水，off=下班。"""
        if kind == "sit":
            self._start_action(
                "wave", self._seq("05_wave"), SIT_STEP["05_wave"], True, DURATION["wave"]
            )
        elif kind == "drink":
            seq = self._chain_all(DRINK_FRAMES)
            self._start_action("drink", seq, DRINK_STEP, False, DRINK_STEP * max(1, len(seq)))
        elif kind == "off":
            seq = self._seq("06_laugh")
            self._start_action(
                "hop", seq, LAUGH_STEP, False, max(DURATION["hop"], LAUGH_STEP * len(seq))
            )

    def _start_action(
        self, name: str, seq: list[str], step: float, loop: bool, duration: float
    ) -> None:
        """统一开一个动作：帧序列 + 每帧时长 + 是否循环 + 总时长。"""
        self.action = name
        self.action_start = self.t
        self.action_duration = duration
        self.action_seq = seq
        self.action_step = step
        self.action_loop = loop
        if seq:
            self.expr = seq[0]

    def _progress(self) -> float:
        if not self.action:
            return 0.0
        return max(0.0, min(1.0, (self.t - self.action_start) / self.action_duration))

    # ------------------------------------------------------------ 粒子

    def _spawn_hearts(self) -> None:
        for _ in range(7):
            self.particles.append(
                Particle(
                    x=random.uniform(-42, 42),
                    y=random.uniform(-56, -20),
                    vx=random.uniform(-16, 16),
                    vy=random.uniform(-50, -28),
                    life=1.1,
                    total=1.1,
                    kind="heart",
                    size=random.uniform(7, 11),
                )
            )

    def _spawn_drops(self) -> None:
        for _ in range(12):
            self.particles.append(
                Particle(
                    x=random.uniform(-4, 4),
                    y=-72,
                    vx=random.uniform(-26, 26),
                    vy=random.uniform(-92, -58),
                    life=1.3,
                    total=1.3,
                    kind="drop",
                    size=random.uniform(2.6, 5.2),
                )
            )

    def _spawn_sparks(self) -> None:
        for _ in range(6):
            angle = random.uniform(0, math.tau)
            radius = random.uniform(52, 70)
            self.particles.append(
                Particle(
                    x=math.cos(angle) * radius,
                    y=math.sin(angle) * radius,
                    vx=math.cos(angle) * 30,
                    vy=math.sin(angle) * 30,
                    life=0.7,
                    total=0.7,
                    kind="spark",
                    size=random.uniform(2.6, 4.6),
                    spin=random.uniform(-6, 6),
                )
            )

    # ------------------------------------------------------------ 绘制

    def draw(self, painter: QPainter, cx: float, cy: float) -> None:
        progress = self._progress()
        rot = 0.0
        sx = 1.0
        sy = 1.0
        dy = 0.0

        # 缩放只留给悬停反馈；呼吸的 ±1.4% 涨缩与上下浮动已移除（多帧动画播放时不再一胀一缩）
        hover = 1.04 if (self._hover_until and not self.dragging) else 1.0
        sx *= hover
        sy *= hover

        # 拖动（07~09 摔倒）不再叠加摇晃：帧本身已带倒入姿态，东倒西歪反而脏
        if self.action == "lift":
            rise = min(1.0, progress * 4.0)
            dy -= 14 * rise
            rot = 3.5 * math.sin(self.t * 9) * rise
        elif self.action == "wave":
            dy -= 2.5 * abs(math.sin(progress * math.pi * 2))
        elif self.action == "dizzy":
            rot = 7 * math.sin(progress * math.pi * 6) * (1 - progress * 0.5)

        self._draw_particles(painter, cx)

        pix = self.frames.get(self.expr)
        if pix is None or pix.isNull():
            return

        box = CHAR_BOX
        offset = EXPR_OFFSET.get(char_theme.frame_key(self.expr), 0.0)
        center_y = CHAR_TOP + box / 2 + dy + offset
        target = QRectF(
            cx - box * sx / 2,
            center_y - box * sy / 2,
            box * sx,
            box * sy,
        )

        painter.save()
        if rot:
            painter.translate(cx, center_y)
            painter.rotate(rot)
            painter.translate(-cx, -center_y)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        painter.drawPixmap(target, pix, QRectF(pix.rect()))
        painter.restore()

    def _draw_particles(self, painter: QPainter, cx: float) -> None:
        base = CHAR_TOP + CHAR_BOX / 2
        for p in self.particles:
            ratio = max(0.0, p.life / p.total)
            if p.kind == "heart":
                painter.setBrush(QColor(255, 122, 158, int(235 * ratio)))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.save()
                painter.translate(cx + p.x, base + p.y)
                painter.scale(ratio * 1.1, ratio * 1.1)
                painter.drawPath(_heart_path(p.size))
                painter.restore()
            elif p.kind == "drop":
                painter.setBrush(QColor(150, 205, 250, int(220 * ratio)))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawEllipse(
                    QPointF(cx + p.x, base + p.y), p.size * ratio, p.size * ratio
                )
            else:
                painter.setBrush(QColor(255, 228, 140, int(230 * ratio)))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.save()
                painter.translate(cx + p.x, base + p.y)
                painter.rotate(p.spin * (1 - ratio) * 40)
                painter.drawPath(_heart_path(p.size * ratio))
                painter.restore()
