# ChronoRoot 2.0 - Segmentation Module

[![Hugging Face Models](https://img.shields.io/badge/%F0%9F%A4%97%20Hugging%20Face-Models-yellow)](https://huggingface.co/calvinyong1/arabidopsis-segmentation-model)

This directory contains the AI-powered segmentation module for ChronoRoot 2.0, designed to automatically identify plant root structures from images.

## Overview

The segmentation module uses a deep learning model to classify every pixel of every frame into one of these plant structures, then smooths the masks over time:

1.  **Main root** (primary root axis)
2.  **Lateral roots** (secondary roots)
3.  **Seed** (pre- and post-germination structures)
4.  **Hypocotyl** (stem region between root-shoot junction and cotyledons)
5.  **Leaves** (including both cotyledons and true leaves)
6.  **Petiole** (leaf attachment structures, not available in Tomato model)

This application provides both a graphical user interface (GUI) and command-line interface (CLI) to manage and run segmentation and post-processing tasks on large datasets. The GUI is a monitor/queue window: the real work runs in a background process (`cli.py`) in the conda environment set in the GUI (default `ChronoRoot`).

### Directory Structure

```text
segmentationApp/
├── bash_usage.sh             # Example bash script for demo processing
├── cli.py                    # Command-line interface for quick processing
├── download_weights.sh       # SCRIPT: Syncs model weights from Hugging Face
├── models/                   # Pre-trained nnUNet models (not tracked in git; filled by download_weights.sh)
│   ├── Arabidopsis/
│   │   ├── dataset.json
│   │   ├── plans.json
│   │   └── fold_0/
│   │       └── checkpoint_final.pth
│   └── Tomato/
│       ├── dataset.json
│       ├── plans.json
│       └── fold_0/
│           └── checkpoint_final.pth
├── nnUNet_wrapper.py         # Internal script for nnUNet
├── postprocess.py            # Script for temporal post-processing
├── README.md                 # This file
├── run.py                    # The main GUI application
├── screenshots/
│   └── MainScreen.png        # Screenshot of the GUI interface
├── TRAINING.md               # nnU-Net fine-tuning workflow
└── trainerOrganization/      # Tools for training custom models
    ├── corrected_to_nnunet_cases.py
    ├── CreateArabidopsisDataset.ipynb
    ├── CreateTomatoDataset.ipynb
    ├── dataset_Arabidopsis.json
    ├── dataset_Tomato.json
    ├── PredToNii.ipynb
    └── train.sh

```

## Requirements

- Conda environment **ChronoRoot** with PyTorch and nnU-Net installed. If PyTorch is missing, the app shows "missing PyTorch … monitor mode only".
- Model weights in `models/<Species>/` (see [Model Installation and Updates](#model-installation-and-updates)). The **Model** dropdown lists whatever folders exist there (currently Arabidopsis and Tomato).
- Images directly inside each plate folder.
- A GPU is recommended. The app requests CUDA; if that is unavailable it falls back to Apple MPS, then CPU. CPU is much slower.

## Model Installation and Updates

To keep the repository lightweight and ensure version control efficiency, **model weights are hosted externally on Hugging Face**. 

### Automatic Installation

If you used the Conda Installer provided, the model weights should automatically be downloaded when the installer script is run.

### Manual Installation / Updating

If the `models/` folder is empty, or if you want to check for model updates, run the included helper script:

```bash
# Make the script executable (first time only)
chmod +x download_weights.sh

# Download/Update weights
./download_weights.sh

```

This script handles the connection to Hugging Face, checks for newer versions of the models, and places them correctly into the `models/` directory.

---

## How to Use (GUI Interface)

![Segmentation window with several experiments loaded, showing a mix of statuses](../frontend/src/assets/segmentation-window.png)

Launch the app from the "ChronoRoot Segmentation" shortcut created by the installer, or from a terminal:

```bash
conda activate ChronoRoot
cd segmentationApp
python run.py
```

### Workflow Steps

1. **Choose the model:** Open the **Model** dropdown and pick your species. Switching the model sets **Alpha** automatically: Arabidopsis → **0.85**, Tomato → **0.60**.

2. **Load your experiment:** Click **Load Experiment** and pick one or more experiment folders (you can select several at once). This is the main experiment directory, the one that has all the plate subdirectories in it (e.g., `/path/to/Experiment_1/`).
   * The folder name becomes the experiment name.
   * Its immediate subfolders become the rows in the table.
   * If a plate folder contains an `aligned` subfolder (output of the Image Aligner), that appears as an additional row labelled `<plate>/aligned`.

3. **(Optional) Adjust the settings:** Change **Alpha**, **Fast Mode** or **Conda** if you need to (see the [Interface Reference](#interface-reference)). Systems without a compatible GPU, such as M-series MacBooks, should turn on **Fast Mode** to shorten segmentation time. Running segmentation on a CPU-only system is not recommended, because it is very slow.

4. **Start the pipeline:** Click **Start Pipeline** on a row (green). The folder is queued, and **one folder runs at a time**. The pipeline has two stages:
   * **Stage 1, Segmentation:** nnU-Net predicts each frame and writes to `Segmentation/Fold_0/`.
   * **Stage 2, Temporal postprocessing:** a weighted trailing average over frames (controlled by alpha) writes to `Segmentation/Ensemble/`.

5. **Watch the progress:** Follow the **Segmentation %** and **Postprocessing %** bars and the log.

6. **Confirm it finished:** When Status is **Complete**, the folder is ready for the Single Plant Analysis app.

> **Warning:** Closing the window while a job runs kills the job. A confirmation appears first, and the folder is marked "Error: Terminated" in its metadata so you can click **Resume** later.

### Interface Reference

Hover over any button in the interface to see a tooltip explaining its function.

**Top bar (left to right)**

| Control | What it does |
|---|---|
| **Load Experiment** (green) | Add experiment folders (multi-select) |
| **Remove Experiment** (grey) | Unloads the experiment currently chosen in the *Filter Experiment* dropdown (you must pick one, not "All Experiments"). Asks to confirm. Files untouched |
| `Experiments: N` label | Count of loaded experiments |
| `Queue: N \| Processing: …` label | Queue length and current folder |
| **Alpha: 0.85** (blue) | Opens a numeric dialog (0.00–1.00). Temporal smoothing weight used in postprocessing |
| **Model:** dropdown | Species model to use |
| **Fast Mode** (checkbox) | Disables test-time mirroring augmentation. Faster, slightly less accurate |
| **Hide Empty Folders** (checkbox) | Hides rows with status "No Images" (folders with no png/tif/tiff). Untick to show them again |
| **Clear Queue** (red) | Drops all pending items |
| **Conda: ChronoRoot** | Set the conda environment name used for the background process |

**Filter row**

- **Filter Experiment** (dropdown)
- **Filter Status**: All Status, Not Started, Queued, Segmenting, Stalled, Segmented, Postprocessing, Complete, Different Alpha, Different Model, Error

**Table columns**

Experiment · Folder Name · Images · Segmentation % · Postprocessing % · Model - Alpha · Status · Actions · Remove View · Clear Results

**Per-row buttons**

- **Remove** stops monitoring this folder. Nothing is deleted.
- **Clear Results** (red) **permanently deletes the folder `Segmentation/`** after a confirmation dialog. Source images are untouched. This cannot be undone.

**Status values and the action offered**

| Status | Meaning | Buttons |
|---|---|---|
| Not Started | No results | **Start Pipeline** |
| Queued | Waiting | **Cancel** |
| Segmenting | Stage 1 running | **Kill Process** (if started from this window), otherwise "Running…" |
| Postprocessing | Stage 2 running | **Kill Process** / "Running…" |
| Stalled | Marked "Started" but no progress update for more than 10 × the average time per image | **Resume** (continues from the processed files list) |
| Error (Seg) | Stage 1 failed | **Restart Pipeline** or **Resume** |
| Error (Post) | Stage 2 failed | **Rerun Postprocessing** |
| Segmented | Stage 1 done, Stage 2 not | **Rerun Postprocessing** |
| Complete | Both stages done with the current model and alpha | none |
| Different Alpha | Complete, but done with a different alpha than currently set | **Update Alpha** (reruns Stage 2 only; fast) |
| Different Model | Complete, but with another model | **Rerun Pipeline** (everything) or **Postproc Only** (keep masks) |
| Different Model and Alpha | Both differ | Same two buttons as above |
| No Images | No png/tif/tiff found | none |

**Saved settings:** Conda environment, alpha, model and fast mode are saved to `~/.config/chronoroot/segmentationInterfaceConfig.json` and restored the next time you launch the app.

## Command-Line Interface (CLI)

For faster processing without the GUI overhead, use the CLI tool `cli.py`. This is ideal for batch processing or integration into automated pipelines.

| Option | Description | Default |
| --- | --- | --- |
| `input` | Path to the folder containing PNG images. | **Required** |
| `--model`, `-m` | The specific model to use (must match a folder in `models/`). | **Required** |
| `--alpha`, `-a` | Temporal consistency parameter (0.0 - 1.0). | `0.85` (Arabidopsis) `0.60` (Tomato) |
| `--device` | Computing device to use (`cuda` or `cpu`). | `cuda` |
| `--output`, `-o` | Custom output directory. | `input` folder |
| `--fast` | Enable fast mode (disables test-time augmentation/mirroring). | `False` |
| `--postprocess-only` | Skip segmentation and run only the temporal post-processing. | `False` |
| `--resume` | Resume a stopped run using existing metadata. | `False` |

### Example Workflows

**1. Process a single experiment (Standard)**
This runs both segmentation and post-processing automatically.

```bash
python cli.py /data/Robot_1/Camera_001 --model Arabidopsis

```

**2. Resume an interrupted run**
If a previous run crashed or was stopped, use `--resume` to skip images that were already successfully segmented.

```bash
python cli.py /data/Robot_1/Camera_001 --model Arabidopsis --resume

```

**3. Batch process multiple folders (Fast Mode)**

```bash
for folder in /data/Robot_1/*; do
    python cli.py "$folder" --model Tomato --fast --alpha 0.6
done

```

**4. Re-run post-processing only**
Useful if you want to tweak the `--alpha` parameter without re-running the heavy segmentation step.

```bash
python cli.py /data/Robot_1/Camera_001 --model Tomato --postprocess-only --alpha 0.7

```

**5. See help**

```bash
python cli.py --help

```

## Output Format

The final outputs are saved in the `Segmentation/` folder within each data directory:

```text
<folder>/Segmentation/
    Fold_0/                       raw per-frame predictions (PNG)
    Ensemble/                     smoothed masks. The Analysis app reads this folder
    segmentation_metadata.json    status, progress, model, alpha, timestamps, image list
```

The masks are multi-class, where each pixel value represents a specific plant structure:

  * `0`: Background
  * `1`: Main root
  * `2`: Lateral root
  * `3`: Seed
  * `4`: Hypocotyl
  * `5`: Leaf
  * `6`: Petiole (not available in Tomato model)
  * `7`: Ignore

## Temporal Post-processing (The "Alpha" Value)

Biological structures don't change drastically from one image to the next. The post-processing step uses this fact to recover from occasional mis-segmentations by applying temporal smoothing across the image sequence. It blends each frame's prediction with a running accumulation of earlier frames:

```text
accum = α · accum + (1 − α) · new
```

The **`alpha`** value controls this smoothing. Defaults are **0.85 for Arabidopsis** and **0.60 for Tomato**.

  * A **higher alpha** (e.g., 0.9) trusts history more: the masks are smoother and more stable over time, but slower to react to real growth. Makes sense for slow-growing roots (e.g., Arabidopsis).
  * A **lower alpha** (e.g., 0.5) allows for quicker adaptation to changes, useful for faster-growing plants.

Changing alpha later only needs Stage 2, which is why **Update Alpha** is quick.

`postprocess.py` has two methods (`--method {arabidopsis,tomato}`). The Tomato method is meant for a plant that moves faster and changes structure more suddenly: it first dilates each non-background class, applies the same temporal blend to the dilated masks, then cleans the result with a morphological closing of the binary mask. Note that `cli.py` (and so the GUI's background process) calls `postprocess()` without a method, so it always uses the default Arabidopsis method, even with `--model Tomato`. To use the Tomato method, run `python postprocess.py <image_folder> --method tomato` yourself (this does not update the GUI's status metadata). You can add further methods in the post-processing script if needed.

## Troubleshooting

| Problem | Fix |
|---|---|
| "missing PyTorch … monitor mode only" | The conda environment named in the **Conda** button lacks PyTorch. Use the full install, or correct the environment name. |
| Model dropdown shows "No models found" | Run `./download_weights.sh` in `segmentationApp/`. |
| Status is Stalled | The process died or hung. Click **Resume**. |
| Segmentation is very slow | It is running on CPU. Enable **Fast Mode**, or use a CUDA machine. |
| Closing the window killed my job | This is by design. A confirmation appears first, and the folder is marked "Error: Terminated" in its metadata so you can click **Resume**. |
| I deleted a Segmentation folder by mistake | **Clear Results** is permanent. Rerun the pipeline. |

## About the AI Model (nnUNet)

This tool uses **nnUNet** ("no-new-Net"), a powerful, self-configuring framework for biomedical image segmentation. The GUI runs it in the conda environment named in its **Conda** setting (default `ChronoRoot`). If you use a different environment, ensure that nnUNet is installed and properly configured there, and set the environment name in the GUI.

  * **Official nnUNet Repository:** [https://github.com/MIC-DKFZ/nnUNet](https://github.com/MIC-DKFZ/nnUNet)


## Training Custom Models

For the complete, step-by-step guide to fine-tuning the model on your own corrected frames, see [`TRAINING.md`](TRAINING.md), or the [Training the Model](https://sybednar.github.io/seedling-imager-controller-display2/docs/training/) page on the project site. It also covers a full retrain from scratch.

**Workflow Summary:**

1. **Silver Standard Generation:** Use the existing model to generate initial masks for your new videos.
2. **Active Sampling:** Select only the most informative "failure frames" for manual correction.
3. **Annotation:** Refine labels using ITK-SNAP (NIfTI format).
4. **Organization:** Structure the data for nnU-Net v2 using our provided Jupyter notebooks.
5. **Training:** Fine-tune fold 0 from the existing checkpoint (the app loads only fold 0), or run a full 5-fold retrain from scratch.

### Dataset Access

This fork's annotated Arabidopsis dataset, including its correction cases, is on HuggingFace 🤗: [https://huggingface.co/datasets/calvinyong1/ArabidopsisDataset](https://huggingface.co/datasets/calvinyong1/ArabidopsisDataset). It builds on the original ChronoRoot2 annotations (Arabidopsis & Tomato): [https://huggingface.co/datasets/ngaggion/ChronoRoot2](https://huggingface.co/datasets/ngaggion/ChronoRoot2).

## Replacing or Adding Models

The `download_weights.sh` script manages the official ChronoRoot models. However, if you have trained your own custom nnU-Net model, you can add it manually:

**Structure:**

* `models/`
  * `YourNewSpecies/`
    * `dataset.json` (The metadata file from your training)
    * `plans.json` (CRITICAL: Configuration file specific to your training run)
    * `fold_0/`
    * `checkpoint_final.pth` (The trained model weights)

**To add a model:**

1. Create a new folder in `models/` (e.g., `models/Maize/`).
2. Copy the three required files (`dataset.json`, `plans.json`, and the `fold_0` folder) from your training output directory (`nnUNet_results`) into this new folder.
3. Restart the application; the new model will appear in the dropdown menu.
