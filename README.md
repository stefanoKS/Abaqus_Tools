# CAE Model Tools

Six Abaqus/CAE commands for preparing a model. Each has a button at the bottom of the relevant module's left toolbox and an entry in **Plug-ins → Model Tools**. Commands act on the active model. Tested on Windows with Abaqus/CAE 2026.

## Install or update

1. Download the release ZIP and use **Extract All**. Keep the `icons` folder inside `cae_model_tools`.
2. Double-click **install.cmd** from the extracted folder. It copies the Python files and six icons into the current user's Abaqus plug-in directory. Running it again updates those files.
3. Start a **new Abaqus/CAE session**. In **Part**, look for **Rename Part Reference Point** and **Mesh All Parts**. In **Assembly**, look for the five commands listed below. Hover over an icon to read its name.

For manual installation, copy the entire `cae_model_tools` folder into `%USERPROFILE%\abaqus_plugins\`. If the site sets the `HOME` environment variable, use `%HOME%\abaqus_plugins\`. The registration file should be at `abaqus_plugins\cae_model_tools\cae_model_tools_plugin.py`. CAE supplies the Python runtime. To uninstall, close CAE and remove that plug-in folder. [Abaqus plug-in search locations](https://docs.software.vt.edu/abaqusv2026/English/SIMACAECAERefMap/simacae-c-plgregisterstored.htm)

## Commands

| Icon | Command | Module | Action |
| --- | --- | --- | --- |
| ![I](cae_model_tools/icons/implicit_steps.png) | Generate Implicit Steps | Assembly | Create a sequence of implicit dynamics steps |
| ![E](cae_model_tools/icons/explicit_steps.png) | Generate Explicit Steps | Assembly | Create explicit dynamics steps with a mass-scaling target |
| ![RP](cae_model_tools/icons/rename_rp.png) | Rename Part Reference Point | Part | Name the displayed part's reference point after the part |
| ![J](cae_model_tools/icons/create_job.png) | Create Model Job | Assembly | Create a job for the active model |
| ![Mesh](cae_model_tools/icons/mesh_all.png) | Mesh All Parts | Part, Assembly | Seed and mesh part definitions across the active model |
| ![Clip](cae_model_tools/icons/clip_bcs.png) | Move Clips to Targets | Assembly | Generate displacement BCs from numbered assembly set pairs |

### Generate Implicit Steps and Generate Explicit Steps

Enter the **number of steps**. A count of three produces `Initial → Step-1 → Step-2 → Step-3`. The sequence is inserted immediately after Initial. Each step has the CAE default duration of 1 model time unit. The first generated step starts preselected field and history output at a time interval of 0.02. The commands check for existing step and output-request names before creating anything.

- **Implicit** uses nonlinear geometry, ramp loading, unsymmetric matrix storage, a maximum of 100,000 increments, an initial increment of 0.0001 and a minimum increment of 1e-13.
- **Explicit** uses improved time-increment estimation and semi-automatic mass scaling over the whole model at the beginning of each generated step. Only elements below the target stable increment are scaled. The dialog's positive time increment controls that target. The original macro always used 1e-5, which is the dialog default.

### Rename Part Reference Point

Display the part in the Part module and click **Rename Part Reference Point**. For a part named `DoorPanel`, the feature becomes `RP_DoorPanel`. The command uses the reference-point feature named `RP`, or the sole reference point if it already has another name. It reports ambiguous selections and occupied destination names. Running it again on the renamed point leaves its name as it is.

### Create Model Job

Click **Create Model Job** to create an analysis job with the active model's name. The macro settings include one CPU, zero GPUs, 90 percent memory, single explicit and nodal output precision, and ODB results. An existing job with the same name is reported. Review or submit the created job from Job Manager.

### Mesh All Parts

Enter **Surface part seed size** and **Solid part seed size** in model length units. For example, choose 5 and 1 to give panel parts a coarser global mesh than solid seal parts. The command processes each part definition once, including parts with no instances. Dependent instances inherit the part mesh. Independent instance meshes are managed in Assembly.

Parts containing any cells use the solid size throughout. Shell-only and wire-only parts use the surface size. The original macro's deviation and minimum-size factors are both 0.1. Local edge seeds and the part's element types and meshing controls still apply. A global seed is a target size.

Existing meshes are skipped by default. Select **Replace existing native part meshes** to delete and regenerate them at the new sizes. Save the model before using replacement when node labels, node-based sets or existing mesh edits matter. Orphan-only parts, mixed meshes with unassociated elements and parts without meshable edges are skipped. Inspect the message area for part names, element counts and skips. If a part cannot mesh, the command continues with the remaining parts and reports the failures together. An unsuccessful replacement can leave that part partially meshed or unmeshed. Correct its mesh controls and retry.

### Move Clips to Targets

1. Create assembly node sets such as `CLIP_1`, `CLIP_7`, `PANEL_1` and `PANEL_7`. For an unambiguous point-to-point move, use one node in each set.
2. In Assembly, click **Move Clips to Targets**. Select the source family, target family, motion step and amplitude in one dialog. `CLIP`, `PANEL`, `Step-1` and `Amp-1` are selected when available. **Create smooth ramp** generates a step-time amplitude that goes from zero to one over the selected step duration.
3. Click **OK**. The tool discovers the matching numeric suffixes, including gaps, and creates one BC per pair. Both families must contain the same indices. Unmatched sets, empty node selections, ambiguous numbers or occupied BC names are reported before any BC is created. The message area lists the pairs and global displacement vectors.

For `CLIP_7`, the BC name is `CLIP_7_moveBC`. It locks global U1, U2 and U3 in Initial, leaves rotations free, and prescribes the vector **initial target coordinates minus initial source coordinates** in the selected step. As in the macro, the first node of each set defines the offset and all nodes in the source set receive that displacement. A moving target does not update the prescribed path. A user-supplied amplitude scales the vector; use an amplitude ending at one to reach the initial target location.

The motion command accepts general static, implicit dynamics and explicit dynamics steps. Explicit needs a continuous displacement history across step boundaries. The original macro's BC type is supported by both Standard and Explicit. [Abaqus boundary conditions](https://docs.software.vt.edu/abaqusv2025/English/SIMACAEPRCRefMap/simaprc-c-boundary.htm)

## Verification

The original `generateClipBC` macro was also exercised in CAE 2026 using its expected names (`CLIP_1`, `PANEL_1`, `Amp-1`). It created the BC and wrote the input deck for both implicit dynamics and explicit dynamics.

Abaqus/CAE 2026 tests checked the Part and Assembly button lists after switching modules, step order and output requests, reference-point renaming, job creation, shell and solid seeding, and replacement of a native mesh. In a small elastic-solid test, separate Standard implicit dynamics and Explicit jobs used the generated BC with a smooth ramp. The requested global translation was (0.01, 0.02, 0.03). The last ODB frame from each job matched all components within 1e-8 model length units. Validation used a test model; project geometry, contacts and existing restraints require their own checks.
