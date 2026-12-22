# 角色逐帧动画提示词手册（Gemini 图生图）

「大肥鱼」现在 22 个动作槽位都只有**第 1 帧**。这份手册把每个动作拆成 3~4 帧的连贯动作，
并给出逐帧的完整 Gemini 提示词（**每帧一条，直接复制整块**）。

- 生成工具：Gemini 图像模型（图生图，拿对应槽位的现成图当参考）
- 成品规格与现有素材一致：**384 × 384、透明底 PNG、底边对齐**
- 已有分镜的两组（吃饭 31–36、喝水 37–42）不重新衍生，改为**补中间帧**

> 每条提示词都是自包含的：角色锁定 + 本帧变化 + 输出约束已经拼好，复制一个代码块就行。

---

## 一、先看这节：怎么用

### 1.1 每次的操作

1. **上传该动作的第 1 帧**（`assets/char/` 里现成的那张）作为参考图
2. 粘贴下面某个帧的完整提示词，生成
3. 检查：角色有没有被改、是不是只有描述的部位变了
4. 不对就重抽 —— 同一句多抽 2~3 次基本能出好的

> 补间帧（吃饭 / 喝水）**同时上传前后两张图**，提示词里已经写了「介于图 1 和图 2 之间」。

### 1.2 提示词的结构（知道就行，不用自己拼）

每块都是三段：

- **角色锁定**：`Keep the exact same character, art style, colours, line weight and framing as the attached reference image...`
- **本帧变化**：`Change only: ...`
- **输出约束**：`Square 1:1, keep the character at the same position and size as in the reference, flat pure white background (#FFFFFF)...`

### 1.3 后处理（必须做，否则动画会抖）

Gemini 出的是白底图、尺寸也不一定是 384，直接换上会跳。统一三步：

1. **抠白底**：从四个角做 flood fill 选中接近 #FFFFFF 的连通区域 → 反选 = 角色
   （**别用全局颜色阈值**，白色围裙、白色发带会被一起挖掉）
2. **整图缩放到 384×384**（等比）。不要对每帧单独裁 bbox 再缩放 ——
   起跳、下蹲这类帧的 bbox 高度不一样，单独缩会把这些动作抵消掉
3. **检查基线**：把同一套帧并排，看脚底 / 头顶是否在同一条线上；
   有偏移就在画布内平移，**不要单独缩放**

### 1.4 一致性不稳时

- 在某帧开头加一句：`Only change the part described below. Everything else must stay pixel-identical to the reference.`
- **4 格法**（同一套动作一致性最好）：让 Gemini 一次画 2×2 四格动作分解，再裁开：

```text
Create a 2x2 animation keyframe sheet of the SAME character as the attached reference, four consecutive poses of the same action: top-left = ..., top-right = ..., bottom-left = ..., bottom-right = ... . Keep the character identical in every panel: same size, same position, same art style. No borders, no gaps, no text or numbers. Square 1:1, flat pure white background (#FFFFFF).
```

- 先做**幅度最大的那一帧**当成第二个锚点，再拿它去做中间帧。
- **相邻两帧别只改程度词**：`higher` / `highest`、`a little more`、`slightly` 这类词 Gemini 分不出来，
  两帧会抽成几乎一样的图（`06_laugh` 的 F2 / F3 就踩过：都是"跳在半空 + 举手"，只有幅度差）。
  要换**轮廓级的姿态**（腾空 / 蹲下 / 站起，手在头侧 / 手过头顶），并用参照物写清差异：
  `above her ahoge`、`knees bent, body lowered`。

### 1.5 别用 left / right 写肢体（最容易踩的坑）

写 `手挥到另一侧` 时，如果写成 `swings across toward the other side`、`arm angled to the left`，
Gemini 会给一个**换一只手**（甚至整图镜像）的结果 —— 它分不清「画面左」和「角色的左」，
而「换边」最省力的实现就是换手。

正确写法是**只描述最终画面长什么样**，不用 left / right：

| 别写 | 改写成 |
|---|---|
| `the other side` / `swap` / `the other arm` | `the SAME arm`，并加一句 `not swapped` 兜底 |
| `to the left` / `to the right` | 用画面方位：`on the right side of the image` |
| `swings outward` | 用身体当参照物：`in front of the centre of her chin`、`by her skirt` |
| `the other leg`（换另一条腿） | 写清两条腿各自的状态：`in the reference the foot on the left side is planted ... now the foot on the right side is planted flat, the foot on the left side is lifted`（`07_stumble` 旧 F2 就踩过 —— 只说「另一条腿」，模型保持原样不动；那帧已删） |

> 移动类动作把「哪只手在哪、另一只手在哪」都写全（两只手各自的位置），模型就没有自由发挥的余地。

### 1.6 文件命名

| 文件 | 含义 |
|---|---|
| `14_cheek.png` | 第 1 帧 —— 现有文件，**不要改名** |
| `14_cheek_f2.png` | 第 2 帧 |
| `14_cheek_f3.png` | 第 3 帧 |
| `31_cook_b.png` | 插在 `31_cook` 和 `32_scoop` 之间的补间帧 |
| `07_stumble_b.png` | 跨槽位的过渡帧同样用**前一张**的 key 加 `_b`（07 → 08 之间） |
| `07_stumble_b_f2.png` | 同一处补间要放多张时：`_b` 自己就是第 1 张，后面 `_b_f2`、`_b_f3` 递增 |

规则一句话：**所有后缀都用「母名 + `_fN`」的加法** —— 槽位内是 `{key}_f2…`，补间内是 `{key}_b_f2…`，
`_b` 相当于"补间槽位的首帧"。单张补间不用改（还是 `{key}_b.png`）。

播放顺序按**数字**解析，不要按字符串排：`_f10` 的字符串序会排在 `_f2` 前面，帧多了会乱。

```
07_stumble → 07_stumble_b → 07_stumble_b_f2 → 07_stumble_b_f3 → 08_tumble
```

`char_theme` 已接入多帧：`chain(key)` 按这个命名规则把槽位内帧与 `_b` 补间拼成播放序列，`fish.py` 逐帧播。

---

## 二、动作总览

| 组 | 槽位 | 动作 | 现有 | 本手册生成 | 合计 | 播放 |
|---|---|---|---|---|---|---|
| 待机 | `14_cheek` | 托腮 | F1 | F2 F3 | 3 | 循环 |
| 待机 | `18_lean` | 倚靠 | F1 | F2 F3 | 3 | 循环 |
| 待机 | `16_nap` | 打盹 | F1 | F2 F3 F4 | 4 | 循环 |
| 待机 | `17_wow` | 惊叹 | F1 | F2 F3 | 3 | 单次 |
| 久坐 | `05_wave` | 招手 | F1 | F2 F3 | 3 | 循环 |
| 久坐 | `01_angry` | 生气 | F1 | F2 F3 | 3 | 循环 |
| 久坐 | `02_confused` | 困惑 | F1 | F2 F3 | 3 | 循环 |
| 下班 | `06_laugh` | 大笑 | F1 | F2 F3 F4 | 4 | 单次 |
| 拖动 | `07_stumble` → `08_tumble` → `09_faceplant` | 小碎步 → 踉跄 → 拖飞 | 3 张 | 6 张（4 段内 + 2 过渡） | 9 | 连续一条线 |
| 午休 | `31_cook` ~ `36_full` | 吃饭 | 6 帧 | 补 6 张 | 12 | 顺序 |
| 喝水 | `37_hold_cup` ~ `42_done` | 喝水 | 6 帧 | 补 5 张 | 11 | 顺序 |
| 拎起 | `19_shock` → `20_struggle` → `21_angry` → `22_blank` | 被拎起：炸毛 → 挣扎 → 恼火 → 发呆 | 4 张 | 段内 4 + 过渡 3 | 11 | 顺序（停在发呆） |

共 **42 张**。

---

## 三、待机组（趴桌沿构图）

> 这一组都是**半身趴在桌沿**：手肘 / 双手在画面底部，下半身被卡片上沿挡住。
> 改动集中在表情、头部、手和尾巴，**不要让她站起来**。

### 14_cheek · 托腮（默认待机）

**F1（现有）**：趴桌沿，双手托腮，眼睛睁大直视，嘴微张成小「o」，尾巴尖在右下。
**节奏**：F1 2.4s → F2 0.18s → F3 1.6s → 回到 F1

**F2 · 眨眼**（参考图：`14_cheek.png`）

```text
Keep the exact same character, art style, colours, line weight and framing as the attached reference image; do not redesign, do not change the camera angle, do not add or remove any accessory. Change only: her eyes closed in a soft blink (downward-curved eyelashes). Hands still cupping her cheeks, mouth still a small 'o', hair and tail unchanged. Square 1:1, keep the character at the same position and size as in the reference, flat pure white background (#FFFFFF), no shadow, no text, no watermark.
```

**F3 · 微笑 + 尾巴翘起**（参考图：`14_cheek.png`）

```text
Keep the exact same character, art style, colours, line weight and framing as the attached reference image; do not redesign, do not change the camera angle, do not add or remove any accessory. Change only: a small gentle closed-mouth smile instead of the 'o' mouth, eyes open and relaxed, the whale tail tip lifted slightly upward like a happy wag. Hands still cupping her cheeks. Square 1:1, keep the character at the same position and size as in the reference, flat pure white background (#FFFFFF), no shadow, no text, no watermark.
```

### 18_lean · 倚靠（5 分钟没人理）

**F1（现有）**：趴桌沿，单手撑着脸侧，头微微歪，眼神平静。
**节奏**：F1 2.5s → F2 2.0s → F3 1.5s → 回到 F1

**F2 · 更困了**（参考图：`18_lean.png`）

```text
Keep the exact same character, art style, colours, line weight and framing as the attached reference image; do not redesign, do not change the camera angle, do not add or remove any accessory. Change only: her head tilts a little further to the side and her eyelids droop to half-closed, sleepy and bored. Body, hands and tail unchanged. Square 1:1, keep the character at the same position and size as in the reference, flat pure white background (#FFFFFF), no shadow, no text, no watermark.
```

**F3 · 回正 + 尾巴轻摆**（参考图：`18_lean.png`）

```text
Keep the exact same character, art style, colours, line weight and framing as the attached reference image; do not redesign, do not change the camera angle, do not add or remove any accessory. Change only: her head returns to the slight tilt of the reference and her eyes open relaxed, the whale tail tip lifted slightly upward. Same leaning pose. Square 1:1, keep the character at the same position and size as in the reference, flat pure white background (#FFFFFF), no shadow, no text, no watermark.
```

### 16_nap · 打盹（20 分钟没人理）

**F1（现有）**：趴着睡着，闭眼，头枕在交叠的手臂上。
**节奏**：F1 1.6s → F2 1.2s → F3 1.2s → F4 1.4s → 回到 F1

**F2 · 吸气（打个哈欠）**（参考图：`16_nap.png`）

> 12-22 验收重写：旧版 `slightly` 抬肩跟 F1 几乎分不出（像素差 1.9）。新版把「张嘴 `o` + 腮微鼓 + 抬肩 + 呆毛翘」写死。

```text
Keep the exact same character, art style, colours, line weight and framing as the attached reference image; do not redesign, do not change the camera angle, do not add or remove any accessory. Change only her head and shoulders: she lifts her head a little off her folded arms and takes a deep breath — her mouth opens in a small round 'o' as if yawning, her cheeks slightly puffed, her shoulders raised a bit, the ahoge on top of her head perking up. Eyes stay closed. Arms stay folded, body and whale tail unchanged. Square 1:1, keep the character at the same position and size as in the reference, flat pure white background (#FFFFFF), no shadow, no text, no watermark.
```

**F3 · 呼气 + 冒一个 Z**（参考图：`16_nap.png`）

```text
Keep the exact same character, art style, colours, line weight and framing as the attached reference image; do not redesign, do not change the camera angle, do not add or remove any accessory. Change only: her head sinks back down onto her folded arms, mouth slightly open in sleep, and a small floating letter 'Z' appears beside her head (simple bold hand-drawn Z, same dark blue as the lineart). Everything else unchanged. Square 1:1, keep the character at the same position and size as in the reference, flat pure white background (#FFFFFF), no shadow, no text, no watermark.
```

**F4 · 睡沉 + 第二个 Z**（参考图：`16_nap.png`）

```text
Keep the exact same character, art style, colours, line weight and framing as the attached reference image; do not redesign, do not change the camera angle, do not add or remove any accessory. Change only: her head sinks a little lower and relaxes completely, mouth slightly open; beside her head two small 'Z' letters float upward, the upper one bigger, and the whale tail droops slightly. Square 1:1, keep the character at the same position and size as in the reference, flat pure white background (#FFFFFF), no shadow, no text, no watermark.
```

> 如果 Z 被画得变形，把 `a small floating letter 'Z'` 换成 `a small round sleep bubble coming from her nose`，效果一样。

### 17_wow · 惊叹（鼠标移上来，显示 5 秒）

**F1（现有）**：双手撑在桌沿，睁大眼睛，张嘴成 O，身体微微前倾。
**节奏**：F1 0.15s → F2 0.3s → F3 1.5s（循环回 F1）

**F2 · 惊喜弹起**（参考图：`17_wow.png`）

```text
Keep the exact same character, art style, colours, line weight and framing as the attached reference image; do not redesign, do not change the camera angle, do not add or remove any accessory. Change only: she springs slightly upright with both hands lifted in front of her chest, eyes wide and sparkling with star-shaped highlights, mouth open in a delighted 'wow', the ahoge perked up. Same framing, do not stand up fully. Square 1:1, keep the character at the same position and size as in the reference, flat pure white background (#FFFFFF), no shadow, no text, no watermark.
```

**F3 · 回落 + 笑**（参考图：`17_wow.png`）

```text
Keep the exact same character, art style, colours, line weight and framing as the attached reference image; do not redesign, do not change the camera angle, do not add or remove any accessory. Change only: she settles back to the hands-on-table pose of the reference, keeping a bright excited smile and sparkling eyes. Everything else unchanged. Square 1:1, keep the character at the same position and size as in the reference, flat pure white background (#FFFFFF), no shadow, no text, no watermark.
```

---

## 四、久坐提醒组（全身站立构图）

> 这一组是**全身站立**：头顶到脚底都在画面里，裙摆、尾巴、鞋都可见。

### 05_wave · 招手（第 1 次久坐提醒）

**F1（现有）**：站立，画面右侧的手举到肩上方张开手掌，微笑。
**节奏**：F1 0.4s → F2 0.4s → F3 0.4s → 回到 F1（来回挥）

**F2 · 手挥到中间**（参考图：`05_wave.png`）

```text
Keep the exact same character, art style, colours, line weight and framing as the attached reference image; do not redesign, do not change the camera angle, do not add or remove any accessory. Same happy closed-mouth smile, same head, same body, same skirt and tail. Only her raised arm changes: she keeps waving with the SAME arm — the one on the right side of the image — and that hand has swung inward, now held in front of the centre of her chin and upper chest, fingers pointing up, open palm facing the viewer, elbow bent. The arm on the left side of the image stays hanging down by her skirt, exactly as in the reference. The raised arm is still the same arm, not swapped. Square 1:1, keep the character at the same position and size as in the reference, flat pure white background (#FFFFFF), no shadow, no text, no watermark.
```

**F3 · 手回到肩前 + 挥手弧线**（参考图：`05_wave.png`）

```text
Keep the exact same character, art style, colours, line weight and framing as the attached reference image; do not redesign, do not change the camera angle, do not add or remove any accessory. Same happy closed-mouth smile, same head, same body. Only that same raised arm changes: the hand — still the one on the right side of the image — is now half lifted in front of her shoulder, a little lower than the waving position of the reference, with two small curved motion lines beside the hand showing the swing. The arm on the left side of the image stays hanging down by her skirt. The raised arm is still the same arm, not swapped. Square 1:1, keep the character at the same position and size as in the reference, flat pure white background (#FFFFFF), no shadow, no text, no watermark.
```

### 01_angry · 生气（第 2 次久坐提醒）

**F1（现有）**：站立，皱眉瞪眼，双手握拳举在胸前，脸颊带红晕；**头顶没有任何符号**。
**节奏**：F1 0.5s → F2 0.5s → F3 0.6s → 回到 F1

**F2 · 跺脚 + 鼓腮 + 冒怒符**（参考图：`01_angry.png`）

```text
Keep the exact same character, art style, colours, line weight and framing as the attached reference image; do not redesign, do not change the camera angle, do not add or remove any accessory. Change only: one foot lifts off the ground in a stomp and her cheeks puff out, eyebrows pressed down harder, and a small red anger mark (comic cross-shaped vein symbol) pops up above her head. Arms stay as in the reference. Square 1:1, keep the character at the same position and size as in the reference, flat pure white background (#FFFFFF), no shadow, no text, no watermark.
```

**F3 · 叉腰前倾**（参考图：`01_angry.png`）

```text
Keep the exact same character, art style, colours, line weight and framing as the attached reference image; do not redesign, do not change the camera angle, do not add or remove any accessory. Change only: both hands on her hips, leaning forward glaring at the viewer, mouth open in a shout, cheeks flushed red, with a red anger mark (comic cross-shaped vein symbol) floating above her head. Square 1:1, keep the character at the same position and size as in the reference, flat pure white background (#FFFFFF), no shadow, no text, no watermark.
```

### 02_confused · 困惑（第 3 次及以后）

> ⚠️ 现有 `02_confused.png` 画的是**生气**（皱眉、嘴角下撇、头顶红色怒符 💢、双手在身侧握拳），
> 跟「困惑」对不上，还跟 `01_angry` 撞了。**先按「第 0 步」把它改成困惑**，
> 再拿改好的图去跑 F2 / F3。F2 / F3 也已按改后姿态重写。

**第 0 步 · 把原图改成困惑**（参考图：现有 `02_confused.png`，改完覆盖存回 `02_confused.png`）

```text
Keep the exact same character, art style, colours, line weight, shading, outfit and framing as the attached reference image; do not redesign, do not change the camera angle, do not add or remove any accessory.

Change her mood from angry to confused: the red anger mark above her head is completely gone. Her eyebrows are no longer frowning — one eyebrow is raised higher than the other. Her eyes are wide and round with a lost, puzzled look. Her mouth becomes a small, slightly open 'o'-shaped mouth as if about to say 'huh', instead of the displeased pout. Both hands unclench — relaxed open hands, no fists. Keep the soft pink blush on her cheeks.

Pose: her head tilts about 15 degrees to the viewer's left. The hand on the right side of the image is lifted up beside her cheek, palm half open with fingers loosely spread, as if saying 'huh?'. The hand on the left side of the image hangs down by her skirt, fingers relaxed. A small hand-drawn blue question mark floats in the air above her head, slightly to the left.

Same standing pose, same dress, same whale tail, same position and size in the frame. Square 1:1, flat pure white background (#FFFFFF), no shadow, no watermark, no other text.
```

**F1（改后）**：站立，头歪向画面左侧，画面右侧的手举在脸旁摊开，挑眉、圆眼、嘴微张，头顶偏左飘一个蓝色问号。
**节奏**：F1 0.8s → F2 0.8s → F3 1.4s → 回到 F1

**F2 · 歪向另一边 + 摊手**（参考图：改后的 `02_confused.png`）

```text
Keep the exact same character, art style, colours, line weight and framing as the attached reference image; do not redesign, do not change the camera angle, do not add or remove any accessory. Same standing pose, same body, same dress and tail, same confused mood. Change only her head and her raised hand: her head now tilts about 15 degrees to the viewer's right, the opposite of the reference. The SAME hand — the one raised beside her cheek on the right side of the image — turns palm up in a small puzzled shrug, fingers open, elbow bent. The hand on the left side of the image stays hanging down by her skirt. Eyebrows uneven (one raised, one lowered), eyes round and blank, mouth a tiny 'o'. Keep the small blue question mark above her head, now slightly to the right. Square 1:1, keep the character at the same position and size as in the reference, flat pure white background (#FFFFFF), no shadow, no watermark, no other text.
```

**F3 · 挠头 + 大问号**（参考图：改后的 `02_confused.png`）

```text
Keep the exact same character, art style, colours, line weight and framing as the attached reference image; do not redesign, do not change the camera angle, do not add or remove any accessory. Same standing pose, same body, same dress and tail, same confused mood. Change only her arms, head and the mark above her head: the hand on the right side of the image reaches up to scratch the side of her head (fingers touching her hair just under the maid headdress), while the hand on the left side of the image moves to rest on her hip. Her head is nearly upright with a slight tilt, eyes round and blank looking straight ahead, one eyebrow raised, mouth a small flat line. A bigger hand-drawn blue question mark floats above her head, centred. Square 1:1, keep the character at the same position and size as in the reference, flat pure white background (#FFFFFF), no shadow, no watermark, no other text.
```

---

## 五、下班组

### 06_laugh · 大笑（到下班点蹦一下，约 1.2 秒）

**F1（现有）**：站立，闭眼笑成弯月，张嘴大笑，**画面右侧的手**举在头侧、五指张开（欢呼状），另一只手垂在身侧；周围没有音符或符号。
**节奏**：F1 0.2s → F2 0.3s → F3 0.3s → F4 0.4s

> 这一组四帧靠**轮廓**区分：站（F1）→ 腾空（F2）→ 蹲下缓冲（F3）→ 站起（F4）。
> 别写成「起跳 / 最高点 / 落地」——两帧都在半空、只靠 `higher` / `highest` 这种程度词区分，
> Gemini 会给出几乎一样的图。

**F2 · 腾空欢呼**（参考图：`06_laugh.png`）

```text
Keep the exact same character, art style, colours, line weight and framing as the attached reference image; do not redesign, do not change the camera angle, do not add or remove any accessory. Same happy closed-eye laugh, same crescent eyes, same open laughing mouth, no extra symbols or notes. Change only: she leaps into the air — both feet are off the ground, legs tucked up under the flared skirt, the arm on the right side of the image stretched straight up with the open palm above her ahoge, the hand on the left side of the image spread out and up to the side, hair and whale tail lifted by the jump. Square 1:1, keep the character at the same position and size as in the reference, flat pure white background (#FFFFFF), no shadow, no text, no watermark.
```

**F3 · 落地缓冲（蹲下）**（参考图：`06_laugh.png`）

> 12-22 验收重写：旧版写了 `soft crouch` 但生成出来还是站姿（和 F4 几乎一样）。新版用「身高只有参考 2/3 + knees bent + NOT standing」锁死。

```text
Keep the exact same character, art style, colours, line weight and framing as the attached reference image; do not redesign, do not change the camera angle, do not add or remove any accessory. Same happy closed-eye laugh, same crescent eyes, same open laughing mouth, no extra symbols or notes. Change only her pose: she has landed in a deep crouch — her whole figure is clearly SHORTER than in the reference (about two-thirds of the reference height, her head much lower in the frame), knees deeply bent and spread, body sitting low with both feet flat on the ground, skirt and petticoat flaring out around her feet, both hands pulled in front of her chest, whale tail drooped low to the ground. She is NOT standing upright. Square 1:1, keep the character at the same position and size as in the reference, flat pure white background (#FFFFFF), no shadow, no text, no watermark.
```

**F4 · 站起收势**（参考图：`06_laugh.png`）

```text
Keep the exact same character, art style, colours, line weight and framing as the attached reference image; do not redesign, do not change the camera angle, do not add or remove any accessory. Same happy closed-eye laugh, same crescent eyes, same open laughing mouth, no extra symbols or notes. Change only: she stands back up straight — feet together, body upright, the arm on the right side of the image comes back down in front of her chest, the hand on the left side of the image rests at her side, the skirt and whale tail settled. Square 1:1, keep the character at the same position and size as in the reference, flat pure white background (#FFFFFF), no shadow, no text, no watermark.
```

---

## 六、拖动组（07 → 08 → 09 是一条连续动作线）

三张不是三个独立表情，而是**被拖着走时的一条动作线**：小碎步跑 → 跑不稳翻滚 → 甩飞趴地。
补两张过渡帧把三段接起来，拖动时按下面的时间线播：

| 拖动时长 | 帧序列 | 画面 |
|---|---|---|
| 0.0 ~ 1.4s | `07_stumble`（F1 保持） | 保持前倾跑姿原地不动；**07 不做段内帧**（原 F2/F3 已删），1.4s 由 `07_stumble_b` 前扑接 08 |
| 1.4s 前后 | **`07_stumble_b`**（补） | 勾到脚 → 向左前方失衡前扑 |
| 1.4 ~ 2.8s | `08_tumble` → `08_tumble_f2` → `08_tumble_f3`（**顺序播完停在 f3，不往返**） | 往左前方倾倒：越倒越平 → 横在半空 |
| 2.8s 前后 | **`08_tumble_b`**（补） | 朝左下俯冲下落 |
| 2.8s 之后 | `09_faceplant` → `09_faceplant_f2` → `09_faceplant_f3`（停住） | 倒在左前方 → 眼冒漩涡 → 趴平；松手 5 秒回待机 |

> 08 段是**单向**的（越倒越平），不能往返循环 —— 躺平后弹回 45° 再倒下去会变成"回摆"。
> 一秒多的时间里播完三帧就停在 `08_tumble_f3`，等 2.8s 切过渡。

帧速参考：08 段 0.2s/帧，09 段 0.3 ~ 0.35s/帧（落地那两下放慢更有分量）；07 段只有 F1，原地停到 1.4s。

> **两种帧的分工**：
> - **段内帧**（全名如 `08_tumble_f2` / `08_tumble_f3`、`09_faceplant_f2` / `09_faceplant_f3`，就是下方 08/09 两节里的 F2 / F3）—— 让每一段内部自己动起来：08 的越倒越平、09 的眼晕与趴平。
>   （07 段从 12-22 起**不做段内帧**：F1 在原地停 1.4s，1.4s 时直接由 `07_stumble_b` 前扑。）
>   缺了它们，拖动时只是 3 张静态图按时间切换（跑不起来、翻不过来）。
> - **过渡帧**（`07_stumble_b` / `08_tumble_b`）—— 只负责段与段的接缝：07→08 的失衡前扑、08→09 的俯冲。
>   缺了它们，拖到 1.4s / 2.8s 那一刻会生硬跳姿势。
>
> 所以：只做过渡帧 = 三张静态图加两次转场；只做段内帧 = 三段各自动、但段间硬切。**两类都要**。

### 过渡帧（同时上传前后两张图做 in-between）

#### `07_stumble_b.png` — 07 小碎步 → 08 踉跄 之间

```text
Create a single in-between animation frame between the two attached images of the SAME character. Keep the exact same character design, art style, colours, line weight and framing; do not redesign, do not change the camera angle, do not add or remove accessories. The new pose should be halfway between image 1 and image 2: she has just tripped — her body pitches forward and to the left side of the image, both feet off the ground, arms flung forward and outward trying to catch herself, eyes squeezed into '><', mouth wide open in a yelp, hair and skirt swinging forward, two sweat drops flying behind her. Square 1:1, keep the character at the same position and size as in the reference, flat pure white background (#FFFFFF), no shadow, no text, no watermark.
```

#### `08_tumble_b.png` — 08 踉跄 → 09 趴飞 之间

```text
Create a single in-between animation frame between the two attached images of the SAME character. Keep the exact same character design, art style, colours, line weight and framing; do not redesign, do not change the camera angle, do not add or remove accessories. The new pose should be halfway between image 1 and image 2: she is diving face-first toward the lower-left of the image — body stretched out and angled down to the left, both arms reaching forward and down to break the fall, hair and skirt streaming upward behind her, eyes squeezed shut, mouth open, tail whipping up behind her. No halo ring and no stars yet — those only appear after she lands. Square 1:1, keep the character at the same position and size as in the reference, flat pure white background (#FFFFFF), no shadow, no text, no watermark.
```

> 两张过渡都不要出现光环和星星（那是落地之后才有的，见 09 的 F1）。

---

### 07_stumble · 小碎步（动作线第 1 段，拖动 0 ~ 1.4 秒）

**F1（现有）**：身体前倾，**画面左侧的脚着地、右侧的脚抬起**向前迈，双手张开保持平衡，惊慌张嘴、睁大眼，头侧两颗蓝色汗滴，脚边有落地投影和一颗黄色小闪光。
**节奏**：只有 F1 —— 拖动 0 ~ 1.4s 原地保持（12-22 起不做段内帧，原 F2 / F3 已删），1.4s 由 `07_stumble_b` 前扑接 `08_tumble`。

### 08_tumble · 踉跄（动作线第 2 段，拖动 1.4 ~ 2.8 秒）

**F1（现有）**：身体向左倾倒——**头在画面左上、脚在右下**，双脚离地；双手伸向画面左下方张开乱挥；头发和尾巴甩向画面右侧；眼睛挤成「><」、张嘴叫喊。
**节奏**：F1 0.2s → F2 0.2s → F3 0.2s → 停在 F3（单向，不往返）

**F2 · 继续向左倾倒（更接近水平，还没躺平）**（参考图：`08_tumble.png`）

```text
Keep the exact same character, art style, colours, line weight and framing as the attached reference image; do not redesign, do not change the camera angle, do not add or remove any accessory. Do not zoom in or crop. Change only how far she has tipped, in the SAME direction as the reference: in the reference her head is on the upper-left and her feet are on the lower-right, tipped about halfway over; now she has tipped further — her head sinks lower toward the middle-left of the image and her feet rise higher toward the middle-right, so her body is closer to horizontal than the reference (but not flat yet). Both hands still flung out toward the lower-left, the hair, skirt and whale tail still streaming to the right side of the image. Same squeezed '><' eyes, same open yelling mouth. Square 1:1, keep the character at the same position and size as in the reference, flat pure white background (#FFFFFF), no shadow, no text, no watermark.
```

**F3 · 接近横躺**（参考图：`08_tumble.png`）

```text
Keep the exact same character, art style, colours, line weight and framing as the attached reference image; do not redesign, do not change the camera angle, do not add or remove any accessory. Do not zoom in or crop. Change only: her body is now nearly horizontal in mid-air — head on the left side of the image, feet on the right side, same direction as the reference — with limbs spread, skirt fluttering, hair and whale tail trailing upward. Eyes still squeezed shut. Square 1:1, keep the character at the same position and size as in the reference, flat pure white background (#FFFFFF), no shadow, no text, no watermark.
```

### 09_faceplant · 拖飞（动作线第 3 段，拖动 2.8 秒后；松手停 5 秒）

**F1（现有）**：趴倒在地，头微微抬起、眼睛半睁，双手撑在身体两侧，尾巴翘起，头顶悬着一个白色旋转光环，周围有零星星点。
**节奏**：F1 0.3s → F2 0.35s → F3 3.0s（保持）

**F2 · 眼冒漩涡**（参考图：`09_faceplant.png`）

```text
Keep the exact same character, art style, colours, line weight and framing as the attached reference image; do not redesign, do not change the camera angle, do not add or remove any accessory. Change only her eyes: the half-open eyes become spinning spiral dizzy eyes. Keep everything else exactly as in the reference — same pose lying on the ground, hands still on the ground, head still slightly lifted, the white halo ring still floating above her head, tail up, small stars and dust around her. Square 1:1, keep the character at the same position and size as in the reference, flat pure white background (#FFFFFF), no shadow, no text, no watermark.
```

**F3 · 趴平装死**（参考图：`09_faceplant.png`）

```text
Keep the exact same character, art style, colours, line weight and framing as the attached reference image; do not redesign, do not change the camera angle, do not add or remove any accessory. Change only: her head (still on the left side of the image) drops down flat onto the ground with her face down, her hands slide out and lie spread on the ground, the whale tail flops down limp, eyes closed, the white halo ring is gone and two tiny stars circle above her head instead. Square 1:1, keep the character at the same position and size as in the reference, flat pure white background (#FFFFFF), no shadow, no text, no watermark.
```

---

## 七、午休吃饭（已有 6 帧，补 6 张）

现有：`31_cook` → `32_scoop` → `33_serve`（前段：开锅 → 盛饭 → 捧盆，每帧 1.6 秒）
　　　`34_feast` → `35_eat` → `36_full`（后段：**端盆（还没吃）→ 开吃 → 吃饱**，每帧 1.3 秒）

> **先重画 `33_serve.png`（白瓷小碗 → 不锈钢盆）**：33 原图捧的是小白瓷碗，34 端的是不锈钢大盆，
> 中间还有电饭煲有无、盆大小差三倍的断层。把 33 的碗换成和 34 一样的钢盆后，33 → 34 才是同一套。
> 提示词在节末「重画 `33_serve.png`」，重生成后直接覆盖原图。

补间帧插在相邻两帧之间：**同时上传前后两张图**（图 1 = 前一帧、图 2 = 后一帧），
用下面每一条。插完一套变成 12 帧，单帧时长减半即可（前段 0.8s / 后段 0.65s）。

### `31_cook_b.png` — 插在 31 开锅 → 32 盛饭 之间

```text
Create a single in-between animation frame between the two attached images of the SAME character. Keep the exact same character design, art style, colours, line weight and framing; do not redesign, do not change the camera angle, do not add or remove accessories. The new pose should be halfway between image 1 and image 2: she leans over the open rice cooker peeking inside, hands resting on the cooker's edge, eyes sparkling, steam rising in front of her face. Square 1:1, keep the character at the same position and size as in the reference, flat pure white background (#FFFFFF), no shadow, no text, no watermark.
```

### `32_scoop_b.png` — 插在 32 盛饭 → 33 捧盆 之间

```text
Create a single in-between animation frame between the two attached images of the SAME character. Keep the exact same character design, art style, colours, line weight and framing; do not redesign, do not change the camera angle, do not add or remove accessories. The new pose should be halfway between image 1 and image 2: the rice paddle tips over the large stainless-steel basin in front of her, the rice sliding into the basin, her eyes on the basin, the open rice cooker beside her. Square 1:1, keep the character at the same position and size as in the reference, flat pure white background (#FFFFFF), no shadow, no text, no watermark.
```

**已有小碗版旧图要返工**：图 1 = 旧 `32_scoop_b.jpeg`（定角色 / 构图 / 表情 / 开盖电饭煲），
图 2 = 新 `33_serve.jpeg`（只借钢盆）。

```text
Two attached images of the SAME character. Use image 1 as the strict reference for the character, art style, colours, line weight, pose, expression, framing and the open rice cooker on the left with steam. Use image 2 ONLY as the reference for the bowl — take the large stainless-steel basin from image 2 and replace the small white ceramic bowl in image 1 with it; do not copy the pose, expression, framing or background of image 2, and do not remove the rice cooker. Change only the bowl and the hand that holds it: the small white ceramic bowl is completely gone. The large stainless-steel basin (about as wide as her shoulders, rolled rim) sits in front of her chest and is held from the side by the hand on the right side of the image, its inside already partly filled with white rice. The hand on the left side of the image still holds the white rice paddle above the basin, a heaped scoop of white rice sliding off the paddle into the basin, a few thin wisps of steam rising. Keep her soft smile, her blue eyes looking at the basin, her blush, her standing pose, her maid outfit and the open rice cooker on the left unchanged — the basin must not cover the rice cooker. Square 1:1, keep the character at the same position and size as in image 1, flat pure white background (#FFFFFF), no shadow, no text, no watermark.
```

### `33_serve_b.png` — 插在 33 捧盆 → 34 端盆 之间

```text
Create a single in-between animation frame between the two attached images of the SAME character. Keep the exact same character design, art style, colours, line weight and framing; do not redesign, do not change the camera angle, do not add or remove accessories. The new pose should be halfway between image 1 and image 2: she opens her eyes wide and stares down at the rice with sparkling eyes, mouth opening in a small 'o' of anticipation, holding the large stainless-steel basin in front of her chest with both hands, steam rising from the rice. Square 1:1, keep the character at the same position and size as in the reference, flat pure white background (#FFFFFF), no shadow, no text, no watermark.
```

**已有小碗版旧图要返工**：图 1 = 旧 `33_serve_b.jpeg`（定角色 / 构图 / 表情 / 电饭煲），
图 2 = 新 `33_serve.jpeg`（只借钢盆）。

```text
Two attached images of the SAME character. Use image 1 as the strict reference for the character, art style, colours, line weight, pose, expression, framing and the rice cooker at the lower-left corner. Use image 2 ONLY as the reference for the bowl — take the large stainless-steel basin with its heaped white rice from image 2 and replace the small white ceramic bowl in image 1 with it; do not copy the pose, expression, framing or background of image 2, and do not remove the rice cooker. Change only the bowl: the small white ceramic bowl is completely gone. The large stainless-steel basin (with a rolled rim, about as wide as her shoulders) is held in front of her chest with both arms wrapped around it and both hands gripping its two sides, filled with a heaped mound of white rice and a few thin wisps of steam. Keep her wide sparkling eyes, her open 'o' mouth of anticipation, her blush, her standing pose, her maid outfit, the rice cooker at the lower-left corner and everything else from image 1 unchanged. Square 1:1, keep the character at the same position and size as in image 1, flat pure white background (#FFFFFF), no shadow, no text, no watermark.
```

### `34_feast_b.png` — 插在 34 端盆 → 35 开吃 之间

```text
Create a single in-between animation frame between the two attached images of the SAME character. Keep the exact same character design, art style, colours, line weight and framing; do not redesign, do not change the camera angle, do not add or remove accessories. The new pose should be halfway between image 1 and image 2: she has just sat down on the floor with the big steel bowl, and the hand on the left side of the image lifts a spoon heaped with rice halfway up from the bowl toward her open mouth, eyes bright and fixed on the spoon. Square 1:1, keep the character at the same position and size as in the reference, flat pure white background (#FFFFFF), no shadow, no text, no watermark.
```

### `35_eat_b.png` — 插在 35 开吃 → 36 吃饱 之间

```text
Create a single in-between animation frame between the two attached images of the SAME character. Keep the exact same character design, art style, colours, line weight and framing; do not redesign, do not change the camera angle, do not add or remove accessories. The new pose should be halfway between image 1 and image 2: her cheeks are puffed out full of rice, eyes squeezed shut in bliss, one grain of rice stuck on her cheek, the steel bowl still in one hand and the spoon in the other. Square 1:1, keep the character at the same position and size as in the reference, flat pure white background (#FFFFFF), no shadow, no text, no watermark.
```

### `36_full_b.png` — 36 吃饱之后（收尾）

```text
Same character, art style, colours, line weight and framing as the attached reference image; do not redesign, do not change the camera angle, do not add or remove accessories. A slightly different pose from the reference: eyes closed in a contented sigh, a small puff of breath in front of her mouth, one hand still resting on her belly, the empty bowl beside her. Square 1:1, keep the character at the same position and size as in the reference, flat pure white background (#FFFFFF), no shadow, no text, no watermark.
```

> 后段是 **端盆（34，还没吃）→ 开吃（35，第一勺到嘴边）→ 吃饱（36，摸肚子）**。
> 要给吃饭过程加循环：`35_eat` ↔ `35_eat_b` 交替（勺到嘴边 → 塞满腮帮 → 再一勺）即可，`36_full` 当吃完的收尾。

### 重画 `33_serve.png` — 把小碗换成不锈钢盆

**两张一起传**：图 1 = 旧 `33_serve.png`（定角色 / 构图 / 电饭煲），图 2 = `34_feast.png`（只借钢盆的样式）。

```text
Two attached images of the SAME character. Use image 1 as the strict reference for the character, art style, colours, line weight, pose, expression, framing and the rice cooker at the lower-left corner. Use image 2 ONLY as the reference for the bowl — take the large stainless-steel basin with its heaped white rice from image 2 and replace the small white ceramic bowl in image 1 with it; do not copy the pose, framing or background of image 2, and do not remove the rice cooker. The basin is about as wide as her shoulders, held in front of her chest with both arms wrapped around it and both hands gripping its sides, filled with a heaped mound of white rice and a few thin wisps of steam. Keep her happy closed-eye smile, her blush, her standing pose and everything else from image 1 unchanged. Square 1:1, keep the character at the same position and size as in image 1, flat pure white background (#FFFFFF), no shadow, no text, no watermark.
```

只传一张（旧 `33_serve.png`）也行，把第二句换成直接描述钢盆：
`She now holds a large stainless-steel basin — a wide round silver metal bowl with a rolled rim, bright steel with soft reflections — in front of her chest with both arms, both hands gripping its sides, filled to the brim with a heaped mound of white rice and a few thin wisps of steam.`

重画后 `33_serve` 与 `34_feast` 同为钢盆，只差表情（33 闭眼笑、34 睁眼张嘴）和构图；`32_scoop_b`、`33_serve_b` 两条补间的描述已同步改成「钢盆」。

---

## 八、喝水（已有 6 帧，补 5 张）

现有：`37_hold_cup` → `38_raise` → `39_sip` → `40_gulp` → `41_ahh` → `42_done`，每帧 0.34 秒。

同样**同时上传前后两张**，插完变 11 帧，单帧时长减半（约 0.17 秒/帧，总时长仍是 2 秒左右）。

### `37_hold_cup_b.png` — 插在 37 端杯 → 38 举杯 之间

```text
Create a single in-between animation frame between the two attached images of the SAME character. Keep the exact same character design, art style, colours, line weight and framing; do not redesign, do not change the camera angle, do not add or remove accessories. The new pose should be halfway between image 1 and image 2: she moves the glass up to the middle of her chest with both hands, eyes looking down at the glass. Square 1:1, keep the character at the same position and size as in the reference, flat pure white background (#FFFFFF), no shadow, no text, no watermark.
```

### `38_raise_b.png` — 插在 38 举杯 → 39 抿一口 之间

```text
Create a single in-between animation frame between the two attached images of the SAME character. Keep the exact same character design, art style, colours, line weight and framing; do not redesign, do not change the camera angle, do not add or remove accessories. The new pose should be halfway between image 1 and image 2: the glass is brought right in front of her mouth, eyes half closed. Square 1:1, keep the character at the same position and size as in the reference, flat pure white background (#FFFFFF), no shadow, no text, no watermark.
```

### `39_sip_b.png` — 插在 39 抿一口 → 40 猛喝 之间

```text
Create a single in-between animation frame between the two attached images of the SAME character. Keep the exact same character design, art style, colours, line weight and framing; do not redesign, do not change the camera angle, do not add or remove accessories. The new pose should be halfway between image 1 and image 2: her head tilts back slightly as the glass tips upward, eyes closed. Square 1:1, keep the character at the same position and size as in the reference, flat pure white background (#FFFFFF), no shadow, no text, no watermark.
```

### `40_gulp_b.png` — 插在 40 猛喝 → 41 缓口气 之间

```text
Create a single in-between animation frame between the two attached images of the SAME character. Keep the exact same character design, art style, colours, line weight and framing; do not redesign, do not change the camera angle, do not add or remove accessories. The new pose should be halfway between image 1 and image 2: the glass is lowered away from her mouth, her head comes back level, eyes half open. Square 1:1, keep the character at the same position and size as in the reference, flat pure white background (#FFFFFF), no shadow, no text, no watermark.
```

### `41_ahh_b.png` — 插在 41 缓口气 → 42 喝完 之间

```text
Create a single in-between animation frame between the two attached images of the SAME character. Keep the exact same character design, art style, colours, line weight and framing; do not redesign, do not change the camera angle, do not add or remove accessories. The new pose should be halfway between image 1 and image 2: she opens her eyes and looks at the glass in her hands with a light smile. Square 1:1, keep the character at the same position and size as in the reference, flat pure white background (#FFFFFF), no shadow, no text, no watermark.
```

---

## 九、长按拎起（19 → 20 → 21 → 22 是一条情绪线）

四张原图组成被拎起来之后的四个阶段：**炸毛 → 挣扎 → 恼火 → 发呆**（全身悬空构图，脚离地）。

补 4 张段内帧（每段自己会动）+ 3 张过渡帧（把四段接起来），整套 11 帧：

| 阶段 | 原图 | 段内帧 | 过渡到下一段 |
|---|---|---|---|
| 炸毛 | `19_shock` | `19_shock_f2`（悬空发抖） | `19_shock_b` → 20 |
| 挣扎 | `20_struggle` | `20_struggle_f2`（换边乱蹬） | `20_struggle_b` → 21 |
| 恼火 | `21_angry` | `21_angry_f2`（腮帮更鼓） | `21_angry_b` → 22 |
| 发呆 | `22_blank` | `22_blank_f2`（眼皮更沉） | — |

播放建议：`19_shock → 19_shock_b → 20_struggle → 20_struggle_b → 21_angry → 21_angry_b → 22_blank`
顺序各停约 1.2 秒；之后停在 `22_blank ↔ 22_blank_f2` 循环，直到松手放下。

### 段内帧（单图参考 = 对应的原图）

#### `19_shock_f2.png` — 悬空发抖（参考图：`19_shock.png`）

```text
Keep the exact same character, art style, colours, line weight and framing as the attached reference image; do not redesign, do not change the camera angle, do not add or remove any accessory. Change only: she trembles in mid-air — her shoulders hunch up a little, her hair tips and the hem of her skirt flick upward, her open hands shake a little wider away from her body, and two small sweat drops fly off beside her head. Keep the wide round eyes, the small 'o' mouth, the blush, the dangling legs and the whale tail on the right side of the image unchanged. Square 1:1, keep the character at the same position and size as in the reference, flat pure white background (#FFFFFF), no shadow, no text, no watermark.
```

#### `20_struggle_f2.png` — 换一边乱蹬（参考图：`20_struggle.png`）

```text
Keep the exact same character, art style, colours, line weight and framing as the attached reference image; do not redesign, do not change the camera angle, do not add or remove any accessory. Change only her limbs and the little shake marks: the hand on the left side of the image is now raised high beside her head and the hand on the right side of the image is down at her waist; the leg on the right side of the image kicks out to the right and the leg on the left side of the image tucks up under her skirt. Keep the squeezed '><' eyes, the wide yelling mouth, the blush, the hair and the whale tail on the right side of the image; the two little shake marks near her foot move to the right side of the image. Square 1:1, keep the character at the same position and size as in the reference, flat pure white background (#FFFFFF), no shadow, no text, no watermark.
```

#### `21_angry_f2.png` — 腮帮再鼓一点（参考图：`21_angry.png`）

```text
Keep the exact same character, art style, colours, line weight and framing as the attached reference image; do not redesign, do not change the camera angle, do not add or remove any accessory. Change only her cheeks and mouth: her cheeks puff out even rounder and redder, her brows press down harder, and a tiny puff of white air escapes from the corner of her mouth on the left side of the image. Keep her crossed arms locked in front of her chest, the lifted foot on the left side of the image, her glaring eyes, the hair and the whale tail on the right side of the image unchanged. Square 1:1, keep the character at the same position and size as in the reference, flat pure white background (#FFFFFF), no shadow, no text, no watermark.
```

#### `22_blank_f2.png` — 眼皮更沉（参考图：`22_blank.png`）

```text
Keep the exact same character, art style, colours, line weight and framing as the attached reference image; do not redesign, do not change the camera angle, do not add or remove any accessory. Change only: her eyelids droop a little lower, the ahoge on top of her head wilts down, and a small quiet sigh puff floats from her mouth; her arms hang slightly limper at her sides, her feet dangle side by side, and the whale tail on the right side of the image droops lower. Keep the pale blank eyes and the flat little mouth. Square 1:1, keep the character at the same position and size as in the reference, flat pure white background (#FFFFFF), no shadow, no text, no watermark.
```

### 过渡帧（同时上传前后两张图做 in-between）

#### `19_shock_b.png` — 19 炸毛 → 20 挣扎 之间

```text
Create a single in-between animation frame between the two attached images of the SAME character. Keep the exact same character design, art style, colours, line weight and framing; do not redesign, do not change the camera angle, do not add or remove accessories. The new pose should be halfway between image 1 and image 2: her eyes have just squeezed into '><' and her mouth opens wide into a yell, both arms start flapping up and outward, the leg on the left side of the image starts kicking up; the dangling body and the whale tail on the right side of the image stay the same. Square 1:1, keep the character at the same position and size as in the reference, flat pure white background (#FFFFFF), no shadow, no text, no watermark.
```

#### `20_struggle_b.png` — 20 挣扎 → 21 恼火 之间

```text
Create a single in-between animation frame between the two attached images of the SAME character. Keep the exact same character design, art style, colours, line weight and framing; do not redesign, do not change the camera angle, do not add or remove accessories. The new pose should be halfway between image 1 and image 2: the flailing stops — her arms pull in and cross over her chest, her eyes narrow from '><' into a glare, her mouth closes and her cheeks start to puff out, the kicking stops, the leg on the left side of the image lifts forward and the leg on the right side hangs down. Keep the whale tail on the right side of the image. Square 1:1, keep the character at the same position and size as in the reference, flat pure white background (#FFFFFF), no shadow, no text, no watermark.
```

#### `21_angry_b.png` — 21 恼火 → 22 发呆 之间

```text
Create a single in-between animation frame between the two attached images of the SAME character. Keep the exact same character design, art style, colours, line weight and framing; do not redesign, do not change the camera angle, do not add or remove accessories. The new pose should be halfway between image 1 and image 2: her arms uncross and drop back to her sides, the puffed cheeks go flat again, her glare fades — the eyelids droop halfway over the eyes as her stare turns blank, and the lifted foot on the left side of the image comes down until both feet dangle side by side. Keep the whale tail on the right side of the image. Square 1:1, keep the character at the same position and size as in the reference, flat pure white background (#FFFFFF), no shadow, no text, no watermark.
```

---

## 十、出图后的检查清单

- [ ] 角色没变样：发型、呆毛、女仆发带、蝴蝶结、鲸鱼耳、尾巴、围裙鲸鱼图案、领结
- [ ] 画风和描边粗细一致，腮红、眼睛高光没丢
- [ ] 动作确实只改了描述的部位
- [ ] 透明底干净：白围裙没有被挖洞、边缘没有白边
- [ ] 384×384，底边对齐，同一套帧并排看脚底 / 头顶在同一条线上
- [ ] 起跳 / 倒地的帧**没有**被拉回同一基线（那些帧本来就该离开基线）
