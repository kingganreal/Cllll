package io.github.kingganreal.fancamstage;

import android.content.Context;
import android.content.res.ColorStateList;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.RippleDrawable;
import android.view.Gravity;
import android.view.View;
import android.widget.TextView;

/** The few pieces of look the app and the floating panel share. */
final class Ui {
    static final int TEXT = 0xfff3eef7, DIM = 0xffa89fb5, PINK = 0xffff9fb6, INK = 0xff24141b, CARD = 0xff211d2b, CHIP = 0xff352f42;

    static int dp(Context c, float v) { return Math.round(v * c.getResources().getDisplayMetrics().density); }

    static GradientDrawable box(Context c, int color, float radius) {
        GradientDrawable g = new GradientDrawable();
        g.setColor(color);
        g.setCornerRadius(dp(c, radius));
        return g;
    }

    static TextView text(Context c, String s, float sp, int color) {
        TextView t = new TextView(c);
        t.setText(s);
        t.setTextSize(sp);
        t.setTextColor(color);
        return t;
    }

    static TextView button(Context c, String s, boolean primary, View.OnClickListener l) {
        TextView b = text(c, s, 15, TEXT);
        b.setGravity(Gravity.CENTER);
        b.setMinHeight(dp(c, 46));
        b.setPadding(dp(c, 14), dp(c, 8), dp(c, 14), dp(c, 8));
        b.setOnClickListener(l);
        paint(b, primary);
        return b;
    }

    static void paint(TextView b, boolean primary) {
        Context c = b.getContext();
        b.setTextColor(primary ? INK : TEXT);
        b.setBackground(new RippleDrawable(ColorStateList.valueOf(0x40ffffff), box(c, primary ? PINK : CHIP, 14), null));
    }

    private Ui() {}
}
