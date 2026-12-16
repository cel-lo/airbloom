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


def train_transform():
    return transforms.Compose([
        transforms.RandomResizedCrop(IMG_SIZE, scale=(0.6, 1.0)),
        transforms.RandomHorizontalFlip(),
        transforms.RandomRotation(20),
        transforms.ColorJitter(0.3, 0.3, 0.3),
        transforms.ToTensor(), transforms.Normalize(MEAN, STD)])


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
        from PIL import Image
        path, label = self.items[i]
        with Image.open(path) as im:
            return self.transform(im.convert("RGB")), label
