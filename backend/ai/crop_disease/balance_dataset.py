
import random
import shutil
from pathlib import Path

from torchvision import datasets

BASE_DIR = Path(__file__).resolve().parent
GRAPES_DATASET = BASE_DIR / "dataset" / "grapes"
SUGARCANE_DATASET = BASE_DIR / "dataset" / "sugarcane"
OUTPUT_DIR = BASE_DIR / "dataset" / "balanced"
SAMPLES_PER_CLASS = 400
SEED = 42

random.seed(SEED)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def find_class_directory(root):
    root = Path(root)
    candidates = []

    for directory in [root, *root.rglob("*")]:
        if not directory.is_dir():
            continue

        class_dirs = []

        for child in directory.iterdir():
            if child.is_dir():
                image_files = [
                    file for file in child.rglob("*")
                    if file.is_file()
                    and file.suffix.lower() in {
                        ".jpg", ".jpeg", ".png", ".bmp", ".webp"
                    }
                ]

                if image_files:
                    class_dirs.append(child)

        if len(class_dirs) >= 2:
            candidates.append((directory, class_dirs))

    if not candidates:
        raise ValueError(f"No class folders found under {root}")

    candidates.sort(
        key=lambda item: (
            0 if item[0].name.lower() == "color" else 1,
            len(item[0].parts),
            -len(item[1])
        )
    )

    return candidates[0][0]


def collect_classes(crop_name, dataset_root):
    class_root = find_class_directory(dataset_root)
    dataset = datasets.ImageFolder(class_root)

    result = {}

    for class_name in dataset.classes:
        paths = [
            Path(path)
            for path, label in dataset.samples
            if dataset.classes[label] == class_name
        ]

        result[f"{crop_name}_{class_name}"] = paths

    return result


def main():
    all_classes = {}

    all_classes.update(
        collect_classes("grapes", GRAPES_DATASET)
    )

    all_classes.update(
        collect_classes("sugarcane", SUGARCANE_DATASET)
    )

    print("\nCreating balanced dataset")

    for class_name, image_paths in sorted(all_classes.items()):
        if len(image_paths) < SAMPLES_PER_CLASS:
            raise ValueError(
                f"{class_name} has only {len(image_paths)} images; "
                f"{SAMPLES_PER_CLASS} required."
            )

        selected_paths = random.sample(
            image_paths,
            SAMPLES_PER_CLASS
        )

        class_output = OUTPUT_DIR / class_name
        class_output.mkdir(parents=True, exist_ok=True)

        for existing_file in class_output.iterdir():
            if existing_file.is_file():
                existing_file.unlink()

        for index, source_path in enumerate(selected_paths, start=1):
            destination = class_output / (
                f"{index:04d}_{source_path.name}"
            )
            shutil.copy2(source_path, destination)

        print(f"{class_name}: {len(selected_paths)} images")

    print("\nBalanced dataset created successfully.")
    print(f"Classes: {len(all_classes)}")
    print(f"Images per class: {SAMPLES_PER_CLASS}")
    print(f"Total images: {len(all_classes) * SAMPLES_PER_CLASS}")
    print(f"Output directory: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
