package io.github.kingganreal.fancamstage;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.SharedPreferences;
import android.content.pm.ServiceInfo;
import android.content.res.Configuration;
import android.graphics.PixelFormat;
import android.graphics.Point;
import android.graphics.drawable.Icon;
import android.hardware.input.InputManager;
import android.os.Build;
import android.os.IBinder;
import android.util.Log;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.ViewConfiguration;
import android.view.WindowManager;
import android.widget.Toast;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Set;
import org.json.JSONException;
import org.json.JSONObject;

/** Holds the characters floating over other apps. Runs as long as there is at least one. */
public class OverlayService extends Service {
    static final String SHOW = "show", HIDE_ALL = "hideAll", TOUCH_ON = "touchOn";
    private static final String CHANNEL = "floating";

    /** The running service, for the app's own screen (same process, main thread). */
    static OverlayService running;
    static Runnable onChange;

    private WindowManager wm;
    private SharedPreferences prefs;
    private final Map<String, Floating> floating = new LinkedHashMap<>();
    private Panel panel;

    static void show(Context c, String id) {
        c.startForegroundService(new Intent(c, OverlayService.class).setAction(SHOW).putExtra("id", id));
    }

    boolean isShown(String id) { return floating.containsKey(id); }

    boolean anyShown() { return !floating.isEmpty(); }

    boolean anyPassThrough() {
        for (Floating f : floating.values()) if (f.pass) return true;
        return false;
    }

    private final BroadcastReceiver screen = new BroadcastReceiver() {
        @Override public void onReceive(Context c, Intent i) {
            boolean off = Intent.ACTION_SCREEN_OFF.equals(i.getAction());
            for (Floating f : floating.values()) f.view.setPaused(off);
        }
    };

    @Override public IBinder onBind(Intent i) { return null; }

    @Override public void onCreate() {
        super.onCreate();
        running = this;
        wm = getSystemService(WindowManager.class);
        prefs = getSharedPreferences("floating", MODE_PRIVATE);
        NotificationChannel ch = new NotificationChannel(CHANNEL, "화면에 띄우기", NotificationManager.IMPORTANCE_LOW);
        ch.setShowBadge(false);
        getSystemService(NotificationManager.class).createNotificationChannel(ch);
        IntentFilter f = new IntentFilter(Intent.ACTION_SCREEN_OFF);
        f.addAction(Intent.ACTION_SCREEN_ON);
        registerReceiver(screen, f);
    }

    @Override public int onStartCommand(Intent i, int flags, int startId) {
        try {
            if (Build.VERSION.SDK_INT >= 29) startForeground(1, notification(), ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK);
            else startForeground(1, notification());
        } catch (IllegalStateException e) { // restarted by the system at a moment it doesn't allow this
            Log.w("FancamStage", "foreground", e);
            stopSelf();
            return START_NOT_STICKY;
        }
        String action = i == null ? null : i.getAction();
        if (SHOW.equals(action)) add(i.getStringExtra("id"));
        else if (HIDE_ALL.equals(action)) for (String id : new ArrayList<>(floating.keySet())) hide(id);
        else if (TOUCH_ON.equals(action)) touchOn();
        else if (i == null) for (String id : prefs.getStringSet("shown", new HashSet<>())) add(id); // the system ended us
        if (floating.isEmpty()) stopSelf();
        return START_STICKY;
    }

    @Override public void onDestroy() {
        unregisterReceiver(screen);
        closePanel();
        for (Floating f : floating.values()) f.detach();
        floating.clear();
        running = null;
        if (onChange != null) onChange.run();
        super.onDestroy();
    }

    @Override public void onConfigurationChanged(Configuration c) {
        super.onConfigurationChanged(c);
        closePanel();
        for (Floating f : floating.values()) f.place();
    }

    private void add(String id) {
        if (id == null || floating.containsKey(id)) return;
        Clip clip = Clip.find(this, id);
        if (clip == null) return;
        Floating f = new Floating(clip);
        try {
            wm.addView(f.view, f.p);
        } catch (RuntimeException e) { // the permission was taken back
            Log.w("FancamStage", "addView", e);
            Toast.makeText(this, "\"다른 앱 위에 표시\"를 허용해 주세요.", Toast.LENGTH_LONG).show();
            return;
        }
        floating.put(id, f);
        changed();
    }

    void hide(String id) {
        Floating f = floating.remove(id);
        if (f == null) return;
        if (panel != null && panel.target == f) closePanel();
        f.detach();
        changed();
        if (floating.isEmpty()) stopSelf();
    }

    String report() {
        Point s = screen();
        String out = Build.MANUFACTURER + " " + Build.MODEL + " 안드로이드 " + Build.VERSION.SDK_INT + " 앱 " + BuildConfig.VERSION_NAME + " 폰 " + s.x + "x" + s.y;
        for (Floating f : floating.values()) out += "\n\n창 " + f.p.x + "," + f.p.y + " " + f.p.width + "x" + f.p.height + " 진하기 " + f.p.alpha
            + "\n" + f.view.report();
        return out;
    }

    /** A pink frame around every window: shows whether the window itself can be seen. */
    void outline(boolean on) {
        for (Floating f : floating.values()) {
            android.graphics.drawable.GradientDrawable d = new android.graphics.drawable.GradientDrawable();
            d.setStroke(Ui.dp(this, 4), Ui.PINK);
            f.view.setForeground(on ? d : null);
        }
    }

    /** Draws everything the other way (see ClipView), from now on. */
    void switchView() {
        use((prefs.getInt("way", 0) + 1) % 3);
    }

    private int way(Clip c) {
        int w = prefs.getInt("way", 0);
        return w == ClipView.DIRECT && !ClipView.canDirect(c) ? ClipView.TEXTURE : w;
    }

    private void use(int way) {
        prefs.edit().putInt("way", way).apply();
        java.util.List<String> ids = new ArrayList<>(floating.keySet());
        for (String id : ids) { floating.remove(id).detach(); }
        closePanel();
        for (String id : ids) add(id);
    }

    void touchOn() {
        for (Floating f : floating.values()) if (f.pass) f.setPass(false);
        changed();
    }

    private void changed() {
        prefs.edit().putStringSet("shown", new HashSet<>(floating.keySet())).apply();
        getSystemService(NotificationManager.class).notify(1, notification());
        if (onChange != null) onChange.run();
    }

    private Notification notification() {
        PendingIntent open = PendingIntent.getActivity(this, 0, new Intent(this, MainActivity.class), PendingIntent.FLAG_IMMUTABLE);
        Notification.Builder b = new Notification.Builder(this, CHANNEL)
            .setSmallIcon(R.drawable.ic_note).setContentTitle("직캠 스테이지가 떠 있어요")
            .setContentText(anyPassThrough() ? "터치 통과 중이에요" : "캐릭터를 톡 누르면 메뉴가 나와요")
            .setContentIntent(open).setOngoing(true).setColor(Ui.PINK);
        if (Build.VERSION.SDK_INT >= 31) b.setForegroundServiceBehavior(Notification.FOREGROUND_SERVICE_IMMEDIATE);
        if (anyPassThrough()) b.addAction(action("터치 통과 끄기", TOUCH_ON, 1));
        b.addAction(action("모두 내리기", HIDE_ALL, 2));
        return b.build();
    }

    private Notification.Action action(String label, String what, int code) {
        PendingIntent p = PendingIntent.getService(this, code, new Intent(this, OverlayService.class).setAction(what), PendingIntent.FLAG_IMMUTABLE);
        return new Notification.Action.Builder(Icon.createWithResource(this, R.drawable.ic_note), label, p).build();
    }

    Point screen() {
        Point s = new Point();
        wm.getDefaultDisplay().getRealSize(s);
        return s;
    }

    private void openPanel(Floating f) {
        boolean same = panel != null && panel.target == f;
        closePanel();
        if (!same) panel = new Panel(this, wm, f);
    }

    void closePanel() {
        if (panel != null) panel.close();
        panel = null;
    }

    static WindowManager.LayoutParams window(int flags) {
        WindowManager.LayoutParams p = new WindowManager.LayoutParams(
            WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE | WindowManager.LayoutParams.FLAG_HARDWARE_ACCELERATED | flags,
            PixelFormat.TRANSLUCENT);
        return p;
    }

    /** One character: its window, where it is and how it plays. Remembered per clip. */
    final class Floating {
        final Clip clip;
        final ClipView view;
        final WindowManager.LayoutParams p;
        boolean muted = true, flip, pass;
        float speed = 1, alpha = 1;

        private final int slop = ViewConfiguration.get(OverlayService.this).getScaledTouchSlop();
        private float downX, downY, lastX, lastY, span;
        private boolean moved;

        Floating(Clip clip) {
            this.clip = clip;
            view = new ClipView(OverlayService.this, clip, way(clip), drawing -> {
                // This phone's graphics refuse that way of drawing: the one without OpenGL, from now on.
                if (drawing && way(clip) != ClipView.DIRECT && ClipView.canDirect(clip)) { use(ClipView.DIRECT); return; }
                Toast.makeText(OverlayService.this, clip.name + ": 이 폰에서 재생하지 못했어요.", Toast.LENGTH_LONG).show();
                hide(clip.id);
            });
            view.setContentDescription(clip.name);
            p = window(WindowManager.LayoutParams.FLAG_LAYOUT_NO_LIMITS | WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN);
            p.gravity = Gravity.TOP | Gravity.LEFT;
            p.setTitle("fancam-" + clip.name);
            if (Build.VERSION.SDK_INT >= 30) p.layoutInDisplayCutoutMode = WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_ALWAYS;

            Point s = screen();
            float w = Math.min(s.x * 0.5f, Math.min(s.x, s.y) * 0.9f * clip.aspect());
            JSONObject o = new JSONObject();
            try { o = new JSONObject(prefs.getString(clip.id, "{}")); } catch (JSONException ignored) { /* defaults */ }
            p.width = (int) o.optDouble("w", w);
            int n = floating.size(); // new ones don't land exactly on each other
            p.x = o.optInt("x", (s.x - p.width) / 2 + n * slop * 4);
            p.y = o.optInt("y", s.y / 3 + n * slop * 4);
            muted = o.optBoolean("muted", true);
            flip = o.optBoolean("flip");
            speed = (float) o.optDouble("speed", 1);
            alpha = (float) o.optDouble("alpha", 1);
            fit();
            setMuted(muted);
            setFlip(flip);
            setSpeed(speed);
            view.setOnTouchListener((v, e) -> touch(e));
        }

        void detach() { save(); view.release(); wm.removeView(view); }

        void save() {
            try {
                prefs.edit().putString(clip.id, new JSONObject().put("x", p.x).put("y", p.y).put("w", p.width)
                    .put("muted", muted).put("flip", flip).put("speed", speed).put("alpha", alpha).toString()).apply();
            } catch (JSONException e) {
                Log.w("FancamStage", "save", e);
            }
        }

        void setMuted(boolean m) { muted = m; view.setMuted(m); }
        void setFlip(boolean f) { flip = f; view.setFlip(f); }
        void setSpeed(float s) { speed = s; view.setSpeed(s); }
        void setAlpha(float a) { alpha = a; place(); }

        /** Touches go to the app behind. Android only lets them through if she is a bit see-through. */
        void setPass(boolean on) {
            pass = on;
            if (on) p.flags |= WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE;
            else p.flags &= ~WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE;
            place();
            changed();
        }

        int minWidth() { return Ui.dp(OverlayService.this, 48); }
        int maxWidth() {
            Point s = screen();
            return (int) Math.max(minWidth(), Math.min(s.x * 1.5f, s.y * 1.2f * clip.aspect()));
        }

        /** Same shape whatever the size, and never lost off the edge. */
        private void fit() {
            Point s = screen();
            p.width = Math.max(minWidth(), Math.min(maxWidth(), p.width));
            p.height = Math.max(1, Math.round(p.width / clip.aspect()));
            int keepX = Math.min(p.width / 3, s.x / 3), keepY = Math.min(p.height / 3, s.y / 3);
            p.x = Math.max(keepX - p.width, Math.min(s.x - keepX, p.x));
            p.y = Math.max(keepY - p.height, Math.min(s.y - keepY, p.y));
            float most = 1;
            if (pass) most = Build.VERSION.SDK_INT >= 31
                ? getSystemService(InputManager.class).getMaximumObscuringOpacityForTouch() : 0.8f;
            p.alpha = Math.min(alpha, most);
        }

        void place() { fit(); if (view.isAttachedToWindow()) wm.updateViewLayout(view, p); }

        /** Resizes around a point given as a share of the window (0..1). */
        void resize(float width, float fx, float fy) {
            float oldW = p.width, oldH = p.height;
            p.width = Math.max(minWidth(), Math.min(maxWidth(), Math.round(width)));
            float h = p.width / clip.aspect();
            p.x += Math.round((oldW - p.width) * fx);
            p.y += Math.round((oldH - h) * fy);
            place();
        }

        private boolean touch(MotionEvent e) {
            // The window moves under the fingers, so work in screen coordinates.
            float ox = e.getRawX() - e.getX(), oy = e.getRawY() - e.getY();
            int skip = e.getActionMasked() == MotionEvent.ACTION_POINTER_UP ? e.getActionIndex() : -1;
            float x = 0, y = 0;
            int n = 0;
            for (int i = 0; i < e.getPointerCount(); i++) if (i != skip) { x += e.getX(i) + ox; y += e.getY(i) + oy; n++; }
            x /= n; y /= n;
            float d = n < 2 ? 0 : spanOf(e, skip);
            switch (e.getActionMasked()) {
                case MotionEvent.ACTION_DOWN:
                    downX = x; downY = y; moved = false;
                    break;
                case MotionEvent.ACTION_POINTER_DOWN:
                    moved = true;
                    break;
                case MotionEvent.ACTION_MOVE:
                    if (!moved && Math.hypot(x - downX, y - downY) < slop) return true;
                    if (!moved) { moved = true; closePanel(); }
                    p.x += Math.round(x - lastX);
                    p.y += Math.round(y - lastY);
                    if (d > 0 && span > 0) {
                        resize(p.width * d / span, clamp01((x - p.x) / p.width), clamp01((y - p.y) / p.height));
                    } else place();
                    break;
                case MotionEvent.ACTION_UP:
                    if (moved) { p.x += Math.round(x - lastX); p.y += Math.round(y - lastY); place(); }
                    else openPanel(this);
                    save();
                    break;
                case MotionEvent.ACTION_CANCEL:
                    save();
                    break;
            }
            lastX = x; lastY = y; span = d;
            return true;
        }

        private float spanOf(MotionEvent e, int skip) {
            int a = skip == 0 ? 1 : 0, b = a + 1 == skip ? a + 2 : a + 1;
            return (float) Math.hypot(e.getX(a) - e.getX(b), e.getY(a) - e.getY(b));
        }

        private float clamp01(float v) { return Math.max(0, Math.min(1, v)); }
    }
}
