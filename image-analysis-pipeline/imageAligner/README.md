# Image Aligner

A PyQt5 app that removes horizontal drift from a timelapse. It detects an ArUco
marker in every frame and shifts each frame sideways so the marker sits where it
was in the first frame.

| Before alignment | After alignment |
|:---:|:---:|
| <img src="../frontend/src/assets/aligner-before.gif" alt="Timelapse of a plate before running the Image Aligner. The plate and its ArUco marker drift sideways between frames." width="333"> | <img src="../frontend/src/assets/aligner-after.gif" alt="The same timelapse after running the Image Aligner. The plate and its ArUco marker stay in place from frame to frame." width="333"> |

This step is optional. Run it only if the plate or camera shifted sideways
during the timelapse. If your frames are already lined up, go straight to
`segmentationApp`.

## Requirements

- The `ChronoRoot` conda environment, set up by the installer scripts in the
  repository's `image-analysis-pipeline/` folder.
- An ArUco marker from the `DICT_4X4_50` dictionary, with an ID from 0 to 6,
  visible in the images. Markers from other dictionaries, or with other IDs, are
  not detected.
- Images (`.png`, `.tif` or `.tiff`) directly inside each plate folder.
- The marker must be detected in the **first frame**, because it is the
  reference. If it is not, the app logs "No ArUco marker detected in the first
  frame" and writes unmodified copies.

## Usage

Launch the app from the "ChronoRoot Image Aligner" shortcut created by the
installer, or from a terminal:

```bash
conda activate ChronoRoot
cd imageAligner
python run.py
```

1. Click **Load Folder** and pick the parent folder that holds your plate
   folders. Each immediate subfolder becomes one row in the table.
2. Click **Verify** on a row to scroll through its frames and check that the
   marker is detected at the right position.
3. Click **Align** on the row. Folders are processed one at a time, in the order
   queued.
4. Follow the **Progress** column and the log. The first half of the bar is
   marker detection, the second half is writing the aligned images.
5. When the row turns **Complete**, the output is in `<folder>/aligned/`.

## Output

Aligned images are written to an `aligned/` subfolder of each plate, named
`<original name>_aligned.<ext>`. Source images are never modified.

Segment the `<plate>/aligned` folder next, then point the Analysis app's
**Select Video Folder** at it.

## Limitations

- Horizontal correction only. The shift is computed from the marker centroid in
  x, with no vertical, rotation or scale correction.
- Frames where no marker is detected are copied unchanged into `aligned/`.
- **Re-align** on a completed folder overwrites files in `aligned/` that share
  the same names.

## Troubleshooting

| Problem | Likely cause |
|---|---|
| "No ArUco marker detected in the first frame" | The marker is missing, occluded or out of focus in frame 1. Crop or re-shoot, or skip alignment. |
| Many "no marker detected" warnings | The marker is partly hidden, there is glare, or it is from the wrong dictionary (it must be `DICT_4X4_50`, IDs 0-6). |
| Row says "No Images" | The images are in a subfolder or use another extension. |
| Row stuck at "Error" | Check the log for `Failed to read image: <file>`, fix or remove the file, then click **Retry**. |
| Frames still look misaligned | Use **Verify** to check the marker corners. The marker may be poorly placed or the image quality too low. |

## Files

- `run.py`: the GUI and the worker queue
- `process.py`: marker detection and the alignment shift
- `verify_window.py`: the frame-by-frame detection viewer
- `tests/test_worker.py`: manual PyQt script with a hardcoded local dataset path; edit
  the path before running it
