"""Arsitektur model dan transformasi gambar, dipakai sama persis oleh training, evaluasi, dan aplikasi."""
import torch
from torchvision import models, transforms

MEAN, STD = (0.485, 0.456, 0.406), (0.229, 0.224, 0.225)
IMG_SIZE = 224


def build_model(n_classes: int, pretrained: bool) -> torch.nn.Module:
    weights = models.EfficientNet_B0_Weights.IMAGENET1K_V1 if pretrained else None
    model = models.efficientnet_b0(weights=weights)
    model.classifier[1] = torch.nn.Linear(model.classifier[1].in_features, n_classes)
    return model


def eval_transform():
    return transforms.Compose([transforms.Resize(256), transforms.CenterCrop(IMG_SIZE),
                               transforms.ToTensor(), transforms.Normalize(MEAN, STD)])


def train_transform(strong: bool = False):
    if not strong:
        return transforms.Compose([
            transforms.RandomResizedCrop(IMG_SIZE, scale=(0.6, 1.0)),
            transforms.RandomHorizontalFlip(),
            transforms.RandomRotation(20),
            transforms.ColorJitter(0.3, 0.3, 0.3),
            transforms.ToTensor(), transforms.Normalize(MEAN, STD)])
    # Kuat: meniru foto lapangan (daun terpotong, miring, buram, cahaya beragam, sebagian tertutup).
    return transforms.Compose([
        transforms.RandomResizedCrop(IMG_SIZE, scale=(0.25, 1.0)),
        transforms.RandomHorizontalFlip(),
        transforms.RandomVerticalFlip(),
        transforms.RandomRotation(30),
        transforms.RandomPerspective(0.3, p=0.5),
        transforms.ColorJitter(0.4, 0.4, 0.4, 0.05),
        transforms.RandomApply([transforms.GaussianBlur(5, (0.1, 2.0))], p=0.3),
        transforms.ToTensor(), transforms.Normalize(MEAN, STD),
        transforms.RandomErasing(p=0.25)])


IMAGE_EXT = {".jpg", ".jpeg", ".png"}


def folder_items(split_dir, class_ids: list[str]) -> list[tuple]:
    """(path, index kelas) untuk split_dir/<class_id>/*; kelas tanpa folder dilewati."""
    return [(p, i) for i, c in enumerate(class_ids) if (split_dir / c).is_dir()
            for p in sorted((split_dir / c).iterdir()) if p.suffix.lower() in IMAGE_EXT]


def flat_items(folder) -> list[tuple]:
    return [(p, -1) for p in sorted(folder.iterdir()) if p.suffix.lower() in IMAGE_EXT] if folder.is_dir() else []


class ImageListDataset(torch.utils.data.Dataset):
    def __init__(self, items, transform):
        self.items, self.transform = items, transform

    def __len__(self):
        return len(self.items)

    def __getitem__(self, i):
        from PIL import Image, ImageOps
        path, label = self.items[i]
        with Image.open(path) as im:
            return self.transform(ImageOps.exif_transpose(im).convert("RGB")), label


def batches(ds, batch_size: int, shuffle: bool, threads: int, seed: int = 42):
    """Batch (x, y) dengan thread, bukan proses: di Windows tiap proses worker memuat ulang torch (~1,5 GB RAM).
    Batch berikutnya sudah disiapkan selagi batch sekarang dipakai GPU."""
    import random
    from collections import deque
    from concurrent.futures import ThreadPoolExecutor
    idx = list(range(len(ds)))
    if shuffle:
        random.Random(seed).shuffle(idx)
    chunks = [idx[s:s + batch_size] for s in range(0, len(idx), batch_size)]
    with ThreadPoolExecutor(max(1, threads)) as ex:
        pending = deque()
        for k, chunk in enumerate(chunks):
            pending.append([ex.submit(ds.__getitem__, i) for i in chunk])
            if len(pending) < 2 and k + 1 < len(chunks):
                continue
            items = [f.result() for f in pending.popleft()]
            yield torch.stack([x for x, _ in items]), torch.tensor([y for _, y in items])
        while pending:
            items = [f.result() for f in pending.popleft()]
            yield torch.stack([x for x, _ in items]), torch.tensor([y for _, y in items])
