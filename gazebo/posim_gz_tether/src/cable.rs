// Copyright 2026 POSIM contributors
// SPDX-License-Identifier: Apache-2.0

use crate::{Config, Cylinder, V};

pub const ZERO: V = [0.; 3];
pub fn sub(a: V, b: V) -> V {
    [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
}
pub fn dot(a: V, b: V) -> f64 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}
pub fn mag(a: V) -> f64 {
    dot(a, a).sqrt()
}
pub fn scale(a: V, k: f64) -> V {
    [a[0] * k, a[1] * k, a[2] * k]
}
pub fn add(a: V, b: V) -> V {
    [a[0] + b[0], a[1] + b[1], a[2] + b[2]]
}
pub fn unit(a: V) -> V {
    scale(a, 1. / mag(a).max(1e-12))
}
fn lerp(a: V, b: V, s: f64) -> V {
    add(a, scale(sub(b, a), s))
}

#[derive(Default, Clone, Copy)]
struct Edge {
    rest: f64,
    direction: V,
    lambda: f64,
    diagonal: f64,
    next: f64,
    rhs: f64,
}

#[derive(Default)]
pub struct Load {
    pub force: V,
    pub anchor: f64,
    pub peak: f64,
    pub strain: f64,
    pub contacts: usize,
    pub clearance: f64,
    pub wrap: f64,
}

pub struct Cable {
    pub x: Vec<V>,
    v: Vec<V>,
    edges: Vec<Edge>,
    previous: Vec<V>,
    weights: Vec<f64>,
    length: f64,
}

impl Cylinder {
    // Nearest point of the *segment* in the finite barrel's axial slab.
    // End caps are outside this contact model.
    fn nearest(&self, a: V, b: V) -> Option<(f64, V)> {
        let q = sub(a, self.center);
        let d = sub(b, a);
        let z = dot(q, self.axis);
        let dz = dot(d, self.axis);
        let mut lo = 0.0_f64;
        let mut hi = 1.0_f64;
        if dz.abs() < 1e-12 {
            if z.abs() > self.half_height {
                return None;
            }
        } else {
            let t0 = (-self.half_height - z) / dz;
            let t1 = (self.half_height - z) / dz;
            lo = lo.max(t0.min(t1));
            hi = hi.min(t0.max(t1));
            if lo > hi {
                return None;
            }
        }
        let r = sub(q, scale(self.axis, z));
        let e = sub(d, scale(self.axis, dz));
        let t = (-dot(r, e) / dot(e, e).max(1e-24)).clamp(lo, hi);
        Some((t, add(r, scale(e, t))))
    }
}

impl Cable {
    pub fn new(c: &Config, end: V) -> Result<Self, &'static str> {
        let n = (c.initial_length / c.spacing).ceil() as usize;
        let delta = sub(end, c.anchor);
        let span = mag(delta);
        if span < 1e-5 || span > c.initial_length * 1.01 {
            return Err("invalid initial span");
        }
        let n = if span < c.initial_length - 1e-6 {
            n.max(2)
        } else {
            n
        };
        let mut x: Vec<V> = (0..=n)
            .map(|i| lerp(c.anchor, end, i as f64 / n as f64))
            .collect();
        // A circular arc gives equal chord lengths even with initial slack.
        if span < c.initial_length - 1e-6 {
            let tangent = unit(delta);
            let down = if tangent[2].abs() > 0.999 {
                [1., 0., 0.]
            } else {
                [0., 0., -1.]
            };
            let normal = unit(sub(down, scale(tangent, dot(tangent, down))));
            let (mut a, mut b) = (0.0_f64, std::f64::consts::PI);
            let count = n as f64;
            for _ in 0..52 {
                let h = (a + b) * 0.5;
                if h.sin() / (count * (h / count).sin()) > span / c.initial_length {
                    a = h
                } else {
                    b = h
                }
            }
            let radius = span / (2. * b.sin());
            for (i, p) in x.iter_mut().enumerate().take(n).skip(1) {
                let theta = (2. * i as f64 / count - 1.) * b;
                *p = add(
                    add(c.anchor, scale(tangent, span * 0.5 + radius * theta.sin())),
                    scale(normal, radius * (theta.cos() - b.cos())),
                );
            }
        }
        let edge = Edge {
            rest: c.initial_length / n as f64,
            ..Edge::default()
        };
        Ok(Self {
            x,
            v: vec![ZERO; n + 1],
            edges: vec![edge; n],
            previous: Vec::new(),
            weights: Vec::new(),
            length: c.initial_length,
        })
    }

    fn split(&mut self, i: usize, f: f64, c: &Config) {
        let rest = self.edges[i].rest;
        let length = mag(sub(self.x[i + 1], self.x[i]));
        // Leave the extension of the compliant fitting at the ROV. Splitting
        // that extension equally would preload the new, much stiffer span.
        let position = if i + 1 == self.edges.len() && length > rest {
            let strain = (length - rest) / (rest + c.ea / c.end_stiffness);
            f * rest * (1. + strain) / length
        } else {
            f
        };
        self.x
            .insert(i + 1, lerp(self.x[i], self.x[i + 1], position));
        self.v
            .insert(i + 1, lerp(self.v[i], self.v[i + 1], position));
        self.edges[i].rest = rest * f;
        self.edges.insert(
            i + 1,
            Edge {
                rest: rest * (1. - f),
                ..Edge::default()
            },
        );
    }

    // Only material at the guide changes. Interior contacts stay on their original spans.
    fn remesh(&mut self, length: f64, c: &Config, posts: &[Cylinder]) {
        let delta = length - self.length;
        self.edges[0].rest += delta;
        self.length = length;
        if delta < 0. {
            while self.edges.len() > 1 && self.edges[0].rest < 0.45 * c.spacing {
                let old = self.edges.remove(0);
                self.edges[0].rest += old.rest;
                self.x.remove(1);
                self.v.remove(1);
            }
        } else if delta > 0. {
            while self.edges[0].rest > 1.55 * c.spacing {
                self.split(0, 1. - c.spacing / self.edges[0].rest, c);
            }
        }
        if posts.is_empty() {
            return;
        }
        let mut i = 0;
        while i < self.edges.len() {
            let rest = self.edges[i].rest;
            if posts.iter().any(|p| {
                rest > 0.4 * p.radius
                    && p.nearest(self.x[i], self.x[i + 1])
                        .is_some_and(|(_, r)| mag(r) < p.radius + rest * 0.75)
            }) {
                self.split(i, 0.5, c);
            } else {
                i += 1
            }
        }
    }

    // Half of the last span's distributed load belongs to the prescribed
    // attachment. Its velocity is imposed by Gazebo, so there is no drag solve.
    fn end_load(&self, c: &Config, flow: V, dt: f64) -> V {
        let n = self.edges.len();
        let tangent = unit(sub(self.x[n], self.x[n - 1]));
        let relative = sub(flow, scale(sub(self.x[n], self.previous[n]), 1. / dt));
        let axial = scale(tangent, dot(relative, tangent));
        let normal = sub(relative, axial);
        let k = 0.5 * c.density * c.diameter;
        let mut f = add(
            scale(normal, k * c.cd_normal * mag(normal)),
            scale(axial, k * c.cd_tangent * std::f64::consts::PI * mag(axial)),
        );
        let displaced = c.density * std::f64::consts::PI * c.diameter.powi(2) * 0.25;
        f[2] += (displaced - c.mass_per_m) * 9.81;
        scale(f, self.edges[n - 1].rest * 0.5)
    }

    fn predict(&mut self, c: &Config, flow: V, dt: f64) {
        let n = self.edges.len();
        self.previous.clone_from(&self.x);
        self.weights.resize(n + 1, 0.);
        self.weights[n] = 0.;
        let displaced = c.density * std::f64::consts::PI * c.diameter.powi(2) * 0.25;
        let mass = c.mass_per_m + c.added_mass * displaced;
        for i in 1..n {
            let left = sub(self.previous[i], self.previous[i - 1]);
            let right = sub(self.previous[i + 1], self.previous[i]);
            let t = unit(add(unit(left), unit(right)));
            let ds = 0.5 * (self.edges[i - 1].rest + self.edges[i].rest);
            self.weights[i] = 1. / (mass * ds);
            let relative = sub(flow, self.v[i]);
            let axial = scale(t, dot(relative, t));
            let normal = sub(relative, axial);
            let k = 0.5 * c.density * c.diameter * dt / mass;
            // Implicit damping in each direction prevents drag reversing velocity.
            let drag = |w: V, cd: f64| {
                let beta = k * cd * mag(w);
                scale(w, beta / (1. + beta))
            };
            let dv = add(
                drag(normal, c.cd_normal),
                drag(axial, c.cd_tangent * std::f64::consts::PI),
            );
            self.v[i] = add(self.v[i], dv);
            self.v[i][2] += (displaced - c.mass_per_m) * 9.81 * dt / mass;
        }
        // Bending energy EI |t_right - t_left|^2 / (2 ds) at each interior vertex.
        if c.ei > 0. {
            for i in 1..n {
                let left = sub(self.x[i], self.x[i - 1]);
                let right = sub(self.x[i + 1], self.x[i]);
                let l = unit(left);
                let r = unit(right);
                let k = 2. * dt * c.ei / (self.edges[i - 1].rest + self.edges[i].rest);
                let a = scale(sub(r, scale(l, dot(l, r))), -k / mag(left).max(1e-6));
                let b = scale(sub(l, scale(r, dot(r, l))), k / mag(right).max(1e-6));
                self.v[i - 1] = add(self.v[i - 1], scale(a, self.weights[i - 1]));
                self.v[i + 1] = add(self.v[i + 1], scale(b, self.weights[i + 1]));
                self.v[i] = sub(self.v[i], scale(add(a, b), self.weights[i]));
            }
        }
        for i in 1..n {
            self.x[i] = add(self.x[i], scale(self.v[i], dt));
        }
    }

    // Compliant tension constraints. The shared node of neighboring edges
    // gives a tridiagonal system. Project out compression in each iteration.
    fn stretch(&mut self, dt: f64, c: &Config, paid: f64) {
        let n = self.edges.len();
        let mut last = Edge::default();
        for (i, e) in self.edges.iter_mut().enumerate() {
            let d = sub(self.x[i + 1], self.x[i]);
            let len = mag(d);
            // The strain relief remains compliant even at the minimum payout.
            // Series compliance and implicit Kelvin-Voigt damping on the last span.
            let terminal = i + 1 == n;
            let compliance = e.rest / c.ea + if terminal { 1. / c.end_stiffness } else { 0. };
            let ratio = if terminal {
                c.end_damping / c.end_stiffness / dt
            } else {
                0.
            };
            let alpha = compliance / (dt * dt * (1. + ratio));
            let w = self.weights[i];
            e.direction = unit(d);
            let extension = len - e.rest;
            e.diagonal = w + self.weights[i + 1] + alpha;
            let change = if terminal {
                len - mag(sub(self.previous[i + 1], self.previous[i]))
                    - if i == 0 { paid } else { 0. }
            } else {
                0.
            };
            e.rhs = (extension + ratio * change) / (1. + ratio) - alpha * e.lambda;
            e.next = 0.;
            if extension < 0. && e.lambda == 0. {
                e.rhs = 0.;
                e.direction = ZERO;
            }
            if i > 0 {
                let off = -w * dot(last.direction, e.direction);
                let f = off / last.diagonal;
                e.diagonal -= f * off;
                e.rhs -= f * last.rhs;
                e.next = off;
            }
            last = *e;
        }
        let mut correction = 0.;
        for (i, e) in self.edges.iter_mut().enumerate().rev() {
            let inc = (e.rhs - correction) / e.diagonal;
            let dl = inc.max(-e.lambda);
            correction = e.next * dl;
            e.lambda += dl;
            self.x[i] = add(self.x[i], scale(e.direction, dl * self.weights[i]));
            self.x[i + 1] = sub(self.x[i + 1], scale(e.direction, dl * self.weights[i + 1]));
        }
    }

    fn contact(&mut self, c: &Config, post: &Cylinder) {
        for i in 0..self.edges.len() {
            let Some((f, r)) = post.nearest(self.x[i], self.x[i + 1]) else {
                continue;
            };
            let depth = post.radius + 0.5 * c.diameter - mag(r);
            if depth <= 0. {
                continue;
            }
            let wa = (1. - f) * self.weights[i];
            let wb = f * self.weights[i + 1];
            let w = (1. - f) * wa + f * wb;
            if w < 1e-12 {
                continue;
            }
            let normal = unit(r);
            let shift = sub(
                lerp(self.x[i], self.x[i + 1], f),
                lerp(self.previous[i], self.previous[i + 1], f),
            );
            let slip = sub(shift, scale(normal, dot(shift, normal)));
            let friction = scale(slip, (c.friction * depth / mag(slip).max(1e-15)).min(1.));
            let impulse = sub(scale(normal, depth), friction);
            self.x[i] = add(self.x[i], scale(impulse, wa / w));
            self.x[i + 1] = add(self.x[i + 1], scale(impulse, wb / w));
        }
    }

    pub fn advance(
        &mut self,
        c: &Config,
        flow: V,
        end: V,
        length: f64,
        posts: &[Cylinder],
        dt: f64,
    ) -> Load {
        let paid = length - self.length;
        self.remesh(length, c, posts);
        self.predict(c, flow, dt);
        let n = self.edges.len();
        self.x[n] = end;
        for edge in &mut self.edges {
            edge.lambda = 0.;
        }
        for _ in 0..c.iterations {
            self.stretch(dt, c, paid);
            for post in posts {
                self.contact(c, post);
            }
        }
        let mut out = Load {
            clearance: f64::INFINITY,
            ..Load::default()
        };
        for i in 0..n {
            let e = self.edges[i];
            let force = e.lambda / (dt * dt);
            let ds = mag(sub(self.x[i + 1], self.x[i]));
            let unloaded = if i + 1 == n {
                e.rest + c.ea / c.end_stiffness
            } else {
                e.rest
            };
            out.strain = out.strain.max((ds - e.rest) / unloaded);
            out.peak = out.peak.max(force);
            if i == 0 {
                out.anchor = force;
            }
            if i + 1 == n {
                out.force = add(scale(e.direction, -force), self.end_load(c, flow, dt));
            }
            if i > 0 {
                self.v[i] = scale(sub(self.x[i], self.previous[i]), 1. / dt);
            }
        }
        for p in posts {
            let mut wrap = 0.;
            let mut previous = None;
            for ab in self.x.windows(2) {
                if let Some((_, r)) = p.nearest(ab[0], ab[1]) {
                    let gap = mag(r) - p.radius - c.diameter * 0.5;
                    out.clearance = out.clearance.min(gap);
                    if gap < 1e-4 {
                        out.contacts += 1;
                        // Count the arc between adjacent contact normals. A single
                        // grazing span does not constitute a wrap.
                        let normal = unit(r);
                        if let Some(last) = previous {
                            wrap += dot(last, normal).clamp(-1., 1.).acos();
                        }
                        previous = Some(normal);
                        continue;
                    }
                }
                previous = None;
            }
            out.wrap = out.wrap.max(wrap);
        }
        out
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn config() -> Config {
        Config {
            anchor: ZERO,
            initial_length: 1.,
            min_length: 1.,
            max_length: 300.,
            payout_on: 10.,
            payout_off: 6.,
            payout_speed: 1.2,
            reel_mass: 2.0,
            retrieve_speed: 0.85,
            retrieve_limit: 55.,
            spacing: 2.5,
            substep: 0.002,
            diameter: 0.01,
            mass_per_m: 0.085,
            density: 1025.,
            cd_normal: 1.2,
            cd_tangent: 0.02,
            added_mass: 1.,
            ea: 100000.,
            end_stiffness: 5000.,
            end_damping: 70.,
            ei: 0.01,
            gj: 0.05,
            friction: 0.2,
            max_tension: 200.,
            max_twist: 12.,
            max_wrap: 4.71,
            iterations: 4,
        }
    }

    #[test]
    fn end_reaction_matches_half_span_weight_buoyancy_and_drag() {
        let end = [1., 0., 0.];
        for mass in [0.075, 0.085] {
            let c = Config {
                mass_per_m: mass,
                ..config()
            };
            for speed in [-0.5_f64, 0., 0.5] {
                let mut line = Cable::new(&c, end).unwrap();
                let load = line.advance(&c, [0., speed, 0.], end, 1., &[], c.substep);
                let lift = (1025. * std::f64::consts::PI * 0.005_f64.powi(2) - mass) * 9.81;
                assert!((load.force[2] - 0.5 * lift).abs() < 1e-10);
                assert!(
                    (load.force[1] - 0.25 * 1025. * 1.2 * 0.01 * speed * speed.abs()).abs() < 1e-10
                );
                assert_eq!(load.anchor, 0.);
            }
        }
    }

    #[test]
    fn payout_and_retrieval_preserve_unstretched_length() {
        let c = config();
        let mut line = Cable::new(&c, [1., 0., 0.]).unwrap();
        for length in (1..=300).chain((1..300).rev()) {
            line.remesh(length as f64, &c, &[]);
            assert!(line.edges.iter().all(|edge| edge.rest > 0.));
            assert!(
                (line.edges.iter().map(|edge| edge.rest).sum::<f64>() - length as f64).abs() < 1e-9
            );
            assert_eq!(line.edges.len() + 1, line.x.len());
        }
        assert_eq!(line.x.len(), 2);
    }

    #[test]
    fn splitting_a_loaded_terminal_span_preserves_tension() {
        let c = config();
        let tension = 25.;
        let extension = tension * (1. / c.ea + 1. / c.end_stiffness);
        let mut line = Cable::new(&c, [1. + extension, 0., 0.]).unwrap();
        line.split(0, 0.5, &c);
        let strain = (line.x[1][0] - line.edges[0].rest) / line.edges[0].rest;
        assert!((strain * c.ea - tension).abs() < 1e-8);
    }

    #[test]
    fn no_compression_or_impossible_initial_span() {
        let c = config();
        assert!(Cable::new(&c, [2., 0., 0.]).is_err());
        let mut line = Cable::new(&c, [1., 0., 0.]).unwrap();
        let load = line.advance(&c, ZERO, [0.999, 0., 0.], 1., &[], c.substep);
        assert_eq!(load.peak, 0.);
        assert!(load.force[0] >= 0.); // Only the drag opposing shortening.
    }
}
