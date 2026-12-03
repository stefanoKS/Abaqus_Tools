# CAE Model Tools

**English** | [日本語](README.ja.md)

Sixteen toolbox buttons for Abaqus/CAE model preparation and results. The Part toolbox includes **Import STEP Part with CSYS** and a shortcut to **Tools → Reference Point**. The STEP importer also appears directly under **Plug-ins**. The other model tools are under **Plug-ins → Model Tools**. Tested on Windows with Abaqus/CAE 2026.

Hover over any of the 16 toolbox icons to read its explanation in both English and Japanese. The CAE interface language appears first. In Japanese CAE, the plug-in menu is **プラグイン → モデルツール**. The language links above switch this guide independently of CAE.

## Install or update

1. On Windows, save [install.cmd](https://github.com/stefanoKS/Abaqus_Tools/raw/refs/heads/main/install.cmd) to your PC. If you have an older installer, replace it with this version once.
2. Double-click **install.cmd**. It downloads the current `main` branch from GitHub and installs both plug-ins for your Windows account. Double-click the same file for future updates. It uses Windows PowerShell and works without Git or administrator access.
3. Start a new Abaqus/CAE session and switch to **Part**. Click the cube-and-axes side icon or choose **Plug-ins → Import STEP Part with CSYS...**. Choose a folder, click **Continue**, check the STEP files, then click **Import**. Each file becomes one part. Supplemental coordinate systems become part datum features such as `CSYS_Door`. Files without a CSYS import as geometry only.

For offline installation or a specific revision, download the full ZIP on a connected machine, extract it, and run `install.cmd --local` from the extracted folder. Keep the `windows`, `cae_model_tools` and `nx_step_part` folders together.

For manual installation, copy both plug-in folders into `%USERPROFILE%\abaqus_plugins\` (or `%HOME%\abaqus_plugins\` when HOME is set). To check a missing STEP icon, look for `nx_step_part\nx_step_part_plugin.py` and `step_part.png` alongside it in that location. The side icon appears in Part. The menu command is available in Part and Assembly. To uninstall, close CAE and remove the corresponding plug-in folder. [Abaqus plug-in search locations](https://docs.software.vt.edu/abaqusv2026/English/SIMACAECAERefMap/simacae-c-plgregisterstored.htm)

### Japanese Windows paths

On Windows with Abaqus/CAE 2026, all 16 toolbox buttons loaded with kanji and spaces in the installation, user plug-in, and working folders. A batch import from `形状 入力` included STEP files with and without a CSYS. The Visualization tools plotted from `結果 データ\試験結果.odb` and exported to `出力 結果\荷重曲線.xlsx`. The exported sample values and an analysis input deck written in the working folder were verified.

Folder names and CAE object names follow separate rules. The STEP importer uses ASCII letters, digits, underscores and hyphens to build part names. An entirely Japanese filename such as `扉.stp` becomes `Part`, then `Part_2` if that name is taken. For predictable part and datum names, use a filename such as `Door.stp` inside your Japanese folder.

The native Material Library tab accepts kanji in the folder path. Give the **library file** a name such as `材料 保管\Seal_Materials.lib`. CAE 2026 discovers lowercase `.lib` files whose basename starts with an ASCII letter or underscore and contains only ASCII letters, digits and underscores. For example, `材料試験.lib` does not appear in the tab.

## Open Abaqus/CAE from a folder

Double-click `windows/explorer-menu/install-menu.cmd` to add **Open Abaqus/CAE here** to your Windows account. Right-click a project folder or the empty space inside it, then choose the command. On Windows 11, open **Show more options** if needed. CAE starts a new session in that folder. [English / 日本語 installation and removal guide (A4 PDF)](output/pdf/open-abaqus-cae-here.pdf)

## Commands

| Icon | Command | Module | Action |
| --- | --- | --- | --- |
| ![STEP part with coordinate axes](nx_step_part/step_part.png) | Import STEP Part with CSYS | Part toolbox, Part/Assembly menu | Import checked STEP files with optional part datum coordinate systems |
| ![I](cae_model_tools/icons/implicit_steps.png) | Generate Implicit Steps | Assembly | Create a sequence of implicit dynamics steps |
| ![E](cae_model_tools/icons/explicit_steps.png) | Generate Explicit Steps | Assembly | Create explicit dynamics steps with a mass-scaling target |
| ![Crosshair with plus](cae_model_tools/icons/create_rp.png) | Create Part Reference Point | Part | Start the built-in **Tools → Reference Point** command |
| ![RP tag with pencil](cae_model_tools/icons/rename_rp.png) | Rename Part Reference Point | Part | Name the displayed part's reference point after the part |
| ![Parts and pencil](cae_model_tools/icons/edit_parts.png) | Edit Multiple Parts | Part | Change the type or modeling space of checked parts |
| ![J](cae_model_tools/icons/create_job.png) | Create Model Job | Assembly | Create a job for the active model |
| ![Mesh](cae_model_tools/icons/mesh_all.png) | Mesh All Parts | Part, Assembly | Seed and mesh part definitions across the active model |
| ![Numbered sets](cae_model_tools/icons/empty_sets.png) | Create Numbered Empty Sets | Assembly | Reserve a numbered series of assembly sets for later selection |
| ![Numbered BCs](cae_model_tools/icons/empty_bcs.png) | Create Numbered Blank BCs | Load | Create suppressed Displacement/Rotation BCs for later editing |
| ![Copy BC settings](cae_model_tools/icons/copy_bcs.png) | Copy BC Properties | Assembly, Load | Apply one BC’s settings to checked BCs in a selected step |
| ![Clip](cae_model_tools/icons/clip_bcs.png) | Move Clips to Targets | Assembly | Generate displacement BCs from numbered assembly set pairs |
| ![Contact](cae_model_tools/icons/friction_properties.png) | Create Friction Properties | Interaction | Create contact properties F03, F07 and F09 |
| ![Materials](cae_model_tools/icons/library_sections.png) | Import Materials and Solid Sections | Property | Import checked library materials and create a same-name section for each |
| ![Plot](cae_model_tools/icons/plot_ur.png) | Plot Motion and Reactions | Visualization | Plot a pair of U, UR, RF or RM components |
| ![Excel](cae_model_tools/icons/export_ur.png) | Export Motion and Reactions to Excel | Visualization | Write a workbook sampled at a selected X interval |

### Edit Multiple Parts

Open **Part → Edit Multiple Parts** in the side toolbox. Each checkbox shows the part name, current type and modeling space. For example, check the desired `BODY_*` parts, set **Type** to **Discrete rigid**, leave **Modeling space** at **Keep current**, and click **OK**. The command edits the part definitions used by their assembly instances.

Available target types are **Deformable**, **Discrete rigid**, and **Eulerian**. CAE requires analytical rigid geometry to be created as such. You can also choose **3D**, **2D planar**, or **Axisymmetric** for compatible geometry. Changing modeling space can suppress original features. Changing a solid to discrete rigid changes its type only. Preparing its rigid surface mesh and reference point are separate operations. [Abaqus part properties](https://docs.software.vt.edu/abaqusv2026/English/SIMACAECAERefMap/simacae-c-prtcreatepart.htm)

The tool skips parts with an existing mesh on the part or an independent instance unless you check **Include meshed parts**. Abaqus can discard a mesh during an edit. If a conversion is incompatible, the tool reports the part name and CAE's reason, and continues with the other checked parts. The message area lists successful changes and any skipped or rejected parts.

### Create Numbered Blank BCs

In **Load**, click **Create Numbered Blank BCs**. Enter a base name and count and choose the creation step. For example, `WS_BC` and `3` create `WS_BC_1`, `WS_BC_2` and `WS_BC_3`. New BCs start suppressed, with all six components (U1–U3, UR1–UR3) unset.

The **Assembly set** and **Local CSYS** dropdowns are independent. Their defaults leave the region unassigned and use global axes. **Shared** applies one named set or coordinate system to the batch. **Numbered** substitutes the BC's station number for `{n}`. Use a consistent final number across your names, for example:

| BC | Assembly set | Datum on the placed part instance |
| --- | --- | --- |
| WS_BC_1 | WS_BASE_1 | CSYS_WS2_1 |
| WS_BC_2 | WS_BASE_2 | CSYS_WS2_2 |

For this example, choose **Numbered / WS_BASE_{n}** and **Numbered / Instance / CSYS_WS2_{n}**. Matching uses numeric suffixes, including zero-padded set names such as `WS_BASE_01`. The BC references the actual assembly set, which may still be empty. Populate it before using the BC. For an instance datum the BC uses the placed instance's axes. If the STEP importer added a second frame to each part, choose the separate **CSYS_WS2_{n}_2** series for that frame. Missing or duplicate matches for a requested link are reported before any links are written.

To link BCs you already created, enter their original base name, count and creation step, choose the desired links, and check **Fill missing links on existing suppressed blank BCs**. This fills only unassigned links on eligible displacement BCs with unset components. Active or configured BCs and existing links are preserved. Leave the checkbox clear to create only missing BC names.

To finish a BC in **BC → Manager**, click the red X at the left of its row to resume it, then double-click **Created**. If its region is still unassigned, click **Yes** to continue editing and use **Edit Region**. Check the displacement or rotation components you need and click **OK**. In **Initial**, checked components are fixed at zero. Choose an analysis step to prescribe a nonzero value. Keep unfinished BCs suppressed so CAE can write the analysis input. [Abaqus region editing guide](https://docs.software.vt.edu/abaqusv2026/English/SIMACAECAERefMap/simacae-t-lbihelptopicseditreg.htm)

### Copy BC Properties

In **Assembly** or **Load**, open **Copy BC Properties**. Choose a step and source BC, check one or more targets, then check the properties to copy and click **OK**. The property checklist starts empty. For example, to copy only the closing rotation from `WS_BC_1` to `WS_BC_2` through `WS_BC_12`, check **UR3**. Each target then uses that UR3 setting in its own coordinate system. A checked component that is free on the source also becomes free on the targets.

- **Region / set** assigns the source region to every target. This can be an assembly set, an instance set or a picked region. Several active BCs can then constrain the same nodes.
- **Coordinate system** assigns the source frame, including Global. Abaqus can report the same datum ID for different instances. In that case, choose the exact source frame in **Source CSYS owner**. Region and coordinate system apply across the entire BC history, even when you open the tool in a later step.
- **Components and amplitude** apply in the selected step and propagate under the usual Abaqus rules. Each component has its own checkbox. Other choices depend on the BC and step, including distribution with its field, fixed at current value, temperature degrees of freedom and buckling case.

Supported BC types are displacement/rotation, velocity, acceleration, temperature, pore pressure and electric potential. Targets must have the same type and must either all be in their creation step with the source or all be in a later active step. A suppressed target returns to its suppressed state after the copy.

### Create Numbered Empty Sets

In **Assembly**, click **Create Numbered Empty Sets**. Enter a **Base name** and **Number of sets**. For example, `WS_BASE` and `3` create `WS_BASE_1`, `WS_BASE_2` and `WS_BASE_3` in **Assembly → Sets**. Existing names keep their members, so rerunning with a larger count fills in the missing numbers. To populate a set, open **Tools → Set → Manager**, select its name, click **Edit**, pick the members in the viewport and click **Done**.

To populate sets automatically, check **Link matching reference points (RP_<set name>)**. Enter `BODY` and `3` to put `RP_BODY_1` in `BODY_1`, `RP_BODY_2` in `BODY_2`, and `RP_BODY_3` in `BODY_3`. Any base name works. Matching ignores case and treats station `01` as `1`. The tool searches RP feature names on the assembly and its placed part instances. It creates missing sets, fills existing empty sets, and preserves populated sets. A missing RP or multiple matches for one requested station are reported before the batch changes any sets.

### Create Friction Properties

In **Interaction**, click **Create Friction Properties** and confirm the active model. The button creates **F03** with friction coefficient **0.3**, **F07** with **0.7**, and **F09** with **0.9**. Each uses constant isotropic penalty friction with an elastic slip tolerance of 0.005 times the characteristic surface dimension. Normal behavior uses hard contact, allows separation, and uses default constraint enforcement. Existing property names are skipped and listed in the message area. Choose the desired property when defining a contact interaction.

### Import Materials and Solid Sections

1. In **Property**, open the **Material Library** tab and select the library in its **Name** list.
2. Click **Import Materials and Solid Sections** in the left toolbox. Check one or more materials from that library and click **OK**.
3. Open **Materials** and **Sections** in the active model. Each checked library name identifies both a material and its **Solid → Homogeneous** section. For example, selecting **SPCC** creates the **SPCC** material and a section named **SPCC** that references it. Use **Assign Section** to apply the section to geometry.

If a material already exists in the model, its current definition is used. A matching section can be reused. A same-name section with a different type or material is reported before import. For a library on a new PC, copy its `.lib` file into `%USERPROFILE%\abaqus_plugins\` and start CAE again. On the new PC, use the same library file that supplied the materials on the original PC. [Abaqus material libraries](https://docs.software.vt.edu/abaqusv2026/English/SIMACAECAERefMap/simacae-c-prplibraryoverview.htm)

### Plot Motion and Reactions

[How vector projection works](docs/vector-projection.md) · [A4 PDF](output/pdf/vector-projection-en.pdf)

Open the ODB in **Visualization**. Click **Plot Motion and Reactions**, choose a time-domain step, and check one or more assembly or instance node sets. To compare reference points, check a single-node set for each RP and choose **One curve per set**. **Combine selected nodes** produces one curve using the union of all checked sets. A node in two sets counts once. Each axis uses the aggregation below. Numbered selections appear in natural order, such as BODY_1, BODY_2, …, BODY_10.

Choose a component and **Frame** independently for X and Y. Both frames default to **Global**, with **X = U2** and **Y = RF2**. For a tilted hinge, select its Cartesian CSYS for both frames, then choose **X = UR3** and **Y = RM3** to plot rotation and reaction moment along hinge Z. Suffixes 1, 2 and 3 select local X, Y and Z. For a force–displacement curve along local X, choose **U1** and **RF1** in that frame.

**Invert X** and **Invert Y** reverse the sign of each selected component independently, after projection. To display negative closing rotation and negative reaction moment as positive, check both. A reversal in the underlying motion or load still appears as a sign change. Axis titles and Excel headers show the minus sign, and the export dialog recalls the plot settings for that ODB.

The frame list includes Cartesian datums stored in the ODB and datums created in the current Visualization session. If the desired CSYS is absent, create a fixed Cartesian coordinate system in Visualization and reopen the tool. The projection is the signed dot product of the global nodal vector with the selected unit direction. The direction is held fixed throughout the step. For finite rotations, projected UR is a rotation-vector component converted from ODB radians to degrees on either plot or export axis. It gives the hinge angle for rotation about that fixed axis.

| Quantity | Value for the selected set | Units |
| --- | --- | --- |
| U, displacement | Mean nodal component | Length |
| UR, rotation | Mean nodal component | Degrees |
| RF, reaction force | Signed sum of nodal components | Force |
| RM, reaction moment | Signed sum of nodal components | Force × length |

For torque about a reference point, select its single-node set if the model reports the reaction there. Summing RM across several nodes only adds the recorded nodal moments. A resultant about a common origin would also require the moment arms of the reaction forces.

The plot uses saved nodal field output in ODB coordinates. It pairs the axes in the same frame, in step order, so unloading and changes at fixed X remain visible. Select nodes with rotational degrees of freedom for UR or RM, such as a beam node or a coupled reference point. The ODB must contain the selected components as nodal **field output** at matching times. Frames missing either selected field are skipped. Incomplete node coverage in a paired frame is reported. Each run creates one XY plot with an XY data object per curve. A local projection requires all three nodal field components of the selected vector.

### Export Motion and Reactions to Excel

Click **Export Motion and Reactions to Excel** in Visualization. Confirm the step, set and axes, enter a positive **X interval**, click **Continue**, then choose the output workbook. The export can be used directly or after plotting. It writes an Excel **.xlsx** file using the Abaqus Python runtime.

The default interval of **1** uses the units of X. For displacement in a millimetre model this gives one row per millimetre crossed. For **UR**, enter **1** to sample every degree or **0.5** for half-degree spacing. The grid is anchored at zero and extends in both directions. Between saved frames the tool interpolates Y and step time linearly. Loading and unloading crossings are exported separately, in time order. During a hold exactly on the grid, the final Y is also recorded if it changed. Off-grid endpoints are omitted. Choose a smaller interval to resolve a short excursion.

The **Samples** sheet defaults to **Group X/Y columns by node set**. With **One curve per set**, columns A/B contain the first set's X and Y, C/D contain the second set's X and Y, and so on. Each header includes the signed component and full set name. Each pair follows its own projected X grid in time order. Shorter curves leave blank cells at the bottom of their pair. **Combine selected nodes** exports one pair for the combined curve.

Clear **Group X/Y columns by node set** to export the stacked table with X, Y, step time and node set for every sample. **Transpose samples** works with either layout. For grouped data it puts each set's X and Y on consecutive rows, with samples across columns (up to 16,383 samples per curve). The **Selection** sheet records the ODB, step, sets, frames, axes, interval and sample counts.

The rotation and moment tools were checked against a solved Abaqus/Standard cantilever beam with a prescribed tip rotation of 0.1 rad. That 0.1 rad tip rotation corresponds to approximately 5.73° in the plot and export tools.

### Generate Implicit Steps and Generate Explicit Steps

Enter the **number of steps**. A count of three produces `Initial → Step-1 → Step-2 → Step-3`. The sequence is inserted immediately after Initial. Each step has the CAE default duration of 1 model time unit. The first generated step starts preselected field and history output at a time interval of 0.02. The commands check for existing step and output-request names before creating anything.

- **Implicit** uses nonlinear geometry, ramp loading, unsymmetric matrix storage, a maximum of 100,000 increments, an initial increment of 0.0001 and a minimum increment of 1e-13.
- **Explicit** uses improved time-increment estimation and semi-automatic mass scaling over the whole model at the beginning of each generated step. Only elements below the target stable increment are scaled. The dialog's positive time increment controls that target. The original macro always used 1e-5, which is the dialog default.

### Rename Part Reference Point

Display the part in the Part module and click **Rename Part Reference Point**. The rename takes effect immediately. For a part named `DoorPanel`, the feature becomes `RP_DoorPanel`. The command uses the reference-point feature named `RP`, or the sole reference point if it already has another name. It reports ambiguous selections and occupied destination names. Running it again on the renamed point leaves its name as it is.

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
