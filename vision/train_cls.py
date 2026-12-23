"""Trains the card reader: from one card, warped upright to 64 x 96, its count, colour, shape and fill.

  python train_cls.py --make 4000                      # render crops from 4000 synthetic scenes into data/crops.npz
  python train_cls.py --epochs 30 --out runs/cls       # train (the last 5% of crops are held out)
  python train_cls.py --eval runs/cls/last.pt --export ../static/vision/cards-1.onnx

The contract the app decodes (src/lib/vision/decode.ts):
  input  'crop'    [N,3,96,64] float RGB, the crop divided per channel by its 90th percentile (synth.normalise), so
                   the paper is about 1 whatever the light
  output 'count', 'colour', 'shape', 'fill'   [N,3] probabilities, in the order of src/lib/set.ts
"""
import argparse, os, time
from multiprocessing import Pool
import numpy as np, torch, torch.nn as nn, torch.nn.functional as F
import synth

DEV = torch.device('cuda' if torch.cuda.is_available() else 'mps' if torch.backends.mps.is_available() else 'cpu')
HEADS = ('count', 'colour', 'shape', 'fill')


def _scene_crops(i):
    rng = np.random.default_rng([7, i])
    img, q, l = synth.scene(rng, 640, 480)
    return [synth.crop(img, qq, rng) for qq in q], list(l)


def make(n):
    xs, ys = [], []
    with Pool(max(1, (os.cpu_count() or 2) - 1)) as p:
        for k, (c, l) in enumerate(p.imap_unordered(_scene_crops, range(n), chunksize=8)):
            xs += c; ys += l
            if k % 500 == 0: print(k, len(xs), flush=True)
    os.makedirs('data', exist_ok=True)
    np.savez_compressed('data/crops.npz', x=np.stack(xs), y=np.array(ys))
    print('crops', len(xs))


def block(i, o, stride=1):
    return nn.Sequential(nn.Conv2d(i, o, 3, stride, 1, bias=False), nn.BatchNorm2d(o), nn.ReLU(inplace=True),
                         nn.Conv2d(o, o, 3, 1, 1, bias=False), nn.BatchNorm2d(o), nn.ReLU(inplace=True))


class Reader(nn.Module):
    def __init__(s):
        super().__init__()
        s.body = nn.Sequential(block(3, 24), nn.MaxPool2d(2), block(24, 48), nn.MaxPool2d(2), block(48, 96), nn.MaxPool2d(2), block(96, 128), nn.AdaptiveAvgPool2d(1), nn.Flatten(), nn.Dropout(.2))
        s.heads = nn.ModuleList([nn.Linear(128, 3) for _ in HEADS])

    def forward(s, x):
        f = s.body(x)
        return [h(f) for h in s.heads]


class Export(nn.Module):
    def __init__(s, m): super().__init__(); s.m = m
    def forward(s, crop): return tuple(F.softmax(o, 1) for o in s.m(crop))


def prep(x_u8):
    """uint8 crops (n,96,64,3) -> normalised float tensor (n,3,96,64)."""
    return torch.from_numpy(np.stack([synth.normalise(c) for c in x_u8])).permute(0, 3, 1, 2).contiguous()


def augment(x, rng):
    """Small extra changes per batch: brightness, contrast and half turns."""
    x = x * torch.from_numpy(rng.uniform(.85, 1.1, (len(x), 1, 1, 1)).astype(np.float32))
    flip = torch.from_numpy(rng.random(len(x)) < .5)
    x[flip] = torch.flip(x[flip], (2, 3))
    return x


def accuracy(model, x, y):
    model.eval(); ok = np.zeros(5); n = 0
    with torch.no_grad():
        for i in range(0, len(x), 512):
            out = model(x[i:i + 512].to(DEV)); t = y[i:i + 512].to(DEV)
            right = torch.stack([o.argmax(1) == t[:, k] for k, o in enumerate(out)], 1)
            ok[:4] += right.sum(0).cpu().numpy(); ok[4] += right.all(1).sum().item(); n += len(t)
    return dict(zip(HEADS + ('card',), (ok / n).round(4)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--make', type=int, default=0); ap.add_argument('--epochs', type=int, default=30); ap.add_argument('--bs', type=int, default=256)
    ap.add_argument('--lr', type=float, default=3e-3); ap.add_argument('--out', default='runs/cls')
    ap.add_argument('--eval', default=''); ap.add_argument('--export', default='')
    a = ap.parse_args()
    if a.make: return make(a.make)
    d = np.load('data/crops.npz'); x, y = prep(d['x']), torch.from_numpy(d['y'])
    cut = int(len(x) * .95); xt, yt, xv, yv = x[:cut], y[:cut], x[cut:], y[cut:]
    model = Reader().to(DEV)
    if a.eval:
        model.load_state_dict(torch.load(a.eval, map_location=DEV)['model'])
        print('held out', accuracy(model, xv, yv))
        if a.export:
            m = Export(model).cpu().eval()
            torch.onnx.export(m, torch.zeros(1, 3, synth.CROP_H, synth.CROP_W), a.export, input_names=['crop'], output_names=list(HEADS),
                              dynamic_axes={'crop': {0: 'n'}, **{h: {0: 'n'} for h in HEADS}}, opset_version=17, dynamo=False)
            print('exported', a.export, os.path.getsize(a.export) / 1e6, 'MB')
        return
    os.makedirs(a.out, exist_ok=True)
    opt = torch.optim.AdamW(model.parameters(), a.lr, weight_decay=1e-4)
    steps = a.epochs * (len(xt) // a.bs)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, a.lr, total_steps=steps)
    rng = np.random.default_rng(1); t0 = time.time()
    for ep in range(a.epochs):
        model.train(); perm = torch.randperm(len(xt))
        for i in range(len(xt) // a.bs):
            idx = perm[i * a.bs:(i + 1) * a.bs]
            xb = augment(xt[idx].clone(), rng).to(DEV); yb = yt[idx].to(DEV)
            loss = sum(F.cross_entropy(o, yb[:, k], label_smoothing=.05) for k, o in enumerate(model(xb)))
            opt.zero_grad(set_to_none=True); loss.backward(); opt.step(); sched.step()
        print(f'epoch {ep + 1} loss {loss.item():.3f} held out {accuracy(model, xv, yv)} {time.time() - t0:.0f}s', flush=True)
        torch.save(dict(model=model.state_dict()), f'{a.out}/last.pt')


if __name__ == '__main__':
    main()
