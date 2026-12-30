# Car video: one Blender file per part

## Folders
| Folder | What goes there |
|---|---|
| parts | One .blend per part. Make your changes here |
| full | 00_full_video.blend, rebuilt from the parts |
| scripts | Python scripts |
| archive | Old copies, not used by the build |
| renders | Your exported videos (not saved in Git) |

## Rebuild the full video
1. In Blender: **File > New > General**, and don't save.
2. **Scripting** tab > **Text > Open** > `scripts/make_full_video.py`.
3. Press **Alt+P**. It replaces `full/00_full_video.blend`, so keep lasting edits in `parts`.

## Parts

| File | Part | What is in it |
|---|---|---|
| 01-02_opening_and_exploded_view.blend | Opening | Drive, stop, see-through body, power path, exploded view |
| 03_engine.blend | Engine | Engine lifted out, on a studio backdrop |
| 04_clutch.blend | Clutch | Flywheel, disc and pressure plate open and close |
| 05_gearbox.blend | Gearbox | Outer case on a studio backdrop |
| 06_driveshaft.blend | Driveshaft | Shaft with turning joints |
| 07_differential_axles.blend | Differential | Housing with turning axles |
| 08_wheels_and_road.blend | Wheels | Car moving, force arrows |
| 09_power_flow.blend | Summary | Power path lights up, car drives away |

## Open and play
Double-click a file, then press Space over the 3D view. No script is needed to open or play it.

## Change the explanation
1. Open the **Scripting** tab. In the text list, choose **EXPLANATION**.
2. Edit the lines. Format: `seconds | sentence`. Leave the sentence empty for a pause.
3. In the text list, choose **APPLY_EXPLANATION.py** and press **Alt+P**.
4. Save.

Only the subtitles are rebuilt. If you make a part longer, camera and part movement stop at their old end,
so move the last camera keyframe to the new end.

Keep your research and ideas in the **MY_NOTES** text.

## Change the camera (files 03 to 09)
1. Press **N** over the 3D view, open the **View** tab and tick **Lock: Camera to View**.
2. Move to the frame you want, then rotate and zoom to your angle.
3. With the mouse over the 3D view, press **I** to save a keyframe.
4. Untick the lock.

In file 01-02 the camera follows an object called **camera target**: move the camera or that target, then press **I**.

## Add your own parts
Model them next to the existing part. Names and collections (03 Engine, 04 Clutch and so on) show where each one belongs.

## Not modelled yet
`03_engine_cutaway.blend` has pistons, connecting rods and a crankshaft. Gears, synchronizer and differential gears. The narration mentions them,
so add these (or ask for them one part at a time) before publishing those parts.
