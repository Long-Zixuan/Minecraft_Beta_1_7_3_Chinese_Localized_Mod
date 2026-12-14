// 混淆名版 FontRenderer —— 直接编译进 b1.7.3（无需 MCP）
// 类名 sj，方法 a/b 与游戏调用方一致；依赖 kv=GameSettings, ji=RenderEngine, nw=Tessellator
// 由 build_all.py 自动编译成 sj.class

import java.awt.image.BufferedImage;
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.util.HashMap;
import java.util.Map;
import javax.imageio.ImageIO;
import org.lwjgl.BufferUtils;
import org.lwjgl.opengl.GL11;

public class sj
{
    public static final int GLYPH = 12;
    public static final int COLS = 32;

    private int tex = 0;
    private int tw = 1;
    private int th = 1;
    private final Map<Character, Integer> slots = new HashMap<Character, Integer>();
    private final int[] cw = new int[65536];
    private final int[] gx0 = new int[65536];
    private final int[] gx1 = new int[65536];
    private final int[] colorCode = new int[32];
    private boolean ok = false;
    private int dbgCalls = 0;

    private static void dbg(String s)
    {
        try
        {
            java.io.PrintWriter pw = new java.io.PrintWriter(new java.io.OutputStreamWriter(
                    new java.io.FileOutputStream("C:/Users/Long_/AppData/Roaming/.minecraft/font_debug.txt", true),
                    "UTF-8"));
            pw.println(s);
            pw.close();
        }
        catch (Throwable t)
        {
        }
    }

    public sj(kv gs, String path, ji re)
    {
        for (int i = 0; i < 32; i++)
        {
            int j = (i >> 3 & 1) * 85;
            int k = (i >> 2 & 1) * 170 + j;
            int l = (i >> 1 & 1) * 170 + j;
            int i1 = (i & 1) * 170 + j;
            if (i == 6) k += 85;
            if (i >= 16) { k /= 4; l /= 4; i1 /= 4; }
            colorCode[i] = (k & 255) << 16 | (l & 255) << 8 | (i1 & 255);
        }
        load();
    }

    private void load()
    {
        dbg("=== load start ===");
        try
        {
            java.io.InputStream in = sj.class.getResourceAsStream("/font/default.png");
            dbg("default.png resource: " + (in != null));
            BufferedImage img = ImageIO.read(in);
            dbg("img: " + (img == null ? "NULL" : img.getWidth() + "x" + img.getHeight()));
            if (img == null) { dbg("img NULL -> abort"); return; }
            tw = img.getWidth();
            th = img.getHeight();
            int[] px = new int[tw * th];
            img.getRGB(0, 0, tw, th, px, 0, tw);

            java.nio.ByteBuffer buf = BufferUtils.createByteBuffer(tw * th * 4);
            for (int i = 0; i < px.length; i++)
            {
                int p = px[i];
                buf.put((byte) (p >> 16 & 0xFF));
                buf.put((byte) (p >> 8 & 0xFF));
                buf.put((byte) (p & 0xFF));
                buf.put((byte) (p >> 24 & 0xFF));
            }
            buf.flip();
            tex = GL11.glGenTextures();
            GL11.glBindTexture(GL11.GL_TEXTURE_2D, tex);
            GL11.glTexParameteri(GL11.GL_TEXTURE_2D, GL11.GL_TEXTURE_MIN_FILTER, GL11.GL_NEAREST);
            GL11.glTexParameteri(GL11.GL_TEXTURE_2D, GL11.GL_TEXTURE_MAG_FILTER, GL11.GL_NEAREST);
            GL11.glTexImage2D(GL11.GL_TEXTURE_2D, 0, GL11.GL_RGBA, tw, th, 0,
                    GL11.GL_RGBA, GL11.GL_UNSIGNED_BYTE, buf);
            dbg("texture uploaded tex=" + tex);

            java.io.InputStream cs = sj.class.getResourceAsStream("/font/charset.txt");
            dbg("charset.txt resource: " + (cs != null));
            BufferedReader r = new BufferedReader(new InputStreamReader(cs, "UTF-8"));
            String line;
            int slot = 0;
            while ((line = r.readLine()) != null)
            {
                if (line.length() > 0)
                {
                    char ch = line.charAt(0);
                    slots.put(ch, slot);
                    scan(ch, slot, px);
                }
                slot++;
            }
            r.close();
            dbg("charset lines=" + slot + " slots=" + slots.size());
            ok = true;
            dbg("ok=true");
        }
        catch (Throwable t)
        {
            dbg("LOAD EXCEPTION: " + t);
            t.printStackTrace();
        }
    }

    private void scan(char ch, int slot, int[] px)
    {
        int col = slot % COLS;
        int row = slot / COLS;
        int left = GLYPH, right = -1;
        for (int dx = 0; dx < GLYPH; dx++)
        {
            for (int dy = 0; dy < GLYPH; dy++)
            {
                int x = col * GLYPH + dx;
                int y = row * GLYPH + dy;
                if ((px[x + y * tw] >> 24 & 255) > 0)
                {
                    if (dx < left) left = dx;
                    if (dx > right) right = dx;
                    break;
                }
            }
        }
        int c = ch;
        if (right < 0)
        {
            gx0[c] = 0; gx1[c] = 0;
            cw[c] = (c == ' ') ? 4 : 2;
        }
        else
        {
            gx0[c] = left; gx1[c] = right;
            cw[c] = (right - left + 1) + 1;
        }
    }

    // 4 参 a = drawStringWithShadow
    public void a(String s, int x, int y, int color)
    {
        a(s, x + 1, y + 1, (color & 0xFCFCFC) >> 2, false);
        a(s, x, y, color, false);
    }

    // b = drawString
    public void b(String s, int x, int y, int color)
    {
        a(s, x, y, color, false);
    }

    // a(String) = getStringWidth
    public int a(String s)
    {
        if (s == null) return 0;
        int w = 0;
        for (int i = 0; i < s.length(); i++)
        {
            char c = s.charAt(i);
            if (c == '\u00a7') { i++; continue; }
            w += cw[c] == 0 ? 4 : cw[c];
        }
        return w;
    }

    // 5 参 a = renderString
    private void a(String s, int x, int y, int color, boolean unused)
    {
        if (dbgCalls < 60) {
            dbg("render[" + dbgCalls + "] ok=" + ok + " x=" + x + " y=" + y
                + " color=" + Integer.toHexString(color) + " s=[" + s + "]");
            dbgCalls++;
        }
        if (!ok || s == null || s.length() == 0) return;
        GL11.glBindTexture(GL11.GL_TEXTURE_2D, tex);
        GL11.glColor4f((color >> 16 & 255) / 255.0F, (color >> 8 & 255) / 255.0F,
                (color & 255) / 255.0F, 1.0F);
        nw t = nw.a;
        t.b();
        int cur = color;
        for (int i = 0; i < s.length(); i++)
        {
            char c = s.charAt(i);
            if (c == '\u00a7' && i + 1 < s.length())
            {
                int idx = "0123456789abcdefklmnor".indexOf(Character.toLowerCase(s.charAt(i + 1)));
                if (idx >= 0)
                {
                    cur = colorCode[idx];
                    GL11.glColor4f((cur >> 16 & 255) / 255.0F, (cur >> 8 & 255) / 255.0F,
                            (cur & 255) / 255.0F, 1.0F);
                    i++;
                    continue;
                }
            }
            Integer so = slots.get(c);
            char draw = c;
            int slot;
            if (so != null)
            {
                slot = so.intValue();
            }
            else
            {
                Integer q = slots.get('?');
                if (q == null) { x += 4; continue; }
                slot = q.intValue();
                draw = '?';
            }
            int col = slot % COLS;
            int row = slot / COLS;
            int x0 = gx0[draw], x1 = gx1[draw], w = cw[draw] == 0 ? 4 : cw[draw];
            if (x1 >= x0)
            {
                int qw = x1 - x0 + 1;   // 四边形宽 = 字形实际像素宽，UV 与像素 1:1，不拉伸
                float u0 = (col * GLYPH + x0) / (float) tw;
                float v0 = (row * GLYPH) / (float) th;
                float u1 = (col * GLYPH + x1 + 1) / (float) tw;
                float v1 = (row * GLYPH + GLYPH) / (float) th;
                t.a(x, y + GLYPH, 0.0, u0, v1);
                t.a(x + qw, y + GLYPH, 0.0, u1, v1);
                t.a(x + qw, y, 0.0, u1, v0);
                t.a(x, y, 0.0, u0, v0);
            }
            x += w;
        }
        t.a();
    }

    // 5 参 a(int...) = drawSplitString
    public void a(String s, int x, int y, int width, int color)
    {
        if (s == null) return;
        int start = 0, ly = y;
        for (int i = 0; i <= s.length(); i++)
        {
            if (i == s.length() || s.charAt(i) == '\n')
            {
                a(s.substring(start, i), x, ly, color, false);
                ly += GLYPH;
                start = i + 1;
            }
        }
    }

    // 2 参 a = splitStringWidth
    public int a(String s, int width)
    {
        if (s == null) return 0;
        int w = 0;
        for (int i = 0; i < s.length(); i++)
        {
            char c = s.charAt(i);
            int cv = cw[c] == 0 ? 4 : cw[c];
            if (w + cv > width) break;
            w += cv;
        }
        return w;
    }
}
