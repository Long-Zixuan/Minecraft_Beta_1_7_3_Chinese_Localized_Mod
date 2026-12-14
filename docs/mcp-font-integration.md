# MCP 字体集成指南（方案 A：替换 FontRenderer）

目标：用 16px 中文字形、真正的 Unicode 渲染器，替换原版 8px FontRenderer，
彻底解决「中文糊 / 缺字 / 按钮物品名空白」。

## 0. 准备（生成字体与数据包）

```bat
pip install Pillow
python font\build_font.py
python build.py --jar "C:\Users\你\.minecraft\versions\b1.7.3\b1.7.3.jar" --mcp --out-dir dist-mcp
```

产出：

- `font/default.png`（16px、32 列紧凑图集）
- `font/charset.txt`（字符表，FontRenderer 运行时读取）
- `dist-mcp\B1.7.3-汉化补丁-1.2.0.zip`（字符串汉化 class + lang + 上面两个字体文件）

> `--mcp` 会**跳过** RenderEngine/FontRenderer 的字节码补丁，因为这两处由你重编译的
> FontRenderer 接管（它自己上传贴图，不经过 RenderEngine）。

## 1. 用 MCP 替换 FontRenderer

1. 用 MCP 4.3 / RetroMCP-Java 反编译 Beta 1.7.3；
2. 打开 `src/net/minecraft/src/FontRenderer.java`，**整体替换**为项目里的
   [`font/FontRenderer.java`](../font/FontRenderer.java)；
3. 若你的反编译版本方法名不同，按下面「方法映射」改名即可（签名保持一致）；

| 本项目里的名字 | 混淆类 sj 里的方法 |
|----------------|-------------------|
| `drawString(String,int,int,int)` | `sj.b(...)`（4 参、无阴影） |
| `drawStringWithShadow(String,int,int,int)` | `sj.a(...)`（4 参、带阴影） |
| `getStringWidth(String)` | `sj.a(String)` |
| `renderString(String,int,int,int,boolean)` | `sj.a(...,Z)`（私有） |
| `drawSplitString(String,int,int,int,int)` | `sj.a(String,int,int,int,int)` |
| `splitStringWidth(String,int)` | `sj.a(String,int)` |
| 构造 `FontRenderer(GameSettings,String,RenderEngine)` | `sj(kv,Ljava/lang/String;Lji;)` |

4. 重新编译 → `reobfuscate` → 得到新的 FontRenderer.class（会被混淆成 `sj.class`）。

## 2. 安装

1. 用压缩软件打开 `b1.7.3.jar`，**删除 `META-INF`**；
2. 把 `dist-mcp\B1.7.3-汉化补丁-1.2.0.zip` 里的所有文件拖进去覆盖；
3. 再把第 1 步得到的 `sj.class`（新 FontRenderer）拖进去覆盖同名文件；
4. 启动。

## 3. 已验证与注意事项

- ✅ `font/FontRenderer.java` 已用桩类 `javac` **编译通过**；
- ✅ 16px 图集预览清晰可读；
- ⚠️ **行高**：原版 UI 按 9px 行距排版，16px 字形在**多行**文本（聊天、多行提示框）
  可能轻微重叠；按钮、菜单、物品名等**单行**文本不受影响，显示正常；
- 若想要更小字号：把 `font/build_font.py` 的 `GLYPH_SIZE` 改成 12，同时把
  `font/FontRenderer.java` 的 `GLYPH` 也改成 12，重新生成 + 重编译。

## 4. 常见问题

- **编译报错说找不到 sess/方法**：把 `FontRenderer.java` 里对应调用改成你反编译
  项目里的名字（不同 MCP 映射名字略有差异），签名不要动。
- **中文仍是方框/空白**：确认 `font/default.png`（16px）和 `font/charset.txt` 都进
  jar 了，且 `charset.txt` 顺序与 `font/default.png` 一致（由同一脚本一起生成）。
