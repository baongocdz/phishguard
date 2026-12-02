// Đọc mã QR trong ảnh (dùng chung cho popup và background).
import jsQR from "jsqr";

export interface QrHit {
  text: string;
  box: { left: number; top: number; width: number; height: number }; // theo điểm ảnh của ảnh gốc
}

const MIN_SIDE = 480; // ảnh nhỏ thì phóng to để mỗi ô của mã có vài điểm ảnh
const MAX_SIDE = 2400; // ảnh quá lớn thì thu nhỏ cho nhanh
const TIME_BUDGET_MS = 4000;

/**
 * Đọc MỌI mã QR trong ảnh. jsQR mỗi lần chỉ trả 1 mã, và khi ảnh có nhiều mã thì nó hay ghép nhầm ô định vị
 * của mã này với mã kia rồi không đọc được mã nào. Nên đọc theo 3 bước, mã nào đọc được thì tô trắng để không cản mã khác:
 *  1) Tìm các cụm điểm tối tách nhau bởi khoảng trắng (mã QR luôn có viền trắng), cắt ra đọc riêng từng cụm.
 *  2) Đọc cả ảnh (bắt mã in trên nền tối, mã có logo... mà bước 1 cắt hỏng).
 *  3) Còn thời gian thì đọc từng ô cỡ cố định chồng lên nhau.
 * Nền trong suốt được tô trắng trước (nếu không, phần trong suốt bị đọc thành màu đen).
 */
export function scanImage(img: CanvasImageSource, width: number, height: number, maxCodes = 20, budgetMs = TIME_BUDGET_MS): QrHit[] {
  if (!width || !height) return [];
  const big = Math.max(width, height);
  const s = big < MIN_SIDE ? Math.min(4, Math.ceil(MIN_SIDE / big)) : big > MAX_SIDE ? MAX_SIDE / big : 1;
  const W = Math.max(1, Math.round(width * s));
  const H = Math.max(1, Math.round(height * s));
  const canvas = new OffscreenCanvas(W, H);
  const ctx = canvas.getContext("2d", { willReadFrequently: true })!;
  ctx.fillStyle = "#fff";
  ctx.fillRect(0, 0, W, H);
  ctx.imageSmoothingEnabled = s < 1; // phóng to thì giữ cạnh sắc
  ctx.drawImage(img, 0, 0, W, H);

  const hits: QrHit[] = [];
  const seen = new Set<string>();
  const started = Date.now();
  const done = () => Date.now() - started > budgetMs || hits.length >= maxCodes;

  /** Đọc một vùng; tìm được mã thì tô trắng rồi đọc lại (tối đa `loops` lần). Trả về số mã mới. */
  const scanRegion = (x: number, y: number, w: number, h: number, loops: number): number => {
    x = Math.max(0, Math.round(x));
    y = Math.max(0, Math.round(y));
    w = Math.min(Math.round(w), W - x);
    h = Math.min(Math.round(h), H - y);
    if (w < 21 || h < 21) return 0;
    let added = 0;
    for (let i = 0; i < loops && !done(); i++) {
      const data = ctx.getImageData(x, y, w, h);
      const code = jsQR(data.data, w, h, { inversionAttempts: "attemptBoth" });
      if (!code) break;
      const loc = code.location;
      const pts = [loc.topLeftCorner, loc.topRightCorner, loc.bottomRightCorner, loc.bottomLeftCorner]
        .map((p) => ({ x: p.x + x, y: p.y + y }));
      erase(ctx, pts);
      if (!code.data || seen.has(code.data)) continue;
      seen.add(code.data);
      added++;
      const xs = pts.map((p) => p.x), ys = pts.map((p) => p.y);
      const left = Math.min(...xs), top = Math.min(...ys);
      hits.push({
        text: code.data,
        box: { left: left / s, top: top / s, width: (Math.max(...xs) - left) / s, height: (Math.max(...ys) - top) / s },
      });
    }
    return added;
  };

  // 1) Từng cụm, ở nhiều độ thô (lưới mịn tách mã sát nhau, lưới thô gộp các ô của một mã lại).
  //    Tô trắng mã đã đọc xong thì cụm dính nhau tách ra → tìm cụm thêm một lượt.
  for (let pass = 0; pass < 2 && !done(); pass++) {
    const pixels = ctx.getImageData(0, 0, W, H).data;
    let added = 0;
    for (const cells of [500, 250, 125, 64]) {
      for (const b of darkBlobs(pixels, W, H, cells)) {
        if (done()) break;
        const m = Math.max(b.w, b.h) * 0.15;
        added += scanRegion(b.x - m, b.y - m, b.w + 2 * m, b.h + 2 * m, 3);
      }
    }
    if (!added) break;
  }
  // 2) Cả ảnh.
  scanRegion(0, 0, W, H, maxCodes);
  // 3) Ô cỡ cố định, chồng nửa ô lên nhau.
  for (const t of [540, 360, 240, 160]) {
    if (t >= Math.max(W, H)) continue;
    const tw = Math.min(t, W), th = Math.min(t, H);
    for (let y = 0; y + th / 2 < H; y += th / 2) {
      for (let x = 0; x + tw / 2 < W; x += tw / 2) {
        if (done()) return hits;
        scanRegion(x, y, tw, th, 5);
      }
    }
  }
  return hits;
}

/** Các cụm điểm tối liền nhau trên lưới thô (mỗi ô lưới ~ max(W,H)/cells điểm ảnh); bỏ cụm quá nhỏ / quá dẹt / quá thưa. */
function darkBlobs(px: Uint8ClampedArray, W: number, H: number, cells: number): { x: number; y: number; w: number; h: number }[] {
  const cell = Math.max(1, Math.ceil(Math.max(W, H) / cells));
  const gw = Math.ceil(W / cell), gh = Math.ceil(H / cell);
  const grid = new Uint8Array(gw * gh);
  for (let y = 0; y < H; y++) {
    const row = Math.floor(y / cell) * gw;
    for (let x = 0; x < W; x++) {
      const i = (y * W + x) * 4;
      if (px[i] * 299 + px[i + 1] * 587 + px[i + 2] * 114 < 110_000) grid[row + Math.floor(x / cell)] = 1;
    }
  }
  const seen = new Uint8Array(gw * gh);
  const out: { x: number; y: number; w: number; h: number }[] = [];
  const stack: number[] = [];
  for (let start = 0; start < grid.length; start++) {
    if (!grid[start] || seen[start]) continue;
    let x0 = gw, y0 = gh, x1 = -1, y1 = -1, n = 0;
    seen[start] = 1;
    stack.push(start);
    while (stack.length) {
      const p = stack.pop()!;
      const px0 = p % gw, py0 = (p - px0) / gw;
      n++;
      if (px0 < x0) x0 = px0;
      if (px0 > x1) x1 = px0;
      if (py0 < y0) y0 = py0;
      if (py0 > y1) y1 = py0;
      for (let dy = -1; dy <= 1; dy++) {
        for (let dx = -1; dx <= 1; dx++) {
          const qx = px0 + dx, qy = py0 + dy;
          if (qx < 0 || qy < 0 || qx >= gw || qy >= gh) continue;
          const q = qy * gw + qx;
          if (grid[q] && !seen[q]) {
            seen[q] = 1;
            stack.push(q);
          }
        }
      }
    }
    const cw = x1 - x0 + 1, ch = y1 - y0 + 1;
    const w = cw * cell, h = ch * cell;
    if (w >= 21 && h >= 21 && w < 3 * h && h < 3 * w && n >= 0.2 * cw * ch && (w < W * 0.95 || h < H * 0.95)) {
      out.push({ x: x0 * cell, y: y0 * cell, w, h });
    }
  }
  return out.length > 200 ? [] : out; // ảnh chụp lấm tấm (vd ảnh phong cảnh): quá nhiều cụm, để bước 2-3 lo
}

/** Tô trắng chỗ mã vừa đọc (nới rộng thêm 20% để xóa cả viền trắng quanh mã). */
function erase(ctx: OffscreenCanvasRenderingContext2D, pts: { x: number; y: number }[]): void {
  const cx = pts.reduce((a, p) => a + p.x, 0) / 4;
  const cy = pts.reduce((a, p) => a + p.y, 0) / 4;
  ctx.fillStyle = "#fff";
  ctx.beginPath();
  pts.forEach((p, i) => {
    const x = cx + (p.x - cx) * 1.2, y = cy + (p.y - cy) * 1.2;
    if (i === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  });
  ctx.closePath();
  ctx.fill();
}

export interface LoadedImage {
  source: CanvasImageSource;
  width: number;
  height: number;
  close(): void;
}

const MAX_BYTES = 15 * 1024 * 1024;

/**
 * Tải ảnh từ link (http(s) hoặc data:). Extension có quyền trên mọi trang nên tải được cả ảnh khác
 * tên miền mà trang không cho đọc điểm ảnh. Ảnh SVG chỉ giải được ở trang có DOM (popup), không ở service worker.
 * Mặc định không gửi cookie: trang web nhờ đọc ảnh (qrhover) thì không được đọc trộm ảnh cần đăng nhập ở web khác.
 */
export async function loadImage(url: string, credentials: RequestCredentials = "omit"): Promise<LoadedImage | null> {
  try {
    const res = await fetch(url, { credentials });
    if (!res.ok) return null;
    const blob = await res.blob();
    if (!blob.size || blob.size > MAX_BYTES) return null;
    try {
      const bmp = await createImageBitmap(blob);
      return { source: bmp, width: bmp.width, height: bmp.height, close: () => bmp.close() };
    } catch {
      if (typeof Image === "undefined") return null; // service worker: không có <img> để vẽ SVG
      const objectUrl = URL.createObjectURL(blob);
      const img = new Image();
      img.src = objectUrl;
      try {
        await img.decode();
      } catch {
        URL.revokeObjectURL(objectUrl);
        return null;
      }
      return { source: img, width: img.naturalWidth || 300, height: img.naturalHeight || 300, close: () => URL.revokeObjectURL(objectUrl) };
    }
  } catch {
    return null;
  }
}
