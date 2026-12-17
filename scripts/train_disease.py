"""Latih model deteksi penyakit daun (EfficientNet-B0, transfer learning) pada PlantVillage.

Pakai:  python scripts/train_disease.py --data D:\\airbloom-data\\disease --out models\\disease
Bawaan: hanya pv_train dan pv_val. Varian lapangan (V2): --extra pd_train --extra-repeat 5 --select-on pd_cal
--aug strong. pd_test tidak pernah dibaca di sini.
"""
import argparse
import csv
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from airbloom.disease_classes import load_classes  # noqa: E402
from airbloom.metrics import accuracy, confusion, macro_f1  # noqa: E402
from airbloom.vision import (IMG_SIZE, ImageListDataset, batches, build_model, eval_transform, folder_items,  # noqa: E402
                             train_transform)

def run_epoch(model, loader, device, optimizer=None, scaler=None, scheduler=None):
    train = optimizer is not None
    model.train(train)
    loss_fn = torch.nn.CrossEntropyLoss(label_smoothing=0.1 if train else 0.0)
    total, n, ys, ps = 0.0, 0, [], []
    for x, y in loader:
        x, y = x.to(device, non_blocking=True), y.to(device, non_blocking=True)
        with torch.set_grad_enabled(train), torch.autocast(device.type, enabled=device.type == "cuda"):
            out = model(x)
            loss = loss_fn(out, y)
        if train:
            optimizer.zero_grad(set_to_none=True)
            scaler.scale(loss).backward()
            scaler.step(optimizer)
            scaler.update()
            if scheduler:
                scheduler.step()
        total += loss.item() * len(y)
        n += len(y)
        ys.append(y.cpu().numpy())
        ps.append(out.argmax(1).cpu().numpy())
    return total / max(n, 1), np.concatenate(ys), np.concatenate(ps)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=Path(os.environ.get("AIRBLOOM_RAW_DIR", ROOT / "data/raw")) / "disease")
    ap.add_argument("--out", type=Path, default=ROOT / "models/disease")
    ap.add_argument("--report-dir", type=Path, default=ROOT / "reports/disease")
    ap.add_argument("--epochs-head", type=int, default=2)
    ap.add_argument("--epochs-full", type=int, default=8)
    ap.add_argument("--patience", type=int, default=3)
    ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--workers", type=int, default=8, help="jumlah thread pembaca gambar")
    ap.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    ap.add_argument("--no-pretrained", action="store_true")
    ap.add_argument("--classes-from-folders", action="store_true", help="hanya untuk tes")
    ap.add_argument("--aug", choices=["standard", "strong"], default="standard")
    ap.add_argument("--extra", help="split tambahan untuk dilatih, misalnya pd_train")
    ap.add_argument("--extra-repeat", type=int, default=1, help="berapa kali split tambahan diulang per epoch")
    ap.add_argument("--select-on", default="pv_val", help="split untuk memilih epoch terbaik")
    args = ap.parse_args(argv)

    torch.manual_seed(42)
    np.random.seed(42)
    device = torch.device(args.device)
    torch.backends.cudnn.benchmark = device.type == "cuda"
    class_ids = (sorted(p.name for p in (args.data / "pv_train").iterdir() if p.is_dir())
                 if args.classes_from_folders else [c.id for c in load_classes(ROOT / "data")])
    if args.extra == "pd_test" or args.select_on == "pd_test":
        raise SystemExit("pd_test hanya untuk angka akhir, tidak boleh dipakai melatih atau memilih model.")
    items = folder_items(args.data / "pv_train", class_ids)
    if args.extra:
        items += folder_items(args.data / args.extra, class_ids) * args.extra_repeat
    train_ds = ImageListDataset(items, train_transform(strong=args.aug == "strong"))
    val_ds = ImageListDataset(folder_items(args.data / args.select_on, class_ids), eval_transform())
    print(f"{len(class_ids)} kelas, train {len(train_ds)} foto, val {len(val_ds)} foto, device {device}", flush=True)
    epoch_no = [0]

    def train_dl():
        epoch_no[0] += 1
        return batches(train_ds, args.batch, True, args.workers, seed=42 + epoch_no[0])

    val_dl = lambda: batches(val_ds, args.batch, False, args.workers)

    model = build_model(len(class_ids), pretrained=not args.no_pretrained).to(device)
    scaler = torch.amp.GradScaler(device.type, enabled=device.type == "cuda")
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "meta.json").unlink(missing_ok=True)  # meta lama tidak boleh dipasangkan dengan bobot baru
    args.report_dir.mkdir(parents=True, exist_ok=True)
    log_rows, best, stale, epochs_run = [], -1.0, 0, 0
    phases = [("head", args.epochs_head, 1e-3), ("full", args.epochs_full, 3e-4)]
    for phase, epochs, lr in phases:
        for p in model.features.parameters():
            p.requires_grad = phase == "full"
        params = [p for p in model.parameters() if p.requires_grad]
        opt = torch.optim.AdamW(params, lr=lr, weight_decay=1e-4)
        sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=max(1, epochs * -(-len(train_ds) // args.batch)))
        stale = 0
        for _ in range(epochs):
            t0 = time.time()
            tr_loss, _, _ = run_epoch(model, train_dl(), device, opt, scaler, sched)
            va_loss, y, p = run_epoch(model, val_dl(), device)
            cm = confusion(y, p, len(class_ids))
            acc, f1 = accuracy(cm), macro_f1(cm, [i for i in range(len(class_ids)) if cm[i].sum()])
            epochs_run += 1
            row = [epochs_run, phase, round(tr_loss, 4), round(va_loss, 4), round(acc, 4), round(f1, 4),
                   round(time.time() - t0, 1)]
            log_rows.append(row)
            print("epoch {} [{}] train_loss {} val_loss {} val_acc {} val_macro_f1 {} ({}s)".format(*row), flush=True)
            if f1 > best:
                best, stale = f1, 0
                tmp = args.out / "model.pt.tmp"  # tulis dulu ke file sementara supaya model.pt tidak pernah setengah jadi
                torch.save(model.state_dict(), tmp)
                os.replace(tmp, args.out / "model.pt")
            else:
                stale += 1
                if phase == "full" and stale >= args.patience:
                    print("Berhenti lebih awal: val macro-F1 tidak membaik.", flush=True)
                    break

    with open(args.report_dir / "train_log.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["epoch", "phase", "train_loss", "val_loss", "val_acc", "val_macro_f1", "seconds"])
        w.writerows(log_rows)
    trained_on = "plantvillage-color" + (f" + {args.extra} x{args.extra_repeat}" if args.extra else "")
    meta = {"arch": "efficientnet_b0", "classes": class_ids, "img_size": IMG_SIZE, "threshold": None,
            "trained_on": trained_on, "aug": args.aug, "selected_on": args.select_on,
            "epochs_run": epochs_run, "val_macro_f1": round(best, 4),
            "pretrained": not args.no_pretrained, "created": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    text = json.dumps(meta, indent=2, ensure_ascii=False)
    (args.out / "meta.json").write_text(text, encoding="utf-8")
    (args.report_dir / "model_meta.json").write_text(text, encoding="utf-8")
    print(f"Selesai. Val macro-F1 terbaik {best:.4f}. Model: {args.out / 'model.pt'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
