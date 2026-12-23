"""Trains the card detector (CenterNet style) on synthetic scenes from synth.py.

  python train_det.py --make-test                     # render the held-out synthetic test set once
  python train_det.py --steps 12000 --out runs/det    # train, checkpointing to runs/det
  python train_det.py --eval runs/det/last.pt         # recall / precision on the held-out set
  python train_det.py --eval runs/det/last.pt --export ../static/vision/detect-1.onnx

The contract the app decodes (src/lib/vision/decode.ts):
  input  'image'   [1,3,H,W] float RGB 0..1, H and W multiples of 32 (the app sends the longest side as 640)
  output 'heat'    [1,1,H/4,W/4] probability a card centre is in the cell
  output 'corners' [1,8,H/4,W/4] the card corners TL,TR,BR,BL (portrait: TL->TR is a short edge) as x,y in input
                   pixels, relative to the cell centre ((j + .5) * 4, (i + .5) * 4). A card turned half way round
                   gives the same quad in the order 2301, so the loss takes the better of the two orders.
"""
import argparse, os, time
import cv2, numpy as np, torch, torch.nn as nn, torch.nn.functional as F, torchvision
import synth

S = 4  # output stride
SCALE = 32.  # corner outputs are raw * SCALE pixels
DEV = torch.device('cuda' if torch.cuda.is_available() else 'mps' if torch.backends.mps.is_available() else 'cpu')


def dsconv(i, o):
    return nn.Sequential(nn.Conv2d(i, i, 3, padding=1, groups=i, bias=False), nn.BatchNorm2d(i), nn.ReLU(inplace=True),
                         nn.Conv2d(i, o, 1, bias=False), nn.BatchNorm2d(o), nn.ReLU(inplace=True))


class Det(nn.Module):
    TAPS = {1: 16, 3: 24, 8: 48, 12: 576}  # MobileNetV3-small feature index -> channels; strides 4, 8, 16, 32

    def __init__(s, C=64, pretrained=True):
        super().__init__()
        m = torchvision.models.mobilenet_v3_small(weights='IMAGENET1K_V1' if pretrained else None)
        s.f = m.features[:13]
        s.lat = nn.ModuleList([nn.Sequential(nn.Conv2d(c, C, 1, bias=False), nn.BatchNorm2d(C)) for c in s.TAPS.values()])
        s.smooth = nn.ModuleList([dsconv(C, C) for _ in range(3)])
        s.hh = nn.Sequential(dsconv(C, C), nn.Conv2d(C, 1, 1))
        s.hc = nn.Sequential(dsconv(C, C), dsconv(C, C), nn.Conv2d(C, 8, 1))
        s.hh[-1].bias.data.fill_(-2.2)
        s.register_buffer('mean', torch.tensor([.485, .456, .406]).view(1, 3, 1, 1)); s.register_buffer('std', torch.tensor([.229, .224, .225]).view(1, 3, 1, 1))

    def forward(s, x):
        x = (x - s.mean) / s.std
        feats = []
        for i, l in enumerate(s.f):
            x = l(x)
            if i in s.TAPS: feats.append(x)
        p = s.lat[3](feats[3])
        for k in (2, 1, 0):
            p = F.interpolate(p, size=feats[k].shape[2:], mode='nearest') + s.lat[k](feats[k])
            p = s.smooth[k](p)
        return s.hh(p), s.hc(p) * SCALE


class Export(nn.Module):
    def __init__(s, m): super().__init__(); s.m = m
    def forward(s, image):
        h, c = s.m(image)
        return torch.sigmoid(h), c


def targets(H, W, quads):
    h, w = H // S, W // S
    heat = np.zeros((h, w), np.float32)
    cor = np.zeros((8, h, w), np.float32); cw = np.zeros((h, w), np.float32)
    yy, xx = np.mgrid[:h, :w]
    for q in quads:
        c = q.mean(0); size = np.sqrt(abs(cv2.contourArea(q)))
        ci, cj = int(np.clip(c[1] // S, 0, h - 1)), int(np.clip(c[0] // S, 0, w - 1))
        sig = max(.8, size / S * .11)
        heat = np.maximum(heat, np.exp(-((xx - cj) ** 2 + (yy - ci) ** 2) / (2 * sig ** 2)))
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                i, j = ci + di, cj + dj
                if 0 <= i < h and 0 <= j < w:
                    cor[:, i, j] = (q - [(j + .5) * S, (i + .5) * S]).reshape(8); cw[i, j] = 1. if di == dj == 0 else .5
        heat[ci, cj] = 1.
    return heat[None], cor, cw[None]


class Data(torch.utils.data.Dataset):
    def __init__(s, n, seed, size=512): s.n, s.seed, s.size = n, seed, size
    def __len__(s): return s.n

    def __getitem__(s, i):
        rng = np.random.default_rng([s.seed, i])
        img, q, _ = synth.scene(rng, s.size, s.size)
        heat, cor, cw = targets(s.size, s.size, q)
        return torch.from_numpy(img).permute(2, 0, 1), torch.from_numpy(heat), torch.from_numpy(cor), torch.from_numpy(cw)


def focal(logit, gt):
    p = torch.sigmoid(logit.float()).clamp(1e-4, 1 - 1e-4)
    pos = (gt >= .999).float()
    pl = -((1 - p) ** 2) * torch.log(p) * pos
    nl = -((1 - gt) ** 4) * p ** 2 * torch.log(1 - p) * (1 - pos)
    return (pl.sum() + nl.sum()) / pos.sum().clamp(min=1)


def corner_loss(pred, tgt, cw):
    n, _, h, w = pred.shape
    a = pred.float().view(n, 4, 2, h, w); t = tgt.view(n, 4, 2, h, w)
    l1 = (a - t).abs().sum((1, 2)) / 16.
    l2 = (a - t[:, [2, 3, 0, 1]]).abs().sum((1, 2)) / 16.
    l = torch.minimum(l1, l2)[:, None]
    return (l * cw).sum() / cw.sum().clamp(min=1)


@torch.no_grad()
def predict(model, img_u8, thr=.3):
    model.eval()
    x = torch.from_numpy(img_u8).permute(2, 0, 1)[None].float().to(DEV) / 255
    heat, cor = model(x)
    heat = torch.sigmoid(heat.float())
    keep = (heat == F.max_pool2d(heat, 3, 1, 1)) & (heat > thr)
    i, j = torch.nonzero(keep[0, 0], as_tuple=True)
    sc = heat[0, 0, i, j].cpu().numpy()
    c = cor[0, :, i, j].float().T.reshape(-1, 4, 2).cpu().numpy()
    ctr = np.stack([(j.cpu().numpy() + .5) * S, (i.cpu().numpy() + .5) * S], 1)[:, None]
    return sc, c + ctr


def iou(a, b):
    a, b = cv2.convexHull(a.astype(np.float32)), cv2.convexHull(b.astype(np.float32))
    inter = cv2.intersectConvexConvex(a, b)[0]
    u = cv2.contourArea(a) + cv2.contourArea(b) - inter
    return inter / u if u > 0 else 0.


def score(model, items, thr=.3):
    tp = fp = fn = 0; ious = []
    for img, gt in items:
        sc, pq = predict(model, img, thr)
        pq = pq[np.argsort(-sc)]; used = set()
        for p in pq:
            vs = [(iou(p, g), j) for j, g in enumerate(gt) if j not in used]
            best, bj = max(vs, default=(0, -1))
            if best >= .5: tp += 1; used.add(bj); ious.append(best)
            else: fp += 1
        fn += len(gt) - len(used)
    return dict(recall=tp / max(1, tp + fn), precision=tp / max(1, tp + fp), tp=tp, fp=fp, fn=fn, miou=float(np.mean(ious)) if ious else 0.)


def make_test(n=200):
    rng = np.random.default_rng(10 ** 9)
    imgs, quads, lens = [], [], []
    for _ in range(n):
        img, q, _ = synth.scene(rng, 640, 480)
        imgs.append(img); quads.append(q); lens.append(len(q))
    os.makedirs('data', exist_ok=True)
    np.savez_compressed('data/det_test.npz', imgs=np.stack(imgs), quads=np.concatenate(quads), lens=np.array(lens))
    print('test set', n, 'images', sum(lens), 'cards')


def test_items(n=None):
    d = np.load('data/det_test.npz'); off = np.concatenate([[0], np.cumsum(d['lens'])])
    items = [(d['imgs'][i], d['quads'][off[i]:off[i + 1]]) for i in range(len(d['imgs']))]
    return items[:n] if n else items


def export(model, path):
    m = Export(model).cpu().eval()
    torch.onnx.export(m, torch.zeros(1, 3, 480, 640), path, input_names=['image'], output_names=['heat', 'corners'],
                      dynamic_axes={'image': {2: 'h', 3: 'w'}, 'heat': {2: 'h4', 3: 'w4'}, 'corners': {2: 'h4', 3: 'w4'}}, opset_version=17, dynamo=False)
    model.to(DEV)
    print('exported', path, os.path.getsize(path) / 1e6, 'MB')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--steps', type=int, default=12000); ap.add_argument('--bs', type=int, default=32); ap.add_argument('--lr', type=float, default=2e-3)
    ap.add_argument('--out', default='runs/det'); ap.add_argument('--workers', type=int, default=max(1, (os.cpu_count() or 2) - 2))
    ap.add_argument('--make-test', action='store_true'); ap.add_argument('--eval', default=''); ap.add_argument('--export', default='')
    ap.add_argument('--resume', default='')
    a = ap.parse_args()
    if a.make_test: return make_test()
    model = Det().to(DEV)
    if a.eval:
        model.load_state_dict(torch.load(a.eval, map_location=DEV)['model'])
        if a.export: export(model, a.export)
        if os.path.exists('data/det_test.npz'):
            for t in (.2, .3, .4, .5): print('threshold', t, score(model, test_items(), t))
        return
    os.makedirs(a.out, exist_ok=True)
    ds = Data(a.steps * a.bs, seed=int(time.time()) % 10 ** 6)
    dl = torch.utils.data.DataLoader(ds, a.bs, num_workers=a.workers, persistent_workers=True, prefetch_factor=4, pin_memory=DEV.type == 'cuda')
    bb = list(model.f.parameters()); ids = {id(p) for p in bb}
    opt = torch.optim.AdamW([{'params': bb, 'lr': a.lr * .5}, {'params': [p for p in model.parameters() if id(p) not in ids], 'lr': a.lr}], weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, [a.lr * .5, a.lr], total_steps=a.steps, pct_start=.05)
    step = 0
    if a.resume:
        ck = torch.load(a.resume, map_location=DEV); model.load_state_dict(ck['model']); opt.load_state_dict(ck['opt']); sched.load_state_dict(ck['sched']); step = ck['step']
    t0 = time.time(); acc = np.zeros(2)
    for img, heat, cor, cw in dl:
        if step >= a.steps: break
        model.train()
        x = img.to(DEV, non_blocking=True).float().div(255)
        heat, cor, cw = [t.to(DEV, non_blocking=True) for t in (heat, cor, cw)]
        with torch.autocast(DEV.type, dtype=torch.bfloat16, enabled=DEV.type == 'cuda'):
            lh, lc = model(x)
        l1, l2 = focal(lh, heat), corner_loss(lc, cor, cw)
        loss = l1 + l2
        opt.zero_grad(set_to_none=True); loss.backward(); torch.nn.utils.clip_grad_norm_(model.parameters(), 10.); opt.step(); sched.step(); step += 1
        acc += [l1.item(), l2.item()]
        if step % 200 == 0:
            print(f'step {step} focal {acc[0]/200:.3f} corners {acc[1]/200:.3f} {time.time()-t0:.0f}s', flush=True); acc[:] = 0
        if step % 2000 == 0 or step == a.steps:
            torch.save(dict(model=model.state_dict(), opt=opt.state_dict(), sched=sched.state_dict(), step=step), f'{a.out}/last.pt')
            if os.path.exists('data/det_test.npz'): print('held out:', score(model, test_items(60)), flush=True)
    torch.save(dict(model=model.state_dict(), opt=opt.state_dict(), sched=sched.state_dict(), step=step), f'{a.out}/last.pt')


if __name__ == '__main__':
    main()
