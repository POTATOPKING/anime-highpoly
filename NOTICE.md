# 来源与素材范围

主项目的脚本、说明文字、原创示例 Celeste、可调素头及通用制衣工具以 [Mozilla Public License 2.0](LICENSE) 发布。通用母版是本项目的静态建模起点。随附源文件与工程适配器可供学习、修改和复测。

## 上游代码

[scripts/character3d](scripts/character3d) 收录 [CheshireMew/character-3d](https://github.com/CheshireMew/character-3d/tree/fb4867cd41ef5ee089f1460d5a9d1c9d6844cc24) 的部分源文件，来自提交 `fb4867cd41ef5ee089f1460d5a9d1c9d6844cc24`。Copyright (c) 2026 CheshireMew。保留 [NOTICE](scripts/character3d/NOTICE)、[许可证全文](scripts/character3d/LICENSE)和[文件来源与 Git 对象编号](scripts/character3d/ORIGIN.json)。未打包上游角色资产。

## 图像与模型

- `docs/images/` 中的冕服角色卡、参考板、过程图和效果图用于图文案例展示，代码许可证不覆盖这些图片或其中的角色设计。请勿把它们当成通用素材库。原始角色卡由项目委托者提供。早期设定与深度图包含生成和推断内容，实渲来自不同阶段的 Blender 工程。图文中分别说明了版本。
- 案例静态模型的手部在本地按委托复用，源角色为《异环》明音凛·全金属摇滚，角色与服装来自 Hotta Studio，源文件 StevenWicky199，PMX 转换署名绿豆qwq。没有收录原模型、手模、派生角色工程或 GLB。
- 参考文档提及的其他作品仅用于结构研究。通用头模没有移植研究样本的网格、贴图、权重或表情。Blender、HairMesh、Sculta、检测器与外部权重均未捆绑。若使用这些工具与素材，请分别核实对应授权。
- `docs/images/celeste.webp` 是随附原创程序化示例的实渲。角色案例与此示例独立。

## 方法参考

制衣研究时参考过 [OpenSew 2](https://github.com/MarcelloMorettoni/opensew-2)、[IPC Toolkit](https://github.com/ipc-sim/ipc-toolkit) 与 [Filament](https://github.com/google/filament) 的材料和接触处理思路。本包的规则裁片放松、静态悬链线与 Blender 网格检查分别实现，不要求安装这些项目。
