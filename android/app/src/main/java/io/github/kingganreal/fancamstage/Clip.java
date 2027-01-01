package io.github.kingganreal.fancamstage;

import android.content.Context;
import android.database.Cursor;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.PorterDuff;
import android.graphics.PorterDuffXfermode;
import android.graphics.Rect;
import android.media.MediaMetadataRetriever;
import android.net.Uri;
import android.provider.OpenableColumns;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.UUID;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * A clip saved by the web app ("저장"), copied into the app's own folder.
 * Layouts are the ones in js/player.js: sbs / tb = colour and alpha side by side / stacked,
 * circle = the picture with a 16 px strip under it that says whether she is shown.
 */
final class Clip {
    static final int CIRCLE_STRIP = 16;
    private static final Pattern SAVED = Pattern.compile("\\.stage-(sbs|tb|circle)", Pattern.CASE_INSENSITIVE);

    String id, name, layout;
    /** Size of the picture itself, without the alpha half or the strip. */
    int width, height;
    long created;
    File video, thumb;

    float aspect() { return (float) width / height; }
    int frameWidth() { return layout.equals("sbs") ? width * 2 : width; }
    int frameHeight() {
        return layout.equals("tb") ? height * 2 : layout.equals("circle") ? height + CIRCLE_STRIP : height;
    }

    private static File dir(Context c) {
        File d = new File(c.getFilesDir(), "clips");
        d.mkdirs();
        return d;
    }

    static List<Clip> all(Context c) {
        List<Clip> out = new ArrayList<>();
        File[] files = dir(c).listFiles((d, n) -> n.endsWith(".json"));
        if (files != null) for (File f : files) {
            try { out.add(read(f)); } catch (IOException | JSONException ignored) { /* half-written: skip it */ }
        }
        out.sort((a, b) -> Long.compare(b.created, a.created));
        return out;
    }

    static Clip find(Context c, String id) {
        for (Clip k : all(c)) if (k.id.equals(id)) return k;
        return null;
    }

    private static Clip read(File f) throws IOException, JSONException {
        JSONObject o = new JSONObject(new String(Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8));
        Clip k = new Clip();
        k.id = o.getString("id");
        k.name = o.getString("name");
        k.layout = o.getString("layout");
        k.width = o.getInt("width");
        k.height = o.getInt("height");
        k.created = o.getLong("created");
        k.video = new File(f.getParentFile(), k.id + ".mp4");
        k.thumb = new File(f.getParentFile(), k.id + ".png");
        return k;
    }

    void delete() {
        new File(video.getParentFile(), id + ".json").delete();
        video.delete();
        thumb.delete();
    }

    /** Copies a file in. Slow: call it off the main thread. The exception's message is for the user. */
    static Clip add(Context c, Uri uri) throws IOException {
        String file = displayName(c, uri);
        if (file.toLowerCase(Locale.ROOT).endsWith(".fancam3d")) throw new IOException("3D 클립은 폰 앱에서 아직 못 띄워요.");
        Clip k = new Clip();
        k.id = UUID.randomUUID().toString();
        k.created = System.currentTimeMillis();
        k.video = new File(dir(c), k.id + ".mp4");
        k.thumb = new File(dir(c), k.id + ".png");
        boolean ok = false;
        try {
            try (InputStream in = c.getContentResolver().openInputStream(uri); OutputStream out = new FileOutputStream(k.video)) {
                if (in == null) throw new IOException("파일을 열 수 없어요.");
                byte[] buf = new byte[1 << 16];
                for (int n; (n = in.read(buf)) > 0; ) out.write(buf, 0, n);
            } catch (SecurityException e) {
                throw new IOException("이 파일을 읽을 권한이 없어요.");
            }
            k.inspect(file);
            JSONObject o = new JSONObject();
            o.put("id", k.id).put("name", k.name).put("layout", k.layout)
                .put("width", k.width).put("height", k.height).put("created", k.created);
            Files.write(new File(dir(c), k.id + ".json").toPath(), o.toString().getBytes(StandardCharsets.UTF_8));
            ok = true;
            return k;
        } catch (JSONException e) {
            throw new IOException(e.getMessage());
        } finally {
            if (!ok) k.delete();
        }
    }

    private void inspect(String file) throws IOException {
        MediaMetadataRetriever r = new MediaMetadataRetriever();
        Bitmap frame;
        int w, h;
        try {
            r.setDataSource(video.getPath());
            w = Integer.parseInt(r.extractMetadata(MediaMetadataRetriever.METADATA_KEY_VIDEO_WIDTH));
            h = Integer.parseInt(r.extractMetadata(MediaMetadataRetriever.METADATA_KEY_VIDEO_HEIGHT));
            long ms = Long.parseLong(r.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION));
            frame = r.getFrameAtTime(Math.min(1000, ms / 3) * 1000);
        } catch (RuntimeException e) {
            throw new IOException("영상을 열 수 없어요.");
        } finally {
            r.release();
        }
        if (frame == null) throw new IOException("영상을 열 수 없어요.");

        Matcher m = SAVED.matcher(file);
        boolean named = m.find();
        // KakaoTalk and others rename files, so the shape of the frame has to do then.
        layout = named ? m.group(1).toLowerCase(Locale.ROOT) : h == w + CIRCLE_STRIP ? "circle" : w >= h ? "sbs" : "tb";
        width = layout.equals("sbs") ? w / 2 : w;
        height = layout.equals("circle") ? h - CIRCLE_STRIP : layout.equals("tb") ? h / 2 : h;
        if (!named && !layout.equals("circle") && !greyAlpha(frame)) {
            throw new IOException("직캠 스테이지에서 \"저장\"한 클립이 아니에요.");
        }
        name = (named ? file.substring(0, m.start()) : file.replaceAll("(?i)\\.mp4$", "")).trim();
        if (name.isEmpty()) name = "클립";
        try (OutputStream out = new FileOutputStream(thumb)) {
            thumbnail(frame).compress(Bitmap.CompressFormat.PNG, 100, out);
        }
    }

    private Rect half(Bitmap f, boolean alpha) {
        float sx = (float) f.getWidth() / frameWidth(), sy = (float) f.getHeight() / frameHeight();
        int x = alpha && layout.equals("sbs") ? width : 0, y = alpha && layout.equals("tb") ? height : 0;
        return new Rect(Math.round(x * sx), Math.round(y * sy), Math.round((x + width) * sx), Math.round((y + height) * sy));
    }

    /** The alpha half of a real clip has no colour in it. */
    private boolean greyAlpha(Bitmap f) {
        Rect a = half(f, true);
        int coloured = 0, n = 0;
        for (int j = 0; j < 40; j++) for (int i = 0; i < 40; i++) {
            int p = f.getPixel(a.left + (int) ((i + .5f) * a.width() / 40), a.top + (int) ((j + .5f) * a.height() / 40));
            int hi = Math.max(Color.red(p), Math.max(Color.green(p), Color.blue(p)));
            int lo = Math.min(Color.red(p), Math.min(Color.green(p), Color.blue(p)));
            if (hi - lo > 24) coloured++;
            n++;
        }
        return coloured < n * 0.02;
    }

    private Bitmap thumbnail(Bitmap f) {
        float s = Math.min(1, 360f / Math.max(width, height));
        int w = Math.max(1, Math.round(width * s)), h = Math.max(1, Math.round(height * s));
        Rect to = new Rect(0, 0, w, h);
        Paint smooth = new Paint(Paint.FILTER_BITMAP_FLAG | Paint.ANTI_ALIAS_FLAG);
        Bitmap out = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888);
        Canvas c = new Canvas(out);
        if (layout.equals("circle")) {
            c.drawCircle(w / 2f, h / 2f, Math.min(w, h) / 2f, smooth);
            smooth.setXfermode(new PorterDuffXfermode(PorterDuff.Mode.SRC_IN));
            c.drawBitmap(f, half(f, false), to, smooth);
            return out;
        }
        c.drawBitmap(f, half(f, false), to, smooth);
        Bitmap alpha = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888);
        new Canvas(alpha).drawBitmap(f, half(f, true), to, smooth);
        int[] px = new int[w * h], al = new int[w * h];
        out.getPixels(px, 0, w, 0, 0, w, h);
        alpha.getPixels(al, 0, w, 0, 0, w, h);
        for (int i = 0; i < px.length; i++) px[i] = (px[i] & 0xffffff) | (Color.red(al[i]) << 24);
        out.setPixels(px, 0, w, 0, 0, w, h);
        return out;
    }

    private static String displayName(Context c, Uri uri) {
        try (Cursor q = c.getContentResolver().query(uri, new String[] { OpenableColumns.DISPLAY_NAME }, null, null, null)) {
            if (q != null && q.moveToFirst() && q.getString(0) != null) return q.getString(0);
        } catch (RuntimeException ignored) { /* no name given: fall through */ }
        String last = uri.getLastPathSegment();
        return last == null ? "클립.mp4" : last;
    }
}
