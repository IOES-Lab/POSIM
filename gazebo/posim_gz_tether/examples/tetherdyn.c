// Copyright 2026 POSIM contributors
// SPDX-License-Identifier: Apache-2.0

#include <math.h>
#include <stdio.h>

#include "tetherdyn.h"

int main(void)
{
  TetherConfig config = tether_default_config();
  config.anchor[2] = -5.0;
  config.spacing = 0.25;
  TetherInput input = {.end = {4.0, 0.0, -5.0}, .rotation = {1.0, 0.0, 0.0, 0.0}, .dt = 0.002};
  TetherCable * line = tether_create(config, input);
  if (!line)
  {
    return 1;
  }

  TetherOutput step;
  for (int i = 1; i <= 500; ++i)
  {
    input.end[0] = 4.0 + 0.1 * i * input.dt;
    tether_step(line, &input, NULL, 0, &step);
    if (step.event[0])
    {
      fprintf(stderr, "Step %d stopped: %s\n", i, step.event);
      tether_destroy(line);
      return 1;
    }
  }

  size_t count;
  const TetherVec * nodes = tether_nodes(line, &count);
  const TetherTwistStatus twist = tether_twist_status(step.twist, config.max_twist, 0.8);
  printf(
    "%zu nodes, %.3f m deployed, %.3f N at guide, twist warning %d\n", count, step.length,
    step.anchorLoad, twist.warning);
  const int ok = count > 1 && nodes[0][2] == config.anchor[2] &&
                 fabs(nodes[count - 1][0] - input.end[0]) < 1e-8 && isfinite(step.anchorLoad) &&
                 step.length > config.initial_length && !twist.warning;
  tether_destroy(line);
  return ok ? 0 : 1;
}
