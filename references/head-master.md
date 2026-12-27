# 参数化素头和面部检查

用到母版时按[准备资源](local.md)生成。文件位于本技能的 assets/head、assets/head/family 和 assets/body 目录。

## 按任务选入口

- 按年龄感、脸型和眼型选择时，先读[六套可调素头](head-family.md)。新母版包含下表的 18 项及 4 项扩展。归零返回所选母版的基础网格。原始 Linen 文件保持 18 项，示例路径使用该版。切换母版时要重新导出其基础网格并校准参考，不要跨母版套用局部位移数据。

- 只想调脸或验证预设，复制 「HeadMaster.blend」，无需 Python 或插件。Blender 5.3.1 已实测。无发版保留耳、颈、眉眼、皮肤、原有灯光与相机。中性形态来自 Linen V9。保留外部带发工程做遮挡验收。
- 近正面原图用 [landmarks.py](../scripts/head/landmarks.py)。多角度下颌、表面光顺检查、三维点对迁移用 [geometry.py](../scripts/head/geometry.py)。读写 Blender 工程用 [bridge.py](../scripts/head/bridge.py)，联动回归用 [audit.py](../scripts/head/audit.py)。
- 既有母版的功能测试和版本对照可直接在副本上运行。涉及新角色、改原设或重做几何时，先回主技能按五组参考流程执行。把母版当作起点，保持角色自己的五官比例和眼神。原始图、推断视图、已批准目标、模型自测要分开记录。

## 拖动与复位

打开副本，选中 **00_HEAD • 头部参数**，可在大纲中搜索 00_HEAD。属性编辑器 → 对象属性（橙色方块）→ 自定义属性。拖动编号项或悬停按 Backspace 恢复默认值。数字均为无量纲，除 blink 为 0 到 1，其余为 −1 到 1。初次建议以 0.1 为步长。全零回到原形。先调下脸，再调眼形，再调视线和表情。连续叠加极值可能穿插。

| 编号 | JSON 名称 | 正方向 |
|---|---|---|
|01–05|jaw / taper / length / projection / cheek|宽下颌 / 宽颏 / 延长颏尖 / 前伸下巴 / 饱满脸颊|
|06–08|nose / mouth / smile|鼻尖前伸 / 加宽嘴 / 嘴角上提|
|09–11|spacing / angle / wide|增大眼距 / 上挑眼尾 / 加宽眼裂|
|12–13|brow / slope|抬眉 / 抬眉尾|
|14–15|iris / pupil|放大虹膜组 / 仅放大瞳孔|
|16–18|lookX / lookZ / blink|向画面右 / 向上 / 闭眼|

眼白、虹膜、高光与眉睫保留独立物件。眼睑用形态键控制，接近全闭时眼白和瞳片内退。上、下睫分别按对应眼线带的三角面及重心权重跟随，保留原始偏移。改动拓扑、眼部物件或基形后要重算绑定。此版为静态头部及表情测试，无身体骨架、口腔说话系统或完整表情库。不要对任意外来头模直接运行 [build_master.py](../scripts/head/build_master.py)，该转换器仅适配原始 Linen V9 的坐标、眼部命名与顶点序。新拓扑可使用三维对应点与截面功能。

## 本机 PowerShell

每次运行创建新工作目录。脚本不覆盖现有工程。下列路径仅作示例安装，出错时看命令返回码，失败后修正输入并换新输出名。用独立 Python 环境做图像和数值计算，Blender 只读写场景。使用 -B 避免写入技能目录。

```powershell
$S = "$HOME/.codex/skills/anime-highpoly"
$D = "$S/scripts/head"
$A = "$S/assets/head"
$R = './runtime'
$py = 'python'
$bl = 'blender'
$W = (New-Item -ItemType Directory -Path ("D:/Projects/Head_" + [guid]::NewGuid().ToString("N"))).FullName
$flags = @('-b','--factory-startup','--disable-autoexec','--python-exit-code','1','-P')
& $bl @flags "$D/bridge.py" -- "$A/HeadMaster.blend" "$W/variant.blend" --preset "$A/variation.json"
& $bl @flags "$D/bridge.py" -- "$W/variant.blend" "$W/reset.blend" --preset "$A/neutral.json"
& $bl @flags "$D/bridge.py" -- "$A/HeadMaster.blend" "$W/base.npz"
& $bl @flags "$D/audit.py" -- "$W/reset.blend" "$W/check.json"
```

预设是完整状态，未给定的参数归零。中性 [neutral.json](../assets/head/neutral.json)、组合 [variation.json](../assets/head/variation.json)、眼部 [eye.json](../assets/head/eye.json) 均可复制。若要保留原状态，导出时省略 --preset。audit 检查 initial、base、reset、invalid_drivers、profiles。要对照 V9，末尾额外传原始 V9 路径。控制网格比较暂时关闭副本修改器，成图仍需开着修改器复查。法线转角只能筛查部分折叠。逐项回看正脸、左右 3/4、侧脸及闭眼，尤其检查眼白穿出与眼角断开。

## 1　近正面定位

```powershell
& $py -B "$D/landmarks.py" "$W/front.png" "$W/points.json" --runtime $R
& $py -B "$D/review_points.py" "$W/front.png" "$W/points.json" "$W/review.html"
```

用 [review_points.py](../scripts/head/review_points.py) 生成本地网页，核对原图哈希后可拖动修正并导出带初始值的二维 JSON。未核准时只存草稿。网页嵌入原图，按原图权限保存。

先把原始正脸图放在 front.png。多脸指定 --face 0（按得分降序）或 --box x0 y0 x1 y1（原图像素，左上原点，Y 向下）。七组框做稳定性检查，输出 28 个中位点、分数、最大漂移和原始候选。默认漂移超过脸框宽度 2.5% 或得分低于 0.65 时列入 review。高置信也可能错，放大对照原图逐点确认。严重遮挡、侧脸、低分辨率改为人工定点。禁止直接把二维点塞进三维插值器。先对齐镜头与比例，在已对准的模型或另一独立视角上确定深度。

## 2–4　下脸拟合、局部修形和截面

坐标使用世界毫米，Z 向上，正面沿 +Y 看。导出包含 basis、evaluated、faces、单位和变换。默认找 Head • 开头的对象，其他名称用 --object "实际网格名"。网格须无修改器，必要时在副本上制作拓扑稳定的控制网格。求解与 RBF 以 basis 为基准，截面读 evaluated。想对已拟合结果再次局部修形时，先另存冻结了当前形状的副本并重新取样。

```powershell
& $py -B "$D/geometry.py" solve "$W/base.npz" "$A/rounded_input.json" "$W/solve.json" --preset "$W/fit.json"
& $bl @flags "$D/bridge.py" -- "$A/HeadMaster.blend" "$W/fit.blend" --preset "$W/fit.json"
& $bl @flags "$D/bridge.py" -- "$W/fit.blend" "$W/fit.npz"
& $py -B "$D/geometry.py" sections "$W/fit.npz" "$A/sections.json" "$W/profiles.json" --reference "$W/base.npz"
```

- [轮廓样例](../assets/head/rounded_input.json)是母版模拟数据。实用时替换成同尺度正交画面的裸脸轮廓，排除头发、耳饰、颈部和透视变形。每行 z 是高度，angle 是水平角度（度），side 取 ±1，u 为 max(side × (X cosθ − Y sinθ))。例如正面图右边界取 side=1，左边界取 side=−1 并把相对中心的有符号横坐标反号。用已知宽度换算像素。至少两个不同训练角度，预留独立角度并标 holdout=true。以 held_mm 和各角度的峰值复核，避免把不受轮廓约束的参数一起求解。默认示例用 jaw、taper、projection、length、cheek。
- [截面样例](../assets/head/sections.json)中 axis=z 沿 X 取样，axis=x 沿 Z 取样。at_mm 定切平面，range_mm 为起点、终点、间距，sigma_mm 为高斯平滑尺度。默认读最前方 Y，side=back 取最远处。绕开眼裂等开口，缺交点时分段。固定同一间距与尺度再比深度和曲率，inspect_mm 仅标待查位置。鼻尖、唇峰等有意转折不应一律磨平。
- [点对样例](../assets/head/anchor_example.json)取自 Linen V8→V9 的单侧脸颊，默认仅诊断。换成当前源网格上 5–512 个独立、非共面三维点 source_mm 和同序 target_mm。核对 leave_one_out_mm、recheck、轴向控制范围和未参与拟合的点。bounds_mm 为内框下界、上界、各轴外部渐变宽度，max_mm 限制位移。mirror_x=true 时使用正 X 一侧点对，要求中线为 X=0。先看诊断，确认点对与范围后把工作副本 confirmed 改为 true，并指定 --delta。仅凭自动点位不得确认。
 
```powershell
Copy-Item -LiteralPath "$A/anchor_example.json" -Destination "$W/pairs.json"
& $py -B "$D/geometry.py" rbf "$W/base.npz" "$W/pairs.json" "$W/review.json"
# 用自己的点对复核并确认后再运行以下命令
& $py -B "$D/geometry.py" rbf "$W/base.npz" "$W/pairs.json" "$W/warp.json" --delta "$W/delta.npz"
& $bl @flags "$D/bridge.py" -- "$A/HeadMaster.blend" "$W/local.blend" --fit "$W/delta.npz"
```

最后一行必须用导出对应 NPZ 的原工程。脚本检查顶点、面角索引、矩阵和单位。母版新增 fit19 等控制，普通网格新增 RBF 形态键。局部位移只写入指定网格，修到眼口边界须分别处理配件并复验。新工程重开后再次导出 NPZ，以独立取样点比较均值、P95、最大值和差异图。分别说明目标来源、留出数据、局部退步与未测项目。

## 运行环境与复现

使用前可用 Python 3.13 建虚拟环境，安装 [requirements.txt](../scripts/head/requirements.txt)，torch 与 torchvision 选择对应的 CPU 版。将 [HRNet](https://huggingface.co/hysts/anime-face-detector-hrnetv2/resolve/9b3435248b26aeb82e2a8578fe9d86d5d57158af/model.safetensors) 与 [YOLOv3](https://huggingface.co/hysts/anime-face-detector-yolov3/resolve/afdd4226a79ae8bb81f334dbcffd34f8cc000c38/model.safetensors) 分别放到运行目录 hrnet.safetensors 和 yolov3.safetensors，用 --runtime 或 ANIME_HEAD_RUNTIME 指定。权重和虚拟环境未打入技能包。模型推理只在本地运行。权重文件的 SHA-256 分别为 e71271376406a743c01528a0460637fcc06e72aeeea583f85007cc72dc8b7a4a 和 23bbc708146bcbc1c910f00fe152adbc70d7658d875a0121eaf4ee61d978b2c4。
