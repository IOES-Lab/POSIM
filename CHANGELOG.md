# Changelog

Record changes under **Unreleased** as they land. Move those entries to a
versioned section and add the publication date when that version ships.

## Unreleased

### Changed

- Remove unused `cv_bridge`, `image_transport`, `pcl_conversions` and
  `posim_interfaces` dependencies from `multibeam_sonar`, and declare the
  OpenCV and Eigen dependencies it uses.

## 1.2.0 - 2026-12-16

[Release notes and migration guide](docs/releases/v1.2.0.md).

### Changed

- Apply `sensorGain` to echo amplitude on CPU, WGPU and CUDA in the ray-grid
  model and on WGPU in the second receive model. The default and both shipped
  sonar models use unity gain.
- Remove the whole-matrix normalization from beam correction in the ray-grid
  model, leaving unit on-axis gain. The derived rise for the P900's 512-beam
  fan is about 27.6 dB.
- Apply the same periodic Hamming window to the CUDA and WGPU beam spectra in
  the ray-grid model.
- Require WGPU for a positive `receiveDirectivityBeamWidth`. CPU rejects the
  setting during sensor load. CUDA rejects the model during initialization.
  With `auto`, the sensor starts only if WGPU initializes successfully.

### Fixed

- Use the same cosine incidence law for CPU echo amplitude as WGPU and CUDA.
- Respect `raySkips` in CPU ray-grid calculations. With the default stride of
  10, CPU now samples rows 0, 10, 20 and so on, as CUDA and WGPU do.
- Preserve the 1.0.1 C++ sonar input layout and the argument order at the
  C++ and Rust boundary so existing clients pass the intended values.
- Use the same signed ROS 2 Lyrical package snapshot for native Ubuntu,
  WSL 2 and Docker installations. It supplies MAVROS 2.16.0 and RViz 15.2.6
  for the bundled fixes.
- Prevent a Fast DDS discovery deadlock in the Docker images when removing
  timers while other callbacks are running.

### Build and publication

- Skip image builds for main-branch pushes that change only the website
  or the root README files. Adding a label other than `release-candidate`
  no longer cancels a running Docker check.
- Keep Docker builds separate until publication. Check both architectures
  against the same run and prevent conflicting writes to a commit tag.
- Use `actions/upload-artifact@v7` for image test results and build receipts.

### Migration

- Replace `receiveBeamWidth` with `receiveDirectivityBeamWidth`, `receiveGain`
  with `sensorGain`, and `blazingSonarImage` with the CUDA-only
  `randomizeSpeckleNoise`. The previous names work in 1.2.0 with a warning and
  will be removed in the release after 1.2.0. If an old and new name in the same
  sensor have different parsed values, the sensor fails to load and the log
  shows both values. Keep the new name and delete the old one.
- Recalibrate thresholds that use raw sonar data or CSV logs. The display still
  normalizes each frame to its maximum. The release notes give the derived
  beam-count, CPU gain and incidence, and CUDA window terms.

## 1.0.1 - 2026-11-14

[Read the release notes](docs/releases/v1.0.1.md).

### Fixed

- Prevent a Fast DDS 3.6.2 participant shutdown crash in both Docker images by
  joining the TypeLookup worker before releasing its reply writer and history.
- Restore Wave Sim model/library paths and the terrain resource overlay in fresh
  Apple Silicon RDP desktop sessions.
- Preserve the active Ogre2 material when dynamic geometry buffers change, and
  unmap persistent vertex buffers before releasing them in gz-rendering and Wave Sim.
- Build and select the pinned rendering corrections in the normal Ubuntu/WSL
  installer and both Docker architectures, retaining ROS-owned libraries.
- Give the corrected renderer priority after sourcing ROS underlays, including
  when an RDP session already contains its library paths.
- Retain APT package indexes after Wave Sim installation so the next native
  workspace dependency step can find its packages.
- Exclude standalone renderer tests from colcon package discovery and resolve
  their Wave Sim library dependencies during native linking.

### Changed

- Run AMD64 Docker builds on GitHub-hosted Ubuntu 26.04, alongside the existing
  GitHub-hosted ARM64 builds. All POSIM workflows now use GitHub-hosted runners.
- Pin the image builder versions and remove persistent-server image pruning.
- Make Docker Hub's `latest` follow the latest published GitHub release.
  Main-branch builds publish immutable commit tags without updating `latest`.

### Added

- Versioned Docker publication that verifies the release commit in both
  architectures and aliases its existing image digest without rebuilding.
- Automatic GitHub and Docker release publication after a labeled release
  candidate is merged and its final commit passes CI.
- Reuse the candidate's tested AMD64/ARM64 image after merging when the complete
  source tree is identical. Preserve its digest and actual build revision;
  rebuild when the source differs or the candidate image or receipt is missing.
- A Draft follow-up release candidate when CI fails, with the failed runs linked
  for review. Repeated notifications reuse the existing PR; no PR is approved
  or merged automatically.
- A graphical overview in all eight language editions of the project README.

### Tests

- Exercise concurrent ROS participant creation and teardown with the corrected
  Fast DDS library selected by the installed workspace.
- Exercise material transitions and the installed renderer in image acceptance tests.

## 1.0.0

First stable release of POSIM, the Platform for Ocean Simulation.
[Read the release notes](docs/releases/v1.0.0.md).

### Added

- Ocean worlds, Wave Sim surface waves, uniform and stratified currents,
  terrain, and underwater rendering for maritime robotics simulation.
- REXROV, BlueROV2, Slocum glider and WAM-V examples with ROS 2 control and
  observation interfaces.
- Shallow BlueROV2 inspection and WAM-V buoy-course tutorials, with camera,
  optional sonar or lidar, configured RViz views and QGroundControl video.
- Shared underwater appearance for sensor cameras and the shallow tutorial's
  Gazebo view, including marine snow and gentle Wave Sim surfaces.
- Marine GNSS input for all three BlueROV2 ArduSub profiles, with submerged
  no-fix behavior, reacquisition and altitude/velocity conversion.
- Underwater camera, sea pressure, DVL, USBL, marine GNSS and multibeam sonar
  models. Sonar supports CPU, WGPU and CUDA where the selected platform and
  toolchain support them.
- Documentation in eight languages for installation, first simulations,
  sensor recording, plugin integration and custom models, with tutorial captures
  and links to the separate REXROV control example.

### Runtime

- ROS 2 Lyrical and Gazebo Jetty on Ubuntu 26.04, with AMD64 and ARM64 Docker
  recipes. Windows uses WSL 2, and Apple Silicon uses Docker with RDP.
- ArduSub and ArduRover SITL 4.7.2. Lockstep sensor interpolation preserves
  the Gazebo physics timestep, and the WAM-V example uses MAVROS vision pose
  and speed with all arming checks enabled.
- Scoped MAVROS Router, QGroundControl video and Ogre2 Terra corrections
  for the documented dependency versions.
- An isolated RViz 15.2.6 overlay in the Ubuntu/WSL installer and both Docker
  images stops updates after accepted close and releases view-owned ROS resources
  during shutdown. Cancel keeps updates running; system RViz packages are unchanged.
- QGroundControl 5.1.5 in both Docker images, with verified archive checksums.
- A smaller calm-wave grid reduces rendering work in ocean demos. Local QGC
  streams send a keyframe for every image to reduce video startup and recovery
  delays at low simulation frame rates.
