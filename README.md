# Basic Rigging Tools (Blender)

Blender 4.0+ add-on for modular bone chain generation, 2-bone IK setup with automatic pole-vector placement, spline control shapes, and world-space transform matching.

## Video

Demo video link will be added here.

## Features

### Rig Tools Tab (`View3D > N-Panel > Rig Tools`)

- **Cursor & Origins**
  - `Cursor to Selection`: Snaps the 3D cursor to the current selection.
  - `Selection to Cursor`: Snaps selected objects or elements to the 3D cursor.
  - `Empty at Center`: Creates a `Helper_Empty` (`PLAIN_AXES`) at the selection center inside a `Helpers Position` collection without moving the user's cursor.
- **Modular Chain Generator (Edit Mode)**
  - `Duplicate & Constrain Chain`: Duplicates selected prefixed bones (default `DEF_` -> `MCH_`), disables `use_deform`, strips numeric suffixes, assigns them to a Bone Collection matching the target prefix, clears constraints on duplicated bones, and constrains the original bones via `COPY_TRANSFORMS`.
- **Advanced Kinematics (Edit Mode)**
  - `Create IK System (from MCH)`: From two sequentially parented bones (e.g., upper arm + forearm), computes a pole-vector position using vector projection, creates `CTRL_IK_*` and `CTRL_PV_*` bones in a `CTRL_IK` collection, and sets up a 2-bone IK constraint. Give the limb a slight bend in Edit Mode so the pole-vector plane is unambiguous.
- **Control Shapes (Pose Mode)**
  - Assigns 3D curve primitives (`Ring`, `Cylinder`, `Box`, `Sphere`) stored in a hidden `WGT_Shapes` collection.
  - `Mirror Shape (.L <-> .R)` mirrors shape assignment and local transforms across symmetrical bones.
  - `Copy / Paste Shape` clipboard plus 90-degree rotation, per-axis scale, and offset buttons.
- **Custom Bone Colors (Pose Mode)**
  - Seven color presets (`Red`, `Blue`, `Yellow`, `Green`, `Purple`, `Cyan`, `Orange`) using Blender 4.x custom bone color palettes.

### Item Tab (`View3D > N-Panel > Item`)

- **Global Transforms (Space Matching)**
  - `Copy Transform` and `Paste Transform` in World Space (`armature.matrix_world @ pose_bone.matrix`) for fast snapping and space-matching workflows.

## Requirements

- Blender 4.0 or newer (uses Blender 4.x Bone Collections and Bone Color APIs).
- Includes `blender_manifest.toml` for Blender 4.2+ Extensions.

## Installation

### Blender 4.2+ (Extension)
1. Download the release `.zip` (or compress the repository folder).
2. Open `Edit > Preferences > Get Extensions`.
3. Open the top-right menu (`Install from Disk...`) and select the `.zip` file.

### Blender 4.0 - 4.1 (Legacy Add-on)
1. Rename the downloaded folder to `basic_rigging_tools` and compress it into `basic_rigging_tools.zip`.
2. Open `Edit > Preferences > Add-ons > Install...`, select the `.zip`, and enable **Basic Rigging Tools**.

## Basic Workflow

1. In Edit Mode, select `DEF_*` bones and run `Duplicate & Constrain Chain` (`DEF_` -> `MCH_`).
2. Select two connected `MCH_*` limb bones and run `Create IK System (from MCH)`.
3. In Pose Mode, assign control shapes, adjust scale/rotation/offset, mirror `.L <-> .R`, and assign bone colors.
4. During animation, use `Copy Transform` / `Paste Transform` under `N-Panel > Item` for world-space snapping.

## License

GNU General Public License v3.0 (GPL-3.0). See [LICENSE](LICENSE).

## Author

Pablo Tamariz — Character Rigger, Character Animator, Technical Animator
- Portfolio: https://pablotamariz.com
- GitHub: https://github.com/PabloTamarizCajas
- LinkedIn: https://www.linkedin.com/in/pablotamariz
- ArtStation: https://www.artstation.com/pablotamariz
