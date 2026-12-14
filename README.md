# Minecraft Beta 1.7.3 汉化包（Mod）

把 2011 年的 Minecraft **Beta 1.7.3** 界面、物品/方块名、死亡信息、成就等英文
文本汉化成简体中文的「jar mod」。**没有模组加载器**，玩家直接把改好的文件塞进
`minecraft.jar`（即「jar mod」）。

> 本仓库只包含**汉化工具链与翻译数据**，不包含 Minecraft 本体。你需要自己提供
> 正版 `minecraft.jar`（仅限拥有正版账号、符合 [Mojang EULA] 的前提下使用）。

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

```bat
:: 1) 准备你的正版 b1.7.3.jar（.minecraft\versions\b1.7.3\b1.7.3.jar）

:: 2) 生成中文字体（必须，否则中文显示为方框）
pip install Pillow
python font\build_font.py

:: 3) 一键打包（字符串汉化 + lang + 字体 + RenderEngine/FontRenderer 字节码修复 全自动）
python build.py --jar "C:\Users\你\.minecraft\versions\b1.7.3\b1.7.3.jar"
```

产出在 `dist\`：

- `dist\B1.7.3-汉化补丁-1.1.0.zip` —— 只含**替换/新增文件**（汉化 class、lang、
  中文字体、以及已修复的 `ji.class`(RenderEngine) 和 `sj.class`(FontRenderer)），
  按 jar 内相对路径排好。**不会生成或改动完整的 jar。**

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

## 字体修复

原版字体只有 256 个 ASCII 字形、8×8 格；中文码点远超 256，且 8px 画不下汉字。
因此有两条路：

### 方案 A（推荐）：MCP 重编译 FontRenderer（16px，清晰可读）

用 16px 中文字形 + 真正的 Unicode 渲染器替换原版 FontRenderer，中文清晰、
无缺字、无按钮/物品名空白。步骤见
[`docs/mcp-font-integration.md`](docs/mcp-font-integration.md)，核心是：

```bat
python font\build_font.py
python build.py --jar "<jar>" --mcp --out-dir dist-mcp
:: 然后用 MCP 把 font\FontRenderer.java 编进游戏（详见指南）
```

`font/FontRenderer.java` 已用桩类 `javac` 编译通过；16px 图集预览见
`font/preview16.png`。

### 方案 B：字节码补丁（8px，无需 MCP，仅兼容）

`build.py`（不带 `--mcp`）会自动对 `ji.class`(RenderEngine) 与 `sj.class`(FontRenderer)
做字节级补丁。8px 中文偏糊、且受显示列表机制限制，效果有限；原理见
[`docs/font-patch-guide.md`](docs/font-patch-guide.md)。

## 补译 / 校对

翻译词典在 [`translations.py`](translations.py) 的 `HARDCODED` 字典里。想看看
jar 里还有哪些英文没翻，运行：

```bat
python patch.py --jar "C:\...\minecraft.jar" --report
```

它会列出所有尚未翻译的英文字符串，把它们补进 `HARDCODED` 即可。

## 重要限制（务必阅读）

- **中文字体**：需先运行 `font\build_font.py` 生成 `font/default.png`（2048×2048）。
  否则中文仍是方框。字体是 **8px**，与原版字号一致、不会破坏多行排版。
- **中文输入**：本包只汉化「界面文本」，不包含聊天/告示牌中文输入法（那是当年
  单独的「中文输入补丁」，需要完整 GBK/BIG5 字库 + 输入法支持）。
- **版本**：仅针对 Beta 1.7.3。混淆类名 `ji`(RenderEngine)/`sj`(FontRenderer) 已按
  实际 b1.7.3 jar 验证；其它版本可能不同。
- 参考与致谢：MCP 4.3 / RetroMCP-Java / 1.7.3-LTS（反编译工具链），以及 2011 年
  社区的中文汉化补丁思路（[mcbbs 汉化及中文输入补丁] 等）。

[Mojang EULA]: https://www.minecraft.net/en-us/eula
[mcbbs 汉化及中文输入补丁]: https://archive.mcbbs.run/thread.html?t=6387
