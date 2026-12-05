from collections import Counter, deque
import json
import os
from PIL import Image, ImageSequence

INPUT_GIF = "avatar.gif"
OUT_DIR = "frames"
TOLERANCE = 12


def detect_border_color(data, w, h):
  samples = []
  for x in range(w):
    for y in (0, 1, h - 2, h - 1):
      r, g, b, a = data[y * w + x]
      if a >= 128:
        samples.append((r, g, b))
  for y in range(h):
    for x in (0, 1, w - 2, w - 1):
      r, g, b, a = data[y * w + x]
      if a >= 128:
        samples.append((r, g, b))
  if not samples:
    return (28, 28, 32)
  binned = Counter((r // 4 * 4, g // 4 * 4, b // 4 * 4) for r, g, b in samples)
  return binned.most_common(1)[0][0]


def is_bg(r, g, b, a, bg_color):
  if a < 128:
    return True
  # Protect brown hair & skin (warm tones always have R > B)
  if r - b >= 6 or r - g >= 6:
    return False
  # Protect blue denim & water bottle
  if b - r >= 12:
    return False
  # Protect pure black pixel outlines
  if bg_color[0] >= 18 and max(r, g, b) <= 14:
    return False
  return (
      abs(r - bg_color[0]) <= TOLERANCE
      and abs(g - bg_color[1]) <= TOLERANCE
      and abs(b - bg_color[2]) <= TOLERANCE
  )


def clean_frame(img):
  rgba = img.convert("RGBA")
  w, h = rgba.size
  data = list(rgba.getdata())
  bg_color = detect_border_color(data, w, h)

  bg = bytearray(w * h)
  q = deque()

  for x in range(w):
    for y in (0, h - 1):
      idx = y * w + x
      if not bg[idx] and is_bg(*data[idx], bg_color):
        bg[idx] = 1
        q.append((x, y))
  for y in range(h):
    for x in (0, w - 1):
      idx = y * w + x
      if not bg[idx] and is_bg(*data[idx], bg_color):
        bg[idx] = 1
        q.append((x, y))

  while q:
    x, y = q.popleft()
    for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
      if 0 <= nx < w and 0 <= ny < h:
        nidx = ny * w + nx
        if not bg[nidx] and is_bg(*data[nidx], bg_color):
          bg[nidx] = 1
          q.append((nx, ny))

  # Keep only the main character (removes corner sparkle & stray specks)
  visited = bytearray(w * h)
  components = []
  for y in range(h):
    row = y * w
    for x in range(w):
      idx = row + x
      if not bg[idx] and not visited[idx]:
        comp = []
        cq = deque([(x, y)])
        visited[idx] = 1
        while cq:
          cx, cy = cq.popleft()
          cidx = cy * w + cx
          comp.append(cidx)
          for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
            if 0 <= nx < w and 0 <= ny < h:
              nidx = ny * w + nx
              if not bg[nidx] and not visited[nidx]:
                visited[nidx] = 1
                cq.append((nx, ny))
        components.append(comp)

  keep = bytearray(w * h)
  if components:
    largest = max(len(c) for c in components)
    min_size = max(150, int(largest * 0.05))
    for comp in components:
      if len(comp) >= min_size:
        for idx in comp:
          keep[idx] = 1

  new_data = [
      data[i] if keep[i] else (0, 0, 0, 0) for i in range(w * h)
  ]
  out = Image.new("RGBA", (w, h))
  out.putdata(new_data)
  return out


os.makedirs(OUT_DIR, exist_ok=True)
for f in os.listdir(OUT_DIR):
  os.remove(os.path.join(OUT_DIR, f))

cleaned_frames = []
durations = []

with Image.open(INPUT_GIF) as im:
  for frame in ImageSequence.Iterator(im):
    cleaned_frames.append(clean_frame(frame))
    durations.append(max(40, int(frame.info.get("duration", 100))))

bboxes = [f.getbbox() for f in cleaned_frames if f.getbbox()]
if bboxes:
  pad = 6
  w, h = cleaned_frames[0].size
  left = max(0, min(b[0] for b in bboxes) - pad)
  top = max(0, min(b[1] for b in bboxes) - pad)
  right = min(w, max(b[2] for b in bboxes) + pad)
  bottom = min(h, max(b[3] for b in bboxes) + pad)
  cleaned_frames = [f.crop((left, top, right, bottom)) for f in cleaned_frames]

for idx, frame in enumerate(cleaned_frames):
  frame.save(os.path.join(OUT_DIR, f"frame_{idx:04d}.png"))

with open(os.path.join(OUT_DIR, "meta.json"), "w") as f:
  json.dump({"durations": durations}, f)

print(f"Done! Saved {len(cleaned_frames)} clean frames to {OUT_DIR}/")
