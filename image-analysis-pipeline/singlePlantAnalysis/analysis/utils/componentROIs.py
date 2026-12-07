"""Propose per-plant ROI boxes from the last frame's segmentation mask.

Pure numpy/cv2 (no GUI imports). Boxes are [y_min, y_max, x_min, x_max].
Segmentation classes: 1=main root, 2=lateral root, 3=seed, 4=hypocotyl,
5=leaf, 6=petiole; 0=background and 7=ignore are not part of a plant.

Each seed (class-3 blob) is a starting point: the box is the bounding box
(leftmost, rightmost, topmost, bottommost pixel) of the plant-mask connected
component containing it, plus a margin. Touching plants form one component
and therefore get one box.
"""
import cv2
import numpy as np

from analysis.utils import boxEdit

SEED_CLASS = 3
PLANT_CLASSES = (1, 2, 3, 4, 5, 6)
SHOOT_OR_SEED_CLASSES = (3, 4, 5, 6)
TINY_BOX_SIDE = 90   # px; a nested box is dropped only if both sides are under this


def _nearest_label(labels, x, y, max_distance):
    """Label of the plant pixel nearest to (x, y) within ``max_distance`` px, else 0."""
    h, w = labels.shape
    d = int(np.ceil(max_distance)) + 1
    y0, y1, x0, x1 = max(0, y - d), min(h, y + d + 1), max(0, x - d), min(w, x + d + 1)
    crop = labels[y0:y1, x0:x1]
    ys, xs = np.nonzero(crop)
    if len(ys) == 0:
        return 0
    d2 = (ys + y0 - y) ** 2 + (xs + x0 - x) ** 2
    k = int(np.argmin(d2))
    if d2[k] > max_distance ** 2:
        return 0
    return int(crop[ys[k], xs[k]])


def _drop_inner_boxes(boxes):
    """Drop tiny boxes [y0, y1, x0, x1] lying wholly inside another (edges may touch).

    Larger inner boxes are kept: they are usually separate plants that a
    neighbour's wide box happens to cover. Of identical tiny boxes the first is kept.
    """
    def inside(a, b):
        return a[0] >= b[0] and a[1] <= b[1] and a[2] >= b[2] and a[3] <= b[3]

    def tiny(a):
        return a[1] - a[0] < TINY_BOX_SIDE and a[3] - a[2] < TINY_BOX_SIDE

    return [a for i, a in enumerate(boxes)
            if not tiny(a) or not any(inside(a, b) and (a != b or j < i)
                                      for j, b in enumerate(boxes) if j != i)]


def _unmatched_anchors(anchors, seed_labels, visible, max_distance):
    """Anchors left after pairing each with one visible seed blob, closest first.

    A first-frame seed still visible within ``max_distance`` px is the same seed,
    already counted by the last frame, so it must not seed a second component.
    """
    ys, xs = np.nonzero(np.isin(seed_labels, visible))
    blob = seed_labels[ys, xs]
    pairs = []
    for a, (x, y) in enumerate(anchors):
        d2 = (ys - y) ** 2 + (xs - x) ** 2
        for k in np.nonzero(d2 <= max_distance ** 2)[0]:
            pairs.append((int(d2[k]), a, int(blob[k])))
    used_anchors, used_blobs = set(), set()
    for _, a, b in sorted(pairs):
        if a not in used_anchors and b not in used_blobs:
            used_anchors.add(a)
            used_blobs.add(b)
    return [p for a, p in enumerate(anchors) if a not in used_anchors]


def propose_component_boxes_detail(seg, min_seed_area=30, margin=20,
                                   min_attach_area=200, max_attach_distance=300,
                                   first_seg=None, max_snap_distance=200,
                                   same_seed_distance=50):
    """Propose boxes and report how they were formed.

    Seeds are often tiny blobs detached from their roots, so non-seeded plant
    components of area >= ``min_attach_area`` are attached to the nearest seeded
    component (smallest pixel-to-pixel gap, ties to the lower label) when that
    gap is <= ``max_attach_distance`` px. A seeded component's box is the bounding
    box of itself plus everything attached, plus ``margin``, clipped.

    Returns a dict: ``boxes`` (ordered like boxEdit.renumber), ``n_seed_blobs``
    (qualifying class-3 blobs in the last frame), ``n_components_with_seed``,
    ``n_attached`` (components attached to a seeded one), ``n_unattached`` (large
    components farther than ``max_attach_distance`` from every seed) and
    ``n_specks_ignored`` (components under ``min_attach_area``). A box under
    ``TINY_BOX_SIDE`` px on both sides lying wholly inside another is removed
    (``n_inner_removed``).

    ``seg`` is a path or an already-read grayscale mask array.

    ``first_seg`` (same kinds) is the first frame's mask. Seeds can be covered by
    growth by the last frame, so each qualifying first-frame seed blob's centroid
    is an anchor. An anchor with a last-frame seed blob within
    ``same_seed_distance`` is that same seed and is ignored (one blob accounts for
    one anchor). Otherwise it seeds the last-frame component containing it, or snaps to the
    nearest eligible one within ``max_snap_distance`` (``n_anchors_snapped``); an
    anchor with none in range is ``n_anchors_dropped``. Eligible means already
    seeded, or at least ``min_attach_area`` px with some seed, hypocotyl, leaf or
    petiole pixels, so a stray anchor cannot snap to an unseeded speck or loose
    root. Last-frame seed blobs still seed their components. Touching plants share
    one component and so one box; the confirm screen shows that, so it is not
    reported. An unreadable, missing or differently sized ``first_seg`` is ignored.
    """
    out = {'boxes': [], 'n_seed_blobs': 0, 'n_components_with_seed': 0,
           'n_attached': 0, 'n_unattached': 0,
           'n_specks_ignored': 0,
           'n_anchors_snapped': 0, 'n_anchors_dropped': 0,
           'n_inner_removed': 0}
    mask = cv2.imread(seg, cv2.IMREAD_GRAYSCALE) if isinstance(seg, str) else seg
    if mask is None:
        return out
    h, w = mask.shape[:2]
    plant = np.isin(mask, PLANT_CLASSES).astype(np.uint8)
    n_lab, labels, stats, _ = cv2.connectedComponentsWithStats(plant, connectivity=8)

    seeds = (mask == SEED_CLASS).astype(np.uint8)
    n, seed_labels, seed_stats, _ = cv2.connectedComponentsWithStats(seeds, connectivity=8)
    seeded_set = set()
    to_snap = []                    # first-frame anchors that fell on background

    visible = [i for i in range(1, n) if seed_stats[i, cv2.CC_STAT_AREA] >= min_seed_area]
    for i in visible:
        out['n_seed_blobs'] += 1
        ys, xs = np.nonzero(seed_labels == i)
        seeded_set.add(int(labels[ys[0], xs[0]]))

    first = cv2.imread(first_seg, cv2.IMREAD_GRAYSCALE) if isinstance(first_seg, str) else first_seg
    if first is not None and first.shape[:2] == (h, w):
        fn, _, f_stats, f_cent = cv2.connectedComponentsWithStats(
            (first == SEED_CLASS).astype(np.uint8), connectivity=8)
        anchors = [(min(w - 1, int(round(f_cent[i][0]))), min(h - 1, int(round(f_cent[i][1]))))
                   for i in range(1, fn) if f_stats[i, cv2.CC_STAT_AREA] >= min_seed_area]
        for x, y in _unmatched_anchors(anchors, seed_labels, visible, same_seed_distance):
            lab = int(labels[y, x])
            if lab == 0:
                to_snap.append((x, y))
            else:
                seeded_set.add(lab)

    # Snap only after every directly seeded component is known.
    if to_snap:
        shoot = set(np.unique(labels[np.isin(mask, SHOOT_OR_SEED_CLASSES)]).tolist())
        eligible = seeded_set | {c for c in shoot
                                 if c and stats[c, cv2.CC_STAT_AREA] >= min_attach_area}
        targets = np.where(np.isin(labels, list(eligible)), labels, 0)
        for x, y in to_snap:
            lab = _nearest_label(targets, x, y, max_snap_distance)
            if lab == 0:
                out['n_anchors_dropped'] += 1
                continue
            out['n_anchors_snapped'] += 1
            seeded_set.add(lab)
    seeded = sorted(seeded_set)
    out['n_components_with_seed'] = len(seeded)

    def bbox(lab):
        x = int(stats[lab, cv2.CC_STAT_LEFT]); y = int(stats[lab, cv2.CC_STAT_TOP])
        return [y, y + int(stats[lab, cv2.CC_STAT_HEIGHT]),
                x, x + int(stats[lab, cv2.CC_STAT_WIDTH])]

    extent = {lab: bbox(lab) for lab in seeded}
    candidates = [c for c in range(1, n_lab) if c not in seeded_set]
    big = [c for c in candidates if stats[c, cv2.CC_STAT_AREA] >= min_attach_area]
    out['n_specks_ignored'] = len(candidates) - len(big)

    best = {c: (None, None) for c in big}      # candidate -> (gap, seeded label)
    d = int(np.ceil(max_attach_distance)) + 1
    for lab in seeded:
        y0, y1, x0, x1 = extent[lab]
        cy0, cy1 = max(0, y0 - d), min(h, y1 + d)
        cx0, cx1 = max(0, x0 - d), min(w, x1 + d)
        crop = labels[cy0:cy1, cx0:cx1]
        # Distance of every crop pixel to this seeded component. Pixels outside
        # the crop are farther than max_attach_distance, so nothing is missed.
        dist = cv2.distanceTransform((crop != lab).astype(np.uint8), cv2.DIST_L2,
                                     cv2.DIST_MASK_PRECISE)
        for c in big:
            cy, cy2, cx, cx2 = bbox(c)
            if cy2 <= cy0 or cy >= cy1 or cx2 <= cx0 or cx >= cx1:
                continue
            # Only look inside the candidate's bbox (clipped to the crop).
            ry0, ry1 = max(cy, cy0) - cy0, min(cy2, cy1) - cy0
            rx0, rx1 = max(cx, cx0) - cx0, min(cx2, cx1) - cx0
            sel = crop[ry0:ry1, rx0:rx1] == c
            if not sel.any():
                continue
            gap = float(dist[ry0:ry1, rx0:rx1][sel].min())
            if gap > max_attach_distance:
                continue
            if best[c][0] is None or gap < best[c][0]:     # strict: ties keep lower label
                best[c] = (gap, lab)
    for c in big:
        gap, lab = best[c]
        if lab is None:
            out['n_unattached'] += 1
            continue
        out['n_attached'] += 1
        e, b = extent[lab], bbox(c)
        extent[lab] = [min(e[0], b[0]), max(e[1], b[1]), min(e[2], b[2]), max(e[3], b[3])]

    boxes = [[max(0, e[0] - margin), min(h, e[1] + margin),
              max(0, e[2] - margin), min(w, e[3] + margin)] for e in extent.values()]
    kept = _drop_inner_boxes(boxes)
    out['n_inner_removed'] = len(boxes) - len(kept)
    out['boxes'] = boxEdit.renumber(kept, h)
    return out


def propose_component_boxes_info(seg_path, min_seed_area=30, margin=20):
    """Return (boxes, n_seeds) where n_seeds counts seed blobs (not plants)."""
    d = propose_component_boxes_detail(seg_path, min_seed_area, margin)
    return d['boxes'], d['n_seed_blobs']


def propose_component_boxes(seg_path, min_seed_area=30, margin=20):
    """Boxes only; see propose_component_boxes_detail."""
    return propose_component_boxes_detail(seg_path, min_seed_area, margin)['boxes']


def proposal_notice(detail):
    """Short on-screen text (lines of <= 60 chars joined by newlines) describing
    a proposal; None when no boxes were proposed. Warnings appear only when they
    apply: first-frame seeds matched to nearby growth or left without a plant,
    roots/shoots attached to seeds, tiny inner boxes removed, and pieces left
    out for size or distance."""
    n = len(detail['boxes'])
    if n == 0:
        return None
    lines = ["Auto-proposed %d box%s" % (n, "" if n == 1 else "es")]
    if detail['n_attached'] > 0:
        lines.append("%d roots/shoots attached to seeds" % detail['n_attached'])
    if detail.get('n_anchors_snapped', 0) > 0:
        lines.append("%d seeds matched to nearby growth" % detail['n_anchors_snapped'])
    if detail.get('n_anchors_dropped', 0) > 0:
        lines.append("%d first-frame seeds had no plant nearby" % detail['n_anchors_dropped'])
    if detail.get('n_inner_removed', 0) > 0:
        lines.append("%d tiny boxes inside another box were removed" % detail['n_inner_removed'])
    k = detail['n_unattached']
    if k > 0:
        lines.append("%d roots/shoots too far from any seed were left out" % k)
    return "\n".join(lines)
