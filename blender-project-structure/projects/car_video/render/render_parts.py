"""Used by render_parts.bat: renders numbered .blend parts, in name order, into one video.
Arguments after "--": start_seconds end_seconds fps out_folder files_or_folders...   ("-" = default)"""
import bpy, os, re, sys, glob, shutil, tempfile

args = sys.argv[sys.argv.index("--") + 1:]
start_text, end_text, fps_text, out_dir = (a.strip() for a in args[:4])

def number(path):
    m = re.match(r"(\d+)", os.path.basename(path))
    return int(m.group(1)) if m else None

files = []
for item in args[4:]:
    item = os.path.abspath(item)
    if os.path.isdir(item):
        chosen = {}                                   # one file per number; "cutaway" wins for 03
        for f in sorted(glob.glob(os.path.join(glob.escape(item), "*.blend"))):
            n = number(f)
            if n is None or n == 0:                   # 00 is the old full video
                continue
            if n not in chosen or ("cutaway" in os.path.basename(f) and "cutaway" not in os.path.basename(chosen[n])):
                chosen[n] = f
        files += chosen.values()
    else:                                             # dropped files are used exactly as given
        if not item.lower().endswith(".blend") or number(item) is None:
            raise SystemExit("Not a numbered .blend file: " + item)
        files.append(item)
files.sort(key=lambda f: (number(f), os.path.basename(f).lower()))
if not files:
    raise SystemExit("No numbered .blend files found (01..., 02..., 03...)")

fps = int(fps_text) if fps_text not in ("", "-") else 24
if not 1 <= fps <= 120:
    raise SystemExit("FPS must be between 1 and 120")

# ---------- measure every part ----------
parts, total = [], 0
for path in files:
    bpy.ops.wm.open_mainfile(filepath=path)
    s = bpy.context.scene
    if s.camera is None:
        raise SystemExit("No active camera in " + path)
    file_fps = s.render.fps / s.render.fps_base
    count = round((s.frame_end - s.frame_start + 1) / file_fps * fps)
    parts.append((path, total, count))                # first output frame of this part = total
    print("PART %-45s %6.1f s  (starts at %.1f s)" % (os.path.basename(path), count/fps, total/fps), flush=True)
    total += count

start = float(start_text) if start_text not in ("", "-") else 0.0
end = float(end_text) if end_text not in ("", "-") else total/fps
first, last = round(start*fps), min(round(end*fps), total)     # output frames first .. last-1
if not 0 <= first < last:
    raise SystemExit("Start must be before end. All parts together are %.1f seconds" % (total/fps))

os.makedirs(out_dir, exist_ok=True)
work = tempfile.mkdtemp(prefix="frames_", dir=out_dir)

# ---------- render the wanted frames of each part as pictures ----------
names = []
for path, begin, count in parts:
    a, b = max(first, begin), min(last, begin + count)
    if a >= b:
        continue
    bpy.ops.wm.open_mainfile(filepath=path)
    s = bpy.context.scene
    r = s.render
    file_fps = r.fps / r.fps_base
    if fps != round(file_fps):                        # same speed of movement at the new FPS
        r.frame_map_old, r.frame_map_new = round(file_fps), fps
    offset = round((s.frame_start - 1) * fps / file_fps) + 1
    r.fps, r.fps_base = fps, 1.0
    r.resolution_x, r.resolution_y, r.resolution_percentage = 1280, 720, 100
    if hasattr(r.image_settings, "media_type"):
        r.image_settings.media_type = 'IMAGE'
    r.image_settings.file_format = 'PNG'
    r.image_settings.color_mode = 'RGB'
    print("RENDERING", os.path.basename(path), b - a, "frames", flush=True)
    for out_frame in range(a, b):
        s.frame_set(offset + out_frame - begin)
        name = "f_%06d.png" % (len(names) + 1)
        r.filepath = os.path.join(work, name)
        bpy.ops.render.render(write_still=True)
        names.append(name)

# ---------- join the pictures into one video ----------
bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
editor = s.sequence_editor_create()
strips = editor.strips if hasattr(editor, "strips") else editor.sequences
strip = strips.new_image(name="video", filepath=os.path.join(work, names[0]), channel=1, frame_start=1)
for name in names[1:]:
    strip.elements.append(name)
if hasattr(strip, "right_handle"):
    strip.right_handle = 1 + len(names)
else:
    strip.frame_final_duration = len(names)
r = s.render
r.fps, r.fps_base = fps, 1.0
r.resolution_x, r.resolution_y, r.resolution_percentage = 1280, 720, 100
s.frame_start, s.frame_end = 1, len(names)
s.view_settings.view_transform = 'Standard'           # the pictures already have their final colours
if hasattr(r.image_settings, "media_type"):
    r.image_settings.media_type = 'VIDEO'
r.image_settings.file_format = 'FFMPEG'
r.ffmpeg.format, r.ffmpeg.codec = 'MPEG4', 'H264'
r.ffmpeg.constant_rate_factor = 'HIGH'
output = os.path.join(out_dir, "combined_%g-%gs_%dfps.mp4" % (round(first/fps, 2), round(last/fps, 2), fps))
r.filepath = output
print("JOINING", len(names), "frames", flush=True)
bpy.ops.render.render(animation=True)
if not os.path.exists(output):
    raise SystemExit("The video was not created. The pictures are kept in " + work)
shutil.rmtree(work)                                   # only the temporary folder made above
print("DONE:", output)
