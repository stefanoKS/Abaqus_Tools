# Vector projection in Plot Motion and Reactions

[日本語](vector-projection.ja.md) · [Download A4 PDF](../output/pdf/vector-projection-en.pdf)

## What does the plotted component measure?

A door rotating about a tilted hinge has rotation components in several global directions. To read the rotation about the pin, choose the hinge coordinate system (CSYS) and the local axis along the pin. The same calculation gives displacement or reaction force along a guide, or reaction moment about a shaft.

![Vector v and its perpendicular projection onto axis e](projection.svg)

Express the measured vector **v** and the target direction **d** in global XYZ. Normalize the nonzero direction to get **e = d / |d|**. The graph uses the signed scalar **s** below. The teal arrow represents the projected vector **s e**.

> **s = v · e = v₁ e₁ + v₂ e₂ + v₃ e₃**

Here the subscripts denote global components. A vector parallel to the positive axis gives its full magnitude, a perpendicular vector gives zero, and reversing the axis changes the sign. To obtain the complete vector in a local Cartesian frame, take the dot product with each local unit axis in turn. The component suffix in CAE selects one of those three results.

### Worked example with an inclined axis

Suppose local Z points from (0, 0, 0) toward (3, 4, 0). The direction has length 5, so **e = (0.6, 0.8, 0)**. The table uses illustrative values in a model with mm and N. The force calculation is **30 × 0.6 + 40 × 0.8 + 12 × 0 = 50 N**.

| Quantity at one reference point | Global vector (X, Y, Z) | Along local Z |
| --- | --- | --- |
| U · displacement | (2, 6, 0) mm | U3 = +6 mm |
| RF · reaction force | (30, 40, 12) N | RF3 = +50 N |
| UR · rotation | (−0.06, −0.08, 0) rad | UR3 = −0.10 rad |
| RM · reaction moment | (−30, −40, 10) N·mm | RM3 = −50 N·mm |

## Set up a curve in Abaqus/CAE

1. Open the ODB in **Visualization → Plot Motion and Reactions**. Choose a time-domain step and check the node sets for your reference points (RPs). Use one single-node set per RP to compare their curves.
2. For **force versus deflection** along a guide’s local X, choose **X axis = U1** and **Y axis = RF1**. For **moment versus rotation** about a hinge’s local Z, choose **X axis = UR3** and **Y axis = RM3**.
3. Select the guide or hinge CSYS in **both Frame dropdowns**. The X and Y dropdowns control the horizontal and vertical graph axes. Component suffixes 1, 2 and 3 select local X, Y and Z. If the datum is missing, create a fixed Cartesian CSYS in Visualization and reopen the tool.
4. Choose **One curve per set** to compare RPs. **Combine selected nodes** counts each unique node once, averages U and UR, and sums RF and RM. In the worked example, checking both **Invert X** and **Invert Y** displays the rotation/moment point at (+0.10 rad, +50 N·mm).

### Reading a hinge moment

Projection gives the component of the recorded moment at its existing reference point. For the resultant moment about a different point **O** on the hinge, each offset reaction force contributes a moment as well. For example, a 10 N force along +Y applied 50 mm from O along +X contributes +500 N·mm about +Z, even when the nodal RM is zero.

> **Moment about the hinge axis = e · Σ [RM[i] + (r[i] − r[O]) × RF[i]]**

The vector **r[i] − r[O]** points from O to the force application point. The tool sums the recorded RM components. Calculate any required force-arm contribution separately using consistent positions, forces and units.

### Rotation and output checks

The tool holds the projection axis fixed throughout the step. For rotation about a single fixed hinge axis, projected UR gives the signed hinge angle in radians. For finite rotations about changing axes it gives a component of the reported rotation vector. Extracting a joint angle in that case requires the bodies’ relative orientations and a specified rotation convention.

Projection needs all three global components of each selected nodal **field output** at the chosen nodes. X and Y are paired at the same saved frame. When exporting a rotation curve to Excel, an X interval of **0.0174533 rad** samples approximately every **1°**. [Abaqus documentation on nodal output directions](https://docs.software.vt.edu/abaqusv2026/English/SIMACAEOUTRefMap/simaout-c-dboutput-nodaloutput.htm)

**Hinge-angle check.** With local Z aligned to (0.008727, 0.064529, 0.997878) and global UR equal to (−0.001523, −0.011263, −0.174163) rad, the dot product is approximately −0.174533 rad (−10°). **Invert X** displays this closing rotation at +0.174533 rad.
