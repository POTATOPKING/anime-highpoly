# 各阶段的模型检查与版本保护

继续使用 [主流程](../SKILL.md) 的确认顺序。诊断命令不会授予下一阶段权限。只在有权查看或修改的项目中运行。上游模块版本与许可见 [ORIGIN.json](../scripts/character3d/ORIGIN.json)、[NOTICE](../scripts/character3d/NOTICE) 和 [LICENSE](../scripts/character3d/LICENSE)。只复用代码，没有引入上游角色、底模、素材或自动派工规则。

## 从已保存工程开始

工作目录和输入均使用绝对路径。下例从技能目录设置变量。用当前阶段、实测机位和实际对象名替换示例。只对独立副本工作，每条命令使用全新输出目录。脚本以 Blender 内置 Python 和 NumPy 运行，外部路径不写入技能。不要给建模脚本误加工厂启动参数，尤其是依赖 HairMesh 的任务。以下检查读的是已求值的普通网格与曲线，需要插件才可求值的工程先在可信环境另存可检查副本。

```powershell
$bl = 'blender'
$tools = (Resolve-Path './scripts').Path
$review = "$tools/stage_review.py"
$project = 'D:/Projects/MyCharacter'
$source = "$project/Face02.blend"
$look = @('-b','--factory-startup','--disable-autoexec',$source,'--python-exit-code','1','-P',$review,'--')
& $bl @look inspect "$project/baseline"
$base = Get-Content -LiteralPath "$project/baseline/report.json" -Encoding utf8 -Raw | ConvertFrom-Json
$base.audit.objects | Select-Object name,type,visible,hide_render
```

- 每次换工程都重设 `$source` 和 `$look`。确认进程成功和 `report.json` 的 `completed` 为真，再看实际结果。目录已存在、源文件变更、目标版本错误、命名不匹配等情况先查原因，失败目录仅供排错。`completed` 只说明运行结束。检查文件摘要、工程版本、基准帧、相机及用户已认可范围。
- `inspect` 列出活动场景中可读的对象、修改器、骨架关联、材质、贴图、源历史等。检查缺图、共享材质及隐藏状态。`--only` 支持大小写敏感的对象名和通配式。可加 `--frame 12` 指定帧。
- 每阶段将输入、候选、报告、目标和叠图、保护对象清单、可见差异与用户决定关联到已有项目记录。把确认范围与是否可转段分别记录。修订历史失效时按用户最后认可的文件恢复。不要只凭日期挑最新文件。

## 正式叠验与局部排查

1. 取得本阶段授权后，复用 [五组参考的装载流程](three-plates.md) 中 `guide_scene.py` 输出的 `guide-check.json`。外部参考的 `--span` 为一列长边的**场景长度**。中心和比例通过独立标志点校准，视角固定为正面、右侧朝左、背面。核对该记录对应已确认版，尤其是第二组到第五组的视图映射。未配准时先复核镜头，不拉伸参考。
2. `--plates` 指向同版独立 `Expected.png` 与 `Ink.png` 所在目录。脚本读回两张图并比对校准记录中的摘要、画幅和列序声明，按每列的原始宽高投影，默认使用记录的中心和跨度。场景整体平移后可给 `--center X Y Z`，记录平移依据。若姿势、方向、跨度或目标已变，重做受影响的校准，不能靠微调机位掩盖几何差异。
3. 正式验收使用下列第一条。第二、三条是局部排查示例，不能替代三视图。`--hide` 只临时隐藏指定几何对象。拍正反两种显隐状态时保持其余设置一致。未经授权不要创建后续阶段部件。

```powershell
$guide = "$project/Guides/guide-check.json"
$plates = "$project/Plates"
& $bl @look views "$project/face-lines" --guide $guide --plates $plates --render color
& $bl @look views "$project/side-detail" --orbit 0 -0.305 -0.73 5.3 --angles 0 42 90 --size 800 720 --pixel Front 531 356 --pixel Side 73 496 --render color --samples 8
& $bl @look views "$project/eye-camera" --camera 'EyeClose' --pixel Camera 120 96
```

- 每个视图有 `*.projection.png`（模型独立线），校准模式另有 `*.overlay.png`（红为目标，蓝为模型，重合趋黑）。彩色预览与原始模型线分开保存。对照同机位正式实渲和灰模。`--render color` 关闭合成、序列和运动模糊，方便对位。正式画面另按原工程设置复查。`--samples` 仅改 Cycles 彩色预览。
- 投影取可见部件边界、深度突变和锐折线，未处理透明合成或原生 CURVES 发丝。检查 `viewport_render_mismatch`、`native_hair_not_projected`、实例、隐藏集合、眼部高光和布面装饰。视口与最终渲染的细分或显隐不同，应在检查副本上对齐后重拍。对平滑鼻唇、纹理线和透明发丝以同机位材质渲染、分件隔离及人工标线补充，说明依据。投影是模型证据，不能生成或修订钢笔目标。
- 总叠图仅作初筛。按当前阶段保留对应部件的逐段叠图。眼睛按左右及四类边界，发型按发束编号，身体与服装分开。用 [contour_pairs.py](../scripts/contour_pairs.py) 统计已经配准且语义相同的折线双向误差。遮挡空段单列。不能直接把全图蓝线都当成目标部件，也不能用平均距离替代实渲和用户判断。
- 局部 `--orbit X Y Z SPAN` 默认 0、90、180 度，可选 `--angles`，命名为 Front、Side、Back，其余如 Yaw42。省略轨道与目标记录时采用保存的活动相机或 `--camera` 指定的正交、透视相机，视图名 Camera。单视图层，禁用边界裁切和立体相机。`--size W H` 不用于正式校准，相机模式维持原长宽比。
- `--pixel 视图 X Y` 可重复，使用单幅原分辨率、左上原点的整数坐标。查看 `views.视图.probes[].hits` 按距离排列的物体、面、UV、贴图和透明提示。分别测瑕疵点、邻近正常点、相邻角度，判断前后遮挡或材质问题。射线可能多次穿过同一对象，同位实例也会重复命中。结合 object、instance、face、distance 和世界坐标区分同深度记录与不同表面，不能把命中次数当作几何层数。原始纹素不等同最终颜色。

### 把同名分段直接交给原有误差工具

对本版投影及实渲人工核对后整理 `pairs.json`。按 [面部同名分段格式](face-match.md) 填对象数组。视角用 Front、Side、Back，坐标为各列内部左上原点的原像素，禁止混入另一个版本的实测线。每个连续段单列，示例只表示格式。

```json
[
  {"view":"Front","id":"eye.L.iris.1","target":[[12,15],[35,19]],"observed":[[12,16],[35,20]]},
  {"view":"Side","id":"eye.R.iris.1","target":[],"observed":[]}
]
```

```powershell
& $bl @look segments "$project/face-segments" --report "$project/face-lines/report.json" --pairs "$project/pairs.json"
```

此命令核对原工程、校准文件、目标图和模型投影摘要，复用原有双向距离计算。读 `measurements.segments`，按部件编号查看每个局部红蓝叠图、原图裁框、峰值位置、漏线和多余线。两边都不可见时记为不可测，不出空图。它不能验证手工录入的语义、来源或可见性，记录取线依据、对应视图和本次核对结论。

## 曲面贴合、UV 与材质

```powershell
& $bl @look inspect "$project/attach" --only 'Nostril*' 'Brow*' --clearance-to 'Head • V9 | orbital loops & cheek'
& $bl @look uv "$project/uv" --tiles 1001 --stretch 5
& $bl @look views "$project/layers" --guide $guide --plates $plates --render layers
& $bl @look views "$project/alpha" --guide $guide --plates $plates --render alpha
& $bl @look views "$project/checker" --render checker
```

- 目标必须是当前工程里的精确网格名。`clearance` 测求值顶点到目标表面的最近距离，系统单位已设置时另给毫米值。原生毛发按控制点扣除半径上界。它不判内外，也不证明表面无穿插。结合侧影、原有眉睫检查、发束与衣片接触检查复核。
- `uv` 查看缺失、退化、越界、跨图块、拉伸和检查覆盖。按项目填写全部 UDIM 编号。拉伸阈值用于筛查。程序化静态材质可无 UV，按用途记录。`layers` 按对象分色，`alpha` 用中性材质看常见透明分支，`checker` 标出渲染 UV 方向，无该层时显示洋红。读取诊断警告，恢复正式材质再看实际像素。

## 保护对象、比较和局部补丁

先按 `inspect` 的真实名称列出受保护对象和共享依赖。保护已认可的头脸、眼部各层、控制器、发型、相机等，具体范围服从本轮任务。通配式要检查匹配清单，不能误保护当前要改的分件。`compare` 可直接用于原有专精脚本、手工修改等产生的候选，无须改写原有建模代码。

```powershell
$keep = @('00_HEAD*','Head *','Pupil.*','Jade iris.*','Sclera.*')
& $bl @look compare "$project/check03" --against "$project/Hair03.blend" --expect $base.sha256 --protect @keep
& $bl @look patch "$project/hair04" --expect $base.sha256 --script "$project/fix.py" --protect @keep --ref "$plates/Ink.png"
```

`compare` 只读，检查 `revision.diff` 的增删、变化字段和 `violations`。保护项变化返回非零，不合入候选。尤其留意材质、形态键、骨架、修改器和驱动。对象快照只覆盖部分数据，无法保护同一路径下被替换的外部资源、全部世界设置或渲染观感。即使差异为空，也要重拍受保护的基准机位。

局部修补只用自己编写或已审阅的可信项目脚本，独立定义 `def patch(project):`，接收新目录 Path，在已打开的场景内改动。不能自行开关文件、保存工程、写出外部资源或运行外来指令。入口随新目录复制，`--include` 可加同级 Python 模块，`--ref` 记录外部输入摘要。保护比较不隔离脚本自身文件操作。优先保留手工改动，避免从初版重建。

`patch`、`garment`、`transfer` 要求 `--expect` 匹配基准。先核对保护项，再另存并重开复查，成功产物为新目录中的 `candidate.blend`。若失败，不取临时文件交付。补丁入口和项目内实际导入模块会作为文本快照嵌入，配套 `character-3d.history.json`。保留原始基准、依赖文件、工具版本和人工记录。原生专精建模脚本未经此入口时，按原流程保留脚本和参数，不声称已嵌入。

[建模手册、形变和实时交付](parts-runtime.md) 仅按委托需要使用。
