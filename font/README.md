# Beta 1.7.3 中文字体（FontRenderer）说明

## 为什么必须改字体

Minecraft Beta 1.7.3 的默认字体是 `font/default.png`：

- 尺寸 128×128，每个字形 **8×8** 像素；
- 一共只有 **256 个字形**（纯 ASCII + 少量符号）；
- `FontRenderer` 里写死了 `int[] charWidth = new int[256]`，渲染时按
  `(字符码 % 16) * 8` / `(字符码 / 16) * 8` 去贴图里取字形。

中文有几千个汉字，码点远大于 256。所以**只替换文字、不改字体渲染器的话，
中文会全部显示成竖条/方框**。这就是截图里那个乱码的原因。

## 本目录方案（最小改动）

`build_font.py` 生成 **「槽位 = Unicode 码点」** 布局的大图集：

- 8px/字、**256 列**、**2048×2048**（覆盖整个 BMP 0..65535）；
- 字符放在槽位 `code`：`col = code % 256`，`row = code / 256`。

这样原版 `FontRenderer` 只需改 4 处常量就能读取它（**字号仍 8px，行高不变**）：

| 改动 | 原值 | 新值 |
|------|------|------|
| `charWidth` 数组 | `new int[256]` | `new int[65536]` |
| 字形列计算 | `% 16` | `% 256` |
| 字形行计算 | `/ 16` | `/ 256` |
| 贴图坐标除数 | `128.0F` | `2048.0F` |

**完整步骤、MCP 编译/重混淆流程、自检清单见
[`../docs/font-patch-guide.md`](../docs/font-patch-guide.md)。**

## 文件

| 文件 | 作用 |
|------|------|
| `build_font.py` | 生成 `default.png`（2048×2048、槽位=码点） |
| `default.png` | 由上面脚本生成（需先运行） |
| `layout.json` | 图集参数与「渲染器要改的常量」备忘 |
| `charset.txt` | 仅作记录（渲染器不读） |
| `FontRenderer.java` | 参考实现（槽位=码点版，供对照或整体替换） |

## 使用步骤

1. 生成字体（需 Pillow）：
   ```bat
   pip install Pillow
   python font\build_font.py
   ```
2. 按 [`../docs/font-patch-guide.md`](../docs/font-patch-guide.md) 改 `FontRenderer.java`
   的 4 处常量，用 MCP 重新编译 + reobfuscate，把新 class 覆盖进 jar。
3. 用 `build.py` 重新打包，把补丁包里的文件（含新 `default.png`）拖进 jar，
   删 `META-INF`。

## 已知限制

- 只渲染 `translations.py` 里实际用到的字（几百个），因此图集虽然 2048×2048，
  大部分格子是空的。玩家聊天/告示牌输入任意中文需要完整 GBK/BIG5 字库
  （那是另一个量级的「中文输入补丁」），本汉化包不包含。
- 8px 汉字比英文略小、复杂字会像素化，但与原版行高一致、不会破坏多行排版。
  想要更大字号见指南第 5 节（需额外处理行距）。

## 免责说明

修改 class 属于对游戏程序的修改，请仅在你拥有正版账号、符合 Mojang EULA
的前提下使用。`FontRenderer.java` 是参考实现，方法名以你 MCP 反编译结果为准。
