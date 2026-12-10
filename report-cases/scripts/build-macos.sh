#!/usr/bin/env bash
set -eo pipefail

bundle=$(cd "$(dirname "$0")/.." && pwd)
rev=e0ef55a24a9ddd1c1d3a51b34102baf6fc6d4eba
pkg=gazebo/posim_gz_multibeam_sonar/multibeam_sonar
: "${POSIM_SOURCE:?Set POSIM_SOURCE to the AgnosticSonar source checkout.}"
: "${OCULUS_WORK_DIR:?Set OCULUS_WORK_DIR to a fresh build directory.}"
: "${POSIM_OVERLAY:?Set POSIM_OVERLAY to the installed candidate dependency prefix.}"
: "${POSIM_SDK:?Set POSIM_SDK to the native macOS Gazebo/ROS SDK prefix.}"
mkdir -p "$OCULUS_WORK_DIR"
for mode in stock diagnostic material; do
    src="$OCULUS_WORK_DIR/source-$mode"
    test ! -e "$src"
    mkdir -p "$src"
    git -C "$POSIM_SOURCE" archive "$rev" "$pkg" | tar -xf - -C "$src"
    if [[ $mode == diagnostic || $mode == material ]]; then
        (cd "$src" && git apply "$bundle/scripts/diagnostic.diff")
    fi
    if [[ $mode == material ]]; then
        (cd "$src" && git apply "$bundle/scripts/material-override.diff")
    fi
    "$POSIM_SDK/bin/cmake" -S "$src/$pkg" -B "$OCULUS_WORK_DIR/$mode-build" -G Ninja \
        -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF -DCMAKE_INSTALL_PREFIX="$OCULUS_WORK_DIR/$mode-install" \
        -Dwgpu_vendor_DIR="$POSIM_OVERLAY/share/wgpu_vendor/cmake" \
        -Dposim_interfaces_DIR="$POSIM_OVERLAY/share/posim_interfaces/cmake" \
        -DPython3_EXECUTABLE="$POSIM_SDK/bin/python" "${@}"
    "$POSIM_SDK/bin/cmake" --build "$OCULUS_WORK_DIR/$mode-build" --target install -j 4
done
