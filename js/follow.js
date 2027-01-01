// Who is who among YOLO's boxes, for circle mode's fast tracker.
//
// Following only her box went wrong when members crossed: her box and the other member's are both a
// good match for a moment, everyone wears the same white, and the circle left with the wrong one.
// So everyone on stage is followed at once. Each box goes to one person, which means that a box
// already known to be someone else can't become her, and when she's hidden behind someone she's
// "hidden", not "that someone". Her face, when it's seen, settles it.
// Pure logic (no canvas, no GPU), so it can be run on recorded boxes in Node.

export const iou = (a, b) => {
  const ix = Math.max(0, Math.min(a[2], b[2]) - Math.max(a[0], b[0])), iy = Math.max(0, Math.min(a[3], b[3]) - Math.max(a[1], b[1]));
  const i = ix * iy;
  return i / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - i || 1);
};
const alike = (a, b) => { let s = 0; for (let k = 0; k < a.length; k++) s += Math.sqrt(a[k] * b[k]); return s; };
const width = b => b[2] - b[0], height = b => b[3] - b[1];
const midX = b => (b[0] + b[2]) / 2;

/**
 * @param fps     frames per second of the calls to step()
 * @param start   her box on the first frame (0..1), or null
 * @param tap     where she was tapped (0..1), used while there's no box yet
 * @param other   face => surely someone else's face (clear and unlike hers)
 */
export function makeFollower({ fps, start = null, tap = null, other }) {
  let people = [], her = null, shown = start ? [...start] : null, herHist = null, nextId = 1;
  let doubt = 0, lastSure = null, state = 'lost';
  const seconds = s => Math.max(1, Math.round(s * fps));

  // Which box a face belongs to: it sits in the top part, near the middle. Each face gets one box
  // and each box one face, best pairs first (a face in front of someone lies inside both boxes).
  const facesToBoxes = (faces, boxes) => {
    const pairs = [];
    faces.forEach((f, fi) => boxes.forEach((b, bi) => {
      const x = (f.at[0] + f.at[2]) / 2, y = (f.at[1] + f.at[3]) / 2, fh = f.at[3] - f.at[1];
      if (x < b[0] || x > b[2] || y < b[1] - fh * 0.3 || y > b[1] + height(b) * 0.45) return;
      // (how far below the box's top, in face heights; a raised arm lifts the top, so gently)
      pairs.push([Math.abs(x - midX(b)) / width(b) + 0.12 * Math.abs((y - b[1]) / fh - 0.7), fi, bi]);
    }));
    pairs.sort((a, b) => a[0] - b[0]);
    const of = new Map(), used = new Set();
    for (const [, fi, bi] of pairs) if (!used.has(fi) && !of.has(bi)) { of.set(bi, faces[fi]); used.add(fi); }
    return of;
  };

  const match = (boxes, hists) => {
    const pairs = [];
    for (const p of people) {
      // Out of sight, someone may have walked on or stopped: allow a little more room each frame.
      const g = p.box.map((v, k) => v + p.vel[k % 2] * Math.min(p.lost + 1, seconds(0.3)));
      const room = 0.35 + Math.min(0.9, p.lost / fps * 0.9);
      boxes.forEach((b, bi) => {
        const over = iou(g, b), far = Math.abs(midX(b) - midX(g)) / Math.max(width(b), width(g));
        const sized = Math.min(height(b), height(g)) / Math.max(height(b), height(g));
        if (over < 0.2 && (far > room || sized < 0.6)) return;
        const look = alike(p.hist, hists(bi));
        if (look < 0.6) return;
        pairs.push([over + 0.5 * look - 0.25 * far - 0.3 * Math.min(1, p.lost / fps), p, bi]);
      });
    }
    pairs.sort((a, b) => b[0] - a[0]);
    const taken = new Map(), got = new Set();
    for (const [, p, bi] of pairs) if (!got.has(p) && !taken.has(bi)) { taken.set(bi, p); got.add(p); }
    return taken;
  };

  const become = (p, sure, i) => {
    her = p; p.not = 0; doubt = 0;
    if (sure) { lastSure = { i, box: [...p.box] }; herHist = herHist ? herHist.map((v, k) => v * 0.7 + p.hist[k] * 0.3) : [...p.hist]; }
  };

  /**
   * @param i      frame number
   * @param boxes  [[x0, y0, x1, y1], ...] people on this frame, 0..1
   * @param histOf box => 64 colour shares
   * @param faces  null when not looked for, else [{ at: [x0, y0, x1, y1] in 0..1, ... }]
   * @param herFace the one of `faces` that is hers, or null
   * @returns { box, state } state: 'on' (following), 'hidden' (waiting where she was), 'lost'
   */
  const step = (i, boxes, histOf, faces, herFace) => {
    const cache = [], hists = bi => (cache[bi] ??= histOf(boxes[bi]));
    const taken = match(boxes, hists);
    const at = []; // the person in each box
    boxes.forEach((b, bi) => {
      let p = taken.get(bi);
      if (p) {
        const gap = p.lost + 1;
        for (let k = 0; k < 2; k++) p.vel[k] = p.vel[k] * 0.5 + 0.5 * (b[k] + b[k + 2] - p.box[k] - p.box[k + 2]) / 2 / gap;
        const h = hists(bi); p.hist = p.hist.map((v, k) => v * 0.9 + h[k] * 0.1);
        p.box = b; p.lost = 0; p.age++;
      } else {
        p = { id: nextId++, box: b, vel: [0, 0], hist: [...hists(bi)], lost: 0, age: 0, not: 0, born: i };
        people.push(p);
      }
      at[bi] = p;
    });
    for (const p of people) if (!at.includes(p)) { p.lost++; p.vel = [p.vel[0] * 0.85, p.vel[1] * 0.85]; }
    people = people.filter(p => p === her || p.lost <= seconds(2));

    if (!her && !lastSure && boxes.length) { // the person picked at the start
      let pick = null, best = 0.3;
      if (start) for (const p of at) { const v = iou(p.box, start); if (v > best) { best = v; pick = p; } }
      if (!start && tap) pick = at.filter(p => tap[0] > p.box[0] && tap[0] < p.box[2] && tap[1] > p.box[1] && tap[1] < p.box[3])
        .sort((a, b) => width(a.box) * height(a.box) - width(b.box) * height(b.box))[0] || null;
      if (pick) become(pick, true, i);
    }

    if (faces) {
      const of = facesToBoxes(faces, boxes);
      let hers = null;
      of.forEach((f, bi) => {
        if (f === herFace) hers = at[bi];
        else if (other(f)) at[bi].not = Math.min(4, at[bi].not + 1);
      });
      if (hers) {
        if (her && her !== hers) her.not = Math.max(her.not, 1);
        become(hers, true, i);
      } else if (her && !her.lost) {
        const bi = at.indexOf(her), f = of.get(bi);
        // Someone else's face on her. Once can be a bad frame of her own face; twice isn't.
        if (f && other(f)) { if (++doubt >= 2) { her = null; doubt = 0; } } else if (f) doubt = 0;
      }
    }

    // Hidden: she comes out near where she went in, as someone who wasn't there before. Anyone who
    // was already being followed next to her, or whose face was someone else's, isn't her.
    if ((!her || her.lost) && shown) {
      const gone = her ? her.lost : i - (lastSure?.i ?? i), room = 0.5 + Math.min(1.5, gone / fps * 1.2);
      let best = null, bestV = 0.7;
      for (const p of at) {
        if (p.not || p === her || p.born < i - gone || (herHist && alike(p.hist, herHist) < 0.7)) continue;
        const far = Math.abs(midX(p.box) - midX(shown)) / width(shown);
        if (far > room) continue;
        const v = 1.2 - far / room * 0.4 - (1 - Math.min(height(p.box), height(shown)) / Math.max(height(p.box), height(shown))) * 0.5;
        if (v > bestV) { bestV = v; best = p; }
      }
      if (best) become(best, false, i);
    }

    if (her && !her.lost) {
      const b = her.box;
      // (ease the box itself: it jumps when an arm goes up or a leg is hidden)
      shown = shown && iou(b, shown) > 0.3 ? b.map((v, k) => shown[k] + (v - shown[k]) * 0.6) : [...b];
      state = 'on';
    } else state = her ? 'hidden' : 'lost';
    return { box: shown, state, id: her?.id ?? 0 };
  };
  return { step, get people() { return people; } };
}
