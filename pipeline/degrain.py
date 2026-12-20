import sys, os
import numpy as np
from PIL import Image, ImageFilter
def degrain(src, dst, R=40):
    im = Image.open(src).convert("RGB")
    a = np.asarray(im).astype(np.float32)
    L = im.convert("L")
    dev = np.abs(np.asarray(L, np.float32) - np.asarray(L.filter(ImageFilter.GaussianBlur(10)), np.float32))
    text = Image.fromarray(((dev > 14) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(15)).filter(ImageFilter.MaxFilter(15))
    # protect the top accent bar (14px) so its color never bleeds into the card
    tarr = np.asarray(text).copy(); tarr[:24, :] = 255
    text = Image.fromarray(tarr)
    t = np.asarray(text, np.float32) / 255.0
    bgmask = 1.0 - t
    # normalized convolution: blur background only (quarter size for speed)
    small = (im.width // 4, im.height // 4)
    def box(x, r, axis):
        p = np.pad(x, [(r + 1, r) if i == axis else (0, 0) for i in range(x.ndim)], mode="edge")
        c = np.cumsum(p, axis=axis, dtype=np.float64)
        n = x.shape[axis]
        hi = np.take(c, range(2 * r + 1, 2 * r + 1 + n), axis=axis)
        lo = np.take(c, range(0, n), axis=axis)
        return ((hi - lo) / (2 * r + 1)).astype(np.float32)
    def blur(arr):
        out = []
        for c in range(arr.shape[2]):
            ch = np.asarray(Image.fromarray(arr[..., c], "F").resize(small, Image.BILINEAR), np.float32)
            r = max(1, int(R / 4 / 1.7))
            for _ in range(3):
                ch = box(box(ch, r, 0), r, 1)
            out.append(np.asarray(Image.fromarray(ch, "F").resize(im.size, Image.BICUBIC), np.float32))
        return np.stack(out, -1)
    num = blur((a * bgmask[..., None]).astype(np.float32))
    den = blur(np.repeat(bgmask[..., None], 3, -1).astype(np.float32))
    bg = num / np.maximum(den, 1e-3)
    # soft blend: text halo keeps original pixels
    soft = np.asarray(text.filter(ImageFilter.GaussianBlur(3)), np.float32)[..., None] / 255.0
    out = a * soft + bg * (1 - soft)
    Image.fromarray(np.clip(out + 0.5, 0, 255).astype(np.uint8)).save(dst, "JPEG", quality=95, subsampling=0)
if __name__ == "__main__":
    degrain(sys.argv[1], sys.argv[2])
