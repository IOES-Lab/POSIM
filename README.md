# POSIM v1.2.0 and the Oculus M1200d tank experiment

[Measurements and scientific results](comparison/README.md) · [The original paper](https://doi.org/10.3390/s25051516) · [Release preparation PR](https://github.com/IOES-Lab/POSIM/pull/86)

This archive accompanies the sonar release candidate at `e0ef55a24a9ddd1c1d3a51b34102baf6fc6d4eba`. It includes the published experimental plots and digitizations, all four executed Gazebo worlds, captured sonar inputs, native macOS ROS pings, twelve backend datasets, and the scripts used to regenerate the figures. Run `shasum -a 256 -c SHA256SUMS` in the extracted root to verify the experiment files.

| Directory | Contents |
| --- | --- |
| [measurements](measurements) | Published HF and LF figures, measured traces by range, original-figure cross-checks and attribution |
| [simulation](simulation) | Four SDF worlds, tank mesh, exact source inputs and stock Gazebo outputs |
| [backends](backends) | Apple Metal, CPU and NVIDIA CUDA calculations, complete mean-power images, center-beam pings, build and execution records |
| [comparison](comparison) | Peak tables, every profile, English figures, source-bag checks and reproduction commands |
