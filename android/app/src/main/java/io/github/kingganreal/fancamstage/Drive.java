package io.github.kingganreal.fancamstage;

import android.content.Context;
import android.content.SharedPreferences;
import android.net.ConnectivityManager;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * Brings the clips that the web app keeps in the user's Google Drive (js/drive.js) onto the phone.
 * One way: nothing in Drive is ever changed or deleted from here. Deleting a clip on the phone only
 * hides it on the phone.
 *
 * Signing in is MainActivity's part; this gets an access token. All public methods and the
 * listener are for the main thread.
 */
final class Drive {
    interface Listener {
        /** Only the status line changed. */
        void progress();
        /** The list of clips, or what the card offers, changed. */
        void changed();
    }

    private static final String FILES = BuildConfig.DRIVE_BASE + "/drive/v3/files";
    private static Drive instance;

    static Drive get(Context c) {
        if (instance == null) instance = new Drive(c.getApplicationContext());
        return instance;
    }

    private static final class SignIn extends IOException {}

    private static final class Remote {
        String file, id, name;
        long size;
        JSONObject meta;
    }

    Listener listener;
    String status = "";
    boolean busy, needsSignIn;
    /** Waiting for Wi-Fi, in bytes. */
    long held;

    private final Context c;
    private final SharedPreferences prefs;
    private final Handler main = new Handler(Looper.getMainLooper());
    private final ExecutorService work = Executors.newSingleThreadExecutor();
    private final Set<String> failed = new HashSet<>(); // not worth another download until the app restarts
    private long last;
    private volatile int session; // goes up on disconnect: an older run stops
    private long lastProgress;

    private Drive(Context c) {
        this.c = c;
        prefs = c.getSharedPreferences("drive", Context.MODE_PRIVATE);
    }

    String account() { return prefs.getString("account", null); }
    boolean due() { return account() != null && !busy && System.currentTimeMillis() - last > 15_000; }
    int goneCount() { return gone().size(); }
    private Set<String> gone() { return new HashSet<>(prefs.getStringSet("gone", new HashSet<>())); }

    void connected(String account) { prefs.edit().putString("account", account).apply(); needsSignIn = false; }

    void disconnect() {
        session++;
        prefs.edit().clear().apply();
        // What's already on the phone stays, as if it had been put in by hand.
        for (Clip k : Clip.all(c)) if (k.drive != null) { k.drive = null; k.write(); }
        busy = false; needsSignIn = false; held = 0; status = ""; last = 0;
        if (listener != null) listener.changed();
    }

    /** The user deleted this clip on the phone: don't fetch it again. */
    void forget(Clip k) {
        if (k.drive == null) return;
        Set<String> g = gone();
        g.add(k.drive);
        prefs.edit().putStringSet("gone", g).apply();
    }

    void bringBack() { prefs.edit().remove("gone").apply(); }

    void say(String s) { status = s; if (listener != null) listener.changed(); }

    void sync(String token, boolean overMobile) {
        if (busy || account() == null) return;
        busy = true; needsSignIn = false; held = 0;
        int mine = session;
        say("드라이브 확인하는 중…");
        work.execute(() -> {
            String said;
            boolean signIn = false;
            try {
                said = run(token, overMobile, mine);
            } catch (SignIn e) {
                signIn = true;
                said = "구글 로그인을 다시 확인해야 해요.";
            } catch (IOException e) {
                Log.w("FancamStage", "drive", e);
                said = e instanceof Told ? e.getMessage() : "인터넷 연결이 끊겼어요. 다음에 이어서 받을게요.";
            } catch (JSONException | RuntimeException e) {
                Log.w("FancamStage", "drive", e);
                said = "드라이브를 읽지 못했어요.";
            }
            String s = said;
            boolean again = signIn;
            main.post(() -> {
                if (mine != session) return;
                busy = false;
                needsSignIn = again;
                last = System.currentTimeMillis();
                say(s);
            });
        });
    }

    /** An error whose message is meant for the user. */
    private static final class Told extends IOException { Told(String m) { super(m); } }

    private String run(String token, boolean overMobile, int mine) throws IOException, JSONException {
        Map<String, Remote> remote = list(token);
        if (mine != session) return "";
        Map<String, Clip> here = new LinkedHashMap<>();
        List<Clip> loose = new ArrayList<>();
        for (Clip k : Clip.all(c)) { if (k.drive != null) here.put(k.drive, k); else loose.add(k); }

        boolean changed = false;
        for (Clip k : here.values()) {
            Remote r = remote.get(k.drive);
            if (r == null) {
                // Deleted on another device. An empty Drive is more likely a mistake than a wish.
                if (remote.isEmpty()) continue;
                main.post(() -> { if (OverlayService.running != null) OverlayService.running.hide(k.id); k.delete(); });
                changed = true;
            } else if (!r.name.equals(k.name)) {
                k.name = r.name;
                k.write();
                changed = true;
            }
        }

        Set<String> gone = gone();
        List<Remote> want = new ArrayList<>();
        for (Remote r : remote.values()) {
            if (here.containsKey(r.id) || gone.contains(r.id) || failed.contains(r.id)) continue;
            Clip same = null; // put in by hand before Drive was connected
            for (Clip k : loose) if (k.name.equals(r.name) && k.video.length() == r.size) same = k;
            if (same != null) {
                same.drive = r.id;
                same.write();
                loose.remove(same);
            } else want.add(r);
        }
        if (changed) tellChanged(mine);
        if (want.isEmpty()) return remote.isEmpty() ? "드라이브에 클립이 없어요. 웹앱에서 같은 계정으로 동기화했는지 확인해 주세요." : "드라이브와 같아요.";

        long total = 0;
        for (Remote r : want) total += r.size;
        if (!overMobile && c.getSystemService(ConnectivityManager.class).isActiveNetworkMetered()) {
            long bytes = total;
            main.post(() -> { if (mine == session) held = bytes; });
            return "새 클립 " + want.size() + "개가 있어요. 와이파이에 연결되면 받을게요.";
        }
        int got = 0, bad = 0;
        for (Remote r : want) {
            if (mine != session) return "";
            try {
                fetch(token, r, got + bad + 1, want.size(), mine);
                got++;
                tellChanged(mine);
            } catch (Clip.Unusable e) {
                Log.w("FancamStage", r.name, e);
                failed.add(r.id);
                bad++;
            }
        }
        return bad == 0 ? "새 클립 " + got + "개를 받았어요." : "새 클립 " + got + "개를 받았고, " + bad + "개는 열 수 없었어요.";
    }

    private void tellChanged(int mine) { main.post(() -> { if (mine == session && listener != null) listener.changed(); }); }

    private Map<String, Remote> list(String token) throws IOException, JSONException {
        Map<String, Remote> out = new LinkedHashMap<>();
        String page = null;
        do {
            // With the drive.file permission this only ever returns files the web app made.
            String url = FILES + "?q=" + enc("mimeType='video/mp4' and trashed=false")
                + "&fields=" + enc("nextPageToken,files(id,name,size,description,appProperties)")
                + "&pageSize=1000&spaces=drive&orderBy=createdTime" + (page == null ? "" : "&pageToken=" + enc(page));
            HttpURLConnection h = open(url, token, 0);
            JSONObject o;
            try (InputStream in = h.getInputStream()) { o = new JSONObject(text(in)); } finally { h.disconnect(); }
            JSONArray files = o.getJSONArray("files");
            for (int i = 0; i < files.length(); i++) {
                JSONObject f = files.getJSONObject(i);
                if (!Clip.isSavedName(f.getString("name"))) continue;
                Remote r = new Remote();
                r.file = f.getString("id");
                r.size = f.optLong("size");
                try { r.meta = new JSONObject(f.optString("description", "{}")); } catch (JSONException e) { r.meta = new JSONObject(); }
                JSONObject app = f.optJSONObject("appProperties");
                r.id = app != null && app.has("fancamId") ? app.getString("fancamId") : r.meta.optString("id", r.file);
                r.name = r.meta.optString("name", "").trim();
                if (r.name.isEmpty()) r.name = Clip.nameOf(f.getString("name"));
                r.meta.put("file", f.getString("name"));
                out.put(r.id, r);
            }
            page = o.optString("nextPageToken", "");
        } while (!page.isEmpty());
        return out;
    }

    private void fetch(String token, Remote r, int nth, int of, int mine) throws IOException {
        File part = Clip.part(c, r.id);
        if (part.length() > r.size) part.delete();
        if (part.getParentFile().getUsableSpace() < r.size - part.length() + (200L << 20)) {
            throw new Told("폰에 남은 공간이 부족해서 \"" + r.name + "\"을(를) 못 받았어요.");
        }
        for (int tries = 0; part.length() < r.size; tries++) {
            long had = part.length();
            try {
                HttpURLConnection h = open(FILES + "/" + enc(r.file) + "?alt=media", token, had);
                // 200 = the whole file again, 206 = the rest of it
                try (InputStream in = h.getInputStream(); OutputStream out = new FileOutputStream(part, h.getResponseCode() == 206)) {
                    long at = h.getResponseCode() == 206 ? had : 0;
                    byte[] buf = new byte[1 << 16];
                    for (int n; (n = in.read(buf)) > 0; ) {
                        if (mine != session) return;
                        out.write(buf, 0, n);
                        at += n;
                        progress("받는 중 " + nth + "/" + of + " · " + r.name + " " + at * 100 / Math.max(1, r.size) + "%", mine);
                    }
                } finally {
                    h.disconnect();
                }
                if (part.length() == had) throw new IOException("no data");
            } catch (SignIn | Told e) {
                throw e;
            } catch (IOException e) { // dropped: go on from where it stopped
                if (tries >= 3) throw e;
                try { Thread.sleep(1000L << tries); } catch (InterruptedException x) { throw e; }
            }
        }
        Clip.adopt(c, part, r.id, r.name, r.meta);
    }

    private void progress(String s, int mine) {
        long now = System.currentTimeMillis();
        if (now - lastProgress < 300) return;
        lastProgress = now;
        main.post(() -> { if (mine == session && busy) { status = s; if (listener != null) listener.progress(); } });
    }

    private static HttpURLConnection open(String url, String token, long from) throws IOException {
        HttpURLConnection h = (HttpURLConnection) new URL(url).openConnection();
        h.setConnectTimeout(15_000);
        h.setReadTimeout(30_000);
        h.setRequestProperty("Authorization", "Bearer " + token);
        h.setRequestProperty("Accept-Encoding", "identity");
        if (from > 0) h.setRequestProperty("Range", "bytes=" + from + "-");
        int code = h.getResponseCode();
        if (code == 200 || code == 206) return h;
        String body = "";
        try (InputStream in = h.getErrorStream()) { if (in != null) body = text(in); } finally { h.disconnect(); }
        Log.w("FancamStage", "drive " + code + " " + body);
        if (code == 401) throw new SignIn();
        if (code == 403 && body.matches("(?s).*(has not been used|disabled).*")) throw new Told("구글 클라우드 콘솔에서 Google Drive API를 켜 주세요.");
        if (code == 403 && body.contains("insufficient")) throw new SignIn();
        throw new Told("구글 드라이브 오류 (" + code + ")");
    }

    private static String text(InputStream in) throws IOException {
        ByteArrayOutputStream o = new ByteArrayOutputStream();
        byte[] b = new byte[1 << 14];
        for (int n; (n = in.read(b)) > 0; ) o.write(b, 0, n);
        return new String(o.toByteArray(), StandardCharsets.UTF_8);
    }

    private static String enc(String s) throws IOException { return URLEncoder.encode(s, "UTF-8"); }
}
