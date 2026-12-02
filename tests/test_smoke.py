"""Offline smoke tests for dataset scripts using tiny synthetic files only."""
import csv
import json
import subprocess
import tempfile
import zipfile
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parents[1] / "scripts/dataset"


def run(*args):
    return subprocess.run(list(map(str, args)), check=True, capture_output=True, text=True)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        shapenet_zips = base / "zips"
        shapenet_zips.mkdir()
        for synset, model in [("02691156", "a_model"), ("03001627", "c_model")]:
            with zipfile.ZipFile(shapenet_zips / f"{synset}.zip", "w") as z:
                z.writestr(f"{synset}/{model}/models/model_normalized.obj", "o mesh\nv 0 0 0\n")
        mn_zip = base / "ModelNet40.zip"
        with zipfile.ZipFile(mn_zip, "w") as z:
            for path in (
                "ModelNet40/chair/train/chair_0001.off",
                "ModelNet40/chair/test/chair_0002.off",
                "ModelNet40/table/train/table_0001.off",
            ):
                z.writestr(path, "OFF\n0 0 0\n")
        sn_raw = base / "shapenet/raw"
        mn_raw = base / "modelnet/raw"
        manifests = base / "manifests"
        manifests.mkdir()
        mapping = manifests / "metadata/shapenet_synset_dict_v2.json"
        mapping.parent.mkdir()
        mapping.write_text(json.dumps({"02691156": "airplane", "03001627": "chair"}))
        run("bash", SCRIPT_DIR / "01_extract_shapenet.sh", "--zip-dir", shapenet_zips, "--raw-dir", sn_raw)
        run("bash", SCRIPT_DIR / "02_verify_shapenet.sh", "--zip-dir", shapenet_zips, "--raw-dir", sn_raw)
        run("bash", SCRIPT_DIR / "03_extract_modelnet.sh", "--zip-file", mn_zip, "--raw-dir", mn_raw)
        run("bash", SCRIPT_DIR / "04_verify_modelnet.sh", "--raw-dir", mn_raw,
            "--expected-train", 2, "--expected-test", 1, "--expected-categories", 2)
        run("python3", SCRIPT_DIR / "05_create_inventory.py", "--shapenet-raw", sn_raw,
            "--modelnet-raw", mn_raw, "--out", manifests, "--synset-dict", mapping)
        run("python3", SCRIPT_DIR / "06_label_categories.py", "--manifests", manifests, "--synset-dict", mapping)
        run("python3", SCRIPT_DIR / "07_create_category_mapping.py", "--counts", manifests / "category_counts_labeled.csv",
            "--out", manifests / "category_mapping_draft.csv")
        with (manifests / "dataset_inventory.csv").open() as f:
            records = list(csv.DictReader(f))
        assert len(records) == 5, len(records)
        with (manifests / "category_mapping_draft.csv").open() as f:
            mapped = list(csv.DictReader(f))
        assert len(mapped) == 3, mapped
        assert any(r["relationship"] == "exact_name_candidate" and r["shapenet_category"] == "chair" for r in mapped)
        assert any(r["relationship"] == "manual_review_modelnet" and r["modelnet_category"] == "table" for r in mapped)
        result = subprocess.run(["python3", str(SCRIPT_DIR / "07_create_category_mapping.py"),
                                 "--counts", str(manifests / "category_counts_labeled.csv"),
                                 "--out", str(manifests / "category_mapping_draft.csv")],
                                capture_output=True, text=True)
        assert result.returncode != 0 and "Refusing to overwrite" in result.stderr
        print("PASS: extraction, verification, inventory, labels, bidirectional mapping, overwrite guard")


if __name__ == "__main__":
    main()
