"""Offline catalog builder: furniture images -> precomputed serving artifacts.

Pipeline:
  1. Load rows from the HF furniture dataset parquet (images + labels).
  2. Curate a balanced, visually diverse subset (stratified by type x material).
  3. Save resized JPEGs.
  4. Embed each image with CLIP (vision-language) and DINOv2 (self-supervised).
  5. PCA -> 64-D (learner space), UMAP -> 2-D (viz), k-means (exploration/facets).
  6. Encode an aesthetic text vocabulary with CLIP for zero-shot profile labels.
  7. Write the artifact bundle consumed by app/store.py.

This is the ONLY place torch is needed; the serving container is pure numpy.
Dataset is pluggable: swap `load_rows` to point at Scour's real catalog.

Usage:
  python -m backend.scripts.build_catalog --limit 4000
"""
from __future__ import annotations

import argparse
import io
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from PIL import Image
from tqdm import tqdm

REPO = "filnow/furniture-synthetic-dataset-30k"
MAIN_TYPES = {"chair", "sofa", "table", "bed"}

# Aesthetic vocabulary for zero-shot CLIP labeling of a taste profile.
VOCAB = [
    "minimalist", "maximalist", "mid-century modern", "industrial", "scandinavian",
    "rustic", "traditional", "contemporary", "art deco", "bohemian", "farmhouse",
    "coastal", "japandi", "brutalist", "glam", "vintage", "futuristic", "organic modern",
    "warm", "cool-toned", "monochrome", "colorful", "earthy", "sleek", "ornate",
    "understated", "sculptural", "geometric", "curved", "angular", "plush", "airy",
    "heavy", "light", "natural wood", "metallic", "leather", "upholstered", "glossy",
    "matte", "elegant", "playful", "cozy", "refined", "raw", "luxurious", "casual",
]


def device_of():
    import torch
    if torch.backends.mps.is_available():
        return "mps"
    if torch.cuda.is_available():
        return "cuda"
    return "cpu"


def find_shards(explicit: list[str] | None) -> list[str]:
    if explicit:
        return explicit
    from huggingface_hub import hf_hub_download
    paths = []
    for fn in ["data/train-00000-of-00004.parquet", "data/test-00000-of-00001.parquet"]:
        try:
            paths.append(hf_hub_download(repo_id=REPO, filename=fn, repo_type="dataset"))
        except Exception as e:  # noqa
            print(f"  (skip {fn}: {e})")
    if not paths:
        raise SystemExit("No parquet shards available.")
    return paths


def load_rows(shards: list[str], limit: int, rng: np.random.Generator) -> pd.DataFrame:
    frames = [pq.read_table(s).to_pandas() for s in shards]
    df = pd.concat(frames, ignore_index=True)
    df = df[df["type"].isin(MAIN_TYPES)].copy()
    df["material_coarse"] = df["material"].fillna("other").str.lower().str.split().str[0]

    # Stratified sampling: balance types, keep material diversity within each.
    per_type = max(1, limit // len(MAIN_TYPES))
    picked = []
    for t, g in df.groupby("type"):
        g = g.sample(frac=1.0, random_state=int(rng.integers(1 << 30)))
        # round-robin across materials so no single material dominates a type
        by_mat = {m: list(sub.index) for m, sub in g.groupby("material_coarse")}
        order, cursors = list(by_mat), {m: 0 for m in by_mat}
        taken = []
        while len(taken) < min(per_type, len(g)):
            progressed = False
            for m in order:
                if cursors[m] < len(by_mat[m]):
                    taken.append(by_mat[m][cursors[m]]); cursors[m] += 1; progressed = True
                    if len(taken) >= min(per_type, len(g)):
                        break
            if not progressed:
                break
        picked.extend(taken)
    out = df.loc[picked].reset_index(drop=True)
    out.insert(0, "id", range(len(out)))
    return out


def save_images(df: pd.DataFrame, out_dir: Path, max_size: int = 512) -> list[int]:
    img_dir = out_dir / "images"
    img_dir.mkdir(parents=True, exist_ok=True)
    good = []
    files = []
    for r in tqdm(df.itertuples(), total=len(df), desc="images"):
        try:
            cell = r.image
            raw = cell["bytes"] if isinstance(cell, dict) else cell
            im = Image.open(io.BytesIO(raw)).convert("RGB")
        except Exception:
            files.append(None); continue
        im.thumbnail((max_size, max_size))
        fn = f"{r.id}.jpg"
        im.save(img_dir / fn, "JPEG", quality=88)
        files.append(fn); good.append(r.Index)
    df["image"] = files
    return good


# ------------------------------------------------------------------ embedding
def embed_clip(df, img_dir, device, model_name, pretrained):
    import open_clip, torch
    model, _, preprocess = open_clip.create_model_and_transforms(model_name, pretrained=pretrained)
    tokenizer = open_clip.get_tokenizer(model_name)
    model = model.to(device).eval()
    vecs, bs = [], 64
    paths = [img_dir / f for f in df["image"]]
    with torch.no_grad():
        for i in tqdm(range(0, len(paths), bs), desc="clip"):
            batch = torch.stack([preprocess(Image.open(p).convert("RGB")) for p in paths[i:i + bs]]).to(device)
            f = model.encode_image(batch).float()
            f = f / f.norm(dim=-1, keepdim=True)
            vecs.append(f.cpu().numpy())
        # text anchors
        toks = tokenizer([f"a {v} piece of furniture" for v in VOCAB]).to(device)
        tf = model.encode_text(toks).float()
        tf = (tf / tf.norm(dim=-1, keepdim=True)).cpu().numpy()
    return np.concatenate(vecs).astype("float32"), tf.astype("float32")


def embed_dino(df, img_dir, device, model_name):
    import torch
    from transformers import AutoImageProcessor, AutoModel
    proc = AutoImageProcessor.from_pretrained(model_name)
    model = AutoModel.from_pretrained(model_name).to(device).eval()
    vecs, bs = [], 32
    paths = [img_dir / f for f in df["image"]]
    with torch.no_grad():
        for i in tqdm(range(0, len(paths), bs), desc="dino"):
            imgs = [Image.open(p).convert("RGB") for p in paths[i:i + bs]]
            inp = proc(images=imgs, return_tensors="pt").to(device)
            out = model(**inp).last_hidden_state[:, 0]  # CLS token
            out = out / out.norm(dim=-1, keepdim=True)
            vecs.append(out.cpu().numpy())
    return np.concatenate(vecs).astype("float32")


def reduce_cluster(full, pca_dim, n_clusters, rng):
    from sklearn.decomposition import PCA
    from sklearn.cluster import KMeans
    import umap
    pca_dim = min(pca_dim, full.shape[1], full.shape[0])
    red = PCA(n_components=pca_dim, random_state=0).fit_transform(full).astype("float32")
    n_clusters = min(n_clusters, len(full) // 10 or 2)
    km = KMeans(n_clusters=n_clusters, n_init=4, random_state=0).fit(red)
    um = umap.UMAP(n_components=2, random_state=42, n_neighbors=15, min_dist=0.1).fit_transform(red)
    return red, um.astype("float32"), km.labels_.astype("int32"), km.cluster_centers_.astype("float32")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=4000)
    ap.add_argument("--out", default=str(Path(__file__).resolve().parents[2] / "data"))
    ap.add_argument("--shards", nargs="*", default=None)
    ap.add_argument("--clip-model", default="ViT-B-32")
    ap.add_argument("--clip-pretrained", default="laion2b_s34b_b79k")
    ap.add_argument("--dino-model", default="facebook/dinov2-small")
    ap.add_argument("--pca-dim", type=int, default=64)
    ap.add_argument("--clusters", type=int, default=30)
    ap.add_argument("--no-dino", action="store_true")
    ap.add_argument("--device", default=None)
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(0)
    device = args.device or device_of()
    print(f"device={device}")

    shards = find_shards(args.shards)
    print(f"shards: {[os.path.basename(s) for s in shards]}")
    df = load_rows(shards, args.limit, rng)
    print(f"curated {len(df)} rows; types={df['type'].value_counts().to_dict()}")

    good = save_images(df, out)
    df = df.loc[good].reset_index(drop=True)
    df["id"] = range(len(df))
    df["image"] = [f"{i}.jpg" for i in df["id"]]
    print(f"saved {len(df)} images")

    img_dir = out / "images"
    spaces = {}

    clip_full, text_anchors = embed_clip(df, img_dir, device, args.clip_model, args.clip_pretrained)
    np.save(out / "emb_clip.npy", clip_full)
    np.save(out / "text_anchors.npy", text_anchors)
    (out / "text_labels.json").write_text(json.dumps(VOCAB))
    red, um, km, kmc = reduce_cluster(clip_full, args.pca_dim, args.clusters, rng)
    np.save(out / "pca_clip.npy", red); np.save(out / "umap_clip.npy", um)
    np.save(out / "km_clip.npy", km); np.save(out / "kmc_clip.npy", kmc)
    spaces["clip"] = {"dim": int(clip_full.shape[1]), "pca_dim": int(red.shape[1])}

    if not args.no_dino:
        dino_full = embed_dino(df, img_dir, device, args.dino_model)
        np.save(out / "emb_dino.npy", dino_full)
        red, um, km, kmc = reduce_cluster(dino_full, args.pca_dim, args.clusters, rng)
        np.save(out / "pca_dino.npy", red); np.save(out / "umap_dino.npy", um)
        np.save(out / "km_dino.npy", km); np.save(out / "kmc_dino.npy", kmc)
        spaces["dino"] = {"dim": int(dino_full.shape[1]), "pca_dim": int(red.shape[1])}

    cols = ["id", "type", "style", "color", "material", "details", "room_type", "prompt", "image"]
    df[cols].to_parquet(out / "catalog.parquet", index=False)

    manifest = {
        "n": int(len(df)),
        "spaces": spaces,
        "primary": "clip",
        "models": {"clip": f"{args.clip_model}/{args.clip_pretrained}",
                   "dino": None if args.no_dino else args.dino_model},
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2))
    print("manifest:", json.dumps(manifest, indent=2))
    print("done ->", out)


if __name__ == "__main__":
    main()
