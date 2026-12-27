# SPDX-License-Identifier: BSD-3-Clause
# Copyright (c) 2026 CYGNO animation contributors.
#
# Redistribution and use in source and binary forms, with or without modification, are permitted provided that
# the following conditions are met:
#
# 1. Redistributions of source code must retain the above copyright notice, this list of conditions and the
# following disclaimer.
#
# 2. Redistributions in binary form must reproduce the above copyright notice, this list of conditions and the
# following disclaimer in the documentation and/or other materials provided with the distribution.
#
# 3. Neither the name of the copyright holder nor the names of its contributors may be used to endorse or
# promote products derived from this software without specific prior written permission.
#
# THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND ANY EXPRESS OR IMPLIED
# WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A
# PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE FOR ANY
# DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO,
# PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION)
# HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING
# NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE
# POSSIBILITY OF SUCH DAMAGE.
"""Small Blender (EEVEE) toolkit, adapted from the film kit of DirectionalDM_animations.

A shot is a function that builds a scene and returns update(t): everything that moves is a plain
function of time in seconds, so any frame can be drawn alone and a render can stop and resume.
"""
import math
import os

import bpy
import numpy as np
from mathutils import Matrix, Vector

TAU = math.tau


# ---------------------------------------------------------------- time and arrays
def ease(t, a, b):
    """0 before a, 1 after b, smooth in between."""
    x = np.clip((t - a) / (b - a), 0, 1)
    return x * x * x * (x * (6 * x - 15) + 10)


def mix(a, b, x):
    return np.asarray(a, float) * (1 - x) + np.asarray(b, float) * x


def pulse(t, t0, decay):
    return 0.0 if t < t0 else math.exp(-(t - t0) / decay)


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def rgba(color, alpha):
    alpha = np.asarray(alpha, float)
    return np.concatenate([np.broadcast_to(color, (*alpha.shape, 3)), alpha[..., None]], -1)


# ---------------------------------------------------------------- scene
def new_scene(size, samples=32, exposure=0.0, look="AgX - Medium High Contrast", bloom=(1.0, 0.45, 0.55), rays=False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    r = s.render
    r.resolution_x, r.resolution_y = size
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
    r.image_settings.compression = 15
    r.use_persistent_data = True
    r.engine = "BLENDER_EEVEE"
    r.hair_type = "STRIP"
    s.eevee.taa_render_samples = samples
    s.eevee.use_raytracing = rays
    s.eevee.shadow_pool_size = "1024"
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = look
    s.view_settings.exposure = exposure
    s.world = bpy.data.worlds.new("World")
    s.world.node_tree.nodes.clear()
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    cam.data.clip_start, cam.data.clip_end = 0.01, 5000
    s.collection.objects.link(cam)
    s.camera = cam
    glow(s, *bloom)
    return s


def glow(scene, threshold, strength, size):
    tree = bpy.data.node_groups.new("Glow", "CompositorNodeTree")
    tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    layers, glare, out = (tree.nodes.new(k) for k in
                          ("CompositorNodeRLayers", "CompositorNodeGlare", "NodeGroupOutput"))
    for key, value in dict(Type="Bloom", Quality="High", Threshold=threshold,
                           Strength=strength, Size=size).items():
        glare.inputs[key].default_value = value
    tree.links.new(layers.outputs["Image"], glare.inputs["Image"])
    tree.links.new(glare.outputs["Image"], out.inputs[0])
    scene.compositing_node_group = tree


def look(eye, target, lens=50, focus=None, fstop=2.8):
    cam = bpy.context.scene.camera
    eye, target = Vector(eye), Vector(target)
    q = (target - eye).to_track_quat("-Z", "Y")
    cam.matrix_world = Matrix.Translation(eye) @ q.to_matrix().to_4x4()
    cam.data.lens = lens
    cam.data.dof.use_dof = focus is not None
    if focus is not None:
        cam.data.dof.focus_distance = (Vector(focus) - eye).length
        cam.data.dof.aperture_fstop = fstop


def orbit(target, distance, azimuth, elevation, **kw):
    """Look at target from a distance, with angles in degrees."""
    a, e = math.radians(azimuth), math.radians(elevation)
    way = np.array((math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)))
    look(np.asarray(target, float) + distance * way, target, **kw)


def link(name, data):
    ob = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def light(kind, loc, energy, color=(1, 1, 1), size=1.0, target=None):
    data = bpy.data.lights.new(kind, kind)
    data.energy, data.color = energy, color
    if kind == "AREA":
        data.shape, data.size = "DISK", size
    else:
        data.shadow_soft_size = size
    ob = link(kind, data)
    ob.location = loc
    if target is not None:
        ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return ob


# ---------------------------------------------------------------- nodes
def _put(socket, value):
    if isinstance(value, bpy.types.NodeSocket):
        socket.id_data.links.new(value, socket)
    elif socket.type == "RGBA" and len(value) == 3:
        socket.default_value = (*value, 1)
    else:
        socket.default_value = value


class Nodes:
    """n("TexNoise", Scale=4) adds a node and returns an output socket.

    Keywords are inputs (spaces as underscores) or node properties; positional arguments fill the inputs in order.
    """

    def __init__(self, tree):
        self.tree = tree

    def __call__(self, kind, *args, out=0, **kw):
        node = self.tree.nodes.new("ShaderNode" + kind)
        inputs = {k: v for k, v in kw.items() if k.replace("_", " ") not in node.inputs}
        for k, v in inputs.items():
            setattr(node, k, v)
        for i, v in enumerate(args):
            _put(node.inputs[i], v)
        for k, v in kw.items():
            if k not in inputs:
                _put(node.inputs[k.replace("_", " ")], v)
        return node.outputs[out]

    def math(self, op, *args, clamp=False):
        return self("Math", *args, operation=op, use_clamp=clamp)

    def disc(self):
        """0 at the heart of a point, 1 at its edge."""
        return self("VectorMath", self("Attribute", attribute_name="corner", out="Vector"), operation="LENGTH", out="Value")


def material(name, build, **props):
    """build(n) returns the surface shader socket."""
    m = bpy.data.materials.new(name)
    m.node_tree.nodes.clear()
    out = m.node_tree.nodes.new("ShaderNodeOutputMaterial")
    m.node_tree.links.new(build(Nodes(m.node_tree)), out.inputs["Surface"])
    for k, v in props.items():
        setattr(m, k, v)
    return m


def _color(n):
    return n("Attribute", attribute_name="col", out="Color"), n("Attribute", attribute_name="col", out="Alpha")


def emitter(name, strength=1.0):
    """Round solid glowing points; colour and alpha come from their 'col' attribute."""
    def build(n):
        col, alpha = _color(n)
        alpha = n.math("MULTIPLY", alpha, n("MapRange", n.disc(), 0.85, 1.0, 1.0, 0.0))
        return n("MixShader", alpha, n("BsdfTransparent"), n("Emission", col, strength))
    return material(name, build, surface_render_method="DITHERED")


def additive(name, strength=1.0, soft=False):
    """Light that adds to what is behind it; soft points fade smoothly to their edge."""
    def build(n):
        col, alpha = _color(n)
        if soft:
            alpha = n.math("MULTIPLY", alpha, n.math("POWER", n.math("SUBTRACT", 1.0, n.disc(), clamp=True), 2.0))
        return n("AddShader", n("BsdfTransparent"), n("Emission", col, n.math("MULTIPLY", alpha, strength)))
    return material(name, build, surface_render_method="BLENDED", use_transparency_overlap=True)


def world(color):
    tree = bpy.context.scene.world.node_tree
    out = tree.nodes.new("ShaderNodeOutputWorld")
    tree.links.new(Nodes(tree)("Background", color, 1.0), out.inputs["Surface"])


# ---------------------------------------------------------------- geometry
def mesh(name, verts, faces, mat):
    me = bpy.data.meshes.new(name)
    me.from_pydata(np.asarray(verts).tolist(), [], faces)
    me.update()
    me.materials.append(mat)
    return link(name, me)


CORNERS = np.array([(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], np.float32)


class Points:
    """A cloud of round points with position, radius and colour per point, drawn as squares that face the lens."""
    all = []

    def __init__(self, name, n, mat):
        me = bpy.data.meshes.new(name)
        me.vertices.add(4 * n)
        me.loops.add(4 * n)
        me.loops.foreach_set("vertex_index", np.arange(4 * n, dtype=np.int32))
        me.polygons.add(n)
        me.polygons.foreach_set("loop_start", np.arange(0, 4 * n, 4, dtype=np.int32))
        me.update(calc_edges=True)
        me.attributes.new("corner", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", np.tile(CORNERS, (n, 1)).ravel())
        me.attributes.new("col", "FLOAT_COLOR", "POINT")
        me.materials.append(mat)
        self.n, self.data = n, me
        self.pos, self.radius = np.zeros((n, 3)), np.zeros(n)
        link(name, me).visible_shadow = False   # lights and thin air; shadows cost most of an EEVEE frame
        self.all.append(self)

    def set(self, pos=None, radius=None, col=None):
        if pos is not None:
            self.pos = np.asarray(pos, float)
        if radius is not None:
            self.radius = np.broadcast_to(np.asarray(radius, float), self.n)
        if col is not None:
            self.data.attributes["col"].data.foreach_set("color", np.repeat(np.float32(col), 4, 0).ravel())
        return self

    def face(self, camera):
        eye = np.array(camera.matrix_world.translation)
        away = unit(self.pos - eye + 1e-9)
        right = unit(np.cross(away, np.array(camera.matrix_world.col[1][:3])))
        up = np.cross(right, away)
        r = 0.7 * self.radius[:, None, None]
        self.data.attributes["position"].data.foreach_set("vector", np.float32(
            self.pos[:, None] + r * (CORNERS[:, :1] * right[:, None] + CORNERS[:, 1:2] * up[:, None])).ravel())
        self.data.update_tag()


class Lines:
    """n thin curves with k points each; colour and alpha per point."""

    def __init__(self, name, n, k, mat):
        self.data = bpy.data.hair_curves.new(name)
        self.data.add_curves([k] * n)
        self.shape = n, k
        for key, kind in (("radius", "FLOAT"), ("col", "FLOAT_COLOR")):
            if key not in self.data.attributes:
                self.data.attributes.new(key, kind, "POINT")
        self.data.materials.append(mat)
        link(name, self.data).visible_shadow = False

    def set(self, pos=None, radius=None, col=None):
        a = self.data.attributes
        for key, field, value, tail in (("position", "vector", pos, (3,)), ("radius", "value", radius, ()),
                                        ("col", "color", col, (4,))):
            if value is not None:
                a[key].data.foreach_set(field, np.broadcast_to(np.float32(value), (*self.shape, *tail)).ravel().copy())
        self.data.update_tag()
        return self


# ---------------------------------------------------------------- render
def render(update, times, paths):
    """Draw one picture per time; existing pictures are kept, so an interrupted render resumes."""
    s = bpy.context.scene
    for i, (t, path) in enumerate(zip(times, paths)):
        if path.exists():
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        s.frame_set(i)
        update(t)
        bpy.context.view_layer.update()
        for p in Points.all:
            p.face(s.camera)
        # a picture gets its name only when it is whole
        part = path.with_name(f"part_{path.name}")
        s.render.filepath = str(part)
        bpy.ops.render.render(write_still=True)
        os.replace(part, path)
