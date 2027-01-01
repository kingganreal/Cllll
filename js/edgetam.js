// EdgeTAM video object tracking on the GPU via onnxruntime-web (WebGPU): Meta's small SAM 2.
// Same use as js/sam2.js (start() on the person picked, next() on every following frame), but a
// remembered frame is 512 tokens instead of 4096, so it can look back over six frames and still
// spend far less time on memory. Follows transformers' modeling_edgetam_video.py.
import { loadOrt, createSession, gpuAdapter } from './ort.js';

const DIR = new URL('../models/edgetam/', import.meta.url).href;
const SIZE = 1024, HW = 64 * 64, C = 256, MEM = 64, BLOCK = 512;
const MAX_MEM = 7, MAX_PTRS = 16;
const FILES = { encoder: 'vision_encoder.onnx', decoder: 'mask_decoder.onnx', memAttn: 'memory_attention.onnx', memEnc: 'memory_encoder.onnx' };
// What never leaves the GPU: it only goes from one model into the next.
const KEEP = {
  encoder: { feats0: 'gpu-buffer', feats1: 'gpu-buffer', feats2: 'cpu', pos0: 'gpu-buffer', pos1: 'gpu-buffer', pos2: 'cpu' },
  decoder: { high_res_masks: 'gpu-buffer', pred_masks: 'cpu', iou_scores: 'cpu', object_pointer: 'cpu', object_score_logits: 'cpu' },
};

let loadPromise = null;
export function load(onProgress) {
  loadPromise ??= (async () => {
    const ep = globalThis.__FANCAM_SAM_EP__ || 'webgpu';
    if (ep === 'webgpu' && !(await gpuAdapter())) throw new Error('WebGPU를 쓸 수 없어요.');
    const ort = await loadOrt();
    const consts = await (await fetch(DIR + 'constants.json')).json();
    const sessions = {}, names = Object.keys(FILES);
    for (const [n, k] of names.entries()) {
      const keep = ep === 'webgpu' && KEEP[k] ? { preferredOutputLocation: KEEP[k] } : {};
      sessions[k] = await createSession(DIR + FILES[k], { executionProviders: [ep], graphOptimizationLevel: 'all', ...keep });
      onProgress?.((n + 1) / names.length);
    }
    return { ort, sessions, consts, ep, edge: true };
  })().catch(err => { loadPromise = null; throw err; });
  return loadPromise;
}

const data = async t => (t.location && t.location !== 'cpu' ? await t.getData() : t.data);
const broken = a => { let s = 0; for (let i = 0; i < a.length; i++) s += a[i]; return !Number.isFinite(s); };
const drop = (...ts) => { for (const t of ts) if (t?.location === 'gpu-buffer') t.dispose(); };

// (1, 256, 64, 64) -> (4096, 1, 256)
function toTokens(src) {
  const out = new Float32Array(HW * C);
  for (let ch = 0; ch < C; ch++) { const b = ch * HW; for (let p = 0; p < HW; p++) out[p * C + ch] = src[b + p]; }
  return out;
}
function fromTokens(src) {
  const out = new Float32Array(HW * C);
  for (let p = 0; p < HW; p++) { const r = p * C; for (let ch = 0; ch < C; ch++) out[ch * HW + p] = src[r + ch]; }
  return out;
}

/** Does this GPU get it right? Her on the first picture, then the same picture again from memory:
 *  both masks have to be there, agree, and lie in her box. (Under a second, so nothing is saved.) */
export async function gpuTrusted(models, input, points, labels, box) {
  if (models.ep !== 'webgpu') return true;
  const t = new Tracker(models);
  const a = (await t.start(input, points, labels, box)).low, b = (await t.next(input)).low;
  let both = 0, any = 0, first = 0, inBox = 0;
  for (let k = 0; k < 65536; k++) {
    const p = a[k] > 0, q = b[k] > 0;
    both += p && q; any += p || q; first += p;
    if (p && box) { const x = (k % 256) * 4, y = (k >> 8) * 4; inBox += x >= box[0] - 40 && x <= box[2] + 40 && y >= box[1] - 40 && y <= box[3] + 40; }
  }
  return first >= 20 && both / any > 0.6 && (!box || inBox / first > 0.6);
}

export class Tracker {
  constructor({ ort, sessions, consts }) {
    Object.assign(this, { ort, s: sessions, k: consts, cond: null, recent: new Map(), frame: -1, pos: null });
  }

  T(type, arr, dims) { return new this.ort.Tensor(type, arr, dims); }

  // Now and then (about 1 run in 50 on an RTX 3050) the GPU answers with NaN. Kept as a memory, that
  // loses the person for good, so such a frame is worked out again.
  async sound(work) {
    for (let n = 0; ; n++) {
      const r = await work();
      if (!broken(r.out.low) && !broken(r.memory.mem) && !broken(r.memory.ptr)) return r;
      this.retries = (this.retries || 0) + 1;
      if (n === 3) throw new Error('GPU가 계산을 제대로 못 했어요. 다른 프로그램을 닫고 다시 해 보세요.');
    }
  }

  async encode(input) {
    const o = await this.s.encoder.run({ pixel_values: this.T('float32', input, [1, 3, SIZE, SIZE]) });
    if (!this.pos) { const pos = toTokens(await data(o.pos2)); if (!broken(pos)) this.pos = pos; }
    drop(o.pos0, o.pos1);
    return { f0: o.feats0, f1: o.feats1, f2: await data(o.feats2) };
  }

  // Mask and object pointer from `pix` (the features, told what to look for), then its memory.
  async finish(pix, f, points, labels) {
    const n = Math.max(1, points.length), xy = new Float32Array(n * 2), lab = new Int32Array(n).fill(-1);
    points.forEach(([x, y], i) => { xy[2 * i] = x; xy[2 * i + 1] = y; lab[i] = labels[i]; });
    const o = await this.s.decoder.run({
      feats0: f.f0, feats1: f.f1, feats2: this.T('float32', pix, [1, C, 64, 64]),
      input_points: this.T('float32', xy, [1, 1, n, 2]), input_labels: this.T('int32', lab, [1, 1, n]),
    });
    const m = await this.s.memEnc.run({
      vision_features: this.T('float32', f.f2, [1, C, 64, 64]), pred_masks_high_res: o.high_res_masks,
      is_mask_from_pts: this.T('bool', new Uint8Array([points.length ? 1 : 0]), [1]),
    });
    const out = {
      low: Float32Array.from(await data(o.pred_masks)), ptr: Float32Array.from(await data(o.object_pointer)),
      score: (await data(o.object_score_logits))[0], iou: Math.max(...await data(o.iou_scores)),
    };
    const memory = { mem: Float32Array.from(await data(m.memory_tokens)), memPos: Float32Array.from(await data(m.memory_pos_enc)), ptr: out.ptr };
    drop(o.high_res_masks, f.f0, f.f1);
    return { out, memory };
  }

  /** First frame: see Tracker.start in js/sam2.js. */
  async start(input, points, labels = points.map(() => 1), box = null) {
    if (box) { points = [[box[0], box[1]], [box[2], box[3]], ...points]; labels = [2, 3, ...labels]; }
    const { out, memory } = await this.sound(async () => {
      const f = await this.encode(input), pix = Float32Array.from(f.f2);
      for (let ch = 0; ch < C; ch++) { const b = ch * HW; for (let p = 0; p < HW; p++) pix[b + p] += this.k.no_mem[ch]; }
      return this.finish(pix, f, points, labels);
    });
    this.frame = 0;
    this.cond = memory;
    this.recent.clear();
    return out;
  }

  /** Next frame: 256x256 mask logits (of the 1024x1024 square view) and a score. */
  async next(input) {
    const frame = ++this.frame;
    // The picked frame (offset 0), then up to six before this one, oldest first.
    const mems = [[0, this.cond]];
    for (let d = MAX_MEM - 1; d > 0; d--) { const m = this.recent.get(frame - d); if (m) mems.push([d, m]); }
    const n = mems.length * BLOCK, m1 = new Float32Array(n * MEM), p1 = new Float32Array(n * MEM);
    mems.forEach(([d, m], i) => {
      const off = i * BLOCK * MEM, t = this.k.tpos[(d - 1 + MAX_MEM) % MAX_MEM];
      m1.set(m.mem, off);
      for (let k = 0; k < BLOCK * MEM; k++) p1[off + k] = m.memPos[k] + t[k % MEM];
    });
    const ptrs = [this.cond.ptr];
    for (let d = 1; d < MAX_PTRS; d++) { const m = this.recent.get(frame - d); if (m) ptrs.push(m.ptr); }
    const n2 = ptrs.length * C / MEM, m2 = new Float32Array(n2 * MEM);
    ptrs.forEach((p, i) => m2.set(p, i * C));
    const { out, memory } = await this.sound(async () => {
      const f = await this.encode(input);
      const o = await this.s.memAttn.run({
        current_vision_features: this.T('float32', toTokens(f.f2), [HW, 1, C]),
        current_vision_position_embeddings: this.T('float32', this.pos, [HW, 1, C]),
        spatial_memory: this.T('float32', m1, [n, 1, MEM]), spatial_memory_position_embeddings: this.T('float32', p1, [n, 1, MEM]),
        pointer_memory: this.T('float32', m2, [n2, 1, MEM]), pointer_memory_position_embeddings: this.T('float32', new Float32Array(n2 * MEM), [n2, 1, MEM]),
      });
      return this.finish(fromTokens(await data(o.conditioned_features)), f, [], []);
    });
    this.recent.set(frame, memory);
    for (const k of this.recent.keys()) if (k <= frame - MAX_PTRS) this.recent.delete(k);
    return out;
  }
}
