# MOSAiC ice draft, 5 May 2020

`draft.csv` contains a spatial subset of the PANGAEA dataset by Philipp Anhaus,
Stefanie Arndt, Christian Katlein, Daniela Krampe, Benjamin Allen Lange, Ilkka
Matero, Julia Regnery, Jan Rohde, Martin Schiller and Marcel Nicolaus (2024),
[Multi-beam sea-ice draft from remotely operated vehicle (ROV) surveys during the MOSAiC expedition 2019/20, version 2.0](https://doi.org/10.1594/PANGAEA.971872).
The data and derived ice geometry are licensed under
[Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/).
Keep this attribution with redistributions and describe any further changes.

## Reproducing the crop

Download [PS122_3_39_20_20200505_ROV_MULTIBEAM_v1_new.tab](https://download.pangaea.de/dataset/971872/files/PS122_3_39_20_20200505_ROV_MULTIBEAM_v1_new.tab).
The source file has SHA-256
`86e8bd92e921943d6a3e3d4f196b1bbb4bdf5dfe697ce9f31279c9ad3e296389`.

Select the rows with relative X between −46.89 and 2.00 m and relative Y between
189.92 and 239.16 m, including both limits. Sort both axes in ascending order
and pivot the draft column into a table. The first row gives the 99 X coordinates
and the first column gives the 99 Y coordinates. This selection has all 9,801
samples, with draft from 0.44 to 5.31 m. No gaps were filled. The generator
rejects missing samples. The CSV has SHA-256
`f66a60123f550273efc4efd49f37ae602e4e4aaef9fa5ddd6fe0f5a66ed4d9e9`.

The Gazebo origin is at source coordinates (−22.45, 214.60) m on the water
surface. The generator preserves the measured grid spacing, negates draft to
obtain world Z, and joins adjacent samples with two downward-facing triangles
per cell. Rendering and collision use the same 19,208 triangles. The surface normals average local slopes for shading. The illustrative
texture darkens deeper areas and adds fine grain. It does not alter the
measured elevations or represent measured optical properties. The guide,
BlueROV2 survey route, sonar returns and tether behavior are simulated.
