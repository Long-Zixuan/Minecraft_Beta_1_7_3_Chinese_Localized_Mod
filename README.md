![](https://cdn.modrinth.com/data/5vV6tCDu/images/0ab34a46d9814be15d35213f5963814f865ed50d.png)

# Minecraft Beta 1.7.3 汉化包（Mod）

把 2011 年的 Minecraft **Beta 1.7.3** 界面、物品/方块名、死亡信息、成就等英文
文本汉化成简体中文的「jar mod」。**没有模组加载器**，玩家直接把改好的文件塞进
`minecraft.jar`（即「jar mod」）。

> 本仓库只包含**汉化工具链与翻译数据**，不包含 Minecraft 本体。你需要自己提供
> 正版 `minecraft.jar`（仅限拥有正版账号、符合 [Mojang EULA] 的前提下使用）。

![](./screenshot/img1.png)

![](./screenshot/img2.png)

![](./screenshot/img3.png)

![](./screenshot/img4.png)

![](./screenshot/img5.png)

## 目录结构

```
B1_7_3Chinese/
├── patch.py                 # 字符串常量替换（界面文本、物品名等）
├── patch_renderengine.py    # 修补 RenderEngine 贴图缓冲区（1MB→32MB，修崩溃）
├── patch_fontrenderer.py    # 修补 FontRenderer 字形常量（256→65536 等，修乱码）
├── translations.py          # 汉化词典（英文 -> 简体中文），核心数据
├── build.py                 # 一键打包（以上全自动，只产出替换文件 zip）
├── build.bat                # Windows 双击/命令行入口
├── test_patch.py            # 自测
├── font/                    # 中文字体：生成器 + 参考实现
│   ├── build_font.py        #   生成中文字体贴图 default.png
│   ├── FontRenderer.java    #   支持 Unicode 的字体渲染器（参考，已不用）
│   └── README.md            #   字体说明
└── docs/
    ├── modding-guide.md     # Beta 1.7.3 开发 Mod 的研究笔记
    ├── localization-notes.md# 汉化技术细节与局限
    └── font-patch-guide.md  # 字体修复原理（现由 build.py 自动完成，仅供参考）
```

## 快速开始
在Release界面下载模组的zip文件，解压后用解压软件（例如BandZip）打开游戏的jar文件，将zip里面的文件全部拖入替换，然后删除jar内的META-INF文件夹后。启动游戏即可
### 如果您想自己编译mod，则按照以下步骤
在项目根目录（`B1_7_3Chinese`）下按顺序执行：

```bat
:: 1) 准备你的正版 b1.7.3.jar（.minecraft\versions\b1.7.3\b1.7.3.jar）

:: 2) 重新生成字体图集（换了字体/字号/对齐时运行；不换可跳过）
pip install Pillow
python font\build_font_combined.py

:: 3) 生成手动安装的补丁包 zip
python build_zip.py --jar "C:\Users\你\.minecraft\versions\b1.7.3\b1.7.3.jar"

:: 4)（可选）直接输出可替换的完整 jar，避免压缩软件改 jar 导致 CEN 损坏
python build_all.py --jar "...\b1.7.3.jar" --out-jar "dist\b1.7.3.jar"
```

产出在 `dist\`：

- `dist\我的世界Beta1.7.3汉化补丁.zip` —— 只含**替换/新增文件**（汉化后的 .class、
  `lang\en_US.lang`、`lang\stats_US.lang`、`font\default.png`、`font\charset.txt`、
  `sj.class`、`安装说明.txt`），共 41 个文件，按 jar 内相对路径排好。
  **不会生成或改动完整的 jar。**

> `build_zip.py` 会自动编译 `sj.class`（需要 javac），并打语言包与字体图集。

### 字体

- 字体文件：`font\FZG_CN.ttf`（破晓像素 PoxiaoPixel），随工程一起存放，脚本用**相对路径**引用；
- 字号：**12px**；渲染为**二值硬边**（无抗锯齿），避免 GUI 放大后发糊；
- 对齐：按字体基线对齐（英文/数字/中文共用一条基线）；
- 生成脚本：`font\build_font_combined.py`（`GLYPH_SIZE = 12`）。

### 手动安装（经典 jar mod 流程）

1. 用 7-Zip / WinRAR 打开 `b1.7.3.jar`；
2. **删除 jar 内的 `META-INF` 目录**（删签名，否则改过的 jar 无法启动）；
3. 把补丁包里的文件拖进去覆盖同名文件；
4. 保存，启动游戏。

> **不再需要 MCP 反编译重编译**：字体渲染所需的两处改动（RenderEngine 贴图缓冲区、
> FontRenderer 字形常量）已由 `build.py` 直接对字节码打补丁完成。

## 工作原理

Beta 1.7.3 的英文文本分两类存放：

1. **硬编码在 class 里** —— 窗口标题 `"Minecraft"`、物品/方块名、死亡信息、成就名等，
   以字符串常量写死在 `.class` 文件的常量池里。
   `patch.py` 直接解析常量池，把命中词典的英文替换成中文（**无需反编译/重编译**，
   对混淆后的 jar 也能用）。
2. **放在 `lang/en_US.lang` 里** —— 菜单、多人游戏、按键设置等界面文本，
   通过 `StringTranslate` 读取。`patch.py` 按「值」翻译每一行。

> 此外还提供一个兜底：`lang/zh_CN.lang`（与 en_US 同内容的翻译副本）。

## 补译 / 校对

翻译词典在 [`translations.py`](translations.py) 的 `HARDCODED` 字典里。想看看
jar 里还有哪些英文没翻，运行：

```bat
python patch.py --jar "C:\...\minecraft.jar" --report
```

它会列出所有尚未翻译的英文字符串，把它们补进 `HARDCODED` 即可。

## 重要限制（务必阅读）

- **中文字体**：需先运行 `font\build_font_combined.py` 生成 `font/default.png`（384×276）。
  否则中文仍是方框。字体是 **12px**（`font\FZG_CN.ttf`）。
- **中文输入**：本包只汉化「界面文本」，不包含聊天/告示牌中文输入法（那是当年
  单独的「中文输入补丁」，需要完整 GBK/BIG5 字库 + 输入法支持）。
- **版本**：仅针对 Beta 1.7.3。混淆类名 `ji`(RenderEngine)/`sj`(FontRenderer) 已按
  实际 b1.7.3 jar 验证；其它版本可能不同。
- 参考与致谢：MCP 4.3 / RetroMCP-Java / 1.7.3-LTS（反编译工具链），以及 2011 年
  社区的中文汉化补丁思路。

[Mojang EULA]: https://www.minecraft.net/en-us/eula
