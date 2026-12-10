#!/usr/bin/env bash
set -eo pipefail

bundle=$(cd "$(dirname "$0")/.." && pwd)
: "${POSIM_SDK:?Set POSIM_SDK to the native macOS Gazebo/ROS SDK prefix.}"
: "${POSIM_OVERLAY:?Set POSIM_OVERLAY to the candidate system plugin and WGPU dependency prefix.}"
: "${OCULUS_WORK_DIR:?Set OCULUS_WORK_DIR to the directory prepared by build-macos.sh.}"
: "${POSIM_SOURCE:?Set POSIM_SOURCE to the AgnosticSonar source checkout.}"
world=${1:?world name}
mode=${2:?stock, diagnostic or material}
export ROS_DOMAIN_ID=${3:?isolated numeric ROS domain}
out=${4:?new output directory}
test -f "$bundle/worlds/$world.sdf"
case $mode in
    stock|diagnostic|material) ;;
    *) exit 2 ;;
esac
mkdir -p "$out"
out=$(cd "$out" && pwd)
test -z "$(ls -A "$out")" || { echo "Output directory must be empty: $out" >&2; exit 2; }
lib="$OCULUS_WORK_DIR/$mode-install/lib/multibeam_sonar"
test -r "$lib/libmultibeam_sonar.dylib"
export ROS_LOG_DIR="$OCULUS_WORK_DIR/ros-logs/$world-$mode" GZ_HOMEDIR="$OCULUS_WORK_DIR/gz-home/$world-$mode" ROS_HOME="$OCULUS_WORK_DIR/ros-home/$world-$mode"
mkdir -p "$ROS_LOG_DIR" "$GZ_HOMEDIR" "$ROS_HOME"
export GZ_PARTITION="oculus_${world}_${mode}_${ROS_DOMAIN_ID}_$$"
export GZ_SIM_RESOURCE_PATH="$bundle/assets:${GZ_SIM_RESOURCE_PATH:-}"
export GZ_SIM_SYSTEM_PLUGIN_PATH="$POSIM_OVERLAY/lib/multibeam_sonar_system:$POSIM_SDK/lib/gz-sim-10/plugins"
export GZ_CONFIG_PATH="$POSIM_SDK/share/gz"
export GZ_RENDERING_PLUGIN_PATH="$POSIM_SDK/lib"
export GZ_RENDERING_RESOURCE_PATH="$POSIM_SDK/share/gz/gz-rendering"
export OGRE2_RESOURCE_PATH="$POSIM_SDK/lib/OGRE-Next:$POSIM_SDK/share/OGRE-Next"
export GZ_SIM_RENDER_ENGINE=ogre2 ROS_LOCALHOST_ONLY=1 RMW_IMPLEMENTATION=rmw_fastrtps_cpp
export FASTDDS_DEFAULT_PROFILES_FILE="$POSIM_SOURCE/gazebo/posim_gz_multibeam_sonar/multibeam_sonar/config/fastdds_macos_local.xml"
export WGPU_BACKEND=metal POSIM_SONAR_COMPUTE_BACKEND=wgpu
export DYLD_LIBRARY_PATH="$lib:$POSIM_OVERLAY/lib:${CV_BRIDGE_PREFIX:+$CV_BRIDGE_PREFIX/lib:}$POSIM_SDK/lib:${DYLD_LIBRARY_PATH:-}"
subscriber_mode="$mode"
if [[ $mode == material ]]; then
    : "${POSIM_OCULUS_MATERIAL_MAP_FILE:?Provide the calibrated map matching this world.}"
    test -r "$POSIM_OCULUS_MATERIAL_MAP_FILE"
    subscriber_mode=diagnostic
fi
if [[ $mode == diagnostic || $mode == material ]]; then
    export POSIM_OCULUS_BOUNDARY_DIR="$out"
else
    unset POSIM_OCULUS_BOUNDARY_DIR
fi
"$POSIM_SDK/bin/python" "$bundle/scripts/run-owned.py" "$POSIM_SDK/bin/python" "$bundle/scripts/sample_ros.py" "$out" "$subscriber_mode" "$POSIM_SDK/bin/ruby" "$POSIM_SDK/bin/gz" "$bundle/worlds/$world.sdf"
