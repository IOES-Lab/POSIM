// Copyright 2026 POSIM contributors
// SPDX-License-Identifier: Apache-2.0

//! Move one end of a slack line and write the midpoint response as CSV.
use posim_gz_tether::{Config, Input, System};

fn main() -> Result<(), &'static str> {
    let ei = std::env::args()
        .nth(1)
        .and_then(|s| s.parse().ok())
        .ok_or("usage: slack EI_in_N_m2")?;
    let config = Config {
        ei,
        initial_length: 4.,
        max_length: 4.,
        spacing: 0.2,
        substep: 0.001,
        ..Config::default()
    };
    let mut pose = Input {
        end: [3., 0., 0.],
        rotation: [1., 0., 0., 0.],
        flow: [0.; 3],
        dt: 0.004,
        retrieve: false,
    };
    let mut line = System::create(config, &pose)?;
    println!("time_s,end_y_m,mid_y_m,mid_z_m,guide_N");
    for i in 1..=2500 {
        let t = i as f64 * pose.dt;
        pose.end[1] = 0.25 * (1. - (t * std::f64::consts::PI).cos());
        let step = line.advance(&pose, &[])?;
        if i % 5 == 0 {
            // Fixed length and no obstacles keep all 20 rest lengths equal.
            let mid = line.nodes()[10];
            println!(
                "{t},{},{},{},{}",
                pose.end[1], mid[1], mid[2], step.anchor_load
            );
        }
    }
    Ok(())
}
