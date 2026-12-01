"""Turns the gate video into a WebP sequence whose doorway is transparent.

    python site-build/make_frames.py   (run from the HelaGov folder)

Each frame's doorway (the cream opening inside the gold arch) is detected,
cleaned up and written as alpha, so the live homepage behind the canvas shows
only through the door while the gold pillars stay in front.
"""
import os, subprocess, numpy as np, cv2
from PIL import Image

import sys
# usage: make_frames.py <video> <out_dir> [fps_factor]  (fps_factor 2 for a 48 fps interpolated source)
SRC = sys.argv[1] if len(sys.argv) > 1 else "Video/Camera_gliding_through_golden_gate_67c3ae6a_1080p.mp4"
OUT = sys.argv[2] if len(sys.argv) > 2 else "sahaya-web/public/frames"
FACTOR = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
W, H = 1600, 900          # output size
AW, AH = 960, 540         # analysis size
REVEAL_START, REVEAL_FULL = round(76 * FACTOR), round(100 * FACTOR)   # door starts / finishes becoming see-through

def door_mask(rgb):
    small = cv2.resize(rgb, (AW, AH), interpolation=cv2.INTER_AREA)
    hsv = cv2.cvtColor(small, cv2.COLOR_RGB2HSV)
    cream = ((hsv[..., 1] < 55) & (hsv[..., 2] > 185)).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(cream, 8)
    c = lab[AH // 2, AW // 2]
    if c == 0:
        return None
    m = (lab == c).astype(np.uint8) * 255
    cnts, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    m = np.zeros_like(m); cv2.drawContours(m, cnts, -1, 255, -1)          # fill holes
    ys, xs = np.where(m > 0)
    y0, y1 = ys.min(), ys.max()
    if y1 < AH - 2:                                                         # door bottom visible:
        lower = m.copy(); lower[: (y0 + y1) // 2] = 0                      # square off the ragged sill
        pts = cv2.findNonZero(lower)
        if pts is not None:
            cv2.fillConvexPoly(m, cv2.convexHull(pts), 255)
    m = cv2.erode(m, np.ones((3, 3), np.uint8))                             # stay inside the gold edge
    m = cv2.resize(m, (W, H), interpolation=cv2.INTER_LINEAR)
    return cv2.GaussianBlur(m, (0, 0), 1.2)

def main():
    os.makedirs(OUT, exist_ok=True)
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", SRC, "-vf", f"scale={W}:{H}:flags=lanczos",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    i, total = 0, 0
    while True:
        buf = p.stdout.read(W * H * 3)
        if len(buf) < W * H * 3:
            break
        rgb = np.frombuffer(buf, np.uint8).reshape(H, W, 3)
        alpha = np.full((H, W), 255, np.uint8)
        if i >= REVEAL_START:
            m = door_mask(rgb)
            if m is not None:
                k = min(1.0, (i - REVEAL_START) / (REVEAL_FULL - REVEAL_START))
                k = k * k * (3 - 2 * k)                                     # smoothstep
                alpha = (255 - m.astype(np.float32) * k).astype(np.uint8)
        im = Image.fromarray(np.dstack([rgb, alpha]), "RGBA")
        path = f"{OUT}/f{i:03d}.webp"
        im.save(path, "WEBP", quality=78, method=4)
        total += os.path.getsize(path)
        i += 1
    print(f"{i} frames, {total/1e6:.1f} MB")

if __name__ == "__main__":
    main()
