# 可调素头库

用到母版时按[准备资源](local.md)生成。文件位于本技能的 assets/head、assets/head/family 和 assets/body 目录。

## 先按轮廓，再按眼形挑选

六套新素头使用相同拓扑和参数名，各有独立基础网格、眉眼与睫根偏移。年龄感是风格描述，先以目标的脸长、转侧轮廓和眼形为准。遇到新角色或更改指定设计时，仍遵守主技能的五组参考确认流程。下面的实渲仅用于选型与工具验证。

| 母版 | 脸型 | 眼型 | 结构重点 |
|---|---|---|---|
| 「01_Round」 | 幼感圆脸 | 圆弧大眼 | 额颅较宽，面中和下巴短，眼裂更高，鼻尖收浅。 |
| 「02_Heart」 | 少女心形脸 | 上扬猫眼 | 额颞部舒展，下颌快速收窄，眼尾上提，保留尖颏。 |
| 「03_Oval」 | 柔和椭圆脸 | 下垂杏眼 | 颧颊圆滑，颏尖圆钝，外眼角放低，眉峰平缓。 |
| 「04_Square」 | 英气方脸 | 平直深目 | 颌角外展，颏底较宽，眉压低，眼裂平直。 |
| 「05_Diamond」 | 冷峻菱形脸 | 狭长挑眼 | 颧部突出，太阳穴收紧，眼尾锐利，颏尖前伸。 |
| 「06_Long」 | 成熟长脸 | 细长凤眼 | 面中和下庭拉长，鼻梁挺拔，眼裂收窄，眉弓舒展。 |
| 「HeadMaster」 | Linen 原形 | 上挑杏眼 | 仅在指定原版或复现旧预设时优先。旧版 18 项。 |

[正面对照](../assets/head/family/Comparison.webp) · [42° 对照](../assets/head/family/Angles.webp)。眼睛颜色、肤色和灯光统一。正面先比瞳心至颏尖的距离以及眼裂相对宽高，转侧再看额颞、鼻尖、嘴和下巴。目标脸型和眼型分属两套时先匹配下颌及侧影，随后用眼裂高度、眼尾、眉峰和眼宽修形。

## 复制与调节

1. 复制选中的 blend 再打开，保留中性版。选择 **00_HEAD • 头部参数**，对象属性 → 自定义属性。以 0.1 为步长试调。归零恢复当前母版，换母版需重新打开对应文件。旧版 JSON 可用于新母版，数值相对各自基形。带扩展参数的预设只适用于新母版。
2. [原始 18 项、拟合与诊断](head-master.md)仍适用。新增 19 zygoma 颧颊宽、20 midface 面中长度、21 browArch 眉峰弧度、22 openness 眼裂高度。正值依次加宽、延长、抬高、睁大。四项范围均为 −1 至 1。18 blink 范围为 0 到 1，完全闭合时眼裂高度的驱动影响自动归零。
3. 先调面中、颧颊和下颌，再调鼻唇、眼睛和眉。记录母版 ID、使用版本、相对预设和目标参考。用原角度、3/4 和正侧验收，另外查半闭、全闭、转眼、眉眼组合以及全零。注意不同眼型的虹膜露白和上眼线、眉毛的遮挡。发型或眼口配件需单独适配。
4. 六套重用对应的顶点序，基础坐标不同。对每套重新导出 NPZ、确认三维点、重算局部拟合。不可沿用别的母版带签名的位移。多角度求解仍按 [原有几何工具](../scripts/head/geometry.py) 支持的大形参数运行。扩展参数用预设或界面另行调节，脸长和颧宽变化后再检查截面与轮廓。

## 批量与自定义

以下示例使用本机 Blender，仅需内置 Python。脚本不覆盖已有结果。预设没有列出的参数恢复默认值。保留已有姿态导出时省略 --preset。

```powershell
$S = "$HOME/.codex/skills/anime-highpoly"
$A = "$S/assets/head"
$D = "$S/scripts/head"
$B = 'blender'
$F = @('-b','--factory-startup','--disable-autoexec','--python-exit-code','1','-P')
$W = (New-Item -ItemType Directory -Path ("D:/Projects/Face_" + [guid]::NewGuid().ToString("N"))).FullName
& $B @F "$D/bridge.py" -- "$A/family/03_Oval.blend" "$W/changed.blend" --preset "$A/family/adjust.json"
& $B @F "$D/bridge.py" -- "$W/changed.blend" "$W/zero.blend" --preset "$A/neutral.json"
& $B @F "$D/audit.py" -- "$W/zero.blend" "$W/test.json"
```

- [组合调形](../assets/head/family/adjust.json) 和 [视线半闭](../assets/head/family/expression.json) 是相对值。[profiles.json](../assets/head/family/profiles.json) 存的是建库形态，不能当相对预设使用。
- [family.py](../scripts/head/family.py) 专门从技能内未更改的 Linen 基形重建。参数 1 为母版 ID 或单条自定义 JSON，参数 2 为新 .blend 路径。用 all 和新目录批量重建。加 --original-controls 可只保留 18 个用户滑杆。
- 自定义时把一条完整记录复制为独立 JSON，修改 id、label、eye、desc 和 shape。skull、temple、cheek、jaw、chin 为局部宽度增量比例，lower 控制下庭，forward 和 nose 为前伸，eyeLevel 为眼位下移，gap 增大眼距，eyeWidth 与 opening 调眼宽与睑高，tilt 正值降低眼尾，arch 正值降低眼裂中点。brow、browTilt、browArch 调眉部高低与斜率。造型配方使用原始头部的局部坐标，线性量每单位约 0.4 mm，不等同界面滑杆。小范围改动后逐套回归，避免一次把数个参数推到极值。
- [family_check.py](../scripts/head/family_check.py) 对一个仅含新母版的目录重开测量，同时自动读取原版做对照。查各文件的中性顶点摘要、控制器数、截面宽度、还原差异和三角面法线转角。用 [brow_check.py](../scripts/head/brow_check.py) 检查两侧眉毛，结果每组依次给出离皮肤的最小间距（毫米）和沉入皮肤的眉部顶点数。用 audit.py 核对睫根。它无法排除所有自相交，仍需看实渲。

```powershell
& $B @F "$D/family.py" -- all "$W/NewHeads"
& $B @F "$D/family_check.py" -- "$W/NewHeads" "$W/shape_check.json"
& $B @F "$D/brow_check.py" -- "$W/NewHeads" "$W/brows.json"
```

本套定位为可调静态高模和表情测试。没有配套头发、口型库、游戏蒙皮或身体骨骼。
