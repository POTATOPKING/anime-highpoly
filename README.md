# Anime Highpoly · 从一张角色卡到 Blender 高模

**一个给 Codex 使用的二次元角色建模技能。** 从角色卡提炼多角度目标，再在 Blender 里分阶段制作头脸、发束、饰品、身体和衣装。每一步都可以看图验收，保留上一个通过的版本。

<p align="center">
  <img src="docs/images/card.webp" width="25%" alt="输入的冕服角色卡">
  <img src="docs/images/front.webp" width="37.5%" alt="04.9 空手 TPOSE 全身正面实渲">
  <img src="docs/images/portrait.webp" width="33%" alt="04.9 半身实渲">
</p>
<p align="center"><em>左为原画，中间和右侧是同一版 Blender 模型的正面与近景。点击图片可放大。</em></p>

[**图文全流程**](docs/process.md) · [**下载分享包**](https://github.com/TIEWANGBA/anime-highpoly/archive/refs/heads/main.zip) · [安装与示例](references/local.md) · [技能入口](SKILL.md) · [English](docs/english.md)

**离线看过程**　解压后双击 `Showcase.html`，用方向键翻看九个制作节点，在 TPOSE 页拖动滑块对照立体图与钢笔线。无需安装 Blender。

### 这张图是怎么做成立体角色的？

冕板遮住了颅顶，宽袖藏住了肘和腕，双手分别握剑、拿杯。最早的转面图沿用了这个动作，能看清服饰，却很难量准手长。我们把道具暂时移开，保留冠冕、珠帘、眼镜和腰佩，用空手 **TPOSE** 重新确定肩、肘、腕和指尖的位置。

![空手 TPOSE 钢笔稿](docs/images/tpose.webp)

| 阶段 | 实际工作 | 停下来检查什么 |
| --- | --- | --- |
| 01 参考 | 设定和立体预想各 12 个角度，另出灰模、相对深度、钢笔三视图 | 先对照原画量头肩和头身，再把钢笔稿叠回立体源图。五组都确认后再建模 |
| 02 头脸 | 选择母版，调整下颌、眼裂、虹膜、瞳孔和眼睑 | 近景看眼神，转侧看鼻唇、下巴和远眼 |
| 03 头发 | 把影响发流与视线的饰品先放到位，再排发束 | 戴着眼镜和冠饰核对刘海、露额、镜腿和发尾 |
| 04 身体与衣装 | 校准人台、手和袖口，调整裁片、重力褶、层距与材质 | 正侧背叠线，检查穿插，重开工程复拍，按需回读 GLB |

<p align="center">
  <img src="docs/images/face.webp" width="45%" alt="第二阶段面部与双眼">
  <img src="docs/images/glasses.webp" width="52.5%" alt="第三阶段完整佩戴的眼窗">
</p>

![第四阶段空手 TPOSE 全身实渲与细节](docs/images/final.webp)

角色案例记录到第四阶段 **04.9 待验收稿**，保留了返工过程。[查看前后对比、袖褶、腰封剖面和肤色测试](docs/process.md)。示例图中的剑、杯和四位小助手没有加入当前 TPOSE 实渲。单图看不见的背面与深度仍依赖设计判断。

## 用自己的角色卡开始

1. 下载 ZIP，解压后把含有 `SKILL.md` 的文件夹命名为 `anime-highpoly`，放到 `~/.codex/skills/`。如果已经安装过，先另存旧版。
2. 在能使用该技能的新会话中附上角色图。准备新视图需要可用的图像生成工具，也可以提供现成的同版视图。制作模型需要本地 Blender。
3. 发送下面的第一条指令。只想审图时可以停在这里。

> 用 $anime-highpoly 处理这张角色卡。先出五组空手 TPOSE 参考，保留身上佩戴物。单独展示立体和钢笔三视图，标出头肩、手长和裙摆的比例差异。等我确认后再建模。

确认后可逐阶段使用[示例指令](docs/process.md#prompts)。换发型、改衣服或只调灯光时，指明可以改动的部件和需要保护的版本。

## 先试跑一个可复现的例子

安装 Python 和 Blender 后，在解压目录执行。示例已在 **Blender 5.3.1** 上实测。若 Blender 不在 PATH 中，在命令末尾追加 `--blender "Blender 可执行文件的完整路径"`。输出目录须尚不存在。

```sh
python scripts/demo.py ../celeste-preview --draft
```

<img align="right" src="docs/images/celeste.webp" alt="独立例子 Celeste 的快速实渲" width="180">

脚本按内置截面搭建原创示例 Celeste，生成可编辑的 `.blend`、发束导轨、3 张预览、静态 GLB 和回读报告。省略 `--draft` 可渲染 12 个视角。示例不需要联网、模型权重或插件。[查看本次回读数据](docs/demo-check.json)。

角色卡案例和 Celeste 的用途不同。前者展示从单图出发的交互式制作过程，后者用来验证你的 Blender 环境。任意角色仍要逐次确认参考、调整几何与材质。

<br clear="right">

### 可用的建模工具

- [素头库](references/head-family.md) 包含中性头模、六套脸型的生成配方和每套 22 项可调参数。[人台与服装](references/body-atelier.md) 包含人体控制器、裁片放松求解、悬链线与层间复测。运行下列命令生成母版。
- [三视图量测](references/three-plates.md) 支持手工标点比较和图格筛查。[发束工作流](references/hair-flow.md) 保留导轨、截面与逐束反馈。[模型检查](references/stage-review.md) 支持投影、遮挡定位和版本保护。
- [运行环境](references/local.md) 列出依赖与可选功能。未捆绑 Blender、外部模型权重、商业角色网格或建模服务。

```sh
python scripts/prepare_assets.py
```

## 来源与许可

项目代码、流程文档与自制通用模板采用 [MPL 2.0](LICENSE)。场景检查和部分参考工具来自 [CheshireMew/character-3d](https://github.com/CheshireMew/character-3d)，保留[原始声明](scripts/character3d/NOTICE)与[版本索引](scripts/character3d/ORIGIN.json)。感谢原作者。

冕服角色卡与案例图仅用于说明工作过程，未随代码授予角色或素材的再分发许可。完整案例工程和第三方手部网格未收录。详见[素材与署名](NOTICE.md)。
