import { clips, kv, requestPersistence } from './store.js';
import { AlphaClip } from './player.js';
import * as sync from './sync.js';
import * as drive from './drive.js';
import { GOOGLE_CLIENT_ID } from './config.js';
import * as pcHelper from './helper.js';
import * as colab from './colab.js';
import * as drivejob from './drivejob.js';

const $ = sel => document.querySelector(sel);
const fmtTime = s => {
  if (!isFinite(s)) return '0:00';
  s = Math.max(0, s);
  return `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
};
// SAM 2 tracking on PCs with WebGPU (each GPU is checked against the CPU once, see sam2.js).
const SAM_ENABLED = true;
// Finding her by face (js/face.js), with a few photos registered on the 만들기 screen.
const FACE_ENABLED = true;
const uid = () => Date.now().toString(36) + Math.random().toString(36).slice(2, 7);

let toastTimer;
function toast(msg, ms = 2600) {
  const t = $('#toast');
  t.textContent = msg;
  t.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { t.hidden = true; }, ms);
}

// ---------------------------------------------------------------------------
// Routing

const views = { library: $('#view-library'), create: $('#view-create'), stage: $('#view-stage'), '3d': $('#view-3d') };
let current = null;

function go(name) {
  if (!views[name]) name = 'library';
  if (location.hash !== '#' + name) history.replaceState(null, '', '#' + name);
  if (current === name) return;
  if (current === 'stage') stage.leave();
  if (current === 'create') create.leave();
  if (current === '3d') viewer3d.leave();
  current = name;
  for (const [k, el] of Object.entries(views)) el.hidden = k !== name;
  if (name === 'library') library.render();
  if (name === 'create') create.enter();
  if (name === 'stage') stage.enter();
  if (name === '3d') viewer3d.enter();
}

// 3D clips (js/body3d.js): their own view, where she can be turned and zoomed.
const viewer3d = {
  clipId: null, view: null,
  open(id) { this.clipId = id; if (current === '3d') { this.leave(); this.enter(); } else go('3d'); },
  async enter() {
    const c = this.clipId && await clips.get(this.clipId);
    if (!c) { go('library'); return; }
    $('#v3d-title').textContent = c.name;
    const { Body3D, parse } = await import('./body3d.js');
    this.view = new Body3D($('#v3d-host'), await parse(c.blob));
    this.view.play();
    $('#v3d-play').textContent = '일시정지';
  },
  leave() { this.view?.dispose(); this.view = null; },
};
$('#v3d-play').addEventListener('click', () => {
  if (viewer3d.view) $('#v3d-play').textContent = viewer3d.view.toggle() ? '일시정지' : '재생';
});
const is3d = c => c.kind === '3d';
document.addEventListener('click', e => {
  const nav = e.target.closest('[data-nav]');
  if (nav) go(nav.dataset.nav);
});
window.addEventListener('hashchange', () => go(location.hash.slice(1)));

// ---------------------------------------------------------------------------
// Wake lock (keep the screen on while processing or showing the stage)

let wakeLock = null, wantWake = false;
async function keepAwake(on) {
  wantWake = on;
  try {
    if (on && !wakeLock && navigator.wakeLock) {
      wakeLock = await navigator.wakeLock.request('screen');
      wakeLock.addEventListener('release', () => { wakeLock = null; });
    } else if (!on && wakeLock) {
      await wakeLock.release();
      wakeLock = null;
    }
  } catch {}
}
document.addEventListener('visibilitychange', () => {
  if (document.visibilityState === 'visible' && wantWake) keepAwake(true);
});

// ---------------------------------------------------------------------------
// Library

const library = {
  refresh() { if (current === 'library') this.render(); },

  async render() {
    const grid = $('#clip-grid');
    let list = [];
    try { list = await clips.all(); } catch (err) { toast('저장소를 열 수 없어요: ' + err.message); }
    for (const img of grid.querySelectorAll('img')) URL.revokeObjectURL(img.src);
    grid.replaceChildren();
    $('#clip-count').textContent = list.length ? String(list.length) : '';
    $('#empty-library').hidden = list.length > 0;
    for (const c of list) grid.append(this.card(c));
    // With the Windows app running, clips can go straight onto the desktop.
    if (await pcHelper.desktopRunning()) {
      for (const b of grid.querySelectorAll('[data-a=desktop]')) b.hidden = b.closest('.card')?.dataset.kind === '3d';
    }
  },

  card(c) {
    const el = document.createElement('article');
    el.className = 'card';
    el.dataset.kind = c.kind || 'clip';
    const thumb = document.createElement('div');
    thumb.className = 'card-thumb checker';
    if (c.thumbnail) {
      const img = document.createElement('img');
      img.src = URL.createObjectURL(c.thumbnail);
      img.alt = c.name;
      thumb.append(img);
    }
    thumb.addEventListener('click', () => (is3d(c) ? viewer3d.open(c.id) : stage.addAndOpen(c.id)));
    const body = document.createElement('div');
    body.className = 'card-body';
    const sizeMb = (c.blob.size / 1048576).toFixed(c.blob.size > 1e7 ? 0 : 1);
    body.innerHTML = `
      <div><div class="card-name"></div>
      <div class="card-meta mono">${is3d(c) ? '3D · ' : ''}${fmtTime(c.duration)} · ${c.hasAudio ? '소리 있음' : '소리 없음'} · ${sizeMb}MB</div>
      <div class="card-meta sync-badge" data-sync="${c.id}">${cloud.on ? (c.inDrive ? '모든 기기에 있음' : '올리기 대기') : ''}</div></div>
      <div class="card-actions">
        <button class="btn primary" type="button" data-a="stage">${is3d(c) ? '3D 보기' : '무대로'}</button>
        <button class="btn ghost" type="button" data-a="desktop" hidden>바탕화면에</button>
        <button class="btn ghost" type="button" data-a="rename">이름</button>
        <button class="btn ghost" type="button" data-a="save">저장</button>
        <button class="btn ghost danger" type="button" data-a="delete">삭제</button>
      </div>`;
    const nameEl = body.querySelector('.card-name');
    nameEl.textContent = c.name;
    body.addEventListener('click', async e => {
      const b = e.target.closest('[data-a]');
      if (!b) return;
      const a = b.dataset.a;
      if (a === 'stage') is3d(c) ? viewer3d.open(c.id) : stage.addAndOpen(c.id);
      if (a === 'desktop') sendToDesktop(c, b);
      if (a === 'save') downloadClip(c);
      if (a === 'rename') {
        const input = document.createElement('input');
        input.type = 'text'; input.value = c.name; input.maxLength = 40;
        nameEl.replaceChildren(input);
        input.focus(); input.select();
        const commit = async () => {
          const v = input.value.trim() || c.name;
          nameEl.textContent = v;
          if (v === c.name) return;
          // Re-read: sync may have changed the record since this card was drawn.
          const fresh = (await clips.get(c.id)) || c;
          fresh.name = c.name = v;
          fresh.updated = c.updated = Date.now();
          if (fresh.inDrive) fresh.dirtyMeta = true;
          await clips.put(fresh);
          cloud.kick();
        };
        input.addEventListener('keydown', ev => { if (ev.key === 'Enter') input.blur(); });
        input.addEventListener('blur', commit, { once: true });
      }
      if (a === 'delete') {
        if (b.dataset.confirm) {
          const fresh = (await clips.get(c.id)) || c;
          await clips.delete(c.id);
          stage.forget(c.id);
          if (fresh.inDrive || cloud.running) {
            const pending = (await kv.get('pendingDeletes')) || [];
            await kv.set('pendingDeletes', [...new Set([...pending, c.id])]);
          }
          this.render();
          toast(cloud.on ? '삭제했어요. 다른 기기에서도 지워져요.' : '삭제했어요');
          cloud.kick();
        } else {
          b.dataset.confirm = '1';
          b.textContent = '한 번 더 누르면 삭제';
          setTimeout(() => { delete b.dataset.confirm; b.textContent = '삭제'; }, 3000);
        }
      }
    });
    el.append(thumb, body);
    return el;
  },
};

async function sendToDesktop(c, button) {
  const label = button?.textContent;
  try {
    const full = (await clips.get(c.id)) || c;
    await pcHelper.sendToDesktop(full, f => { if (button) button.textContent = `보내는 중 ${Math.round(f * 100)}%`; });
    toast('바탕화면에 띄웠어요. 끌어서 옮기고, 오른쪽 클릭으로 설정을 바꿀 수 있어요.', 4200);
  } catch (err) {
    toast(err.message, 4500);
  } finally {
    if (button) button.textContent = label;
  }
}

function downloadClip(c) {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(c.blob);
  // The layout is kept in the name so 가져오기 can read it back.
  a.download = is3d(c) ? `${c.name.replace(/[\\/:*?"<>|]/g, '_')}.fancam3d`
    : `${c.name.replace(/[\\/:*?"<>|]/g, '_')}.stage-${c.layout}.mp4`;
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 60000);
  toast('기기에 저장했어요. 다른 기기에서 "파일 가져오기"로 열 수 있어요.', 3600);
}

$('#btn-new').addEventListener('click', () => go('create'));
$('#btn-open-stage').addEventListener('click', () => go('stage'));
$('#btn-import').addEventListener('click', () => $('#import-input').click());
$('#import-input').addEventListener('change', async e => {
  const files = [...e.target.files];
  e.target.value = '';
  for (const f of files) {
    try {
      await importClip(f);
      toast(`"${f.name}" 가져왔어요`);
    } catch (err) {
      toast('가져오지 못했어요: ' + err.message, 4000);
    }
  }
  library.render();
  cloud.kick();
});

// Reads back a clip saved with "저장" (or any colour|alpha packed MP4, or a .fancam3d).
async function importClip(file) {
  if (/\.fancam3d$/i.test(file.name)) {
    const { parse, thumbnail } = await import('./body3d.js');
    const { header, audio } = await parse(file);
    await clips.put({
      id: uid(), kind: '3d', name: file.name.replace(/\.fancam3d$/i, ''), created: Date.now(), blob: file,
      thumbnail: await thumbnail(file), duration: header.frames / header.fps, hasAudio: !!audio,
    });
    return;
  }
  const v = document.createElement('video');
  v.muted = true; v.playsInline = true; v.preload = 'auto';
  v.src = URL.createObjectURL(file);
  try {
    await new Promise((res, rej) => { v.onloadeddata = res; v.onerror = () => rej(new Error('영상을 열 수 없어요')); });
    const m = file.name.match(/\.stage-(sbs|tb|circle)\.mp4$/i);
    const layout = m ? m[1].toLowerCase() : (v.videoWidth >= v.videoHeight ? 'sbs' : 'tb');
    const width = layout === 'sbs' ? v.videoWidth / 2 : v.videoWidth;
    const height = layout === 'sbs' ? v.videoHeight : layout === 'circle' ? v.videoHeight - 16 : v.videoHeight / 2;
    v.currentTime = Math.min(1, v.duration / 3);
    await new Promise(r => { v.onseeked = r; });
    const thumbnail = await packedThumbnail(v, layout, width, height);
    const name = file.name.replace(/(\.stage-(sbs|tb|circle))?\.mp4$/i, '');
    await clips.put({
      id: uid(), name, created: Date.now(), blob: file, thumbnail, layout,
      crop: { x: 0, y: 0, w: 1, h: 1 }, width, height, duration: v.duration, hasAudio: true,
    });
  } finally {
    URL.revokeObjectURL(v.src);
  }
}

// Thumbnail of a packed clip from its file.
async function clipThumbnail(blob, layout, width, height) {
  const v = document.createElement('video');
  v.muted = true; v.playsInline = true; v.preload = 'auto';
  v.src = URL.createObjectURL(blob);
  try {
    await new Promise((res, rej) => { v.onloadeddata = res; v.onerror = () => rej(new Error('영상을 열 수 없어요')); });
    v.currentTime = Math.min(1, v.duration / 3);
    await new Promise(r => { v.onseeked = r; });
    return await packedThumbnail(v, layout, width, height);
  } finally {
    URL.revokeObjectURL(v.src);
  }
}

function packedThumbnail(v, layout, width, height) {
  const s = Math.min(1, 360 / Math.max(width, height));
  const w = Math.round(width * s), h = Math.round(height * s);
  const c = document.createElement('canvas'); c.width = w; c.height = h;
  const ctx = c.getContext('2d', { willReadFrequently: true });
  if (layout === 'circle') { // the picture, cut round (see player.js)
    ctx.beginPath(); ctx.arc(w / 2, h / 2, Math.min(w, h) / 2, 0, Math.PI * 2); ctx.clip();
    ctx.drawImage(v, 0, 0, width, height, 0, 0, w, h);
    return new Promise(r => c.toBlob(r, 'image/png'));
  }
  const ax = layout === 'sbs' ? width : 0, ay = layout === 'sbs' ? 0 : height;
  ctx.drawImage(v, ax, ay, width, height, 0, 0, w, h);
  const a = ctx.getImageData(0, 0, w, h);
  ctx.clearRect(0, 0, w, h);
  ctx.drawImage(v, 0, 0, width, height, 0, 0, w, h);
  const img = ctx.getImageData(0, 0, w, h);
  for (let j = 0; j < img.data.length; j += 4) img.data[j + 3] = a.data[j];
  ctx.putImageData(img, 0, 0);
  return new Promise(r => c.toBlob(r, 'image/png'));
}

// ---------------------------------------------------------------------------
// Cloud sync across phone / tablet / computer through Google Drive (see js/drive.js).
// Clips synced earlier through GitHub (js/sync.js) are moved over once.

// ---------------------------------------------------------------------------
// Backup on this PC: with the Windows app running, every clip is also kept as a file in
// 문서\직캠 스테이지, so clearing the browser doesn't lose it. Clips there that this browser has
// never had (it was cleared, or it's another browser) come back into the library; ones deleted
// here stay deleted.

const BACKUP_SEEN = 'fancam-pc-backup-seen';
const pcBackup = {
  running: false,
  again: false,

  async run() {
    if (this.running) { this.again = true; return; }
    if (!(await pcHelper.desktopRunning())) return;
    this.running = true;
    try {
      let seen;
      try { seen = new Set(JSON.parse(localStorage.getItem(BACKUP_SEEN)) || []); } catch { seen = new Set(); }
      const mine = (await clips.all()).filter(c => !is3d(c));
      const kept = await pcHelper.listBackups();
      const there = new Set(kept.map(c => c.id));
      const here = new Set(mine.map(c => c.id));
      for (const c of mine) {
        if (!there.has(c.id) && c.blob) await pcHelper.backupClip(c);
        seen.add(c.id);
      }
      let restored = 0;
      for (const meta of kept) {
        if (here.has(meta.id) || seen.has(meta.id)) continue;
        await clips.put(await pcHelper.fetchBackup(meta));
        seen.add(meta.id);
        restored++;
      }
      try { localStorage.setItem(BACKUP_SEEN, JSON.stringify([...seen])); } catch {}
      if (restored) {
        toast(`PC에 저장된 클립 ${restored}개를 다시 불러왔어요.`, 3500);
        if (current === 'library') library.render();
      }
    } catch (err) {
      console.warn('PC backup failed', err);
    } finally {
      this.running = false;
      if (this.again) { this.again = false; this.run(); }
    }
  },
};

const cloud = {
  running: false,
  again: false,
  lastRun: 0,

  get on() { return drive.isEnabled(); },

  kick() {
    pcBackup.run();
    if (!this.on) return;
    if (!drive.hasToken()) { this.askSignIn(); return; }
    if (this.running) { this.again = true; return; }
    this.run();
  },

  status(text, kind = '') {
    const el = $('#sync-status');
    el.hidden = !text;
    el.textContent = text;
    el.className = 'sync-status ' + kind;
  },

  // Google sign-ins last about an hour; renewing one needs a tap (it opens a popup).
  askSignIn() {
    const el = $('#sync-status');
    el.hidden = false;
    el.className = 'sync-status';
    el.textContent = '';
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'btn primary';
    b.textContent = '구글 드라이브와 동기화하기';
    b.onclick = () => this.signInAndSync();
    const note = document.createElement('span');
    note.textContent = '로그인 확인이 필요해요';
    el.append(b, note);
    drive.preload().catch(() => {});
  },

  async signInAndSync() {
    try {
      await drive.signIn();
      this.renderPanel();
      library.refresh();
      this.kick();
    } catch (err) {
      toast(err.message, 4500);
    }
  },

  badge(id, text) {
    const el = document.querySelector(`[data-sync="${CSS.escape(id)}"]`);
    if (el) el.textContent = text;
  },

  async run() {
    this.running = true;
    try {
      do { this.again = false; await this.pass(); } while (this.again);
      const t = new Date();
      this.status(`드라이브 동기화 완료 · ${t.getHours()}:${String(t.getMinutes()).padStart(2, '0')}`);
    } catch (err) {
      console.error(err);
      if (drive.isSignInError(err)) this.askSignIn();
      else this.status('동기화 실패: ' + err.message + (err.offline ? ' 연결되면 다시 시도해요.' : ''), 'error');
    } finally {
      this.running = false;
      this.lastRun = Date.now();
    }
  },

  async pass() {
    this.status('구글 드라이브 확인 중…', 'busy');
    const folderBefore = (await kv.get('driveFolder')) || drive.knownFolder();
    let remote = await drive.listRemote();

    // A different folder (new account, new Google project, or the old one is gone): "in Drive" meant
    // the old one. Without this, step 2 would take every clip for deleted elsewhere and delete it here.
    if (folderBefore !== drive.knownFolder()) {
      for (const c of await clips.all()) if (c.inDrive) { c.inDrive = false; await clips.put(c); }
    }
    await kv.set('driveFolder', drive.knownFolder());

    // 0. One-time move of clips that only exist in the old GitHub sync.
    const github = sync.getConfig();
    if (github) {
      try {
        const { clips: old } = await sync.listRemote(github);
        const have = new Set([...(await clips.all()).map(c => c.id), ...remote.map(r => r.id)]);
        for (const [i, r] of old.filter(r => !have.has(r.id)).entries()) {
          const label = `GitHub에서 옮기는 중 (${i + 1}) ${r.meta.name}`;
          this.status(label, 'busy');
          const rec = await sync.downloadClip(github, r, f => this.status(`${label} ${Math.round(f * 100)}%`, 'busy'));
          delete rec.uploaded;
          await clips.put(rec);
        }
        sync.setConfig(null);
        toast('GitHub에 있던 클립을 구글 드라이브로 옮기고 있어요. 다 끝나면 GitHub 저장소는 지워도 돼요.', 5000);
      } catch (err) {
        console.warn('GitHub migration skipped', err);
      }
    }

    // 1. Deletions made on this device.
    const pending = (await kv.get('pendingDeletes')) || [];
    for (const id of pending) {
      const entry = remote.find(r => r.id === id);
      if (entry) await drive.deleteClip(entry);
    }
    if (pending.length) {
      await kv.set('pendingDeletes', []);
      remote = remote.filter(r => !pending.includes(r.id));
    }

    // 2. Changes made on other devices: deletions and renames.
    const remoteById = new Map(remote.map(r => [r.id, r]));
    const local = (await clips.all()).filter(c => !is3d(c));
    let changed = false;
    for (const c of local) {
      const r = remoteById.get(c.id);
      if (!r) {
        if (c.inDrive) { await clips.delete(c.id); stage.forget(c.id); changed = true; }
        continue;
      }
      const remoteNewer = (r.meta.updated || 0) > (c.updated || 0);
      const localNewer = (c.updated || 0) > (r.meta.updated || 0);
      if (c.dirtyMeta || (localNewer && c.name !== r.meta.name)) {
        await drive.updateMeta(c, r);
        c.dirtyMeta = false;
        c.inDrive = true;
        await clips.put(c);
      } else if (remoteNewer || !c.inDrive) {
        c.name = r.meta.name || c.name;
        c.updated = r.meta.updated;
        c.inDrive = true;
        await clips.put(c);
        changed = true;
      }
    }
    if (changed) library.refresh();

    // 3. New clips from this device.
    const toUpload = (await clips.all()).filter(c => !is3d(c) && !c.inDrive && !remoteById.has(c.id));
    for (const [i, c] of toUpload.entries()) {
      const label = `드라이브에 올리는 중 (${i + 1}/${toUpload.length}) ${c.name}`;
      this.status(label, 'busy');
      await drive.uploadClip(c, f => {
        this.status(`${label} ${Math.round(f * 100)}%`, 'busy');
        this.badge(c.id, `올리는 중 ${Math.round(f * 100)}%`);
      });
      const still = await clips.get(c.id);
      if (still) {
        still.inDrive = true;
        await clips.put(still);
        this.badge(c.id, '모든 기기에 있음');
      } else {
        // Deleted while uploading: remove it from Drive on the next pass.
        const p = (await kv.get('pendingDeletes')) || [];
        await kv.set('pendingDeletes', [...p, c.id]);
        this.again = true;
      }
    }

    // 4. New clips from other devices.
    const localIds = new Set((await clips.all()).map(c => c.id));
    const toDownload = remote.filter(r => !localIds.has(r.id));
    for (const [i, r] of toDownload.entries()) {
      const label = `받는 중 (${i + 1}/${toDownload.length}) ${r.meta.name || ''}`;
      this.status(label, 'busy');
      const rec = await drive.downloadClip(r, f => this.status(`${label} ${Math.round(f * 100)}%`, 'busy'));
      rec.inDrive = true;
      delete rec.uploaded;
      await clips.put(rec);
      requestPersistence();
      library.refresh();
    }

    // 5. Her face photos: the newer list wins.
    try {
      const local = await faces.get();
      const remoteFaces = await drive.getFaces();
      const ru = remoteFaces?.data?.updated || 0;
      if (ru > local.updated) {
        faces.data = remoteFaces.data;
        await kv.set('faces', remoteFaces.data);
        if (current === 'create') faces.render();
      } else if (local.updated > ru) {
        await drive.putFaces(local, remoteFaces?.fileId);
      }
    } catch (err) {
      if (drive.isSignInError(err)) throw err;
      console.warn('face photos not synced', err);
    }
  },

  renderPanel() {
    const hasId = !!drive.clientId();
    $('#drive-setup').hidden = hasId;
    $('#drive-signin').hidden = !hasId || (this.on && drive.hasToken());
    $('#drive-connected').hidden = !(this.on && drive.hasToken());
    $('#drive-reset').hidden = !!GOOGLE_CLIENT_ID;
    $('#sync-link').hidden = !!GOOGLE_CLIENT_ID;
    $('#drive-origin').textContent = location.origin;
    $('#sync-link-text').hidden = true;
    drive.preload().catch(() => {}); // the sign-in popup must open straight from a tap
  },
};

$('#btn-sync').addEventListener('click', () => {
  const panel = $('#sync-panel');
  panel.hidden = !panel.hidden;
  cloud.renderPanel();
});
$('#sync-close').addEventListener('click', () => { $('#sync-panel').hidden = true; });
$('#drive-origin-copy').addEventListener('click', () => copyText(location.origin, '주소를 복사했어요.'));
$('#drive-form').addEventListener('submit', async e => {
  e.preventDefault();
  const id = $('#drive-client').value.trim();
  if (!drive.looksLikeClientId(id)) {
    toast('클라이언트 ID는 ".apps.googleusercontent.com"으로 끝나요. 다시 확인해 주세요.', 4500);
    return;
  }
  drive.setClientId(id);
  cloud.renderPanel();
  await cloud.signInAndSync();
});
$('#drive-login').addEventListener('click', () => cloud.signInAndSync());
$('#drive-reset').addEventListener('click', () => {
  drive.setClientId(null);
  drive.disable();
  cloud.renderPanel();
});
$('#sync-now').addEventListener('click', () => cloud.kick());
$('#sync-link').addEventListener('click', () => {
  const link = `${location.origin}${location.pathname}#gdrive=${encodeURIComponent(drive.clientId())}`;
  copyText(link, '복사했어요. 다른 기기로 보내서 열어 주세요.', $('#sync-link-text'));
});
$('#sync-off').addEventListener('click', e => {
  const b = e.currentTarget;
  if (!b.dataset.confirm) {
    b.dataset.confirm = '1';
    b.textContent = '한 번 더 누르면 끊기';
    setTimeout(() => { delete b.dataset.confirm; b.textContent = '이 기기 연결 끊기'; }, 3000);
    return;
  }
  delete b.dataset.confirm;
  b.textContent = '이 기기 연결 끊기';
  drive.disable();
  cloud.status('');
  cloud.renderPanel();
  library.refresh();
  toast('이 기기만 연결을 끊었어요. 클립은 그대로 남아 있어요.');
});

async function copyText(text, done, fallbackField) {
  try {
    await navigator.clipboard.writeText(text);
    toast(done);
  } catch {
    if (fallbackField) {
      fallbackField.hidden = false;
      fallbackField.value = text;
      fallbackField.select();
    }
    toast('길게 눌러 복사해 주세요: ' + text, 5000);
  }
}

document.addEventListener('visibilitychange', () => {
  if (document.visibilityState === 'visible' && Date.now() - cloud.lastRun > 60000) cloud.kick();
});

// ---------------------------------------------------------------------------
// Her face: a few photos registered once (shared through Drive), used to tell her from the
// other members when picking and while making a clip (see js/face.js).

const faces = {
  data: null, // { updated, refs: [{ id, emb: number[512], thumb: data URL }] }

  async get() {
    this.data ??= (await kv.get('faces').catch(() => null)) || { updated: 0, refs: [] };
    return this.data;
  },
  async save(data) {
    this.data = { ...data, updated: Date.now() };
    await kv.set('faces', this.data);
    this.render();
    cloud.kick();
  },
  async reference() {
    if (!FACE_ENABLED) return null;
    const { refs } = await this.get();
    if (!refs.length) return null;
    return (await import('./face.js')).reference(refs.map(r => r.emb));
  },

  async render() {
    const { refs } = await this.get();
    const list = $('#faces-list');
    list.replaceChildren(...refs.map(ref => {
      const el = document.createElement('div');
      el.className = 'face-thumb';
      const img = document.createElement('img');
      img.src = ref.thumb; img.alt = '';
      const x = document.createElement('button');
      x.type = 'button'; x.className = 'face-remove'; x.textContent = '×'; x.title = '지우기';
      x.onclick = async () => {
        const d = await this.get();
        await this.save({ ...d, refs: d.refs.filter(r => r.id !== ref.id) });
      };
      el.append(img, x);
      return el;
    }));
    $('#faces-count').textContent = refs.length ? `${refs.length}장 등록됨` : '아직 없음';
  },

  async add(files) {
    const btn = $('#faces-add');
    const label = btn.textContent;
    btn.textContent = '얼굴 찾는 중…';
    try {
      const f = await import('./face.js');
      const m = await f.load();
      const d = await this.get();
      const refs = [...d.refs];
      let added = 0;
      for (const file of files) {
        let bmp;
        try { bmp = await createImageBitmap(file); } catch { toast(`"${file.name}"은 사진으로 열 수 없어요`); continue; }
        const found = await f.faces(m, ctx => ctx.drawImage(bmp, 0, 0), bmp.width, bmp.height, { minSize: 24 });
        if (!found.length) { toast(`"${file.name}"에서 얼굴을 찾지 못했어요. 얼굴이 크게 나온 사진으로 넣어 주세요.`, 4000); continue; }
        // The biggest face is hers (a group photo would be ambiguous, so say so).
        const fc = found.reduce((a, b) => (b.box[2] - b.box[0] > a.box[2] - a.box[0] ? b : a));
        if (found.length > 1) toast('사진에 얼굴이 여러 개라 가장 큰 얼굴을 썼어요. 혼자 나온 사진이 더 좋아요.', 4000);
        const ref = refs.length && f.reference(refs.map(r => r.emb));
        if (ref && f.similarity2(fc.emb, ref) < 0.2) toast('앞서 넣은 사진들과 다른 사람 같아요. 맞는지 확인해 주세요.', 4500);
        const [x0, y0, x1, y1] = fc.box, side = Math.max(x1 - x0, y1 - y0) * 1.3;
        const c = document.createElement('canvas'); c.width = c.height = 96;
        c.getContext('2d').drawImage(bmp, (x0 + x1) / 2 - side / 2, (y0 + y1) / 2 - side / 2, side, side, 0, 0, 96, 96);
        refs.push({ id: uid(), emb: Array.from(fc.emb, v => +v.toFixed(5)), thumb: c.toDataURL('image/jpeg', 0.85) });
        bmp.close();
        added++;
      }
      if (added) {
        await this.save({ ...d, refs });
        toast(refs.length < 3 ? `${added}장 등록했어요. 3장 이상이면 더 정확해요.` : `${added}장 등록했어요.`);
      }
    } catch (err) {
      console.error(err);
      toast('얼굴 모델을 불러오지 못했어요: ' + err.message, 4000);
    } finally {
      btn.textContent = label;
    }
  },
};

// Colab GPU address (js/colab.js): saved as typed, with a check that the notebook answers.
const colabBox = {
  async check() {
    const text = $('#colab-url').value.trim(), state = $('#colab-state');
    if (drivejob.enabled()) {
      state.textContent = '· 확인 중…'; state.className = 'colab-state';
      const r = await drivejob.ready();
      if (!drivejob.enabled()) return this.check();
      state.textContent = r.ok ? `· 드라이브로 연결됨${r.gpu ? ` (${r.gpu})` : ''}` : '· ' + r.why;
      state.className = 'colab-state ' + (r.ok ? 'ok' : 'warn');
      return;
    }
    if (!text) { state.textContent = ''; return; }
    if (!colab.parse(text)) { state.textContent = '· 주소 형식이 달라요'; state.className = 'colab-state warn'; return; }
    state.textContent = '· 확인 중…'; state.className = 'colab-state';
    const s = await colab.status(text);
    if ($('#colab-url').value.trim() !== text) return;
    state.textContent = s ? `· 연결됨${s.gpu ? ` (${s.gpu})` : ''}` : '· 연결 안 됨 (코랩 칸이 실행 중인지 확인해 주세요)';
    state.className = 'colab-state ' + (s ? 'ok' : 'warn');
  },
  show() {
    $('#colab-url').value = colab.saved();
    $('#colab-drive').checked = drivejob.enabled();
    $('#colab-box').open = !!colab.saved() || drivejob.enabled();
    this.check();
  },
};
$('#shape').addEventListener('change', () => {
  try { localStorage.setItem('fancam-shape', $('#shape').value); } catch {}
  $('#tracker-row').hidden = $('#shape').value !== 'circle';
});
$('#tracker').addEventListener('change', () => { try { localStorage.setItem('fancam-tracker', $('#tracker').value); } catch {} });
$('#colab-url').addEventListener('change', () => { colab.save($('#colab-url').value); colabBox.check(); });
$('#colab-drive').addEventListener('change', () => { drivejob.setEnabled($('#colab-drive').checked); colabBox.check(); });

$('#faces-input').addEventListener('change', e => {
  const files = [...e.target.files];
  e.target.value = '';
  if (files.length) faces.add(files);
});

// ---------------------------------------------------------------------------
// Create (extract a member from a fancam)

const create = {
  file: null, url: null, start: 0, end: 0, persons: null, target: null, abort: null, busy: false,
  detectedRect: null, runId: 0,

  // The area of the frame we work on: the picture without black bars, unless switched off.
  rect() {
    const v = $('#src-video');
    return this.detectedRect && $('#auto-crop').checked
      ? this.detectedRect
      : { x: 0, y: 0, w: v.videoWidth, h: v.videoHeight };
  },

  enter() {
    colabBox.show();
    try {
      $('#shape').value = localStorage.getItem('fancam-shape') || 'cutout';
      $('#tracker').value = localStorage.getItem('fancam-tracker') || 'yolo';
    } catch {}
    $('#tracker-row').hidden = $('#shape').value !== 'circle';
    $('#faces').hidden = !FACE_ENABLED;
    if (FACE_ENABLED) faces.render();
    // "새 클립 만들기" always starts from an empty page, not the last video.
    if (!this.busy && !youtubeHelper.busy && capture.recorder?.state !== 'recording') this.clear();
    const warn = [];
    if (typeof VideoEncoder === 'undefined') warn.push('이 브라우저는 영상 인코딩을 지원하지 않아요. 최신 Chrome, Edge, Safari(iOS 16.4 이상)에서 열어 주세요.');
    $('#create-error').hidden = !warn.length;
    $('#create-error').textContent = warn.join(' ');
    // Load the models in the background so they're ready by the time she's picked.
    import('./processor.js').then(p => p.getLandmarker()).catch(err => console.warn(err));
    // and the GPU models (SAM 2, matting, face) in their worker.
    import('./gpu.js').then(async g => {
      if (await g.webgpuAvailable()) g.gpuWorker().call('preload', [$('#shape').value === 'circle' ? $('#tracker').value : 'cutout']).catch(() => {});
    });
  },

  leave() {
    if (this.busy) this.cancel();
    keepAwake(false);
  },

  clear() {
    this.file = this.detectedRect = this.tap = null;
    if (this.url) URL.revokeObjectURL(this.url);
    this.url = null;
    const v = $('#src-video');
    v.removeAttribute('src');
    v.load();
    $('#step-edit').hidden = true;
    $('#crop-row').hidden = true;
    $('#drop').classList.remove('compact');
    $('#drop strong').textContent = '직캠 영상 고르기';
    $('#yt-url').value = '';
    $('#yt-help').hidden = true;
    $('#yt-help').innerHTML = '';
    clearInterval(youtubeHelper.checkTimer);
    delete $('#clip-name').dataset.touched;
    this.reset();
  },

  reset() {
    this.persons = this.target = null;
    $('#pick-canvas').hidden = true;
    $('#src-video').hidden = false;
    $('#pick-hint').hidden = true;
    $('#btn-start').hidden = true;
    $('#btn-pick').hidden = false;
    $('#btn-pick').textContent = '멤버 고르기';
  },

  /** @param {string} [sourceUrl] the YouTube link it came from (Colab can fetch it itself) */
  async load(file, sourceUrl = null) {
    this.file = file;
    this.sourceUrl = sourceUrl;
    if (this.url) URL.revokeObjectURL(this.url);
    this.url = URL.createObjectURL(file);
    const v = $('#src-video');
    v.src = this.url;
    v.controls = true;
    await new Promise((res, rej) => {
      v.onloadedmetadata = res;
      v.onerror = () => rej(new Error('이 영상 형식은 브라우저에서 열 수 없어요. MP4로 바꿔서 다시 시도해 주세요.'));
    });
    await ensureDuration(v);
    this.detectedRect = null;
    $('#crop-row').hidden = true;
    try {
      const p = await import('./processor.js');
      this.detectedRect = await p.detectContentRect(v, 0, v.duration);
      await p.seek(v, 0);
    } catch (err) { console.warn('border detection failed', err); }
    if (this.detectedRect) {
      $('#crop-row').hidden = false;
      $('#auto-crop').checked = true;
      $('#crop-label').textContent = `검은 테두리 잘라내기 (${this.detectedRect.w}×${this.detectedRect.h}만 사용)`;
    }
    this.start = 0;
    this.end = v.duration;
    $('#scrub').max = String(v.duration);
    $('#step-edit').hidden = false;
    $('#drop').classList.add('compact');
    $('#drop strong').textContent = '다른 영상 고르기';
    $('#create-error').hidden = true;
    const base = file.name.replace(/\.[^.]+$/, '');
    if (!$('#clip-name').dataset.touched) $('#clip-name').value = /설윤|sullyoon|seolyoon/i.test(base) ? '설윤' : $('#clip-name').value;
    this.reset();
    this.updateTrim();
  },

  updateTrim() {
    const v = $('#src-video');
    $('#start-out').textContent = fmtTime(this.start);
    $('#end-out').textContent = fmtTime(this.end);
    $('#len-out').textContent = fmtTime(this.end - this.start);
    $('#now-out').textContent = fmtTime(v.currentTime);
  },

  async pick() {
    const btn = $('#btn-pick');
    btn.disabled = true;
    btn.textContent = 'AI 모델 불러오는 중…';
    try {
      const p = await import('./processor.js');
      await p.getLandmarker();
      const v = $('#src-video');
      v.pause();
      btn.textContent = '사람 찾는 중…';
      const r = this.rect();
      const [aw, ah] = p.analysisSize(r, Number($('#quality').value));
      const c = document.createElement('canvas'); c.width = aw; c.height = ah;
      // Everyone in the frame at time t (the video is left showing that frame).
      const look = async t => {
        await p.seek(v, t + 0.02);
        c.getContext('2d').drawImage(v, r.x, r.y, r.w, r.h, 0, 0, aw, ah);
        return p.detect(c);
      };
      // With her face registered, pick her by face.
      const ref = await faces.reference();
      let f = null, m = null;
      if (ref) {
        try { f = await import('./face.js'); m = await f.load(); } catch (err) { console.warn('face models off', err); }
      }
      const byFace = async persons => {
        try {
          const found = await f.faces(m, ctx => ctx.drawImage(v, r.x, r.y, r.w, r.h, 0, 0, r.w, r.h), r.w, r.h,
            { minSize: Math.max(r.w, r.h) * 0.012 });
          const her = f.findHer(found, ref);
          const who = her && await p.personAtFace(c, persons, her, r.w, r.h);
          globalThis.__fancamDebug?.push({ pick: found.map(fc => ({ sim: +fc.sim.toFixed(3), size: Math.round(fc.size), box: fc.box.map(Math.round) })), her: !!her, who: !!who });
          return who ? { who, her } : null;
        } catch (err) { console.warn('face pick failed', err); return null; }
      };
      let persons = await look(this.start), hit = null, moved = 0;
      if (m) {
        btn.textContent = '얼굴 찾는 중…';
        hit = await byFace(persons);
        // Her face isn't visible at the start (turned away, hidden): look up to 3 s further on and
        // start there instead.
        for (let dt = 0.5; !hit && dt <= 3 && this.start + dt < this.end - 1; dt += 0.5) {
          const ps = await look(this.start + dt);
          const h = ps.length ? await byFace(ps) : null;
          if (h) { hit = h; persons = ps; moved = dt; }
        }
        if (!hit) persons = await look(this.start);
      }
      if (moved) {
        this.start += moved;
        this.updateTrim();
      }
      this.persons = persons;
      if (!this.persons.length) {
        throw new Error('시작 장면에서 사람을 찾지 못했어요. 시작 지점을 멤버가 잘 보이는 곳으로 옮겨 주세요.');
      }
      this.target = p.pickDefault(this.persons);
      this.tap = null;
      this.tapped = false;
      this.pickApi = p;
      this.faceFound = m ? !!hit : null;
      this.faceMoved = moved;
      this.faceSeed = null;
      if (hit) {
        const { who, her } = hit;
        if (!this.persons.includes(who)) this.persons.push(who);
        this.target = who;
        this.faceSeed = her.emb;
        this.tap = [(her.box[0] + her.box[2]) / 2 / r.w, (her.box[1] + her.box[3]) / 2 / r.h];
      }
      this.drawPick();
      $('#pick-canvas').hidden = false;
      v.hidden = true;
      $('#pick-hint').hidden = false;
      $('#btn-start').hidden = false;
      btn.textContent = '다시 고르기';
    } catch (err) {
      $('#create-error').textContent = err.message;
      $('#create-error').hidden = false;
      btn.textContent = '멤버 고르기';
    } finally {
      btn.disabled = false;
    }
  },

  // The same clip, made on the Colab GPU (js/colab.js): it gets where she was picked (as parts of
  // the whole frame) and her face, and sends back the finished packed MP4.
  async extractOnColab(opts, name) {
    const v = opts.video, r = opts.rect, t = opts.target;
    const full = ([x, y]) => [(r.x + x * r.w) / v.videoWidth, (r.y + y * r.h) / v.videoHeight];
    const tap = opts.tap || (t?.bbox ? [(t.bbox[0] + t.bbox[2]) / 2, t.bbox[1] + (t.bbox[3] - t.bbox[1]) * 0.3] : [t.cx, t.cy]);
    const box = t?.bbox ? [...full([t.bbox[0], t.bbox[1]]), ...full([t.bbox[2], t.bbox[3]])] : null;
    const { blob, meta } = await (drivejob.enabled() ? drivejob : colab).extract(opts.file, {
      name, start: opts.start, end: opts.end, fps: opts.fps, maxSide: opts.maxSide, shape: opts.shape,
      tracker: opts.tracker, url: this.sourceUrl || null,
      faceRef: opts.faceRef ? Array.from(opts.faceRef) : null, pick: { tap: full(tap), box },
    }, {
      stop: opts.stop, signal: opts.signal,
      onProgress: info => opts.onProgress(info.stage ? info : {
        ...info, found: true, face: !!opts.faceRef, colab: true, threeD: opts.shape === '3d', circle: opts.shape === 'circle',
        yolo: opts.shape === '3d' || (opts.shape === 'circle' && opts.tracker === 'yolo'),
        sam: opts.shape === 'cutout' || (opts.shape === 'circle' && opts.tracker !== 'yolo'), matting: opts.shape === 'cutout',
      }),
    });
    if (meta.kind === '3d') {
      const { thumbnail } = await import('./body3d.js');
      return { kind: '3d', blob, thumbnail: await thumbnail(blob), duration: meta.duration, hasAudio: true, partial: !!meta.partial };
    }
    const thumbnail = await clipThumbnail(blob, meta.layout, meta.width, meta.height);
    return {
      blob, thumbnail, layout: meta.layout, crop: { x: 0, y: 0, w: 1, h: 1 }, width: meta.width, height: meta.height,
      fps: opts.fps, duration: meta.duration, hasAudio: true, codec: 'avc1', partial: !!meta.partial,
    };
  },

  // A start scene where she overlaps someone makes it harder to tell them apart later.
  pickHint() {
    const t = this.target, hint = $('#pick-hint');
    const overlap = t?.bbox && this.persons.some(p => {
      if (p === t || !p.bbox) return false;
      const ix = Math.max(0, Math.min(t.bbox[2], p.bbox[2]) - Math.max(t.bbox[0], p.bbox[0]));
      const iy = Math.max(0, Math.min(t.bbox[3], p.bbox[3]) - Math.max(t.bbox[1], p.bbox[1]));
      return ix * iy > (t.bbox[2] - t.bbox[0]) * (t.bbox[3] - t.bbox[1]) * 0.08;
    });
    const byFace = this.faceFound && !this.tapped;
    hint.textContent = (byFace && this.faceMoved ? `시작 장면엔 얼굴이 안 보여서, 얼굴이 보이는 ${this.faceMoved}초 뒤로 시작 지점을 옮기고 설윤을 찾았어요. `
      : byFace ? '얼굴로 설윤을 찾았어요. ' : this.faceFound === false && !this.tapped ? '이 장면에선 얼굴로 못 찾았어요. 직접 탭해 주세요 (만드는 동안에도 얼굴로 계속 확인해요). ' : '')
      + (overlap
        ? '고른 멤버가 다른 멤버와 겹쳐 있어요. 혼자 잘 보이는 장면을 시작 지점으로 고르면 더 정확해요.'
        : byFace ? '아니면 탭해서 바꿀 수 있어요.' : '따낼 멤버를 탭하세요. 분홍색으로 표시된 사람만 남아요.');
    hint.classList.toggle('warn', !!overlap || (this.faceFound === false && !this.tapped));
  },

  drawPick() {
    this.pickHint();
    const v = $('#src-video');
    const c = $('#pick-canvas');
    const rect = this.rect();
    const s = Math.min(1, 1280 / Math.max(rect.w, rect.h));
    c.width = Math.round(rect.w * s); c.height = Math.round(rect.h * s);
    const ctx = c.getContext('2d');
    ctx.drawImage(v, rect.x, rect.y, rect.w, rect.h, 0, 0, c.width, c.height);
    // Dim everyone, then tint each person: pink for the chosen one, blue for the rest.
    ctx.fillStyle = 'rgba(8,6,12,.45)';
    ctx.fillRect(0, 0, c.width, c.height);
    for (const p of this.persons) {
      const chosen = p === this.target;
      const m = document.createElement('canvas'); m.width = p.w; m.height = p.h;
      const mctx = m.getContext('2d');
      const img = mctx.createImageData(p.w, p.h);
      const [r, g, b] = chosen ? [255, 159, 182] : [159, 211, 255];
      for (let k = 0, j = 0; k < p.mask.length; k++, j += 4) {
        img.data[j] = r; img.data[j + 1] = g; img.data[j + 2] = b;
        img.data[j + 3] = p.mask[k] > 0.5 ? (chosen ? 110 : 70) : 0;
      }
      mctx.putImageData(img, 0, 0);
      ctx.drawImage(m, 0, 0, c.width, c.height);
      if (chosen) {
        // Re-draw her un-dimmed so she pops.
        mctx.globalCompositeOperation = 'source-in';
        mctx.drawImage(v, rect.x, rect.y, rect.w, rect.h, 0, 0, p.w, p.h);
        ctx.globalAlpha = 0.75;
        ctx.drawImage(m, 0, 0, c.width, c.height);
        ctx.globalAlpha = 1;
      }
      if (p.bbox) {
        const [x0, y0] = p.bbox;
        ctx.font = `600 ${Math.round(c.height / 32)}px ${getComputedStyle(document.body).fontFamily}`;
        ctx.fillStyle = chosen ? '#ff9fb6' : '#9fd3ff';
        ctx.fillText(chosen ? '✓ 선택됨' : '탭해서 선택', x0 * c.width + 6, Math.max(c.height / 28, y0 * c.height - 8));
      }
    }
  },

  async run() {
    const v = $('#src-video');
    const p = this.pickApi;
    const opts = {
      file: this.file, video: v, start: this.start, end: this.end, target: this.target, rect: this.rect(),
      tap: this.tap, others: this.persons, stop: (this.stopFlag = { requested: false }),
      useSam: SAM_ENABLED, faceRef: await faces.reference(), faceSeed: this.tapped ? null : this.faceSeed,
      fps: Number($('#fps').value), maxSide: Number($('#quality').value), shape: $('#shape').value, tracker: $('#tracker').value,
      withAudio: $('#with-audio').checked,
    };
    // ~3.7 Mbps at 960, ~6.5 at 1280, ~15 at 1920 (30fps): the cut-out's edges need the bits.
    opts.bitrate = Math.round(opts.maxSide * opts.maxSide * 4 * opts.fps / 30);
    // The circle is a full picture (stage, lights, other members behind her), not her alone on
    // black: at the cut-out's bitrate it came out blocky.
    if (opts.shape === 'circle') opts.bitrate *= 2.5;
    const name = $('#clip-name').value.trim() || '설윤';

    this.busy = true;
    const runId = ++this.runId;
    this.abort = new AbortController();
    opts.signal = this.abort.signal;
    $('#step-edit').hidden = true;
    $('#drop').hidden = true;
    $('#step-progress').hidden = false;
    keepAwake(true);
    const pc = $('#progress-canvas'), pctx = pc.getContext('2d');
    let lastDraw = 0;
    $('#progress-text').textContent = 'AI 준비 중…';
    opts.onProgress = info => {
      if (runId !== this.runId) return;
      if (info.stage) { $('#progress-text').textContent = info.stage + '…'; return; }
      const pct = info.done / info.total * 100;
      $('#progress-bar').style.width = pct.toFixed(1) + '%';
      // what is actually doing the work (the circle has no cut-out; 3D is SAM 3D Body on Colab)
      const track = info.yolo ? 'YOLO 빠른 추적' : info.edge ? 'EdgeTAM 추적' : info.sam ? 'SAM 2 추적' : '포즈 추적';
      const mode = (info.colab ? '코랩 GPU · ' : '')
        + (info.threeD ? `${track} + SAM 3D Body` : info.circle ? track
          : info.sam ? 'SAM 2 추적 + GPU 누끼' : info.matting ? 'GPU 고급 누끼' : '기본 누끼')
        + (info.face ? ` + 얼굴 확인${info.fixes ? ` (${info.fixes}번 바로잡음)` : ''}` : '');
      $('#progress-text').textContent =
        `${info.done} / ${info.total} 프레임 · ${pct.toFixed(0)}% · 남은 시간 약 ${fmtTime(info.eta)}\n${mode}${info.found ? '' : ' · 멤버를 놓쳐서 다시 찾는 중'}${info.received ? ` · 미리 받은 클립 ${(info.received / 1048576).toFixed(0)}MB` : ''}`;
      const now = performance.now();
      if (now - lastDraw > 250 && info.preview) {
        lastDraw = now;
        if (pc.width !== info.preview.width) { pc.width = info.preview.width; pc.height = info.preview.height; }
        pctx.drawImage(info.preview, 0, 0);
      }
    };
    try {
      let remote;
      if (drivejob.enabled()) {
        const r = await drivejob.ready();
        if (!r.ok) throw new Error(r.why + ' ("구글 드라이브로 주고받기"를 끄면 코랩 주소나 이 기기로 처리해요.)');
        remote = true;
      } else remote = colab.parse() && await colab.status();
      if (opts.shape === '3d' && !remote) throw new Error('3D는 코랩 GPU에서 만들어요. 위의 "코랩 GPU로 처리"에 코랩 주소를 넣고 코랩을 켜 주세요.');
      const result = remote ? await this.extractOnColab(opts, name) : await p.extract(opts);
      if (runId !== this.runId) return; // cancelled meanwhile
      const clip = { id: uid(), name, created: Date.now(), ...result };
      delete clip.partial;
      delete clip.error;
      await clips.put(clip);
      requestPersistence();
      cloud.kick();
      if (is3d(clip)) {
        toast(result.partial ? `${fmtTime(result.duration)}까지 3D로 만들었어요` : '3D 완성!');
        this.done();
        viewer3d.open(clip.id);
        return;
      }
      toast(result.error ? `중간에 오류가 나서 ${fmtTime(result.duration)}까지 저장했어요. 무대에 올렸어요` : result.partial ? `${fmtTime(result.duration)}까지 저장했어요. 무대에 올렸어요` : '완성! 무대에 올렸어요', result.error ? 5000 : undefined);
      this.done();
      await stage.addAndOpen(clip.id);
    } catch (err) {
      if (runId !== this.runId) return; // cancelled: the screen was already reset
      this.done();
      if (err.name !== 'AbortError') {
        console.error(err);
        $('#create-error').textContent = '추출에 실패했어요: ' + err.message;
        $('#create-error').hidden = false;
      }
    }
  },

  // Finish early: stop at the next frame and save what's done so far as a clip.
  stopAndSave() {
    if (!this.busy || !this.stopFlag) return;
    this.stopFlag.requested = true;
    const b = $('#btn-stop');
    b.disabled = true;
    b.textContent = '저장하는 중…';
  },

  // Stop right away: reset the screen now; the work still in flight notices the abort and quits.
  cancel() {
    if (!this.busy) return;
    this.abort?.abort();
    this.runId++;
    this.done();
    toast('취소했어요');
  },

  done() {
    this.busy = false;
    $('#btn-stop').disabled = false;
    $('#btn-stop').textContent = '여기까지 저장';
    keepAwake(false);
    $('#step-progress').hidden = true;
    $('#step-edit').hidden = false;
    $('#drop').hidden = false;
    $('#progress-bar').style.width = '0';
    this.reset();
  },
};

$('#file-input').addEventListener('change', async e => {
  const f = e.target.files[0];
  e.target.value = '';
  if (!f) return;
  try { await create.load(f); }
  catch (err) { $('#create-error').textContent = err.message; $('#create-error').hidden = false; }
});
$('#clip-name').addEventListener('input', e => { e.target.dataset.touched = '1'; });
$('#src-video').addEventListener('timeupdate', () => {
  $('#scrub').value = String($('#src-video').currentTime);
  create.updateTrim();
});
$('#scrub').addEventListener('input', e => {
  const v = $('#src-video');
  v.currentTime = Number(e.target.value);
  create.reset();
});
$('#set-start').addEventListener('click', () => {
  const t = $('#src-video').currentTime;
  create.start = Math.min(t, create.end - 0.5);
  create.reset();
  create.updateTrim();
});
$('#set-end').addEventListener('click', () => {
  const t = $('#src-video').currentTime;
  create.end = Math.max(t, create.start + 0.5);
  create.updateTrim();
});
$('#btn-pick').addEventListener('click', () => {
  if (!create.file) return;
  if (create.persons) { create.reset(); $('#src-video').hidden = false; return; }
  create.pick();
});
$('#pick-canvas').addEventListener('click', e => {
  const c = e.currentTarget, r = c.getBoundingClientRect();
  const nx = (e.clientX - r.left) / r.width, ny = (e.clientY - r.top) / r.height;
  create.target = create.pickApi.pickAt(create.persons, nx, ny);
  create.tap = [nx, ny];
  create.tapped = true;
  create.drawPick();
});
$('#btn-start').addEventListener('click', () => create.run());
$('#auto-crop').addEventListener('change', () => create.reset());
// The pick is analysed at a size that depends on quality, so re-pick after changing it.
$('#quality').addEventListener('change', () => { if (create.persons) create.reset(); });
$('#btn-cancel').addEventListener('click', () => create.cancel());
$('#btn-stop').addEventListener('click', () => create.stopAndSave());

// ---------------------------------------------------------------------------
// YouTube: the browser can't download from YouTube, so we record it while it plays.
// Desktop Chrome/Edge records the YouTube tab directly; phones use built-in screen recording.

// MediaRecorder files often have no duration until the browser has scanned to the end.
async function ensureDuration(v) {
  if (isFinite(v.duration) && v.duration > 0) return;
  await new Promise(resolve => {
    const done = () => { v.removeEventListener('durationchange', check); clearTimeout(timer); resolve(); };
    const check = () => { if (isFinite(v.duration)) done(); };
    const timer = setTimeout(done, 8000);
    v.addEventListener('durationchange', check);
    v.currentTime = 1e7;
  });
  v.currentTime = 0;
  if (!isFinite(v.duration)) throw new Error('영상 길이를 알 수 없어요. 다시 녹화해 주세요.');
}

function parseYouTube(text) {
  const m = text.trim().match(
    /(?:youtube\.com\/(?:watch\?(?:.*&)?v=|shorts\/|live\/|embed\/|v\/)|youtu\.be\/)([\w-]{11})/i);
  return m ? m[1] : null;
}

const isTouchDevice = /Android|iPhone|iPad|iPod/i.test(navigator.userAgent)
  || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
const canCaptureTab = !!navigator.mediaDevices?.getDisplayMedia && !isTouchDevice
  && typeof MediaRecorder !== 'undefined';

const capture = {
  recorder: null, stream: null, chunks: [], startedAt: 0, timer: null, videoId: null,

  showHelp(id) {
    this.videoId = id;
    const watch = `https://www.youtube.com/watch?v=${id}`;
    const help = $('#yt-help');
    help.hidden = false;
    if (canCaptureTab) {
      const record = `
        <ol>
          <li><b>유튜브 탭 열기</b> <a id="yt-open" href="${watch}" target="_blank" rel="noopener">이 링크</a>를 새 탭에서 열고, 화질을 가장 높게 맞춘 다음 일시정지해 두세요.</li>
          <li><b>녹화 시작</b> 아래 버튼을 누르고 방금 연 유튜브 탭을 고르세요. <b>"탭 오디오도 공유"</b>를 켜야 노래가 같이 녹음돼요.</li>
          <li><b>재생</b> 유튜브 탭에서 <b>전체화면(F 키)</b>으로 처음부터 재생하세요. 전체화면이어야 화면 속 영상만 깔끔하게 녹화돼요.</li>
          <li><b>녹화 끝</b> 다 보면 이 탭으로 돌아와서 "녹화 끝"을 누르세요. 앞뒤 남는 부분은 다음 화면에서 잘라 내면 돼요.</li>
        </ol>
        <div class="row" id="rec-controls">
          <button id="rec-start" class="btn ${pcHelper.isWindowsDesktop ? 'ghost' : 'primary'}" type="button">녹화 시작</button>
        </div>`;
      if (pcHelper.isWindowsDesktop) {
        // The PC helper gets the original file (up to 4K); recording stays as a fallback.
        help.innerHTML = `
          <div id="helper-box" class="helper-box"></div>
          <details class="alt">
            <summary>또는 화면 녹화로 가져오기 (화질이 화면 크기로 제한돼요)</summary>
            ${record}
          </details>`;
        youtubeHelper.show(watch);
      } else {
        help.innerHTML = record;
      }
      $('#rec-start').onclick = () => this.start();
    } else {
      help.innerHTML = `
        <ol>
          <li><b>유튜브에서 열기</b> <a href="${watch}" target="_blank" rel="noopener">이 링크</a>를 눌러 유튜브 앱에서 여세요.</li>
          <li><b>화면 녹화 켜기</b> iPhone·iPad: 제어 센터 → 화면 기록 버튼. 갤럭시 등 안드로이드: 빠른 설정 → 화면 녹화(소리는 "미디어 소리" 선택).</li>
          <li><b>전체화면으로 재생</b> 영상을 전체화면으로 끝까지 재생하고 녹화를 멈추세요.</li>
          <li><b>불러오기</b> 이 화면으로 돌아와 위의 "직캠 영상 고르기"에서 방금 녹화한 영상을 고르세요. 검은 테두리는 자동으로 잘라 내요.</li>
        </ol>
        <p class="hint">휴대폰 브라우저는 다른 앱 화면을 직접 녹화할 수 없어서, 기기의 화면 녹화 기능을 써야 해요. PC의 Chrome이나 Edge에서는 이 앱이 유튜브 탭을 바로 녹화해요.</p>`;
    }
  },

  async start() {
    const ask = audio => navigator.mediaDevices.getDisplayMedia({
      video: { frameRate: { ideal: 30 } },
      audio: audio && { suppressLocalAudioPlayback: false },
      preferCurrentTab: false,
      selfBrowserSurface: 'exclude',
      surfaceSwitching: 'exclude',
    });
    let stream;
    try {
      try {
        stream = await ask(true);
      } catch (err) {
        if (err.name === 'NotAllowedError') throw err;
        stream = await ask(false); // some systems can't capture audio at all
      }
    } catch (err) {
      if (err.name !== 'NotAllowedError') toast('녹화를 시작할 수 없어요: ' + err.message, 4000);
      return;
    }
    if (!stream.getAudioTracks().length) toast('소리 없이 녹화돼요. 노래도 담으려면 "탭 오디오도 공유"를 켜고 다시 시작하세요.', 5000);
    const type = ['video/mp4;codecs=avc1,mp4a.40.2', 'video/webm;codecs=vp9,opus', 'video/webm;codecs=vp8,opus', 'video/webm']
      .find(t => MediaRecorder.isTypeSupported(t)) || '';
    this.stream = stream;
    this.chunks = [];
    this.recorder = new MediaRecorder(stream, { mimeType: type, videoBitsPerSecond: 10_000_000, audioBitsPerSecond: 192_000 });
    this.recorder.ondataavailable = e => { if (e.data.size) this.chunks.push(e.data); };
    this.recorder.onstop = () => this.finish();
    // Chrome's "공유 중지" bar ends the track: treat it like pressing 녹화 끝.
    stream.getVideoTracks()[0].addEventListener('ended', () => this.stop());
    this.recorder.start(1000);
    this.startedAt = Date.now();
    keepAwake(true);
    const ctl = $('#rec-controls');
    ctl.innerHTML = `<span class="mono"><span class="rec-dot"></span><span id="rec-time">0:00</span> 녹화 중</span>
      <button id="rec-stop" class="btn primary" type="button">녹화 끝</button>`;
    $('#rec-stop').onclick = () => this.stop();
    this.timer = setInterval(() => { $('#rec-time').textContent = fmtTime((Date.now() - this.startedAt) / 1000); }, 500);
  },

  stop() {
    if (this.recorder?.state === 'recording') this.recorder.stop();
    this.stream?.getTracks().forEach(t => t.stop());
  },

  async finish() {
    clearInterval(this.timer);
    keepAwake(false);
    const type = this.recorder.mimeType || 'video/webm';
    const blob = new Blob(this.chunks, { type });
    this.recorder = this.stream = null;
    this.chunks = [];
    this.showHelp(this.videoId);
    if (blob.size < 1000) { toast('녹화된 내용이 없어요.'); return; }
    const ext = type.includes('mp4') ? 'mp4' : 'webm';
    const file = new File([blob], `youtube-${this.videoId}.${ext}`, { type });
    try {
      await create.load(file);
      toast('녹화 완료! 구간을 다듬고 멤버를 골라 주세요.', 3600);
    } catch (err) {
      $('#create-error').textContent = err.message;
      $('#create-error').hidden = false;
    }
  },
};

// Links to the Windows app. They open the release page until GitHub has said which installer is the
// newest; from then on they download it directly. Asked ahead of time, so a click never waits.
let installer = null;
function linkDesktopApp(a) {
  if (installer) { a.href = installer.url; a.removeAttribute('target'); }
  a.onclick = () => {
    if (installer) toast(`윈도우 앱 ${installer.version} 받기 시작 (${Math.round(installer.size / 1e6)}MB). 다 받으면 실행하세요. "Windows의 PC 보호" 창이 뜨면 추가 정보 → 실행.`, 9000);
  };
}
async function findInstaller() {
  for (let tries = 0; !installer && tries < 3; tries++) {
    try { installer = await pcHelper.latestInstaller(); } catch (err) { console.warn('Latest installer not found:', err); }
  }
  for (const a of document.querySelectorAll('#btn-app, #helper-app')) linkDesktopApp(a);
}
if (pcHelper.isWindowsDesktop) {
  $('#btn-app').hidden = false;
  findInstaller();
}

// Windows PC helper: downloads the original YouTube file (up to 4K) and hands it to the editor.
const youtubeHelper = {
  url: null, checkTimer: null, busy: false,

  async show(url) {
    this.url = url;
    clearInterval(this.checkTimer);
    this.render('checking');
    if (await pcHelper.isRunning()) { this.render('ready'); return; }
    this.render('off');
    // Notice the helper as soon as it's started, without a click.
    this.checkTimer = setInterval(async () => {
      if (!document.body.contains($('#helper-box'))) { clearInterval(this.checkTimer); return; }
      if (await pcHelper.isRunning()) { clearInterval(this.checkTimer); this.render('ready'); }
    }, 3000);
  },

  render(state, info = {}) {
    const box = $('#helper-box');
    if (!box) return;
    const head = '<p class="helper-title"><b>4K 원본으로 받기</b> <span class="pill">추천</span></p>';
    if (state === 'checking') {
      box.innerHTML = head + '<p class="hint">PC 도우미를 찾는 중…</p>';
    } else if (state === 'off') {
      box.innerHTML = head + `
        <p class="hint">직캠 스테이지 윈도우 앱이 유튜브 원본 파일을 받아 줘요. 클립을 바탕화면에 띄우는 것도 이 앱이 해요.</p>
        <ol>
          <li><b>윈도우 앱 설치</b> <a id="helper-app" href="${pcHelper.DESKTOP_APP_URL}" target="_blank" rel="noopener">설치 파일 받기</a>를 눌러
            <code>FancamStage-Setup-….exe</code>를 받고 실행하세요. "Windows의 PC 보호" 창이 뜨면 <b>추가 정보 → 실행</b>.</li>
          <li><b>앱이 켜지면</b> 여기가 자동으로 바뀌어요. 처음 받을 때 필요한 프로그램(200MB 정도)을 받느라 몇 분 걸려요.</li>
        </ol>
        <p class="hint">켰는데도 그대로라면, 주소창 왼쪽 아이콘을 눌러 <b>로컬 네트워크 접근</b>을 허용해 주세요.
          앱을 설치하기 싫으면 <button id="helper-get" class="btn small" type="button">도우미 스크립트(.bat)</button>만 써도 돼요.</p>`;
      linkDesktopApp($('#helper-app'));
      $('#helper-get').onclick = () => {
        const a = document.createElement('a');
        a.href = URL.createObjectURL(pcHelper.launcherFile());
        a.download = 'FancamStage-Helper.bat';
        document.body.append(a); a.click(); a.remove();
        setTimeout(() => URL.revokeObjectURL(a.href), 60000);
      };
    } else if (state === 'ready') {
      box.innerHTML = head + `
        <p class="hint"><span class="ok-dot"></span>PC 도우미가 켜져 있어요. 유튜브에 있는 가장 좋은 화질(최대 4K)로 받아요.</p>
        <div class="row"><button id="helper-start" class="btn primary" type="button">원본 받기</button></div>`;
      $('#helper-start').onclick = () => this.download();
    } else if (state === 'working') {
      box.innerHTML = head + `
        <div class="bar"><span style="width:${(info.progress * 100).toFixed(1)}%"></span></div>
        <p class="mono helper-progress"></p>`;
      box.querySelector('.helper-progress').textContent = info.text;
    } else if (state === 'error') {
      box.innerHTML = head + '<p class="error"></p><div class="row"><button id="helper-retry" class="btn" type="button">다시 시도</button></div>';
      box.querySelector('.error').textContent = info.text;
      $('#helper-retry').onclick = () => this.show(this.url);
    }
  },

  async download() {
    if (this.busy) return;
    this.busy = true;
    keepAwake(true);
    let id = null;
    try {
      id = await pcHelper.startDownload(this.url);
      let st;
      for (;;) {
        await new Promise(r => setTimeout(r, 1000));
        st = await pcHelper.jobState(id);
        if (st.state === 'done') break;
        if (st.state === 'error') throw new Error(st.error.replace(/^ERROR:\s*/, ''));
        if (st.state === 'missing') throw new Error('도우미가 다시 시작돼서 작업이 사라졌어요.');
        const what = st.state === 'merging' ? '영상과 소리 합치는 중…'
          : `${st.part > 1 ? '소리' : '영상'} 받는 중 ${Math.round(st.percent)}%`;
        // Video is most of the bytes: count it as 0–85%, audio 85–95%, merging the rest.
        const progress = st.state === 'merging' ? 0.97 : (st.part > 1 ? 0.85 + st.percent / 1000 : st.percent / 100 * 0.85);
        this.render('working', { progress, text: (st.title ? st.title + '\n' : '') + what });
      }
      const file = await pcHelper.fetchFile(id, st.title, st.ext, f =>
        this.render('working', { progress: 1, text: `앱으로 옮기는 중 ${Math.round(f * 100)}%` }));
      pcHelper.finish(id);
      id = null;
      await create.load(file, this.url);
      const v = $('#src-video');
      if (Math.max(v.videoWidth, v.videoHeight) >= 2000) {
        $('#quality').value = '1920';
        toast('4K 원본이라 화질을 "FHD · 4K 원본용"으로 맞췄어요. 구간을 다듬고 멤버를 골라 주세요.', 4200);
      } else {
        toast('받았어요! 구간을 다듬고 멤버를 골라 주세요.', 3600);
      }
    } catch (err) {
      if (id) pcHelper.finish(id);
      this.render('error', { text: '받지 못했어요: ' + err.message });
    } finally {
      this.busy = false;
      keepAwake(false);
    }
  },
};

$('#yt-form').addEventListener('submit', e => {
  e.preventDefault();
  const id = parseYouTube($('#yt-url').value);
  if (!id) { toast('유튜브 영상 링크가 아니에요. 공유 버튼으로 복사한 링크를 붙여 넣어 주세요.', 4000); return; }
  capture.showHelp(id);
});

// ---------------------------------------------------------------------------
// Stage: the "wallpaper" where clips dance

const BACKGROUNDS = [
  { id: 'night', name: '밤 무대', css: 'radial-gradient(80% 60% at 50% 100%, #3a2a4a 0%, #16121f 60%, #0b0910 100%)' },
  { id: 'spot', name: '스포트라이트', css: 'radial-gradient(40% 70% at 50% 35%, rgba(255,236,214,.35), transparent 70%), linear-gradient(#07060a, #1c1726)' },
  { id: 'dawn', name: '새벽', css: 'linear-gradient(160deg, #ffd6e0 0%, #c9d8ff 55%, #a6c8ff 100%)' },
  { id: 'mint', name: '민트', css: 'linear-gradient(180deg, #d9fff3, #a8e8dc)' },
  { id: 'black', name: '검정', css: '#000' },
  { id: 'white', name: '흰색', css: '#fff' },
  { id: 'green', name: '그린스크린', css: '#00ff00' },
  { id: 'blue', name: '블루스크린', css: '#0047ff' },
];

const stage = {
  state: { bg: 'night', color: '#222222', sprites: [] },
  sprites: [],          // { s: state entry, el, clip: AlphaClip, data }
  selected: null,
  loaded: false,
  playing: true,
  bgUrl: null,

  async load() {
    if (this.loaded) return;
    this.loaded = true;
    try {
      const saved = await kv.get('stage');
      if (saved) this.state = { ...this.state, ...saved };
    } catch {}
  },

  save() {
    clearTimeout(this.saveTimer);
    this.saveTimer = setTimeout(() => kv.set('stage', this.state).catch(() => {}), 300);
  },

  async enter() {
    await this.load();
    await this.applyBackground();
    await this.mount();
    this.playing = true;
    this.updatePlayButton();
    keepAwake(true);
    this.poke();
    if (!this.resizeObserver) {
      this.resizeObserver = new ResizeObserver(() => this.layoutAll());
      this.resizeObserver.observe($('#stage'));
    }
  },

  leave() {
    keepAwake(false);
    this.closeSheet();
    this.select(null);
    for (const sp of this.sprites) { sp.clip.destroy(); sp.el.remove(); }
    this.sprites = [];
    if (document.fullscreenElement) document.exitFullscreen?.().catch(() => {});
  },

  async mount() {
    for (const sp of this.sprites) { sp.clip.destroy(); sp.el.remove(); }
    this.sprites = [];
    const keep = [];
    for (const s of this.state.sprites) {
      const data = await clips.get(s.clipId).catch(() => null);
      if (!data) continue;
      keep.push(s);
      this.spawn(s, data);
    }
    this.state.sprites = keep;
    $('#stage-empty').hidden = keep.length > 0;
  },

  spawn(s, data) {
    const clip = new AlphaClip(data);
    const el = document.createElement('div');
    el.className = 'sprite';
    el.append(clip.canvas);
    $('#stage').append(el);
    clip.setFlip(!!s.flip);
    clip.video.playbackRate = s.speed || 1;
    clip.video.muted = true; // autoplay needs muted; the user turns sound on with a tap
    const sp = { s, el, clip, data };
    this.sprites.push(sp);
    this.layout(sp);
    this.bindGestures(sp);
    if (this.playing) clip.play();
    return sp;
  },

  // From the library (or right after making a clip): the stage shows just that clip.
  // From the stage's "클립 올리기": it joins the others, and they're lined up side by side.
  async addAndOpen(clipId, { alongside = false } = {}) {
    await this.load();
    const s = { clipId, x: 0.5, y: 0.55, h: 0.85, flip: false, speed: 1 };
    if (!alongside) {
      this.state.sprites = [s];
      this.save();
      if (current === 'stage') await this.mount(); else go('stage');
      return;
    }
    this.state.sprites.push(s);
    if (current === 'stage') {
      const data = await clips.get(clipId);
      const sp = this.spawn(s, data);
      $('#stage-empty').hidden = true;
      this.arrange();
      this.select(sp);
    } else {
      this.arrange();
      go('stage');
    }
  },

  // Equal slots across the stage, each clip as tall as fits its slot without overlapping.
  arrange() {
    const st = $('#stage').getBoundingClientRect();
    const list = this.state.sprites, k = list.length;
    if (!k || !st.width) { this.save(); return; }
    const aspectOf = s => this.sprites.find(sp => sp.s === s)?.clip.aspect || 0.5625;
    list.forEach((s, i) => {
      const slot = st.width / k;
      s.x = (i + 0.5) / k;
      s.h = Math.min(0.85, (slot * 0.96) / (aspectOf(s) * st.height));
      s.y = 0.95 - s.h / 2;
    });
    this.layoutAll();
    this.save();
  },

  forget(clipId) {
    this.state.sprites = this.state.sprites.filter(s => s.clipId !== clipId);
    this.save();
  },

  layout(sp) {
    const st = $('#stage').getBoundingClientRect();
    const h = sp.s.h * st.height;
    const w = h * sp.clip.aspect;
    Object.assign(sp.el.style, {
      width: w + 'px', height: h + 'px',
      left: (sp.s.x * st.width - w / 2) + 'px', top: (sp.s.y * st.height - h / 2) + 'px',
    });
    sp.clip.resize(w, h);
  },
  layoutAll() { for (const sp of this.sprites) this.layout(sp); },

  bindGestures(sp) {
    const pts = new Map();
    let startDist = 0, startH = 0, last = null;
    const stageRect = () => $('#stage').getBoundingClientRect();
    const mid = () => {
      const a = [...pts.values()];
      return { x: a.reduce((s, p) => s + p.x, 0) / a.length, y: a.reduce((s, p) => s + p.y, 0) / a.length };
    };
    const dist = () => { const [a, b] = [...pts.values()]; return Math.hypot(a.x - b.x, a.y - b.y); };

    sp.el.addEventListener('pointerdown', e => {
      e.preventDefault();
      e.stopPropagation();
      sp.el.setPointerCapture(e.pointerId);
      pts.set(e.pointerId, { x: e.clientX, y: e.clientY });
      this.select(sp);
      this.poke();
      last = mid();
      if (pts.size === 2) { startDist = dist(); startH = sp.s.h; }
    });
    sp.el.addEventListener('pointermove', e => {
      if (!pts.has(e.pointerId)) return;
      pts.set(e.pointerId, { x: e.clientX, y: e.clientY });
      const r = stageRect();
      const m = mid();
      sp.s.x += (m.x - last.x) / r.width;
      sp.s.y += (m.y - last.y) / r.height;
      last = m;
      if (pts.size === 2 && startDist > 0) sp.s.h = Math.min(3, Math.max(0.1, startH * dist() / startDist));
      this.layout(sp);
    });
    const end = e => {
      if (!pts.delete(e.pointerId)) return;
      last = pts.size ? mid() : null;
      if (pts.size === 2) { startDist = dist(); startH = sp.s.h; } else startDist = 0;
      this.save();
    };
    sp.el.addEventListener('pointerup', end);
    sp.el.addEventListener('pointercancel', end);
    sp.el.addEventListener('wheel', e => {
      e.preventDefault();
      sp.s.h = Math.min(3, Math.max(0.1, sp.s.h * Math.exp(-e.deltaY * 0.0015)));
      this.layout(sp);
      this.save();
    }, { passive: false });
  },

  select(sp) {
    for (const o of this.sprites) o.el.classList.toggle('selected', o === sp);
    this.selected = sp;
    $('#sprite-bar').hidden = !sp;
    if (sp) {
      pcHelper.desktopRunning().then(on => { $('[data-sprite=desktop]').hidden = !on; });
      $('#sprite-speed').value = String(sp.s.speed || 1);
      const snd = $('#sprite-sound');
      snd.hidden = !sp.data.hasAudio;
      snd.textContent = sp.clip.video.muted ? '소리 켜기' : '소리 끄기';
    }
  },

  // Show the controls for a moment; in fullscreen they fade away on their own.
  poke() {
    const view = views.stage;
    view.classList.remove('ui-hidden');
    $('#stage').classList.remove('immersive');
    clearTimeout(this.hideTimer);
    this.hideTimer = setTimeout(() => {
      if (!$('#sheet').hidden) return;
      view.classList.add('ui-hidden');
      $('#stage').classList.add('immersive');
    }, 3500);
  },

  async applyBackground() {
    const st = $('#stage');
    if (this.bgUrl) { URL.revokeObjectURL(this.bgUrl); this.bgUrl = null; }
    const { bg } = this.state;
    if (bg === 'image') {
      const blob = await kv.get('bgImage').catch(() => null);
      if (blob) {
        this.bgUrl = URL.createObjectURL(blob);
        st.style.background = `center / cover no-repeat url("${this.bgUrl}"), #000`;
        return;
      }
    }
    if (bg === 'color') { st.style.background = this.state.color; return; }
    st.style.background = (BACKGROUNDS.find(b => b.id === bg) || BACKGROUNDS[0]).css;
  },

  openSheet(title, content) {
    $('#sheet-title').textContent = title;
    $('#sheet-body').replaceChildren(content);
    $('#sheet').hidden = false;
    this.poke();
  },
  closeSheet() { $('#sheet').hidden = true; },

  async showAddSheet() {
    const list = (await clips.all()).filter(c => !is3d(c));
    const wrap = document.createElement('div');
    if (!list.length) {
      wrap.innerHTML = '<p class="hint">아직 클립이 없어요. 보관함에서 직캠 영상으로 먼저 만들어 주세요.</p>';
      const b = document.createElement('button');
      b.className = 'btn primary'; b.type = 'button'; b.textContent = '클립 만들러 가기';
      b.onclick = () => go('create');
      wrap.append(b);
    } else {
      wrap.className = 'pick-list';
      for (const c of list) {
        const b = document.createElement('button');
        b.type = 'button'; b.className = 'pick-item';
        const img = document.createElement('img');
        img.className = 'checker';
        if (c.thumbnail) img.src = URL.createObjectURL(c.thumbnail);
        const span = document.createElement('span');
        span.textContent = c.name;
        b.append(img, span);
        b.onclick = () => { this.closeSheet(); this.addAndOpen(c.id, { alongside: true }); };
        wrap.append(b);
      }
    }
    this.openSheet('클립 올리기', wrap);
  },

  showBgSheet() {
    const wrap = document.createElement('div');
    wrap.style.display = 'grid'; wrap.style.gap = '14px';
    const sw = document.createElement('div');
    sw.className = 'swatches';
    for (const b of BACKGROUNDS) {
      const el = document.createElement('button');
      el.type = 'button';
      el.className = 'swatch' + (this.state.bg === b.id ? ' on' : '');
      el.style.background = b.css;
      el.textContent = b.name;
      el.onclick = () => { this.state.bg = b.id; this.save(); this.applyBackground(); this.showBgSheet(); };
      sw.append(el);
    }
    const img = document.createElement('button');
    img.type = 'button';
    img.className = 'swatch' + (this.state.bg === 'image' ? ' on' : '');
    img.style.background = 'repeating-linear-gradient(45deg, #2e2a3b 0 8px, #1b1825 8px 16px)';
    img.textContent = '내 사진…';
    img.onclick = () => $('#bg-input').click();
    sw.append(img);

    const row = document.createElement('label');
    row.className = 'swatch-color';
    row.innerHTML = '<input type="color" id="bg-color"> 단색 직접 고르기';
    const input = row.querySelector('input');
    input.value = this.state.color;
    input.oninput = () => { this.state.bg = 'color'; this.state.color = input.value; this.save(); this.applyBackground(); };

    const tip = document.createElement('p');
    tip.className = 'hint';
    tip.textContent = '그린스크린/블루스크린은 화면 녹화 후 다른 편집 앱에서 크로마키로 배경을 지울 때 써요.';
    wrap.append(sw, row, tip);
    this.openSheet('배경', wrap);
  },

  updatePlayButton() { $('#btn-play').textContent = this.playing ? '일시정지' : '재생'; },

  togglePlay() {
    this.playing = !this.playing;
    for (const sp of this.sprites) this.playing ? sp.clip.play() : sp.clip.video.pause();
    this.updatePlayButton();
  },

  async fullscreen() {
    const el = document.documentElement;
    try {
      if (document.fullscreenElement || document.webkitFullscreenElement) {
        await (document.exitFullscreen || document.webkitExitFullscreen).call(document);
      } else if (el.requestFullscreen || el.webkitRequestFullscreen) {
        await (el.requestFullscreen || el.webkitRequestFullscreen).call(el, { navigationUI: 'hide' });
      } else {
        toast('iPhone은 공유 → "홈 화면에 추가"로 설치하면 전체화면으로 열려요.', 4200);
      }
    } catch {
      toast('전체화면을 열 수 없어요.');
    }
  },

  // Desktop Chrome/Edge: pop the stage into an always-on-top mini window.
  async pip() {
    if (this.pipWindow) { this.pipWindow.close(); return; }
    try {
      const st = $('#stage');
      const r = st.getBoundingClientRect();
      const pw = await documentPictureInPicture.requestWindow({
        width: Math.round(Math.min(480, r.width / 2)), height: Math.round(Math.min(720, r.height / 1.5)),
      });
      this.pipWindow = pw;
      for (const link of document.querySelectorAll('link[rel=stylesheet], style')) pw.document.head.append(link.cloneNode(true));
      pw.document.body.style.cssText = 'margin:0;height:100vh;overflow:hidden;background:#000';
      const placeholder = document.createElement('div');
      placeholder.className = 'stage-empty';
      placeholder.innerHTML = '<p>작은 창에서 재생 중이에요.</p>';
      st.before(placeholder);
      pw.document.body.append(st);
      const ro = new pw.ResizeObserver(() => this.layoutAll());
      ro.observe(st);
      pw.addEventListener('pagehide', () => {
        ro.disconnect();
        placeholder.replaceWith(st);
        this.pipWindow = null;
        this.layoutAll();
      });
      this.layoutAll();
    } catch (err) {
      toast('작은 창을 열 수 없어요: ' + err.message);
    }
  },
};

$('#stage').addEventListener('pointerdown', e => {
  if (e.target.closest('.sprite')) return;
  stage.select(null);
  if (views.stage.classList.contains('ui-hidden')) stage.poke();
  else if (!$('#sheet').hidden) stage.closeSheet();
});
views.stage.addEventListener('pointermove', e => { if (e.pointerType === 'mouse') stage.poke(); });
views.stage.addEventListener('click', e => {
  const a = e.target.closest('[data-action]');
  if (!a) return;
  stage.poke();
  ({
    add: () => stage.showAddSheet(),
    bg: () => stage.showBgSheet(),
    arrange: () => stage.arrange(),
    play: () => stage.togglePlay(),
    fullscreen: () => stage.fullscreen(),
    pip: () => stage.pip(),
    'close-sheet': () => stage.closeSheet(),
  })[a.dataset.action]?.();
});
$('#sprite-bar').addEventListener('click', e => {
  const b = e.target.closest('[data-sprite]');
  const sp = stage.selected;
  if (!b || !sp) return;
  stage.poke();
  const act = b.dataset.sprite;
  if (act === 'flip') { sp.s.flip = !sp.s.flip; sp.clip.setFlip(sp.s.flip); }
  if (act === 'sound') {
    sp.clip.video.muted = !sp.clip.video.muted;
    if (!sp.clip.video.muted) sp.clip.play();
    b.textContent = sp.clip.video.muted ? '소리 켜기' : '소리 끄기';
  }
  if (act === 'desktop') sendToDesktop(sp.data, b);
  if (act === 'front') {
    $('#stage').append(sp.el);
    stage.state.sprites = [...stage.state.sprites.filter(s => s !== sp.s), sp.s];
  }
  if (act === 'remove') {
    sp.clip.destroy(); sp.el.remove();
    stage.sprites = stage.sprites.filter(o => o !== sp);
    stage.state.sprites = stage.state.sprites.filter(s => s !== sp.s);
    stage.select(null);
    $('#stage-empty').hidden = stage.sprites.length > 0;
  }
  stage.save();
});
$('#sprite-speed').addEventListener('change', e => {
  const sp = stage.selected;
  if (!sp) return;
  sp.s.speed = Number(e.target.value);
  sp.clip.video.playbackRate = sp.s.speed;
  stage.save();
});
$('#bg-input').addEventListener('change', async e => {
  const f = e.target.files[0];
  e.target.value = '';
  if (!f) return;
  await kv.set('bgImage', f);
  stage.state.bg = 'image';
  stage.save();
  await stage.applyBackground();
  stage.showBgSheet();
});
document.addEventListener('keydown', e => {
  if (current !== 'stage' || e.target.matches('input, select, textarea')) return;
  if (e.key === ' ') { e.preventDefault(); stage.togglePlay(); }
  if (e.key === 'f') stage.fullscreen();
  if ((e.key === 'Delete' || e.key === 'Backspace') && stage.selected) $('[data-sprite=remove]').click();
});

// ---------------------------------------------------------------------------
// Boot

if ('documentPictureInPicture' in window && matchMedia('(pointer: fine)').matches) $('#btn-pip').hidden = false;
if (typeof VideoEncoder === 'undefined') {
  const w = $('#support-warning');
  w.hidden = false;
  w.textContent = '이 브라우저에선 새 클립을 만들 수 없어요(보기만 가능). 최신 Chrome, Edge, Safari(iOS 16.4 이상)를 써 주세요.';
}
if ('serviceWorker' in navigator && location.protocol !== 'file:') {
  navigator.serviceWorker.register('sw.js').catch(() => {});
}
// "Connect another device" link: #gdrive=<client id>
if (location.hash.startsWith('#gdrive=')) {
  const id = decodeURIComponent(location.hash.slice('#gdrive='.length));
  history.replaceState(null, '', '#library');
  if (drive.looksLikeClientId(id)) {
    drive.setClientId(id);
    setTimeout(() => {
      $('#sync-panel').hidden = false;
      cloud.renderPanel();
      toast('"구글로 로그인"을 누르면 이 기기도 연결돼요.', 4000);
    });
  }
}
go(location.hash.slice(1) || 'library');
pcBackup.run();
cloud.kick();
