package io.github.kingganreal.fancamstage;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.Intent;
import android.graphics.BitmapFactory;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.provider.Settings;
import android.text.TextUtils;
import android.view.Gravity;
import android.view.View;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** The clips in the app, each with a button that puts it on the screen. */
public class MainActivity extends Activity {
    private static final int PICK = 1;
    private final ExecutorService work = Executors.newSingleThreadExecutor();
    private LinearLayout list;
    private String waiting; // clip to float once the permission is given
    private int adding;

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        ScrollView scroll = new ScrollView(this);
        scroll.setFitsSystemWindows(true);
        list = new LinearLayout(this);
        list.setOrientation(LinearLayout.VERTICAL);
        int pad = Ui.dp(this, 18);
        list.setPadding(pad, pad, pad, pad);
        scroll.addView(list);
        setContentView(scroll);
        if (saved == null) receive(getIntent());
        if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission("android.permission.POST_NOTIFICATIONS") != 0) {
            requestPermissions(new String[] { "android.permission.POST_NOTIFICATIONS" }, 1);
        }
    }

    @Override protected void onNewIntent(Intent i) { super.onNewIntent(i); receive(i); }

    @Override protected void onResume() {
        super.onResume();
        OverlayService.onChange = this::render;
        if (waiting != null && Settings.canDrawOverlays(this)) { OverlayService.show(this, waiting); waiting = null; }
        render();
    }

    @Override protected void onDestroy() {
        OverlayService.onChange = null;
        work.shutdown();
        super.onDestroy();
    }

    private void render() {
        list.removeAllViews();
        add(Ui.text(this, "직캠 스테이지", 26, Ui.TEXT), 0);
        add(Ui.text(this, "클립을 다른 앱 위에 배경 없이 띄워요.", 15, Ui.DIM), 4);

        if (!Settings.canDrawOverlays(this)) {
            LinearLayout card = card();
            card.addView(Ui.text(this, "먼저 권한을 켜 주세요", 17, Ui.TEXT));
            TextView how = Ui.text(this, "버튼을 누르면 설정이 열려요. 목록에서 \"직캠 스테이지\"를 찾아 \"다른 앱 위에 표시\"를 켜고 돌아오세요.", 14, Ui.DIM);
            how.setPadding(0, Ui.dp(this, 4), 0, Ui.dp(this, 12));
            card.addView(how);
            card.addView(Ui.button(this, "권한 켜러 가기", true, v -> askOverlay()));
            add(card, 16);
        }

        OverlayService s = OverlayService.running;
        if (s != null && s.anyPassThrough()) add(Ui.button(this, "터치 통과 끄기", true, v -> s.touchOn()), 16);
        add(Ui.button(this, adding > 0 ? "넣는 중…" : "클립 파일 넣기", s == null || !s.anyPassThrough(), v -> pick()), 12);

        List<Clip> clips = Clip.all(this);
        if (clips.isEmpty()) {
            add(Ui.text(this, "웹앱 보관함에서 클립의 \"저장\"을 누르면 이름이 .stage-…mp4로 끝나는 파일이 생겨요. 그 파일을 여기에 넣으세요.\n\n"
                + "내 파일이나 카톡에서 \"공유\" → \"직캠 스테이지\"로 보내도 돼요.", 15, Ui.DIM), 20);
        }
        for (Clip k : clips) add(row(k, s != null && s.isShown(k.id)), 12);
    }

    private View row(Clip k, boolean shown) {
        LinearLayout r = card();
        r.setOrientation(LinearLayout.HORIZONTAL);
        r.setGravity(Gravity.CENTER_VERTICAL);
        ImageView pic = new ImageView(this);
        pic.setImageBitmap(BitmapFactory.decodeFile(k.thumb.getPath()));
        r.addView(pic, new LinearLayout.LayoutParams(Ui.dp(this, 64), Ui.dp(this, 84)));
        TextView name = Ui.text(this, k.name, 17, Ui.TEXT);
        name.setMaxLines(2);
        name.setEllipsize(TextUtils.TruncateAt.END);
        name.setPadding(Ui.dp(this, 12), 0, Ui.dp(this, 8), 0);
        r.addView(name, new LinearLayout.LayoutParams(0, -2, 1));
        r.addView(Ui.button(this, shown ? "내리기" : "띄우기", !shown, v -> {
            if (shown) { if (OverlayService.running != null) OverlayService.running.hide(k.id); }
            else if (Settings.canDrawOverlays(this)) OverlayService.show(this, k.id);
            else { waiting = k.id; askOverlay(); }
        }));
        TextView del = Ui.button(this, "삭제", false, v -> new AlertDialog.Builder(this)
            .setMessage("\"" + k.name + "\"을(를) 이 앱에서 지울까요? 원본 파일은 그대로 있어요.")
            .setNegativeButton("취소", null)
            .setPositiveButton("삭제", (d, w) -> {
                if (OverlayService.running != null) OverlayService.running.hide(k.id);
                k.delete();
                getSharedPreferences("floating", MODE_PRIVATE).edit().remove(k.id).apply();
                render();
            }).show());
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-2, -2);
        lp.leftMargin = Ui.dp(this, 6);
        r.addView(del, lp);
        return r;
    }

    private LinearLayout card() {
        LinearLayout c = new LinearLayout(this);
        c.setOrientation(LinearLayout.VERTICAL);
        c.setBackground(Ui.box(this, Ui.CARD, 20));
        int pad = Ui.dp(this, 14);
        c.setPadding(pad, pad, pad, pad);
        return c;
    }

    private void add(View v, int top) {
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-1, -2);
        lp.topMargin = Ui.dp(this, top);
        list.addView(v, lp);
    }

    private void askOverlay() {
        startActivity(new Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION, Uri.parse("package:" + getPackageName())));
    }

    private void pick() {
        try {
            startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
                .setType("video/*").putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true), PICK);
        } catch (ActivityNotFoundException e) {
            Toast.makeText(this, "파일 고르는 앱이 없어요.", Toast.LENGTH_LONG).show();
        }
    }

    @Override protected void onActivityResult(int req, int result, Intent i) {
        super.onActivityResult(req, result, i);
        if (req != PICK || result != RESULT_OK || i == null) return;
        List<Uri> uris = new ArrayList<>();
        ClipData many = i.getClipData();
        if (many != null) for (int n = 0; n < many.getItemCount(); n++) uris.add(many.getItemAt(n).getUri());
        else if (i.getData() != null) uris.add(i.getData());
        addAll(uris);
    }

    private void receive(Intent i) {
        // Opened again from the recent apps list: the file was taken the first time.
        if (i == null || (i.getFlags() & Intent.FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY) != 0) return;
        List<Uri> uris = new ArrayList<>();
        if (Intent.ACTION_VIEW.equals(i.getAction()) && i.getData() != null) uris.add(i.getData());
        else if (Intent.ACTION_SEND.equals(i.getAction())) {
            Uri u = i.getParcelableExtra(Intent.EXTRA_STREAM);
            if (u != null) uris.add(u);
        } else if (Intent.ACTION_SEND_MULTIPLE.equals(i.getAction())) {
            List<Uri> l = i.getParcelableArrayListExtra(Intent.EXTRA_STREAM);
            if (l != null) uris.addAll(l);
        }
        addAll(uris);
    }

    private void addAll(List<Uri> uris) {
        for (Uri u : uris) {
            // Only files other apps hand over, never a path into this app's own folder.
            if (!"content".equals(u.getScheme())) continue;
            adding++;
            work.execute(() -> {
                String said;
                try {
                    said = "\"" + Clip.add(getApplicationContext(), u).name + "\"을(를) 넣었어요.";
                } catch (IOException e) {
                    said = "못 넣었어요: " + e.getMessage();
                }
                String msg = said;
                runOnUiThread(() -> {
                    adding--;
                    Toast.makeText(getApplicationContext(), msg, Toast.LENGTH_LONG).show();
                    if (!isDestroyed()) render();
                });
            });
        }
    }
}
