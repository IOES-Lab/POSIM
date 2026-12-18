// Copyright 2026 POSIM contributors
// SPDX-License-Identifier: Apache-2.0

mod cable;
mod guard;
mod hull;
mod mesh;
mod winch;

use cable::{add, scale, sub, unit, Cable};
use guard::{self_contact, Twist};
use winch::{Winch, WinchConfig};
type V = [f64; 3];

#[repr(C)]
#[derive(Clone, Copy)]
pub struct Config {
    anchor: V,
    initial_length: f64,
    min_length: f64,
    max_length: f64,
    payout_on: f64,
    payout_off: f64,
    payout_speed: f64,
    reel_mass: f64,
    retrieve_speed: f64,
    retrieve_limit: f64,
    spacing: f64,
    substep: f64,
    diameter: f64,
    mass_per_m: f64,
    displaced_area: f64,
    density: f64,
    cd_normal: f64,
    cd_tangent: f64,
    added_mass: f64,
    ea: f64,
    end_stiffness: f64,
    end_damping: f64,
    ei: f64,
    gj: f64,
    friction: f64,
    max_tension: f64,
    max_twist: f64,
    max_wrap: f64,
    iterations: u32,
    floor_z: f64,
    resolve_self_contact: bool,
    hull_size: V,
    hull_offset: V,
}
#[repr(C)]
pub struct Cylinder {
    center: V,
    axis: V,
    radius: f64,
    half_height: f64,
}

#[repr(C)]
pub struct Input {
    end: V,
    rotation: [f64; 4],
    flow: V,
    dt: f64,
    retrieve: bool,
}

#[repr(C)]
#[derive(Default)]
pub struct Output {
    force: V,
    torque: V,
    length: f64,
    anchor_load: f64,
    payout_trigger: f64,
    peak: f64,
    strain: f64,
    twist: f64,
    wrap: f64,
    gap: f64,
    contacts: usize,
    mode: [u8; 12],
    event: [u8; 24],
    floor_load: f64,
    floor_drag: f64,
    self_load: f64,
    hull_load: f64,
}
pub struct System {
    config: Config,
    cable: Cable,
    winch: Winch,
    twist: Twist,
    tension: f64,
}
fn label<const N: usize>(slot: &mut [u8; N], s: &str) {
    slot[..s.len()].copy_from_slice(s.as_bytes());
}

impl System {
    fn new(c: Config, end: V) -> Result<Self, &'static str> {
        let winch = Winch::new(WinchConfig {
            initial_length: c.initial_length,
            min_length: c.min_length,
            max_length: c.max_length,
            payout_on: c.payout_on,
            payout_off: c.payout_off,
            payout_speed: c.payout_speed,
            reel_mass: c.reel_mass,
            retrieve_speed: c.retrieve_speed,
            retrieve_limit: c.retrieve_limit,
        })?;
        if ![
            c.spacing,
            c.substep,
            c.diameter,
            c.mass_per_m,
            c.displaced_area,
            c.density,
            c.ea,
            c.end_stiffness,
            c.max_tension,
            c.max_twist,
            c.max_wrap,
        ]
        .into_iter()
        .all(|x| x.is_finite() && x > 0.)
            || ![
                c.cd_normal,
                c.cd_tangent,
                c.added_mass,
                c.ei,
                c.end_damping,
                c.gj,
                c.friction,
            ]
            .into_iter()
            .all(|x| x.is_finite() && x >= 0.)
            || !c.anchor.into_iter().chain(end).all(f64::is_finite)
            || !(c.floor_z.is_finite() || c.floor_z == f64::NEG_INFINITY)
            || !(c.hull_size == cable::ZERO
                || c.hull_size.into_iter().all(|d| d.is_finite() && d > 0.)
                    && c.hull_offset.into_iter().all(f64::is_finite)
                    && (0..3).any(|k| 2. * c.hull_offset[k].abs() > c.hull_size[k] + c.diameter))
            || !(1..=64).contains(&c.iterations)
            || c.max_length / c.spacing > 100_000.
        {
            return Err("invalid tether configuration");
        }
        Ok(Self {
            winch,
            cable: Cable::new(&c, end)?,
            config: c,
            twist: Twist::default(),
            tension: 0.,
        })
    }

    fn step(
        &mut self,
        input: &Input,
        posts: &[Cylinder],
        out: &mut Output,
    ) -> Result<(), &'static str> {
        let c = &self.config;
        if !input
            .end
            .iter()
            .chain(&input.rotation)
            .chain(&input.flow)
            .all(|v| v.is_finite())
            || !input.dt.is_finite()
            || input.dt <= 0.
            || input.dt / c.substep > 10000.
            || posts.iter().any(|p| {
                !p.radius.is_finite()
                    || p.radius < c.diameter
                    || !p.half_height.is_finite()
                    || p.half_height <= 0.
                    || !p.center.iter().chain(&p.axis).all(|x| x.is_finite())
            })
        {
            return Err("invalid_input");
        }
        let start = *self.cable.x.last().unwrap();
        let steps = (input.dt / c.substep).ceil() as usize;
        let dt = input.dt / steps as f64;
        self.cable.hull = hull::Hull::new(c, input.rotation);
        self.winch.retrieve(input.retrieve);
        out.gap = f64::INFINITY;
        for j in 1..=steps {
            let held = self.winch.mode() == "hold";
            self.winch
                .step(dt, self.tension)
                .map_err(|_| "invalid_winch")?;
            if held && self.winch.mode() != "hold" {
                out.payout_trigger = self.tension;
            }
            let end = add(start, scale(sub(input.end, start), j as f64 / steps as f64));
            let load = self
                .cable
                .advance(c, input.flow, end, self.winch.length(), posts, dt);
            out.length = self.winch.length();
            if !load.anchor.is_finite()
                || !load.peak.is_finite()
                || !load.strain.is_finite()
                || !load.force.into_iter().all(f64::is_finite)
                || !self.cable.x.iter().flatten().all(|x| x.is_finite())
            {
                return Err("nonfinite");
            }
            self.tension = load.anchor;
            out.anchor_load += load.anchor / steps as f64;
            out.force = add(out.force, scale(load.force, 1. / steps as f64));
            out.contacts = out.contacts.max(load.contacts);
            out.wrap = out.wrap.max(load.wrap);
            out.floor_load += load.floor_load / steps as f64;
            out.floor_drag += load.floor_drag / steps as f64;
            out.self_load += load.self_load / steps as f64;
            out.hull_load += load.hull_load / steps as f64;
            out.torque = add(out.torque, scale(load.hull_moment, 1. / steps as f64));
            if load.hull_load >= c.max_tension || load.hull_overlap > 0.125 * c.diameter {
                return Err("hull_contact");
            }
            out.peak = out.peak.max(load.peak);
            out.strain = out.strain.max(load.strain);
            out.gap = out.gap.min(load.clearance);
            if load.clearance < -0.25 * c.diameter {
                return Err("penetration");
            }
            if load.peak >= c.max_tension {
                return Err("tension");
            }
            if load.wrap >= c.max_wrap {
                return Err("wrap");
            }
            // Keep the legacy trip by default. In contact mode a deeply
            // unresolved overlap still stops the simulation.
            let limit = if c.resolve_self_contact {
                0.75 * c.diameter
            } else {
                c.diameter
            };
            if self_contact(&self.cable.x, limit) {
                return Err("self_contact");
            }
        }
        out.twist = self.twist.update(&self.cable.x, input.rotation);
        let n = self.cable.x.len();
        let axis = unit(sub(self.cable.x[n - 1], self.cable.x[n - 2]));
        out.torque = add(out.torque, scale(axis, -c.gj * out.twist / out.length));
        if out.twist.abs() >= c.max_twist {
            return Err("twist");
        }
        Ok(())
    }
}

// The Gazebo adapter owns the opaque allocation and serializes all calls.
// Keep panics inside Rust. A failed step is terminal until Gazebo resets.
#[no_mangle]
pub extern "C" fn tether_create(config: Config, initial: Input) -> *mut System {
    match std::panic::catch_unwind(|| System::new(config, initial.end)) {
        Ok(Ok(mut sys)) => {
            sys.twist.update(&sys.cable.x, initial.rotation);
            Box::into_raw(Box::new(sys))
        }
        _ => std::ptr::null_mut(),
    }
}

/// Replace the static collision mesh from world-space triangles. Input
/// vertices are copied. Invalid input leaves the previous mesh unchanged.
///
/// # Safety
/// Pass a live unique handle and vertex_count readable xyz triples.
#[no_mangle]
pub unsafe extern "C" fn tether_set_mesh(
    system: &mut System,
    vertices: *const V,
    vertex_count: usize,
) -> bool {
    if vertices.is_null() || vertex_count > isize::MAX as usize / std::mem::size_of::<V>() {
        return false;
    }
    let vertices = std::slice::from_raw_parts(vertices, vertex_count);
    if let Ok(Some(mesh)) = std::panic::catch_unwind(|| mesh::Mesh::new(vertices)) {
        system.cable.mesh = Some(mesh);
        return true;
    }
    false
}

/// # Safety
/// Pass a live unique handle and a valid slice of cylinders (null allowed for zero).
#[no_mangle]
pub unsafe extern "C" fn tether_step(
    system: &mut System,
    input: &Input,
    posts: *const Cylinder,
    count: usize,
    out: &mut Output,
) {
    *out = Output::default();
    let obstacles = if count == 0 {
        &[]
    } else {
        std::slice::from_raw_parts(posts, count)
    };
    let result = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
        system.step(input, obstacles, out)
    }));
    label(&mut out.mode, system.winch.mode());
    if let Err(reason) = result.unwrap_or(Err("solver_error")) {
        label(&mut out.event, reason);
    }
}

#[repr(C)]
pub struct TwistStatus {
    ratio: f64,
    warning: bool,
}

/// Report the fraction of the stop limit in either direction without latching a trip.
#[no_mangle]
pub extern "C" fn tether_twist_status(twist: f64, limit: f64, warning_ratio: f64) -> TwistStatus {
    let ratio = twist.abs() / limit;
    TwistStatus {
        ratio,
        warning: ratio >= warning_ratio,
    }
}

/// # Safety
/// Points are borrowed until the next step or destruction.
#[no_mangle]
pub unsafe extern "C" fn tether_nodes(system: &System, count: &mut usize) -> *const V {
    *count = system.cable.x.len();
    system.cable.x.as_ptr()
}

/// # Safety
/// Pass the handle from tether_create exactly once, or null.
#[no_mangle]
pub unsafe extern "C" fn tether_destroy(system: *mut System) {
    if !system.is_null() {
        drop(Box::from_raw(system));
    }
}

#[cfg(test)]
mod tests {
    use super::tether_twist_status;

    #[test]
    fn warning_includes_threshold_in_both_directions_and_clears_on_unwind() {
        for sign in [-1., 1.] {
            let at = tether_twist_status(sign * 8., 10., 0.8);
            assert_eq!(at.ratio, 0.8);
            assert!(at.warning);
            assert!(tether_twist_status(sign * 10., 10., 0.8).warning);
            assert!(!tether_twist_status(sign * 7.99, 10., 0.8).warning);
        }
    }

    #[test]
    fn warning_follows_configured_threshold_and_limit() {
        assert!(!tether_twist_status(3., 5., 0.8).warning);
        assert!(tether_twist_status(3., 5., 0.6).warning);
        assert!(!tether_twist_status(3., 6., 0.6).warning);
        assert_eq!(tether_twist_status(6., 5., 0.6).ratio, 1.2);
    }
}
