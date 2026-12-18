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

Select the rows with relative X between −35.45 and −9.44 m and relative Y between
204.04 and 225.15 m, including both limits. Sort both axes in ascending order
and pivot the draft column into a table. The first row gives the 53 X coordinates
and the first column gives the 43 Y coordinates. This selection has all 2,279
samples, with draft from 0.78 to 3.64 m. No gaps were filled. The generator
rejects missing samples. The CSV has SHA-256
`ae6428b97434e42a6802559405d105cdfe8a578a8a811b86b6589fc09f9d21e0`.

The Gazebo origin is at source coordinates (−22.45, 214.60) m on the water
surface. The generator preserves the measured grid spacing, negates draft to
obtain world Z, and joins adjacent samples with two downward-facing triangles
per cell. Rendering and collision use the same 4,368 triangles. The guide,
BlueROV2 survey route, sonar returns and tether behavior are simulated.
