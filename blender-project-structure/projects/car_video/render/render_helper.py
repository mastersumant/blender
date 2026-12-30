"""Used by render_blend.bat. Arguments after "--": start_seconds end_seconds fps (empty = keep the file's)."""
import bpy, os, sys

args = sys.argv[sys.argv.index("--") + 1:]
start_text, end_text, fps_text, out_dir = (a.strip() for a in args[:4])
scene = bpy.context.scene

file_fps = scene.render.fps / scene.render.fps_base
file_start, file_end = scene.frame_start, scene.frame_end
length = (file_end - file_start + 1) / file_fps

fps = int(fps_text) if fps_text not in ("", "-") else round(file_fps)
start = float(start_text) if start_text not in ("", "-") else 0.0
end = float(end_text) if end_text not in ("", "-") else length
end = min(end, length)
if not 1 <= fps <= 120:
    raise SystemExit("FPS must be between 1 and 120")
if not 0 <= start < end:
    raise SystemExit("Start must be before end. This file is %.2f seconds long" % length)
if scene.camera is None:
    raise SystemExit("This .blend file has no active camera")

# Keep the animation at its normal speed when the FPS is changed
if fps != round(file_fps):
    scene.render.frame_map_old = round(file_fps)
    scene.render.frame_map_new = fps
scene.render.fps, scene.render.fps_base = fps, 1.0
offset = round((file_start - 1) * fps / file_fps)
scene.frame_start = offset + round(start * fps) + 1
scene.frame_end = offset + round(end * fps)

name = os.path.splitext(os.path.basename(bpy.data.filepath))[0]
output = os.path.join(out_dir, "%s_%g-%gs_%dfps.mp4" % (name, start, round(end, 2), fps))
image = scene.render.image_settings
if hasattr(image, "media_type"):
    image.media_type = 'VIDEO'
image.file_format = 'FFMPEG'
scene.render.ffmpeg.format = 'MPEG4'
scene.render.ffmpeg.codec = 'H264'
scene.render.ffmpeg.constant_rate_factor = 'HIGH'
scene.render.filepath = output

print("RENDERING", scene.frame_end - scene.frame_start + 1, "frames to", output, flush=True)
bpy.ops.render.render(animation=True)
print("DONE:", output)
