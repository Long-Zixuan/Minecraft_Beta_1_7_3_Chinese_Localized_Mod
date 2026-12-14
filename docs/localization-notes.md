# 汉化技术细节与局限

## patch.py 是怎么替换字符串的

`.class` 文件开头的常量池（constant pool）里，每个字符串字面量是一条
`CONSTANT_Utf8` 条目，并被一条 `CONSTANT_String` 引用。patch.py：

1. 解析常量池，记录所有 `CONSTANT_Utf8` 条目（偏移 + 解码后的值）；
2. 只挑**被 `CONSTANT_String` 引用**的那些（避免误改字段名/方法名/描述符）；
3. 值命中 `translations.py` 的 `HARDCODED` 字典 → 用「修改过的 UTF-8」编码中文
   写回，并同步更新长度字段；
4. 其余字节原样拼接，保证 class 结构不变。

**为什么对混淆后的 jar 有效**：混淆只改类名/方法名/字段名，**不改字符串常量**，
所以 `"Singleplayer"` 之类在混淆后的 class 里依然是明文英文。

**替换的安全边界**：
- 只改「被 CONSTANT_String 引用」的 Utf8，不会碰方法/字段名；
- 多个字符串常量共享同一 Utf8 时去重后一次替换，索引不变，class 依旧合法；
- 中文都是 BMP 字符，修改过的 UTF-8 与标准 UTF-8 编码一致，不会出现
  NUL/代理对等边缘情况。

## lang/en_US.lang 的翻译

`StringTranslate` 从 `/lang/en_US.lang` 读 `key=value`。patch.py 用「按值匹配」：
对每一行 `key=EnglishValue`，拿 `EnglishValue` 去 `HARDCODED` 里查，命中就换成
中文值。这样**不需要预先知道确切的 key**，只要英文原文在词典里即可。

同时额外写入 `lang/zh_CN.lang`（同内容的副本），供希望按语言文件加载的版本使用。

## 已知局限

1. **字体**：不装中文字体，中文显示为方框/空白。见 `font/README.md`。
2. **字符串拼接**：少数文本是运行时用 `StringBuilder` 拼出来的（例如带玩家名的
   死亡信息用了 `%1$s` 占位符）。词典已覆盖带占位符的完整格式串，但如果有
   **拆分后拼接**的短语（如 `"Save"` + `" "` + `"and quit"`），替换后可能不通顺，
   需用 `--report` 核对。
3. **中文输入**：聊天/告示牌中文输入不在范围内（需完整字库 + 输入法补丁）。
4. **版本精确性**：仅针对 Beta 1.7.3。相邻 Beta 版本字符串可能略有出入，建议
   用 `python patch.py --jar <jar> --report` 核对漏译项。
5. **字体渲染参考实现未实测**：`font/FontRenderer.java` 是参考实现，需对照你
   自己反编译出的源码微调字段/方法名后重新编译（见 `font/README.md`）。

## 如何核对翻译覆盖率

```bat
python patch.py --jar "C:\...\minecraft.jar" --report
```

会列出 jar 中所有「尚未翻译」的英文字符串常量，把它们补进 `translations.py` 即可。
