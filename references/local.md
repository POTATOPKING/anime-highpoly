# 安装、准备母版与复查交付

从 [GitHub 下载](https://github.com/TIEWANGBA/anime-highpoly/archive/refs/heads/main.zip)后解压，把包含 SKILL.md 的文件夹命名为 `anime-highpoly`。放在 `~/.codex/skills/` 下，Windows 也可使用 `$HOME\.codex\skills\anime-highpoly`。先备份已有同名版本。新开会话，在提示词中写 `$anime-highpoly` 并附上角色卡。没有 Codex 也可按本文使用命令行工具。

## 最小环境

- 实测 Windows、Blender 5.3.1 和 Python 3.13。示例及模板生成使用普通 Python 启动 Blender 后台进程，不要求安装 bpy 或下载模型权重。其他系统请用本机可执行文件路径。下列命令均从含 SKILL.md 的目录执行，可将 python 换成 python3。
- 普通 Python 与 Blender 内置 Python 分开。首次试跑无需 pip。若 Blender 不在 PATH 中，给示例或模板命令加 `--blender "完整路径"`，或设置 `BLENDER_EXECUTABLE`。其他章节的 PowerShell 命令以 blender、D:/Projects 等作示例，请替换为本机实际路径。
- 出图使用宿主提供的图像生成能力或已有同版资料。本包没有接入自动上传参考图的服务。用别人提供的工程前检查脚本与资源。模型读回命令默认禁用自动运行。
- 只做参考图时不运行模板、演示和建模命令。脚本不会替用户批准下一阶段。

## 重建随附示例

```sh
python scripts/demo.py ../celeste-quick --draft
python scripts/demo.py ../celeste-quick --draft --check-only
```

第一条在新目录生成 Celeste.blend、Locks.json、三张预览、Celeste.glb 和 mesh-check.json。第二条只检查现有输出。完整演示用新的目录，例如 `python scripts/demo.py ../celeste-full`，包含正侧八方向、头顶及特写共 12 图。脚本只处理内置原创静态示例，用 [portable_guides.py](../scripts/portable_guides.py) 构造发束曲面和胸针，避免依赖相邻技能。示例相机仅适用于 Celeste。

## 准备资源

```sh
python scripts/prepare_assets.py --only base
python scripts/prepare_assets.py --only 06_Long
python scripts/prepare_assets.py --only body
```

第一条用标准库从 XZ 无损存档还原 HeadMaster.blend，并验证 SHA-256。第二条调用 Blender 从中性头生成指定脸型，第三条生成可调人台。也可直接运行 `python scripts/prepare_assets.py` 批量生成全部。完整展开建议预留 1 GB 空间。存档已去除作者机器的文件夹路径。模板生成脚本保留已有同名变体，不覆盖修改过的基形。需要重新生成时另解压一份。

- 中性头在 `assets/head/HeadMaster.blend`。六套带 22 项控制的脸型在 `assets/head/family/`，见[选型与预设](head-family.md)。先另存角色副本再编辑。
- 可调人台在 `assets/body/Atelier.blend`。按已确认的角色比例调手臂和站姿，参考[身体与制衣](body-atelier.md)。脚本中的 Linen V14 适配器和 V9 构建脚本是特定历史工程的接口，原始完整工程未收录。使用通用母版不需要这些历史工程。

## 按功能选依赖

| 需要使用 | 额外条件 |
|---|---|
| 演示、模板生成、钢笔标点数值比较、静态悬链线 | Python 标准库。生成几何时另需 Blender |
| 五组图筛查、发流提取、数值拟合和裁片求解 | 在独立虚拟环境中执行 `python -m pip install -r requirements.txt` |
| 自动面部标点 | 按[头部工具](head-master.md)另装 [检测环境](../scripts/head/requirements.txt) 和两个本地权重。不做自动定位可省略 |
| 发束网格与导轨 | 普通网格流程不依赖 HairMesh。另存 .hairmesh 导轨时需启用对应的 HairMesh 1.2 插件并保留插件环境。Sculta 文件仅作可选输入示例 |
| 索引与 PDF | 普通索引走标准库。PDF 另需 ReportLab、Pillow、pypdf 和能显示中文的字体，见[手册](parts-runtime.md) |

手工标点可先试 `python scripts/tpose_compare.py examples/ink.json --reference examples/expected.json --out ../tpose-check.json`。两份点表是演示用合成数据，不是角色案例的实测值。用新的输出文件名。更多说明见[三视图](three-plates.md#proportions)。

## 静态 GLB 回读

仅用于允许导出的无绑定静态场景副本。隔离展台、隐藏对象和参考板。该脚本对骨骼、驱动和复杂约束有前置检查，不用于直接导出带控制器的生产工程。

```sh
blender -b --factory-startup --disable-autoexec character.blend --python-exit-code 1 -P scripts/export_check.py -- ../new-review
```

查看 mesh-check.json 中的 evaluated、reimport、units_match 与 triangles_match。回读检查尺寸与三角面数。顶点可因 UV 接缝或硬边拆分。另查表面穿插、遮挡、复杂着色和材质变化。交付可动版本还需要绑定与动作测试。
