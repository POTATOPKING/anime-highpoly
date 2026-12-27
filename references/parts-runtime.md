# 部件索引、可选手册与动态交付

## 不改变验收顺序的部件记录

沿用每个角色的一份进度记录和稳定的部件编号。先关联原图和五组参考，按阶段补充可见结构、来源、图号、机位、推断段、遮挡层次、连接点、实渲、遗留问题、认可范围和下一步授权。多格图写明行列或原像素裁框。第一阶段只记录设计与主要结构，不在面部确认继续前拆编号发束，不在发型通过前制衣或试算。只修局部就沿用原项目记录。

整角色或复杂分件优先用 [part_book.py](../scripts/part_book.py) 建工作索引。用户只要参考或已有清单够用时，无须另做手册。若需要纸面或 PDF 交接，按原画、比例、头脸、分区发束、身体、衣片、配饰、整装分配页面。按实际授权阶段组织，部件图说明装配次序和关键截面。将工作书稿放在项目内的 `book.json`，原图放同级 `assets`。图号全书唯一。每个图位带身份、视角、用途、范围和可读图注。示例只演示索引，其他图组按实际材料续填。

```json
{
  "title":"角色名 · AI 建模指导手册","edition":"r01",
  "cover":{"id":"cover.art","file":"Art.png","status":"待核"},
  "pages":[{"id":"face","title":"眼睛与下颌","section":"头部",
    "intro":"先核对左右眼的倾角，再核对颏尖位置。",
    "rows":[{"label":"正面","figures":[
      {"id":"eye.front","file":"Art.png","view":"Front","role":"原画",
       "source":"原画","status":"待核","scope":"左右眼","tags":["虹膜","眼裂"],
       "caption":"对照高光位置和上睑遮挡，深度待侧面核实。"}
    ]}]}]
}
```

```powershell
$book = (Resolve-Path './scripts/part_book.py').Path
$dir = 'D:/Projects/MyCharacter/Book'
python -X utf8 -B $book index "$dir/book.json" "$dir/index01"
python -X utf8 -B $book find "$dir/index01/book.index.json" 虹膜
python -X utf8 -B $book find "$dir/index01/book.index.json" --id eye.front
```

工作索引检查书稿和图像摘要，换图后复核来源再用新目录重建。`crop` 可填原图左上为原点的 [左,上,右,下]。工作版允许推定图，标注范围。检索命中后实际打开原图核对，索引状态不构成授权。

正式 PDF 仅在需要时生成。封面和正文只收经核实的原画和当前版模型图。检查每张图，核实后逐一填 `"status":"生效"`，书稿顶层写 `"model_source":"Face02.blend"` 和逐文件来源表，例如 `"approved_sources":{"Art.png":"原画","Face.png":"Face02.blend"}`。每个 `source` 与表内一致，版次不可空。按用户实际验收范围定稿。不同版本另存。下列命令使用本机已有的 ReportLab、Pillow、pypdf 及微软雅黑字体。重开逐页检查图文、跳转、缩放和截框。

```powershell
$docpy = 'python'
& $docpy -X utf8 -B $book pdf "$dir/book.json" "$dir/pdf01"
python -X utf8 -B $book find "$dir/pdf01/guide.index.json" --page 2
```

## 已有绑定、权重和形态键

只有用户需要可动或实时交付时才扩展，完整角色在原阶段静态验收之后单独工作。既有绑定的局部复查仅测本轮影响范围，不扩大授权。保留原有素头闭眼、眉睫和发束联动检查。下列命令沿用 [检查与版本保护](stage-review.md) 的 `$look`、`$base`、`$keep`。把示例名改成实际对象和骨骼名，先检查原文件、正版授权、静置姿态、单位、骨架、蒙皮和变形空间。

```powershell
& $bl @look garment "$project/fit01" --reference "$project/before-body.blend" --body Body --garment Blouse --max-gap 0.012 --weights --protect @keep --expect $base.sha256
& $bl @look transfer "$project/key01" --donor "$project/face-keys.blend" --object Face --donor-object Face --keys Blink_L Blink_R --protect 'Body' --expect $base.sha256
& $bl @look deform "$project/test01" --recipe "$project/poses.json" --baseline "$project/earlier.blend"
```

- `garment` 读取另一个工程里的同名原始身体，以对应表面位移调整当前贴身衣物。原身体和新身体拓扑一致，衣物单用户，静置姿态和世界变换一致。`--max-gap` 按场景单位填写，示例值不能当作通用容差。`--weights` 才转移变形骨权重。只用于贴身区域的初始匹配，垂裙、袖口、长发和挂件另设权重与动态。原高模仍按裁片和布料求解制作。
- `transfer` 从另一个工程按顶点顺序迁移相对形态键，需要相同拓扑、正确的解剖对应和坐标。保留现有同名键，冲突时停止。检查形态键遮罩、驱动、左右以及中立状态。两种操作均只生成候选，不覆盖母版。分别从正确版本起步，不能把示例命令当作自动串联。
- `poses.json` 例如 `{"tests":[{"name":"half","object":"Face","keys":{"Blink_L":0.5}},{"name":"bend","object":"Body","bones":{"LowerArm_L":[0,0,35]}}]}`。旋转按骨骼局部 XYZ 度。`--baseline` 可省略。按真实位移、受影响边长倍率、塌陷、过度拉伸及相对退步定位问题。单独看 `deform.passed`、`regression_free` 和逐项结果。受驱动器控制的键要从现有控制器实测，未产生位移时查驱动。脚本只在内存试姿，不创建动作。
- 实际变形验证需看半闭到全闭、转眼后眨眼再睁眼、微笑和发音口型，手肘、膝、颈和多层裙摆的极限姿态。核对脚底滑动、回摆和穿插。次级运动按时间顺序求值，记录风险帧和相邻过渡。未做片段实渲不能宣布动态通过。

## 实时交付核查

不把高模直接当运行时成品。先明确目标端、预算、格式、骨骼和表情映射。另存运行时版本，处理拓扑、UV、烘焙、法线、骨骼和权重，检查多层透明、材质和变形。先试一个最容易穿帮的组合。静态未绑定资产仍用 [原静态导出流程](local.md)。已有带骨架的独立 GLB 可冷启动回读。

```powershell
& $bl -b --factory-startup --disable-autoexec --python-exit-code 1 -P $review -- glb "$project/runtime01" --file "$project/character.glb"
```

对照 `glb.declared` 和实际导入的网格、三角面、骨架、动作范围、形态键与丢图清单。只检查自包含 GLB 在 Blender 的读入。目标引擎、VRM 版本和实际播放须按交付要求另行核实。区分 Blender 结果、目标端结果和未验证项，不宣称自动完成重拓扑、绑定或引擎验收。
