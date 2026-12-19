// Copyright 2026 POSIM contributors
// SPDX-License-Identifier: Apache-2.0

#include <math.h>
#include <stdio.h>
#include <string.h>

#include "tetherdyn.h"

static int check_twist_trip(void)
{
  TetherConfig config = tether_default_config();
  config.spacing = 4.0;
  config.max_twist = 1.0;
  TetherInput input = {.end = {4.0, 0.0, 0.0}, .rotation = {1.0, 0.0, 0.0, 0.0}, .dt = 0.002};
  TetherCable * line = tether_create(config, input);
  if (!line)
  {
    return 0;
  }

  const double angles[] = {0.75, 0.85, 1.05};
  TetherOutput step;
  int ok = tether_set_water_level(line, 1.0);
  for (int i = 0; i < 3; ++i)
  {
    input.rotation[0] = cos(angles[i] / 2);
    input.rotation[1] = sin(angles[i] / 2);
    tether_step(line, &input, NULL, 0, &step);
    const TetherTwistStatus state = tether_twist_status(step.twist, config.max_twist, 0.8);
    printf(
      "%.2f rad, warning %d, event %s\n", step.twist, state.warning,
      step.event[0] ? step.event : "none");
    ok = ok && fabs(step.twist - angles[i]) < 1e-10 && state.warning == (i >= 1) &&
         strcmp(step.event, i == 2 ? "twist" : "") == 0 && tether_last_duration(line) == input.dt;
  }
  tether_step(line, &input, NULL, 0, &step);
  ok = ok && strcmp(step.event, "twist") == 0 && tether_last_duration(line) == 0.0;
  tether_destroy(line);
  return ok;
}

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
  return ok && check_twist_trip() ? 0 : 1;
}
