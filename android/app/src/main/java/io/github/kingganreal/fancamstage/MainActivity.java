package io.github.kingganreal.fancamstage;

import android.accounts.Account;
import android.accounts.AccountManager;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.Intent;
import android.content.IntentSender;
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
import com.google.android.gms.auth.api.identity.AuthorizationRequest;
import com.google.android.gms.auth.api.identity.AuthorizationResult;
import com.google.android.gms.auth.api.identity.Identity;
import com.google.android.gms.common.api.ApiException;
import com.google.android.gms.common.api.CommonStatusCodes;
import com.google.android.gms.common.api.Scope;
import java.io.IOException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** The clips in the app, each with a button that puts it on the screen. */
public class MainActivity extends Activity {
    private static final int PICK = 1, ACCOUNT = 2, GRANT = 3;
    private final ExecutorService work = Executors.newSingleThreadExecutor();
    private LinearLayout list;
    private String waiting; // clip to float once the permission is given
    private int adding;
    private Drive drive;
    private TextView driveStatus;
    private String signingIn; // the account being connected
    private boolean overMobile;

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        drive = Drive.get(this);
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
        drive.listener = new Drive.Listener() {
            @Override public void progress() { if (driveStatus != null) driveStatus.setText(drive.status); }
            @Override public void changed() { render(); }
        };
        if (drive.due() && signingIn == null) authorize(drive.account(), false);
        if (waiting != null && Settings.canDrawOverlays(this)) { OverlayService.show(this, waiting); waiting = null; }
        render();
    }

    @Override protected void onDestroy() {
        OverlayService.onChange = null;
        drive.listener = null;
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

        add(driveCard(), 12);

        List<Clip> clips = Clip.all(this);
        if (clips.isEmpty()) {
            add(Ui.text(this, "웹앱 보관함에서 클립의 \"저장\"을 누르면 이름이 .stage-…mp4로 끝나는 파일이 생겨요. 그 파일을 여기에 넣으세요.\n\n"
                + "내 파일이나 카톡에서 \"공유\" → \"직캠 스테이지\"로 보내도 돼요.", 15, Ui.DIM), 20);
        }
        for (Clip k : clips) add(row(k, s != null && s.isShown(k.id)), 12);
    }

    private LinearLayout driveCard() {
        LinearLayout card = card();
        boolean on = drive.account() != null;
        card.addView(Ui.text(this, "구글 드라이브", 17, Ui.TEXT));
        if (on) card.addView(Ui.text(this, drive.account(), 13, Ui.DIM));
        driveStatus = Ui.text(this, on || !drive.status.isEmpty() ? drive.status : "웹앱에서 드라이브에 올린 클립이 여기에 저절로 나타나요.", 14, Ui.DIM);
        driveStatus.setPadding(0, Ui.dp(this, 4), 0, 0);
        card.addView(driveStatus);
        List<TextView> b = new ArrayList<>();
        if (!on) b.add(Ui.button(this, "드라이브 연결", false, v -> chooseAccount()));
        else {
            if (drive.needsSignIn) b.add(Ui.button(this, "다시 로그인", true, v -> authorize(drive.account(), true)));
            else if (!drive.busy) b.add(Ui.button(this, "지금 확인", false, v -> authorize(drive.account(), true)));
            b.add(Ui.button(this, "연결 끊기", false, v -> new AlertDialog.Builder(this)
                .setMessage("드라이브 연결을 끊을까요? 이미 받은 클립은 폰에 남아요.")
                .setNegativeButton("취소", null).setPositiveButton("끊기", (d, w) -> drive.disconnect()).show()));
        }
        buttons(card, b);
        if (on && !drive.busy) {
            List<TextView> more = new ArrayList<>();
            if (drive.held > 0) more.add(Ui.button(this, "모바일 데이터로 받기 (" + Math.max(1, drive.held >> 20) + "MB)", false, v -> {
                overMobile = true;
                authorize(drive.account(), true);
            }));
            if (drive.goneCount() > 0) more.add(Ui.button(this, "폰에서 지운 " + drive.goneCount() + "개 다시 받기", false, v -> {
                drive.bringBack();
                authorize(drive.account(), true);
            }));
            for (TextView t : more) buttons(card, Collections.singletonList(t));
        }
        return card;
    }

    private void buttons(LinearLayout card, List<TextView> b) {
        LinearLayout r = new LinearLayout(this);
        for (TextView t : b) {
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, -2, 1);
            if (r.getChildCount() > 0) lp.leftMargin = Ui.dp(this, 8);
            r.addView(t, lp);
        }
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-1, -2);
        lp.topMargin = Ui.dp(this, 10);
        card.addView(r, lp);
    }

    // Signing in to Google. Which Cloud project this is comes from the package name and the signing
    // key, registered there as an "Android" client; there is no ID or secret in the app.

    @SuppressWarnings("deprecation")
    private void chooseAccount() {
        if (BuildConfig.DEBUG) { drive.connected("test"); drive.sync("test", true); return; }
        try {
            startActivityForResult(AccountManager.newChooseAccountIntent(null, null, new String[] { "com.google" }, null, null, null, null), ACCOUNT);
        } catch (ActivityNotFoundException e) {
            drive.say("이 폰에서는 구글 로그인을 쓸 수 없어요.");
        }
    }

    /** Gets a token and syncs. ask = may show Google's screens; without it, only a button appears. */
    private void authorize(String account, boolean ask) {
        if (BuildConfig.DEBUG) { drive.sync("test", true); return; }
        signingIn = account;
        AuthorizationRequest req = AuthorizationRequest.builder()
            .setRequestedScopes(Collections.singletonList(new Scope("https://www.googleapis.com/auth/drive.file")))
            .setAccount(new Account(account, "com.google")).build();
        Identity.getAuthorizationClient(this).authorize(req).addOnSuccessListener(this, r -> {
            if (!r.hasResolution()) { granted(r); return; }
            if (!ask) {
                signingIn = null;
                drive.needsSignIn = true;
                drive.say("구글 로그인을 다시 확인해야 해요.");
                return;
            }
            try {
                startIntentSenderForResult(r.getPendingIntent().getIntentSender(), GRANT, null, 0, 0, 0);
            } catch (IntentSender.SendIntentException e) {
                refused(e);
            }
        }).addOnFailureListener(this, this::refused);
    }

    private void granted(AuthorizationResult r) {
        String account = signingIn;
        boolean mobile = overMobile;
        signingIn = null;
        overMobile = false;
        if (account == null) return;
        if (r.getAccessToken() == null || !r.getGrantedScopes().contains("https://www.googleapis.com/auth/drive.file")) {
            drive.say("드라이브 접근을 허용해야 클립을 받을 수 있어요. 체크 상자를 켜 주세요.");
            return;
        }
        drive.connected(account);
        drive.sync(r.getAccessToken(), mobile);
    }

    private void refused(Exception e) {
        android.util.Log.w("FancamStage", "google", e);
        signingIn = null;
        overMobile = false;
        int code = e instanceof ApiException ? ((ApiException) e).getStatusCode() : 0;
        String m = String.valueOf(e.getMessage());
        if (code == CommonStatusCodes.DEVELOPER_ERROR || m.contains("28444") || m.contains("UNREGISTERED")) {
            drive.say("구글 콘솔에 이 앱이 아직 등록되지 않았어요. 등록한 직후라면 몇 분 뒤에 다시 해 보세요.");
        } else if (code == CommonStatusCodes.CANCELED) drive.say("로그인을 취소했어요.");
        else if (code == CommonStatusCodes.NETWORK_ERROR) drive.say("인터넷에 연결할 수 없어요.");
        else drive.say("구글 로그인을 하지 못했어요. (" + code + ")");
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
        LinearLayout words = new LinearLayout(this);
        words.setOrientation(LinearLayout.VERTICAL);
        words.addView(name);
        if (shown) {
            TextView help = Ui.text(this, "안 보여요?", 14, Ui.PINK);
            help.setPadding(Ui.dp(this, 12), Ui.dp(this, 8), Ui.dp(this, 12), Ui.dp(this, 8));
            help.setOnClickListener(v -> help(k));
            words.addView(help);
        }
        r.addView(words, new LinearLayout.LayoutParams(0, -2, 1));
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
                drive.forget(k);
                k.delete();
                getSharedPreferences("floating", MODE_PRIVATE).edit().remove(k.id).apply();
                render();
            }).show());
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-2, -2);
        lp.leftMargin = Ui.dp(this, 6);
        r.addView(del, lp);
        return r;
    }

    private void help(Clip k) {
        OverlayService s = OverlayService.running;
        if (s == null) return;
        String report = s.report(k.id);
        new AlertDialog.Builder(this).setTitle("화면에 안 보이면")
            .setMessage("\"다른 방식으로\"를 눌러 보세요. 그래도 안 보이면 이 화면을 찍어서 보내 주세요.\n\n" + report)
            .setPositiveButton("다른 방식으로", (d, w) -> { if (OverlayService.running != null) OverlayService.running.switchView(); })
            .setNegativeButton("닫기", null).show();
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
        if (req == ACCOUNT) {
            String name = i == null ? null : i.getStringExtra(AccountManager.KEY_ACCOUNT_NAME);
            if (result == RESULT_OK && name != null) authorize(name, true);
            return;
        }
        if (req == GRANT) {
            if (result != RESULT_OK) { signingIn = null; overMobile = false; drive.say("로그인을 취소했어요."); return; }
            try {
                granted(Identity.getAuthorizationClient(this).getAuthorizationResultFromIntent(i));
            } catch (ApiException e) {
                refused(e);
            }
            return;
        }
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
