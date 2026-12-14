# 字体修复指南：用 MCP 重编译 FontRenderer（最小改动）

适用：你已经用 `build.py` 打好包、装进 jar 后发现**中文是竖条乱码**。
原因就是原版 `FontRenderer` 只会按 8×8/16 列/256 槽去采样，而中文码点远超 256。
本指南用**最小改动**让它认识中文字体，同时保留你反编译出的全部方法（不会出现缺方法编译不过）。

> 前置：已反编译出源码（MCP 4.3 / RetroMCP-Java / 1.7.3-LTS），且能重新编译。
> 反编译流程见 [`modding-guide.md`](modding-guide.md)。

## 0. 先重新生成字体

字体生成器已改成「槽位 = Unicode 码点」的新布局（8px/字、256 列、2048×2048）：

```bat
python font\build_font.py
```

它会覆盖 `font/default.png`。确认 `font/layout.json` 里
`texture_width=2048`、`glyph_size=8`、`columns=256`。

## 1. 找到 FontRenderer.java

反编译后位于 `src/minecraft/net/minecraft/src/FontRenderer.java`
（RetroMCP-Java 可能在 `src/...`；总之类名是 `FontRenderer`）。

## 2. 只改 4 处常量

### 改动 A：字符宽度数组扩容

原版（`charWidth` 只有 256 个槽）：

```java
private int[] charWidth = new int[256];
```

改成：

```java
private int[] charWidth = new int[65536];   // 覆盖 char(0..65535)
```

### 改动 B：字形列号计算 `% 16` → `% 256`

在 `renderString`（或 `drawString` 底层调用的那个渲染方法）里，找
**用字符码算贴图列/行** 的两行（变量名可能不同，认 `% 16` / `/ 16` 即可）：

```java
int k = j % 16;      // 字形所在列
int l = j / 16;      // 字形所在行
```

改成：

```java
int k = j % 256;     // 256 列
int l = j / 256;     // 256 行
```

> 若你的源码是 `c % 16` / `c / 16` 或其它变量名，对应改成 `% 256` / `/ 256` 即可。

### 改动 C：贴图尺寸除数 `128.0F` → `2048.0F`

同一渲染方法里，计算贴图坐标的几行都除以旧的 128（贴图 128×128）：

```java
float f2 = (float)(k * glyphWidth) / 128.0F;
float f3 = (float)(l * glyphHeight) / 128.0F;
float f4 = (float)(k * glyphWidth + glyphWidth - 0.01F) / 128.0F;
float f5 = (float)(l * glyphHeight + glyphHeight - 0.01F) / 128.0F;
```

把这几处 `128.0F` 全部改成 `2048.0F`（新贴图 2048×2048）。

```java
float f2 = (float)(k * glyphWidth) / 2048.0F;
float f3 = (float)(l * glyphHeight) / 2048.0F;
float f4 = (float)(k * glyphWidth + glyphWidth - 0.01F) / 2048.0F;
float f5 = (float)(l * glyphHeight + glyphHeight - 0.01F) / 2048.0F;
```

### 改动 D：构造函数确认能扫满全部格子

构造函数里读 `default.png` 并填 `charWidth` 的循环，通常是：

```java
int k = i / glyphWidth;   // 列数 = 2048/8 = 256
int l = j / glyphHeight;  // 行数 = 2048/8 = 256
for (int i1 = 0; i1 < k * l; i1++) {
    ...
    charWidth[i1] = l1;
}
```

只要循环上界是 `k * l`（=65536），就**无需改动**。若你看到写死的 `256` 或
`i1 < 256`，把它改成 `i1 < charWidth.length`。

## 3. 重新编译 → reobfuscate → 塞回 jar

1. 用 MCP 的 `recompile.bat`（或 RetroMCP 的对应按钮）重新编译；
2. 再 `reobfuscate`（把 `net.minecraft.src.*` 转回混淆名）；
3. 得到新的 `FontRenderer.class`，路径是反编译/重混淆后的实际类路径
   （MCP 4.3 一般是 `net/minecraft/src/FontRenderer.class` 经 reobf 变成
   `xx.class` 这种混淆名）；
4. 把这个新 class **覆盖**进 `minecraft.jar` 里同名文件；
5. 确保其它由 `build.py` 产生的替换文件也都已放进 jar，并**删除 `META-INF`**。

> 简单做法：先按原流程把 `build.py` 的补丁包拖进 jar，再单独把这个新
> `FontRenderer.class` 拖进去覆盖。

## 3.5 常见崩溃：`BufferOverflowException`（贴图上传）

如果启动时报：

```
java.nio.BufferOverflowException
    at ...FontRenderer.loadFontTexture(...)
```

说明「把 png 像素写进 ByteBuffer」时**缓冲区大小算错**。正确写法是**每像素 4 字节**：

```java
int w = img.getWidth();
int h = img.getHeight();
int[] px = new int[w * h];
img.getRGB(0, 0, w, h, px, 0, w);

// 必须 w * h * 4（RGBA 各 1 字节），不是 w * h！
ByteBuffer buf = BufferUtils.createByteBuffer(w * h * 4);
for (int i = 0; i < px.length; i++)
{
    int p = px[i];
    buf.put((byte) (p >> 16 & 0xFF)); // R
    buf.put((byte) (p >> 8 & 0xFF));  // G
    buf.put((byte) (p & 0xFF));       // B
    buf.put((byte) (p >> 24 & 0xFF)); // A
}
buf.flip();
```

排查点：
- `createByteBuffer(...)` 里是不是漏了 `* 4`？
- 是不是把容量写死成了旧贴图的 `128 * 128 * 4`？
- `for` 循环是不是按 `px.length` 遍历、每像素恰好 put 4 次？

> 实测：对 2048×2048 图，`w*h*4 = 16777216` 字节，按上面写法**不会溢出**。
> 若你仍崩，把 `loadFontTexture` 整段贴给我。

## 4. 自检清单

- [ ] `font/default.png` 是 2048×2048、8px/字（`layout.json` 校验）
- [ ] `charWidth` 长度 65536
- [ ] 渲染方法里 `% 256`、`/ 256`
- [ ] 贴图坐标除数 `2048.0F`
- [ ] 构造函数 `charWidth[i1]` 的 `i1` 能走到 65535
- [ ] 重新编译无报错，reobf 后的 class 已覆盖进 jar
- [ ] jar 内 `META-INF` 已删除

## 5. 关于字号 / 清晰度（可选）

当前固定 **8px**，与原版字号一致，不会破坏行高与多行排版（聊天、提示框都安全）。
若想要更大的中文（16px），需要同时改：

- `build_font.py` 的 `GLYPH_SIZE = 16`（图集变 4096×4096）；
- 渲染方法的 `% 256`/`/ 256` 保持不变，除数改 `4096.0F`；
- **但注意**：16px 字形会高于原版 9px 行高，多行文本可能重叠，需要额外调整行距逻辑。
  一般建议先用 8px 跑通。

## 6. 仍不行怎么办

- 若编译报错：对比你反编译出的 FontRenderer.java 原始文件，确认只改了上述常量，
  没有动方法签名；
- 若改完仍是乱码：把 `FontRenderer.java` 里 `renderString` 方法贴给我，我按你
  实际的字节码/变量名给精确改法。
