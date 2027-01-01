package io.github.kingganreal.fancamstage;

import android.content.Context;
import android.graphics.Point;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.WindowManager;
import android.widget.LinearLayout;
import android.widget.SeekBar;
import android.widget.TextView;
import android.widget.Toast;

/** The menu that opens when she is tapped. */
final class Panel {
    private static final float[] SPEEDS = { 1, 1.25f, 1.5f, 0.5f, 0.75f };
    private interface Slide { void to(float share); }

    final OverlayService.Floating target;
    private final OverlayService s;
    private final WindowManager wm;
    private final LinearLayout box;

    Panel(OverlayService s, WindowManager wm, OverlayService.Floating f) {
        this.s = s;
        this.wm = wm;
        target = f;
        box = new LinearLayout(s);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setBackground(Ui.box(s, 0xf2211d2b, 22));
        int pad = Ui.dp(s, 14);
        box.setPadding(pad, pad, pad, pad);

        TextView title = Ui.text(s, f.clip.name, 16, Ui.TEXT);
        title.setSingleLine();
        title.setEllipsize(android.text.TextUtils.TruncateAt.END);
        box.addView(title);

        TextView sound = Ui.button(s, "", false, null), flip = Ui.button(s, "좌우 반전", f.flip, null), speed = Ui.button(s, "", false, null);
        Runnable paint = () -> {
            sound.setText(f.muted ? "소리 켜기" : "소리 끄기");
            Ui.paint(sound, !f.muted);
            Ui.paint(flip, f.flip);
            speed.setText("속도 " + (f.speed == Math.round(f.speed) ? String.valueOf(Math.round(f.speed)) : String.valueOf(f.speed)) + "배");
            Ui.paint(speed, f.speed != 1);
            f.save();
        };
        sound.setOnClickListener(v -> { f.setMuted(!f.muted); paint.run(); });
        flip.setOnClickListener(v -> { f.setFlip(!f.flip); paint.run(); });
        speed.setOnClickListener(v -> {
            int at = 0;
            for (int i = 0; i < SPEEDS.length; i++) if (SPEEDS[i] == f.speed) at = i;
            f.setSpeed(SPEEDS[(at + 1) % SPEEDS.length]);
            paint.run();
        });
        paint.run();
        row(sound, flip, speed);

        // Even steps to the finger: each one grows her by the same share.
        double range = Math.log((double) f.maxWidth() / f.minWidth());
        slider("크기", (float) (Math.log((double) f.p.width / f.minWidth()) / range),
            v -> f.resize((float) (f.minWidth() * Math.exp(v * range)), .5f, .5f));
        slider("진하기", (f.alpha - .2f) / .8f, v -> f.setAlpha(.2f + .8f * v));

        row(Ui.button(s, "터치 통과", false, v -> {
            s.closePanel();
            f.setPass(true);
            Toast.makeText(s, "이제 눌러도 뒤에 있는 앱이 눌려요. 끄려면 알림이나 앱에서 \"터치 통과 끄기\"를 누르세요.", Toast.LENGTH_LONG).show();
        }), Ui.button(s, "내리기", false, v -> s.hide(f.clip.id)), Ui.button(s, "닫기", true, v -> s.closePanel()));

        WindowManager.LayoutParams p = OverlayService.window(
            WindowManager.LayoutParams.FLAG_NOT_TOUCH_MODAL | WindowManager.LayoutParams.FLAG_WATCH_OUTSIDE_TOUCH);
        Point scr = s.screen();
        p.width = Math.min(Math.min(scr.x, scr.y) - Ui.dp(s, 24), Ui.dp(s, 380));
        p.height = WindowManager.LayoutParams.WRAP_CONTENT;
        // On the half of the screen she isn't on.
        boolean low = f.p.y + f.p.height / 2 > scr.y / 2;
        p.gravity = Gravity.CENTER_HORIZONTAL | (low ? Gravity.TOP : Gravity.BOTTOM);
        p.y = Ui.dp(s, 24);
        p.setTitle("fancam-panel");
        box.setOnTouchListener((v, e) -> {
            // Taps on her close it from her own touch handling.
            if (e.getActionMasked() == MotionEvent.ACTION_OUTSIDE && !onTarget(e)) s.closePanel();
            return true;
        });
        wm.addView(box, p);
    }

    private boolean onTarget(MotionEvent e) {
        WindowManager.LayoutParams t = target.p;
        float x = e.getRawX(), y = e.getRawY();
        return x >= t.x && y >= t.y && x < t.x + t.width && y < t.y + t.height;
    }

    void close() { target.save(); wm.removeView(box); }

    private void row(View... views) {
        Context c = box.getContext();
        LinearLayout r = new LinearLayout(c);
        for (int i = 0; i < views.length; i++) {
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, -2, 1);
            if (i > 0) lp.leftMargin = Ui.dp(c, 8);
            r.addView(views[i], lp);
        }
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-1, -2);
        lp.topMargin = Ui.dp(c, 10);
        box.addView(r, lp);
    }

    private void slider(String label, float at, Slide slide) {
        Context c = box.getContext();
        LinearLayout r = new LinearLayout(c);
        r.setGravity(Gravity.CENTER_VERTICAL);
        r.addView(Ui.text(c, label, 14, Ui.DIM), new LinearLayout.LayoutParams(Ui.dp(c, 52), -2));
        SeekBar b = new SeekBar(new android.view.ContextThemeWrapper(c, R.style.App));
        b.setContentDescription(label);
        b.setMax(1000);
        b.setProgress(Math.round(at * 1000));
        b.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            @Override public void onProgressChanged(SeekBar x, int v, boolean user) { if (user) slide.to(v / 1000f); }
            @Override public void onStartTrackingTouch(SeekBar x) {}
            @Override public void onStopTrackingTouch(SeekBar x) { target.save(); }
        });
        r.addView(b, new LinearLayout.LayoutParams(0, Ui.dp(c, 44), 1));
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-1, -2);
        lp.topMargin = Ui.dp(c, 6);
        box.addView(r, lp);
    }
}
