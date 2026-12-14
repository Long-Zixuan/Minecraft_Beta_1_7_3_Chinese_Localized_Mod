# Minecraft Beta 1.7.3 开发 Mod：研究笔记

本文整理「如何给 Beta 1.7.3 开发 Mod」，重点是**这个版本没有模组加载器**，
Mod 通过直接修改 `minecraft.jar` 安装（即「jar mod」时代）。

## 1. 时代背景

| 项目 | 说明 |
|------|------|
| 版本 | Minecraft Beta 1.7.3，2011-07-08 发布，是 1.8「冒险更新」前最后一个 Beta |
| 加载器 | **无 Forge/Fabric**。ModLoader 已出现但本汉化不依赖它，直接改 jar |
| 安装方式 | 打开 `bin/minecraft.jar` → 删 `META-INF` → 把改好的文件塞进去 |
| 语言 | Java 6（class 文件版本 50）编译 |
| 混淆 | 源码类名被混淆成 2~3 字母（如 `bdp` = GuiIngameMenu），但**字符串常量不混淆** |

## 2. 安装 Mod 的标准流程（jar mod）

来自 [Modrinth: Better Beta Chat]（同为 b1.7.3 jar mod）与社区老教程：

1. 找到 `minecraft.jar`（旧启动器在 `.minecraft/bin/minecraft.jar`；
   新启动器是 `versions/b1.7.3/b1.7.3.jar`，本质相同）。
2. 用 7-Zip / WinRAR 打开，**删除 `META-INF` 文件夹**。
   - 原因是：jar 里的 `.SF`/`.DSA` 签名校验整个 jar，改了 class 就会
     `SecurityException` 启动失败；删掉 META-INF 即关闭校验。
3. 把 Mod 提供的 `.class` / 资源文件拖进去覆盖同名文件。
4. 保存、启动。

> 关键坑：如果 jar 里有多个嵌套的 META-INF，也都要删干净（见 StackOverflow
> 关于 corrupt jar 的讨论）。

## 3. 反编译 / 重编译工具链

做「改代码」类 Mod 需要反编译→改→重编译→重新混淆（reobfuscate）：

- **MCP 4.3** 官方对应 Beta 1.7.3（[MCP Old Releases] 记录：v4.3 = MC 1.7.3）。
- MCP 已停更，社区有现代化替代：
  - **[RetroMCP-Java]**（MCPHackers）—— 一键下载 jar、支持 Beta 1.7.3 等众多老版本；
  - **[1.7.3-LTS]** / [Dereku/1.7.3-LTS] —— 针对 Beta 1.7.3 的 MCP 补丁包。
- 中文图文教程：[beta1.7.3 客户端的反编译与打包运行及修改游戏标题]（mcmod.cn），
  步骤：改 MCP 的 `commands.py`（清空 `md5srvlist`）→ 拷入 b1.7.3.jar 与 lwjgl
  依赖 → `decompile.bat` → 用 JDK 6 级别编译 → 打包 jar → 覆盖回版本目录。

**重编译要点**：语言级别/目标设为 Java 6；重新混淆后类名才能被游戏其它部分正确
引用；改完记得删 META-INF。

## 4. 汉化类 Mod 的两条路线

汉化本质上就是把英文字符串换成中文。Beta 1.7.3 的文本有两种存放方式：

| 存放位置 | 内容举例 | 汉化方法 |
|----------|----------|----------|
| `lang/en_US.lang`（StringTranslate 读取） | 菜单、多人游戏、按键设置等 | 翻译 lang 文件值 |
| class 常量池里的字符串常量 | 窗口标题 `"Minecraft"`、物品/方块名、死亡信息、成就名 | 替换 class 里的字符串常量 |

本项目的 `patch.py` 走的是**第二条路的自动化版**：不反编译、不重编译，直接改
class 文件的常量池字符串，同时对混淆后的原版 jar 有效——这是最稳、最快、最不易
出错的做法（反编译/重编译整套流程对汉化来说过重）。

## 5. 为什么中文还需要「字体」这一步

原版字体 `font/default.png` 是 128×128、8×8/字、256 个 ASCII 字形，中文（码点
>255）根本画不出来。所以 2011 年的中文补丁都自带「中文显示引擎 + 字库」：

- [MineCraft 1.6&1.7 汉化及中文输入补丁]（yyjdelete）—— 替换 `font/default.png`
  + `font.txt` + 专门的 class 补丁；
- [Русификация — Minecraft wiki] 也记载：Beta 时代俄化 = 直接翻译 `en_US.lang`
  + 重绘字体。

本项目对应做法见 [`../font/README.md`](../font/README.md)。

## 6. 参考文献

- [Modrinth: Better Beta Chat]（b1.7.3 jar mod 安装说明）
- [MCP Old Releases]（MCP 4.3 = 1.7.3）
- [RetroMCP-Java]
- [1.7.3-LTS] / [Dereku/1.7.3-LTS]
- [beta1.7.3 客户端的反编译与打包运行及修改游戏标题]（mcmod.cn）
- [MineCraft 1.6&1.7 汉化及中文输入补丁]（mcbbs 存档）
- [Русификация — Minecraft wiki]

[Modrinth: Better Beta Chat]: https://modrinth.com/mod/better-beta-chat
[MCP Old Releases]: https://web.archive.org/web/20150427034239/http:/mcpold.ocean-labs.de/index.php/MCP_Old_Releases
[RetroMCP-Java]: https://github.com/MCPHackers/RetroMCP-Java
[1.7.3-LTS]: https://github.com/ModificationStation/1.7.3-LTS
[Dereku/1.7.3-LTS]: https://github.com/Dereku/1.7.3-LTS
[beta1.7.3 客户端的反编译与打包运行及修改游戏标题]: https://www.mcmod.cn/post/4197.html
[MineCraft 1.6&1.7 汉化及中文输入补丁]: https://archive.mcbbs.run/thread.html?t=6387
[Русификация — Minecraft wiki]: https://wiki-minecraft.ru/%D0%A0%D1%83%D1%81%D0%B8%D1%84%D0%B8%D0%BA%D0%B0%D1%86%D0%B8%D1%8F
