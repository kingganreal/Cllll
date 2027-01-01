package io.github.kingganreal.fancamstage;

import android.content.Context;
import android.graphics.PixelFormat;
import android.graphics.SurfaceTexture;
import android.media.AudioAttributes;
import android.media.MediaPlayer;
import android.opengl.EGL14;
import android.opengl.EGLConfig;
import android.opengl.EGLContext;
import android.opengl.EGLDisplay;
import android.opengl.EGLSurface;
import android.opengl.GLES11Ext;
import android.opengl.GLES20;
import android.os.Build;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.Looper;
import android.util.Log;
import android.view.Surface;
import android.view.SurfaceHolder;
import android.view.SurfaceView;
import android.view.TextureView;
import android.view.View;
import android.widget.FrameLayout;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.FloatBuffer;

/**
 * Plays a clip with its background see-through: js/player.js on MediaPlayer and OpenGL ES.
 *
 * Three ways to draw: OpenGL into a TextureView, OpenGL into a SurfaceView, or no OpenGL of our own
 * (the system draws the video and a RuntimeShader cuts her out), for graphics chips that refuse ours.
 */
final class ClipView extends FrameLayout implements TextureView.SurfaceTextureListener, SurfaceHolder.Callback {
    /** drawing = the video may be fine, but this way of drawing it isn't. */
    interface OnFail { void failed(boolean drawing); }

    static final int TEXTURE = 0, SURFACE = 1, DIRECT = 2;

    private static final String VERT =
        "attribute vec2 p; varying vec2 v;\n"
        + "void main() { v = vec2(p.x * 0.5 + 0.5, 0.5 - p.y * 0.5); gl_Position = vec4(p, 0.0, 1.0); }";

    // The decoder's picture is first copied to an ordinary texture, by the plainest shader there is:
    // the Galaxy S24+ (Xclipse 940) draws nothing, with error 1282, when FRAG reads it directly.
    private static final String COPY =
        "#extension GL_OES_EGL_image_external : require\n"
        + "precision mediump float;\n"
        + "varying highp vec2 v;\n"
        + "uniform samplerExternalOES tex;\n"
        + "void main() { gl_FragColor = vec4(texture2D(tex, v).rgb, 1.0); }";
    private static final String COPY_VERT =
        "attribute vec2 p; varying highp vec2 v; uniform mat4 m;\n" // m, from the decoder, crops its padding
        + "void main() { v = (m * vec4(p * 0.5 + 0.5, 0.0, 1.0)).xy; gl_Position = vec4(p, 0.0, 1.0); }";

    private static final String FRAG =
        "precision highp float;\n"
        + "varying vec2 v;\n"
        + "uniform sampler2D tex;\n"
        + "uniform vec4 crop;\n"   // x, y, w, h inside the picture (0..1)
        + "uniform float shape;\n" // 0 = side-by-side, 1 = top/bottom, 2 = circle
        + "uniform float cfrac;\n"  // circle: the picture's share of the frame height
        + "uniform float flip;\n"
        + "uniform vec2 texel;\n"   // half a texel, keeps samples away from the seam
        + "uniform vec2 px;\n"      // one drawn pixel
        + "vec3 at(vec2 p) { return texture2D(tex, vec2(p.x, 1.0 - p.y)).rgb; }\n"
        + "vec4 pick(vec2 uv) {\n"
        + "  if (shape > 1.5) {\n"
        + "    float al = 1.0 - smoothstep(0.5 - 2.0 * px.x, 0.5 - 0.5 * px.x, length(uv - 0.5));\n"
        + "    return vec4(at(vec2(uv.x, min(uv.y * cfrac, cfrac - texel.y))) * al, al);\n"
        + "  }\n"
        + "  vec2 cu, au;\n"
        + "  if (shape < 0.5) { uv.x = clamp(uv.x * 0.5, texel.x, 0.5 - texel.x); cu = uv; au = vec2(uv.x + 0.5, uv.y); }\n"
        + "  else { uv.y = clamp(uv.y * 0.5, texel.y, 0.5 - texel.y); cu = uv; au = vec2(uv.x, uv.y + 0.5); }\n"
        + "  float a = smoothstep(0.04, 0.96, at(au).r);\n"
        + "  return vec4(at(cu) * a, a);\n"
        + "}\n"
        + "void main() {\n"
        + "  vec2 uv = v;\n"
        + "  if (flip > 0.5) uv.x = 1.0 - uv.x;\n"
        + "  uv = crop.xy + uv * crop.zw;\n"
        // Four samples a pixel: a 4K clip drawn small would shimmer with one.
        + "  vec2 q = px * crop.zw * 0.25;\n"
        + "  vec4 c = (pick(uv + q) + pick(uv - q) + pick(uv + vec2(q.x, -q.y)) + pick(uv + vec2(-q.x, q.y))) * 0.25;\n"
        + "  if (shape > 1.5) c *= step(0.5, at(vec2(0.5, (1.0 + cfrac) * 0.5)).r);\n"
        + "  gl_FragColor = c;\n"
        + "}";

    // FRAG for DIRECT. content is the whole frame, laid out so that the shown part fills the window.
    private static final String DIRECT_SHADER =
        "uniform shader content; uniform float shape; uniform float2 size; uniform float2 pic;"
        + "half4 main(float2 p) {"
        + "  half4 c = content.eval(p);"
        + "  float a;"
        + "  if (shape > 1.5) {"
        + "    a = 1.0 - smoothstep(0.5 * pic.x - 2.0, 0.5 * pic.x - 0.5, length(p - 0.5 * pic));"
        + "    a *= step(0.5, content.eval(float2(0.5 * size.x, 0.5 * (pic.y + size.y))).r);"
        + "  } else a = smoothstep(0.04, 0.96, content.eval(p + (shape < 0.5 ? float2(pic.x, 0.0) : float2(0.0, pic.y))).r);"
        + "  return half4(c.rgb * a, a);"
        + "}";

    private final Clip clip;
    private final OnFail onFail;
    private final int way;
    private final Handler main = new Handler(Looper.getMainLooper());
    private MediaPlayer player;
    private boolean prepared, paused, muted = true;
    private float speed = 1;
    private volatile boolean flip;
    private Gl gl;
    private Surface feed; // where the player draws
    private final View screen;

    // For report(): how far the picture got.
    private volatile int surfaces, frames, draws, glError, mostAlpha = -1, centre;
    private volatile String renderer = "-", info = "", where = "";

    ClipView(Context c, Clip clip, int way, OnFail onFail) {
        super(c);
        this.clip = clip;
        this.onFail = onFail;
        this.way = way;
        if (way == SURFACE) {
            SurfaceView s = new SurfaceView(c);
            s.setZOrderOnTop(true);
            s.getHolder().setFormat(PixelFormat.TRANSLUCENT);
            s.getHolder().addCallback(this);
            screen = s;
        } else {
            TextureView t = new TextureView(c);
            t.setOpaque(false);
            t.setSurfaceTextureListener(this);
            screen = t;
        }
        if (way == DIRECT) {
            stage = new Stage(c);
            stage.addView(screen);
            addView(stage, new LayoutParams(-1, -1));
        } else addView(screen, new LayoutParams(-1, -1));
    }

    static boolean canDirect(Clip c) { return Build.VERSION.SDK_INT >= 33 || c.layout.equals("circle"); }

    private Stage stage;

    /** Lays the whole frame out behind the window so that only the shown part of the picture is in it. */
    private final class Stage extends FrameLayout {
        Stage(Context c) {
            super(c);
            if (Build.VERSION.SDK_INT < 33) { // circles only
                setOutlineProvider(new android.view.ViewOutlineProvider() {
                    @Override public void getOutline(View v, android.graphics.Outline o) { o.setOval(0, 0, v.getWidth(), v.getHeight()); }
                });
                setClipToOutline(true);
            }
        }

        @Override protected void onLayout(boolean changed, int l, int t, int r, int b) {
            float pw = (r - l) / clip.cw, ph = (b - t) / clip.ch; // the picture
            float fw = pw * clip.frameWidth() / clip.width, fh = ph * clip.frameHeight() / clip.height; // with its mask
            int w = Math.max(1, Math.round(fw)), h = Math.max(1, Math.round(fh));
            screen.measure(MeasureSpec.makeMeasureSpec(w, MeasureSpec.EXACTLY), MeasureSpec.makeMeasureSpec(h, MeasureSpec.EXACTLY));
            int x = -Math.round(clip.cx * pw), y = -Math.round(clip.cy * ph);
            screen.layout(x, y, x + w, y + h);
            if (Build.VERSION.SDK_INT < 33) return;
            android.graphics.RuntimeShader s = new android.graphics.RuntimeShader(DIRECT_SHADER);
            s.setFloatUniform("shape", shape());
            s.setFloatUniform("size", w, h);
            s.setFloatUniform("pic", pw, ph);
            screen.setRenderEffect(android.graphics.RenderEffect.createRuntimeShaderEffect(s, "content"));
        }
    }

    private float shape() { return clip.layout.equals("circle") ? 2 : clip.layout.equals("tb") ? 1 : 0; }

    /** What is going on inside, for when she's up but can't be seen. */
    String report() {
        String p = "없음";
        if (player != null) try {
            p = (prepared ? "준비됨" : "준비 중") + (prepared && player.isPlaying() ? " 재생" : " 멈춤")
                + (prepared ? " " + player.getCurrentPosition() + "ms " + player.getVideoWidth() + "x" + player.getVideoHeight() : "");
        } catch (IllegalStateException e) { p = "오류"; }
        return "TSD".charAt(way) + " 화면 " + screen.getWidth() + "x" + screen.getHeight()
            + (isShown() ? "" : " 숨김") + (isHardwareAccelerated() ? "" : " 가속없음") + " 표면" + surfaces
            + "\n그림 " + renderer + " 오류" + glError + where
            + "\n영상 " + clip.layout + " " + clip.width + "x" + clip.height + " " + p + info
            + "\n받은 장면 " + frames + " 그린 장면 " + draws + " 진하기 " + mostAlpha + " 가운데 " + Integer.toHexString(centre);
    }

    void setFlip(boolean f) { flip = f; if (stage != null) stage.setScaleX(f ? -1 : 1); if (gl != null) gl.redraw(); }

    void setMuted(boolean m) {
        muted = m;
        if (player != null) player.setVolume(m ? 0 : 1, m ? 0 : 1);
    }

    void setSpeed(float s) { speed = s; applyPlayback(); }

    /** Screen off: stop decoding. */
    void setPaused(boolean p) { paused = p; applyPlayback(); }

    private void applyPlayback() {
        if (!prepared) return;
        try {
            if (paused) { if (player.isPlaying()) player.pause(); return; }
            player.start();
            // Left alone at normal speed: some players stumble over it.
            if (speed != 1 || player.getPlaybackParams().getSpeed() != 1) player.setPlaybackParams(player.getPlaybackParams().setSpeed(speed));
        } catch (IllegalStateException | IllegalArgumentException e) {
            Log.w("FancamStage", "playback", e);
        }
    }

    private void startPlayer(Surface surface) {
        stopPlayer();
        feed = surface;
        MediaPlayer p = player = new MediaPlayer();
        try {
            p.setAudioAttributes(new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA)
                .setContentType(AudioAttributes.CONTENT_TYPE_MUSIC).build());
            p.setDataSource(clip.video.getPath());
            p.setSurface(surface);
            p.setLooping(true);
            p.setOnPreparedListener(x -> { if (x == player) { prepared = true; setMuted(muted); applyPlayback(); } });
            p.setOnInfoListener((x, what, extra) -> { if (info.length() < 60) info += " i" + what; return false; });
            p.setOnErrorListener((x, what, extra) -> {
                Log.e("FancamStage", "MediaPlayer error " + what + " " + extra);
                if (x == player) onFail.failed(false);
                return true;
            });
            p.prepareAsync();
        } catch (java.io.IOException | IllegalStateException e) {
            Log.e("FancamStage", "open", e);
            main.post(() -> onFail.failed(false));
        }
    }

    private void stopPlayer() {
        prepared = false;
        if (player != null) player.release();
        player = null;
        if (feed != null) feed.release();
        feed = null;
    }

    void release() {
        stopPlayer();
        if (gl != null) gl.quit();
        gl = null;
    }

    @Override public void surfaceCreated(SurfaceHolder h) { release(); surfaces++; gl = new Gl(h.getSurface(), getWidth(), getHeight()); }
    @Override public void surfaceChanged(SurfaceHolder h, int format, int w, int hh) { if (gl != null) gl.size(w, hh); }
    @Override public void surfaceDestroyed(SurfaceHolder h) { release(); }
    @Override public void onSurfaceTextureAvailable(SurfaceTexture st, int w, int h) {
        release();
        surfaces++;
        if (way == DIRECT) startPlayer(new Surface(st)); else gl = new Gl(st, w, h);
    }
    @Override public void onSurfaceTextureSizeChanged(SurfaceTexture st, int w, int h) { if (gl != null) gl.size(w, h); }
    @Override public void onSurfaceTextureUpdated(SurfaceTexture st) { if (way == DIRECT) frames++; }
    @Override public boolean onSurfaceTextureDestroyed(SurfaceTexture st) {
        if (gl == null) { release(); return true; }
        release(); // the GL thread lets go of st when it is done with it
        return false;
    }

    /** Everything OpenGL, on a thread of its own. */
    private final class Gl {
        private final HandlerThread thread = new HandlerThread("clip-gl");
        private final Handler handler;
        private final Object target; // a SurfaceTexture or a Surface
        private EGLDisplay display;
        private EGLContext context;
        private EGLSurface surface;
        private SurfaceTexture video;
        private boolean hasFrame, dead;
        private volatile int width, height; // told by the view: what EGL says can be out of date
        private int copy, main2, frame, picture, external, uM, uFlip, uPx;
        private boolean told;
        private final float[] matrix = new float[16];
        private final Runnable draw = this::draw;

        Gl(Object target, int w, int h) {
            this.target = target;
            width = w;
            height = h;
            thread.start();
            handler = new Handler(thread.getLooper());
            handler.post(() -> {
                try {
                    init();
                } catch (RuntimeException e) {
                    Log.w("FancamStage", "gl", e);
                    refused();
                }
            });
        }

        void size(int w, int h) { width = w; height = h; redraw(); }
        void redraw() { handler.removeCallbacks(draw); handler.post(draw); }

        void quit() {
            handler.post(() -> {
                dead = true;
                if (video != null) video.release();
                if (display != null) {
                    EGL14.eglMakeCurrent(display, EGL14.EGL_NO_SURFACE, EGL14.EGL_NO_SURFACE, EGL14.EGL_NO_CONTEXT);
                    if (surface != null) EGL14.eglDestroySurface(display, surface);
                    if (context != null) EGL14.eglDestroyContext(display, context);
                    EGL14.eglReleaseThread();
                }
                if (target instanceof SurfaceTexture) ((SurfaceTexture) target).release();
            });
            thread.quitSafely();
        }

        private void init() {
            display = EGL14.eglGetDisplay(EGL14.EGL_DEFAULT_DISPLAY);
            int[] ver = new int[2];
            if (!EGL14.eglInitialize(display, ver, 0, ver, 1)) throw new IllegalStateException("eglInitialize");
            EGLConfig[] conf = new EGLConfig[1];
            int[] n = new int[1];
            EGL14.eglChooseConfig(display, new int[] {
                EGL14.EGL_RENDERABLE_TYPE, EGL14.EGL_OPENGL_ES2_BIT, EGL14.EGL_RED_SIZE, 8, EGL14.EGL_GREEN_SIZE, 8,
                EGL14.EGL_BLUE_SIZE, 8, EGL14.EGL_ALPHA_SIZE, 8, EGL14.EGL_NONE }, 0, conf, 0, 1, n, 0);
            if (n[0] == 0) throw new IllegalStateException("no EGL config with alpha");
            context = EGL14.eglCreateContext(display, conf[0], EGL14.EGL_NO_CONTEXT,
                new int[] { EGL14.EGL_CONTEXT_CLIENT_VERSION, 2, EGL14.EGL_NONE }, 0);
            surface = EGL14.eglCreateWindowSurface(display, conf[0], target, new int[] { EGL14.EGL_NONE }, 0);
            if (!EGL14.eglMakeCurrent(display, surface, surface, context)) throw new IllegalStateException("eglMakeCurrent " + EGL14.eglGetError());
            renderer = GLES20.glGetString(GLES20.GL_RENDERER);

            copy = program(COPY_VERT, COPY);
            uM = GLES20.glGetUniformLocation(copy, "m");
            int prog = main2 = program(VERT, FRAG);
            GLES20.glUseProgram(prog);

            FloatBuffer quad = ByteBuffer.allocateDirect(32).order(ByteOrder.nativeOrder()).asFloatBuffer();
            quad.put(new float[] { -1, -1, 1, -1, -1, 1, 1, 1 }).position(0);
            int[] buf = new int[1];
            GLES20.glGenBuffers(1, buf, 0);
            GLES20.glBindBuffer(GLES20.GL_ARRAY_BUFFER, buf[0]);
            GLES20.glBufferData(GLES20.GL_ARRAY_BUFFER, 32, quad, GLES20.GL_STATIC_DRAW);
            GLES20.glEnableVertexAttribArray(0);
            GLES20.glVertexAttribPointer(0, 2, GLES20.GL_FLOAT, false, 0, 0);

            float W = clip.frameWidth(), H = clip.frameHeight();
            GLES20.glUniform1f(GLES20.glGetUniformLocation(prog, "shape"), shape());
            GLES20.glUniform1f(GLES20.glGetUniformLocation(prog, "cfrac"), clip.height / H);
            GLES20.glUniform2f(GLES20.glGetUniformLocation(prog, "texel"), 0.5f / W, 0.5f / H);
            GLES20.glUniform4f(GLES20.glGetUniformLocation(prog, "crop"), clip.cx, clip.cy, clip.cw, clip.ch);
            uFlip = GLES20.glGetUniformLocation(prog, "flip");
            uPx = GLES20.glGetUniformLocation(prog, "px");
            GLES20.glClearColor(0, 0, 0, 0);

            int[] tex = new int[2];
            GLES20.glGenTextures(2, tex, 0);
            picture = tex[1];
            external = tex[0];
            GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, picture);
            GLES20.glTexImage2D(GLES20.GL_TEXTURE_2D, 0, GLES20.GL_RGBA, (int) W, (int) H, 0, GLES20.GL_RGBA, GLES20.GL_UNSIGNED_BYTE, null);
            filter(GLES20.GL_TEXTURE_2D);
            GLES20.glGenFramebuffers(1, buf, 0);
            frame = buf[0];
            GLES20.glBindFramebuffer(GLES20.GL_FRAMEBUFFER, frame);
            GLES20.glFramebufferTexture2D(GLES20.GL_FRAMEBUFFER, GLES20.GL_COLOR_ATTACHMENT0, GLES20.GL_TEXTURE_2D, picture, 0);
            int whole = GLES20.glCheckFramebufferStatus(GLES20.GL_FRAMEBUFFER);
            if (whole != GLES20.GL_FRAMEBUFFER_COMPLETE) throw new IllegalStateException("framebuffer " + whole);
            GLES20.glBindTexture(GLES11Ext.GL_TEXTURE_EXTERNAL_OES, external);
            filter(GLES11Ext.GL_TEXTURE_EXTERNAL_OES);
            error("준비");
            video = new SurfaceTexture(external);
            video.setOnFrameAvailableListener(s -> {
                if (dead) return;
                video.updateTexImage();
                video.getTransformMatrix(matrix);
                hasFrame = true;
                frames++;
                boolean watch = draws < 3;
                if (watch) error("받기");
                copyFrame();
                if (watch) error("복사");
                draw();
            }, handler);
            Surface out = new Surface(video);
            main.post(() -> { if (gl == this) startPlayer(out); else out.release(); });
        }

        private void filter(int target) {
            GLES20.glTexParameteri(target, GLES20.GL_TEXTURE_MIN_FILTER, GLES20.GL_LINEAR);
            GLES20.glTexParameteri(target, GLES20.GL_TEXTURE_MAG_FILTER, GLES20.GL_LINEAR);
            GLES20.glTexParameteri(target, GLES20.GL_TEXTURE_WRAP_S, GLES20.GL_CLAMP_TO_EDGE);
            GLES20.glTexParameteri(target, GLES20.GL_TEXTURE_WRAP_T, GLES20.GL_CLAMP_TO_EDGE);
        }

        /** Remembers the first thing OpenGL refused, and where. */
        private void error(String at) {
            int e = GLES20.glGetError();
            if (e != 0 && glError == 0) { glError = e; where = "(" + at + ")"; Log.w("FancamStage", "gl error " + e + " " + at); }
        }

        private void refused() {
            if (told) return;
            told = true;
            main.post(() -> { if (gl == this) onFail.failed(true); });
        }

        private int program(String vert, String frag) {
            int prog = GLES20.glCreateProgram();
            GLES20.glAttachShader(prog, shader(GLES20.GL_VERTEX_SHADER, vert));
            GLES20.glAttachShader(prog, shader(GLES20.GL_FRAGMENT_SHADER, frag));
            GLES20.glBindAttribLocation(prog, 0, "p");
            GLES20.glLinkProgram(prog);
            int[] ok = new int[1];
            GLES20.glGetProgramiv(prog, GLES20.GL_LINK_STATUS, ok, 0);
            if (ok[0] == 0) throw new IllegalStateException(GLES20.glGetProgramInfoLog(prog));
            return prog;
        }

        private void copyFrame() {
            GLES20.glBindFramebuffer(GLES20.GL_FRAMEBUFFER, frame);
            GLES20.glViewport(0, 0, (int) clip.frameWidth(), (int) clip.frameHeight());
            GLES20.glUseProgram(copy);
            GLES20.glBindTexture(GLES11Ext.GL_TEXTURE_EXTERNAL_OES, external);
            GLES20.glUniformMatrix4fv(uM, 1, false, matrix, 0);
            GLES20.glDrawArrays(GLES20.GL_TRIANGLE_STRIP, 0, 4);
        }

        private int shader(int type, String src) {
            int s = GLES20.glCreateShader(type);
            GLES20.glShaderSource(s, src);
            GLES20.glCompileShader(s);
            int[] ok = new int[1];
            GLES20.glGetShaderiv(s, GLES20.GL_COMPILE_STATUS, ok, 0);
            if (ok[0] == 0) throw new IllegalStateException(GLES20.glGetShaderInfoLog(s));
            return s;
        }

        private void draw() {
            if (dead || !hasFrame) return;
            int w = Math.max(1, width), h = Math.max(1, height);
            GLES20.glBindFramebuffer(GLES20.GL_FRAMEBUFFER, 0);
            GLES20.glViewport(0, 0, w, h);
            GLES20.glUseProgram(main2);
            GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, picture);
            GLES20.glUniform1f(uFlip, flip ? 1 : 0);
            GLES20.glUniform2f(uPx, 1f / w, 1f / h);
            GLES20.glClear(GLES20.GL_COLOR_BUFFER_BIT);
            GLES20.glDrawArrays(GLES20.GL_TRIANGLE_STRIP, 0, 4);
            if (draws < 3) error("그리기");
            if (draws == 2 || draws % 120 == 60) look(w, h);
            if (!EGL14.eglSwapBuffers(display, surface) && glError == 0) { glError = EGL14.eglGetError(); where = "(내보내기)"; }
            draws++;
            if (draws == 3 && glError != 0) refused();
        }

        /** Reads a few drawn pixels back: is there anything to see? */
        private void look(int w, int h) {
            ByteBuffer b = ByteBuffer.allocateDirect(4).order(ByteOrder.BIG_ENDIAN);
            int most = 0;
            for (int j = 1; j < 8; j++) for (int i = 1; i < 8; i++) {
                b.clear();
                GLES20.glReadPixels(w * i / 8, h * j / 8, 1, 1, GLES20.GL_RGBA, GLES20.GL_UNSIGNED_BYTE, b);
                int v = b.getInt(0);
                most = Math.max(most, v & 255);
                if (i == 4 && j == 4) centre = v;
            }
            mostAlpha = most;
            error("읽기");
        }
    }
}
