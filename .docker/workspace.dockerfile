# PR-only dependency base: POSIM 1.2.0 at dd5ae40496fee61f13dcd6cc3a136f12411cbd36.
# Keep the digest in sync with the reviewed input hash in docker-amd64.yml.
FROM ioeslab/posim@sha256:aac957a156cf5c9548bd92d8d295f209218f2a5152df8d4d7ba2d9127c97b263 AS base

# Keep the release's companion repositories. Replace the whole POSIM checkout
# and remove every workspace output before rebuilding as the original user.
FROM base AS workspace-amd64
WORKDIR /opt/posim_ws
RUN test "$PWD" = "$POSIM_WS" && rm -rf build install log src/posim
COPY . src/posim

FROM base AS workspace-arm64
WORKDIR /home/docker/posim_ws
RUN test "$PWD" = "$POSIM_UNDERLAY" && rm -rf build install log src/posim
COPY --chown=docker:docker . src/posim
USER docker

FROM workspace-${TARGETARCH}
ARG ROS_DISTRO=lyrical
RUN rustc --version && cargo --version && \
    . "/opt/ros/${ROS_DISTRO}/setup.sh" && \
    . "$POSIM_MAVROS_OVERLAY/install/setup.sh" && \
    . "$POSIM_RVIZ_OVERLAY/install/local_setup.sh" && \
    MAKEFLAGS="-j2" CMAKE_BUILD_PARALLEL_LEVEL=2 \
      colcon build --merge-install --executor sequential --symlink-install

RUN . "$PWD/install/setup.sh" && \
    test "$(ros2 pkg prefix mavros)" = "$POSIM_MAVROS_OVERLAY/install" && \
    python3 src/posim/extras/mavros/test_library_selection.py \
      "$POSIM_MAVROS_OVERLAY/install" && \
    test -s install/lib/posim_gz_tether/libTetherSystem.so

USER root
