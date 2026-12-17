// Copyright 2026 POSIM contributors
// SPDX-License-Identifier: Apache-2.0

use crate::cable::{add, dot, mag, scale, sub};
use crate::V;

fn cross(a: V, b: V) -> V {
    [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]
}

struct Triangle {
    p: [V; 3],
    normal: V,
}

pub struct Hit {
    pub fraction: f64,
    // Vector from the surface to the cable, independent of triangle winding.
    pub offset: V,
}

struct Query {
    a: V,
    b: V,
    limit2: f64,
    hit: Option<Hit>,
}

impl Query {
    fn candidate(&mut self, fraction: f64, offset: V) {
        let d2 = dot(offset, offset);
        if d2 < self.limit2 {
            self.limit2 = d2;
            self.hit = Some(Hit { fraction, offset });
        }
    }

    fn triangle(&mut self, t: &Triangle) {
        let a = self.a;
        let b = self.b;
        let d = sub(b, a);
        let [x, y, z] = t.p;
        let edges = [(x, y), (y, z), (z, x)];
        let h = dot(sub(a, x), t.normal);
        let k = dot(sub(b, x), t.normal);
        if h * k > 0. && h.abs().min(k.abs()).powi(2) >= self.limit2 {
            return;
        }
        // If the segment's nearest point to the plane projects inside the
        // face, it is the minimum. This includes a segment piercing the face.
        let s = if h == k {
            0.
        } else {
            (h / (h - k)).clamp(0., 1.)
        };
        let p = add(a, scale(d, s));
        if edges
            .iter()
            .all(|&(u, v)| dot(cross(sub(v, u), sub(p, u)), t.normal) >= 0.)
        {
            self.candidate(s, scale(t.normal, dot(sub(p, x), t.normal)));
            return;
        }
        // Otherwise the minimum is on a triangle edge. Clamp to both
        // finite segments, handling parallel segments and point queries.
        let dd = dot(d, d);
        for (u, v) in edges {
            let e = sub(v, u);
            let w = sub(u, a);
            let n = cross(d, e);
            let det = dot(n, n);
            let mut s = if det > 0. {
                (dot(cross(w, e), n) / det).clamp(0., 1.)
            } else {
                0.
            };
            let r = ((s * dot(d, e) - dot(w, e)) / dot(e, e)).clamp(0., 1.);
            let point = add(w, scale(e, r));
            if dd > 0. {
                s = (dot(point, d) / dd).clamp(0., 1.);
            }
            self.candidate(s, sub(scale(d, s), point));
        }
    }
}

// A static bounding volume hierarchy is built once, outside the time loop.
pub struct Mesh {
    low: V,
    high: V,
    node: Node,
}

enum Node {
    Faces(Box<[Triangle]>),
    Branch(Box<[Mesh; 2]>),
}

impl Mesh {
    pub fn new(vertices: &[V]) -> Option<Self> {
        if !vertices.chunks_exact(3).remainder().is_empty()
            || !vertices.iter().flatten().all(|x| x.is_finite())
        {
            return None;
        }
        let mut faces = Vec::new();
        for v in vertices.chunks_exact(3) {
            let normal = cross(sub(v[1], v[0]), sub(v[2], v[0]));
            let area = mag(normal);
            if !area.is_finite() {
                return None;
            }
            // Mesh exporters occasionally leave zero-area seams.
            if area > 1e-14 {
                faces.push(Triangle {
                    p: [v[0], v[1], v[2]],
                    normal: scale(normal, 1. / area),
                });
            }
        }
        (!faces.is_empty()).then(|| Self::build(faces))
    }

    fn build(mut faces: Vec<Triangle>) -> Self {
        let mut low = faces[0].p[0];
        let mut high = low;
        for p in faces.iter().flat_map(|t| &t.p) {
            for k in 0..3 {
                low[k] = low[k].min(p[k]);
                high[k] = high[k].max(p[k]);
            }
        }
        let node = if faces.len() <= 6 {
            Node::Faces(faces.into_boxed_slice())
        } else {
            let sizes = sub(high, low);
            let axis = (0..3)
                .max_by(|&i, &j| sizes[i].total_cmp(&sizes[j]))
                .unwrap();
            let center = |t: &Triangle| t.p[0][axis] + t.p[1][axis] + t.p[2][axis];
            let middle = faces.len() / 2;
            faces.select_nth_unstable_by(middle, |a, b| center(a).total_cmp(&center(b)));
            let right = faces.split_off(middle);
            Node::Branch(Box::new([Self::build(faces), Self::build(right)]))
        };
        Self { low, high, node }
    }

    fn bound(&self, q: &Query) -> f64 {
        let mut distance = 0.;
        for k in 0..3 {
            let gap = (self.low[k] - q.a[k].max(q.b[k]))
                .max(q.a[k].min(q.b[k]) - self.high[k])
                .max(0.);
            distance += gap * gap;
        }
        distance
    }

    fn visit(&self, q: &mut Query) {
        match &self.node {
            Node::Faces(faces) => {
                for tri in faces {
                    q.triangle(tri);
                }
            }
            Node::Branch(children) => {
                let bounds = [children[0].bound(q), children[1].bound(q)];
                let first = usize::from(bounds[1] < bounds[0]);
                for n in [first, 1 - first] {
                    if bounds[n] < q.limit2 {
                        children[n].visit(q);
                    }
                }
            }
        }
    }

    pub fn nearest(&self, a: V, b: V, limit: f64) -> Option<Hit> {
        let mut query = Query {
            a,
            b,
            limit2: limit * limit,
            hit: None,
        };
        if self.bound(&query) < query.limit2 {
            self.visit(&mut query);
        }
        query.hit
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const TRI: [V; 3] = [[0., 0., 0.], [1., 0., 0.], [0., 1., 0.]];

    #[test]
    fn piercing_and_parallel_segments() {
        let mesh = Mesh::new(&TRI).unwrap();
        let hit = mesh
            .nearest([0.1, 0.1, -1.], [0.7, 0.1, 2.], 0.001)
            .unwrap();
        assert!(mag(hit.offset) < 1e-12);
        assert!((hit.fraction - 1. / 3.).abs() < 1e-12);
        for z in [-0.003, 0.003] {
            let hit = mesh.nearest([-1., 0.5, z], [2., 0.5, z], 0.005).unwrap();
            assert!(mag(sub(hit.offset, [0., 0., z])) < 1e-12);
            assert!(hit.fraction > 0. && hit.fraction < 1.);
        }
    }

    #[test]
    fn edge_interior_and_vertex_distance() {
        let mesh = Mesh::new(&TRI).unwrap();
        let hit = mesh.nearest([0.5, -0.1, -1.], [0.5, -0.1, 1.], 1.).unwrap();
        assert_eq!(hit.fraction, 0.5);
        assert_eq!(hit.offset, [0., -0.1, 0.]);
        let hit = mesh
            .nearest([-0.3, -0.4, 0.], [-0.6, -0.8, 0.], 1.)
            .unwrap();
        assert_eq!(hit.fraction, 0.);
        assert!((mag(hit.offset) - 0.5).abs() < 1e-12);
    }

    #[test]
    fn culls_far_faces_and_finds_nearest_in_hierarchy() {
        let mut v = Vec::new();
        for i in 0..100 {
            v.extend(TRI.map(|p| add(p, [0., 0., i as f64])));
        }
        let mesh = Mesh::new(&v).unwrap();
        let p = [0.25, 0.25, 48.75];
        assert!(mesh.nearest(p, p, 0.24).is_none());
        assert_eq!(mesh.nearest(p, p, 1.).unwrap().offset, [0., 0., -0.25]);
    }

    #[test]
    fn rejects_empty_incomplete_or_nonfinite_geometry() {
        assert!(Mesh::new(&[]).is_none());
        assert!(Mesh::new(&TRI[..2]).is_none());
        assert!(Mesh::new(&[[0.; 3]; 3]).is_none());
        let mut bad = TRI;
        bad[1][0] = f64::NAN;
        assert!(Mesh::new(&bad).is_none());
    }
}
