"""Build the stylized Ranveer model around the supplied Mixamo armature.

Blender coordinates here use (horizontal, height, forward). The mesh is
converted to Blender's Z-up space while the imported rig stays untouched.

Run from the game folder:
    blender --background --python tools/build_ranveer_arena.py -- \
        models/ranveer_full.glb models/ranveer_arena.glb
"""
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

source, target = (Path(name) for name in sys.argv[sys.argv.index('--') + 1:])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(source))
rig = next(obj for obj in bpy.context.scene.objects if obj.type == 'ARMATURE')
for obj in list(bpy.context.scene.objects):
    if obj != rig:
        bpy.data.objects.remove(obj, do_unlink=True)

def linear(channel):
    c = channel / 255
    return c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4

def rgba(hexcode):
    return tuple(linear(int(hexcode[i:i+2], 16)) for i in (0, 2, 4)) + (1,)

def finish(name, hexcode, roughness=.68, metallic=0, vertex_color=False):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = rgba(hexcode)
    bsdf.inputs['Roughness'].default_value = roughness
    bsdf.inputs['Metallic'].default_value = metallic
    if vertex_color:
        color_node = mat.node_tree.nodes.new('ShaderNodeVertexColor')
        color_node.layer_name = 'Pigment'
        mat.node_tree.links.new(color_node.outputs['Color'], bsdf.inputs['Base Color'])
    return mat

skin = finish('Warm skin', 'ba8064')
face = finish('Face pigment', 'ffffff', roughness=.88)
ear = finish('Ear pigment', 'ffffff', vertex_color=True)
hair = finish('Espresso hair', '241b1b', .80)
hairLight = finish('Hair ridges', '302323', .82)
hairCap = finish('Scalp fade', 'ffffff', .87, vertex_color=True)
cloth = finish('Midnight blue twill', '344656', .81)
clothDark = finish('Lapels and fitted cuffs', '23303d', .74)
seam = finish('Stitching', '4a6174', .88)
shirt = finish('Bone cotton', 'e2dbce', .85)
pants = finish('Slate trousers', '2c3544', .82)
leather = finish('Boot and glove leather', '292732', .51)
sole = finish('Boot treads and glove seams', '18191d', .82)
gold = finish('Amber brass', 'c38643', .37, .6)
parts = []

def mesh(name, vertices, faces, mat, weights, colors=None, uvs=None):
    data = bpy.data.meshes.new(name)
    data.from_pydata([(x, -f, y) for x, y, f in vertices], [], faces)
    data.materials.append(mat)
    bm = bmesh.new()
    bm.from_mesh(data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(data)
    bm.free()
    for poly in data.polygons:
        poly.use_smooth = True
    if colors is not None and uvs is None:
        attr = data.color_attributes.new(name='Pigment', type='FLOAT_COLOR', domain='POINT')
        for entry, color in zip(attr.data, colors):
            entry.color = color
        data.color_attributes.active_color = attr
    if uvs is not None:
        blend = data.attributes.new(name='_portrait_blend', type='FLOAT_VECTOR', domain='POINT')
        for entry, color in zip(blend.data, colors):
            entry.vector = color[:3]
        layer = data.uv_layers.new(name='UVMap')
        for loop in data.loops:
            layer.uv[loop.index].vector = uvs[loop.vertex_index]
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    parts.append(obj)
    groups = {}
    for index, position in enumerate(vertices):
        influences = {weights: 1} if isinstance(weights, str) else weights(*position)
        for bone, weight in influences.items():
            if weight < .0001:
                continue
            group = groups.get(bone)
            if group is None:
                group = groups[bone] = obj.vertex_groups.new(name='mixamorig:' + bone)
            group.add([index], weight, 'REPLACE')
    return obj

def cross_sections(name, sections, steps, mat, weights, colors=None, uvs=None):
    verts = [p for section in sections for p in section]
    faces = [(j*steps+k, j*steps+(k+1)%steps, (j+1)*steps+(k+1)%steps, (j+1)*steps+k)
             for j in range(len(sections)-1) for k in range(steps)]
    faces.extend((tuple(reversed(range(steps))), tuple(range(len(verts)-steps, len(verts)))))
    return mesh(name, verts, faces, mat, weights, colors, uvs)

def sweep(name, points, radii, mat, weights, sides=8):
    pts = list(map(Vector, points))
    sections = []
    for i, point in enumerate(pts):
        tangent = (pts[min(i+1, len(pts)-1)] - pts[max(i-1, 0)]).normalized()
        reference = Vector((0, 0, 1)) if abs(tangent.z) < .88 else Vector((0, 1, 0))
        u = tangent.cross(reference).normalized()
        v = tangent.cross(u)
        r = radii[i] if isinstance(radii, (list, tuple)) else radii
        sections.append([tuple(point + r * (u * math.cos(k*math.tau/sides) +
                                             v * math.sin(k*math.tau/sides))) for k in range(sides)])
    return cross_sections(name, sections, sides, mat, weights)

def oval(name, center, scale, mat, weights, sides=24, layers=12):
    cx, cy, cf = center
    sx, sy, sf = scale
    sections = []
    for row in range(layers+1):
        latitude = math.pi*.499*(2*row/layers-1)
        r = math.cos(latitude)
        sections.append([(cx + sx*r*math.sin(k*math.tau/sides),
                          cy + sy*math.sin(latitude), cf + sf*r*math.cos(k*math.tau/sides))
                         for k in range(sides)])
    return cross_sections(name, sections, sides, mat, weights)

def ring_surface(name, rows, mat, weight, sides=32):
    sections = []
    for z, center, front, rx, rz in rows:
        sections.append([(center + rx*math.sin(k*math.tau/sides),
                          z, front + rz*math.cos(k*math.tau/sides)) for k in range(sides)])
    return cross_sections(name, sections, sides, mat, weight)

def smoother(t):
    t = min(1, max(0, t))
    return t*t*(3-2*t)

def blend(a, b, p):
    return {a: 1-p, b: p}

def jacket_weights(x, y, f):
    if y < 1.17:
        return blend('Hips', 'Spine', smoother((y-1.02)/.15))
    if y < 1.29:
        return blend('Spine', 'Spine1', smoother((y-1.17)/.12))
    return blend('Spine1', 'Spine2', smoother((y-1.29)/.12))

jacket = [
    (.97,0,.008,.151,.091), (1.00,0,.009,.159,.105), (1.10,0,.008,.145,.100),
    (1.17,0,.010,.138,.091), (1.25,0,.012,.157,.098), (1.34,0,.018,.181,.112),
    (1.41,0,-.003,.205,.108), (1.45,0,-.013,.192,.096), (1.475,0,-.014,.141,.075),
    (1.504,0,-.017,.073,.064)
]
ring_surface('Tailored jacket', jacket, cloth, jacket_weights)
ring_surface('Neck', [(1.465,0,-.015,.057,.049),(1.52,0,-.012,.05,.048),
                      (1.565,0,-.002,.048,.05),(1.596,0,.002,.05,.051)],
             skin, lambda x,y,f: blend('Neck','Head',smoother((y-1.53)/.07)))

def surface_patch(name, contour, mat, weights):
    # Fan around the center for lightweight raised fabric panels.
    mid = tuple(sum(p[i] for p in contour)/len(contour) for i in range(3))
    lifted = (mid[0], mid[1], mid[2]+.018)
    pts = [*contour, lifted]
    return mesh(name, pts, [(i,(i+1)%len(contour),len(contour)) for i in range(len(contour))], mat, weights)

surface_patch('Open ivory shirt', [(-.071,1.493,.034),(-.039,1.508,.051),(0,1.479,.056),
                                    (.039,1.508,.051),(.071,1.493,.034),(.032,1.403,.116),
                                    (0,1.285,.13),(-.032,1.403,.116)], shirt, jacket_weights)
for side in [-1,1]:
    def mirrored(points):
        return [(side*x,y,f) for x,y,f in points]
    lapel = mirrored([(.054,1.504,.044),(.103,1.477,.064),(.102,1.428,.104),
                      (.082,1.424,.112),(.092,1.403,.119),(.066,1.369,.135),(.016,1.277,.127)])
    surface_patch('Folded lapel', lapel, clothDark, jacket_weights)
    sweep('Lapel edge', [lapel[i] for i in [1,2,3,4,5,6]], [.0015,.0018,.002,.0019,.0017,.0008], seam, jacket_weights)
    surface_patch('Open shirt collar', mirrored([(.047,1.521,.034),(.079,1.494,.046),(.041,1.439,.112),
                                                (.015,1.479,.074)]), shirt, jacket_weights)
    sweep('Welt pocket', mirrored([(.066,1.085,.114),(.1,1.09,.106),(.131,1.096,.081)]),
          .004, clothDark, jacket_weights)
surface_patch('Amber pocket square', [(.084,1.399,.109),(.134,1.417,.081),(.141,1.386,.091),
                                      (.083,1.377,.118)], gold, jacket_weights)
sweep('Pocket square welt', [(.081,1.382,.121),(.106,1.389,.109),(.14,1.394,.093)], .003, clothDark, jacket_weights)
for y in (1.11,1.205):
    oval('Brass jacket button', (.013,y,.108), (.009,.009,.004), gold, jacket_weights, 12, 6)

for sign, side in [(1,'Left'),(-1,'Right')]:
    def arm_weights(x, y, f):
        x = abs(x)
        if x < .23:
            return blend(side+'Shoulder', side+'Arm', smoother((x-.115)/.115))
        return blend(side+'Arm',side+'ForeArm',smoother((x-.368)/.132))
    def sleeve(name, rows, mat):
        n = 24
        sections = [[(sign*x, 1.4378+dy+ry*math.sin(k*math.tau/n),
                      -.05+df+rf*math.cos(k*math.tau/n)) for k in range(n)]
                    for x,dy,df,ry,rf in rows]
        cross_sections(name,sections,n,mat,arm_weights)
    sleeve('Tapered sleeve',[(.13,0,.018,.062,.072),(.19,.003,.014,.079,.082),(.27,.002,.009,.065,.067),
                             (.36,0,.003,.057,.058),(.418,0,0,.053,.054),(.465,0,0,.058,.055),
                             (.54,0,0,.055,.053),(.63,0,0,.044,.047),(.694,0,0,.036,.037)],cloth)
    sleeve('French cuff',[(.674,0,0,.039,.041),(.698,0,0,.037,.039),(.717,0,0,.037,.039)],shirt)
    oval('Cuff link',(sign*.702,1.447,-.008),(.006,.006,.003),gold,side+'ForeArm',12,6)
    hand = side+'Hand'
    oval('Fingerless glove',(sign*.750,1.437,-.044),(.065,.039,.037),leather,hand)
    oval('Leather wrist wrap',(sign*.721,1.438,-.05),(.018,.041,.042),sole,hand)
    for j,z in enumerate((1.46,1.442,1.424,1.409)):
        oval('Knuckle',(sign*(.794-.004*abs(j-1)),z,-.021),(.020,.012,.013),skin,hand,12,8)
    oval('Folded thumb',(sign*.750,1.409,-.014),(.037,.015,.014),skin,hand,16,8)

ring_surface('Trouser waist',[(.895,0,.001,.105,.064),(.935,0,.004,.144,.090),
                             (.998,0,.009,.146,.096),(1.048,0,.009,.139,.089)],pants,'Hips')
for sign, side in [(1,'Left'),(-1,'Right')]:
    def pants_weights(x,y,z):
        if y > .86:
            return blend(side+'UpLeg','Hips',smoother((y-.86)/.14))
        return blend(side+'Leg',side+'UpLeg',smoother((y-.458)/.133))
    rows=[(.072, .083,.001,.052,.059),(.18,.082,-.005,.054,.060),(.31,.081,-.001,.057,.064),
          (.43,.081,.012,.060,.066),(.512,.081,.024,.065,.071),(.575,.081,.013,.065,.072),
          (.69,.083,.007,.073,.081),(.80,.085,.000,.078,.085),(.90,.085,.006,.075,.086),
          (.98,.078,.006,.064,.076),(1.02,.073,.006,.059,.068)]
    ring_surface('Tapered trouser leg',[(y,sign*x,f,rx,rf) for y,x,f,rx,rf in rows],pants,pants_weights)
    sweep('Pressed trouser crease',[(sign*x,y,f+rf+.001) for y,x,f,rx,rf in rows[1:-1]], .0018, seam,pants_weights)
    def shoe_weights(x,y,f):
        return blend(side+'Foot',side+'ToeBase',smoother((f-.083)/.079))
    ring_surface('Boot sole', [(.009,sign*.083,.048,.065,.132),(.023,sign*.083,.048,.065,.132),
                               (.043,sign*.083,.05,.064,.128)],sole,shoe_weights,32)
    ring_surface('Leather boot',[(.036,sign*.083,.047,.063,.121),(.055,sign*.083,.046,.063,.123),
                                 (.075,sign*.083,.041,.060,.117),(.105,sign*.083,.018,.055,.090),
                                 (.128,sign*.083,-.002,.052,.062),(.143,sign*.083,-.005,.051,.057)],
                 leather, shoe_weights,32)
    for i in range(4):
        fr=.052+i*.018
        y=.107-i*.009
        sweep('Boot lace',[(sign*.083-.023,y-.002,fr),(sign*.083,y,fr+.004),
                           (sign*.083+.023,y-.002,fr)],.0026,seam,shoe_weights,6)

# The base head is a closed sculpt with different front and back profiles.
head_rows = [
    (1.547,.013,.021,.031,.010),(1.562,.043,.056,.060,.008),
    (1.580,.074,.079,.077,.002),(1.605,.087,.088,.084,-.001),
    (1.628,.098,.092,.090,-.000),(1.652,.103,.099,.094,-.001),
    (1.678,.101,.094,.098,-.002),(1.706,.100,.091,.105,-.004),
    (1.732,.097,.087,.108,-.004),(1.757,.084,.074,.096,-.008),
    (1.780,.057,.048,.072,-.008),(1.797,.015,.015,.023,-.008)
]

def cross_head(y):
    for i in range(len(head_rows)-1):
        if y <= head_rows[i+1][0]:
            a,b=head_rows[i],head_rows[i+1]
            t=max(0,(y-a[0])/(b[0]-a[0]))
            p=head_rows[max(0,i-1)]
            q=head_rows[min(i+2,len(head_rows)-1)]
            vals=[]
            for j in range(1,5):
                c0,c1=p[j],q[j]
                m0=(b[j]-c0)*.5
                m1=(c1-a[j])*.5
                vals.append((2*t**3-3*t*t+1)*a[j]+(t**3-2*t*t+t)*m0+
                            (-2*t**3+3*t*t)*b[j]+(t**3-t*t)*m1)
            return vals
    return head_rows[-1][1:]

def gauss(x,y,cx,cy,wx,wy):
    return math.exp(-((x-cx)/wx)**2-((y-cy)/wy)**2)

def front_at(x,y):
    rx,front,_,center=cross_head(y)
    side=math.sqrt(max(0,1-(x/rx)**2))
    z=center+front*side**.64
    z+=.014*gauss(x,y,0,1.655,.016,.031)  # bridge
    z+=.013*gauss(x,y,0,1.637,.022,.012)  # rounded tip
    z+=.006*gauss(abs(x),y,.016,1.628,.008,.007)
    z-=.004*gauss(abs(x),y,.041,1.671,.029,.014)
    z+=.004*gauss(abs(x),y,.040,1.687,.034,.009)
    z+=.006*gauss(x,y,0,1.603,.040,.012)
    z+=.004*gauss(x,y,0,1.591,.037,.007)
    z+=.005*gauss(abs(x),y,.057,1.642,.028,.016)
    z+=.006*gauss(x,y,0,1.574,.047,.014)  # chin
    return z


def apply_portrait_texture(material):
    reference = Path(__file__).resolve().with_name('ranveer_face_reference.png')
    image = bpy.data.images.load(str(reference), check_existing=False)
    image.scale(512,512)
    image.pack()
    nodes = material.node_tree.nodes
    texture = nodes.new('ShaderNodeTexImage')
    texture.image = image
    uv = nodes.new('ShaderNodeUVMap')
    uv.uv_map = 'UVMap'
    material.node_tree.links.new(uv.outputs['UV'], texture.inputs['Vector'])
    material.node_tree.links.new(texture.outputs['Color'], nodes.get('Principled BSDF').inputs['Base Color'])


apply_portrait_texture(face)


# Sculpt height, image row, center, and horizontal image scale. The portrait
# is mapped onto the sculpt's UVs and faded into the modeled sides.
PORTRAIT_LANDMARKS = (
    (1.549, 268, 164, 870), (1.572, 253, 164, 895), (1.591, 233, 164, 920),
    (1.601, 217, 164, 939), (1.613, 205, 164, 915), (1.627, 191, 164, 883),
    (1.639, 182, 165, 887), (1.655, 166, 164, 863), (1.675, 150, 164, 862),
    (1.692, 129, 164, 860), (1.714, 103, 162, 872), (1.738, 81, 159, 855),
    (1.760, 65, 159, 835), (1.797, 47, 158, 800)
)


def face_landmarks(y):
    for first,last in zip(PORTRAIT_LANDMARKS,PORTRAIT_LANDMARKS[1:]):
        if y <= last[0]:
            f = max(0,(y-first[0])/(last[0]-first[0]))
            return tuple(a+(b-a)*f for a,b in zip(first[1:],last[1:]))
    return PORTRAIT_LANDMARKS[-1][1:]


face_sections, face_colors, face_uvs = [], [], []
steps = 80
for row in range(81):
    y = 1.547 + .25*row/80
    row_points = []
    rx, _, back, center = cross_head(y)
    image_row, image_center, image_scale = face_landmarks(y)
    for k in range(steps):
        theta = k*math.tau/steps
        x, facing = rx*math.sin(theta), math.cos(theta)
        z = front_at(x,y) if facing >= 0 else center+back*facing
        row_points.append((x,y,z))
        stubble = .32*gauss(y,abs(x),1.575,.057,.025,.044)
        projection = smoother((facing-.31)/.42) * smoother((y-1.547)/.020)
        photo_x = image_center+x*image_scale
        photo_y = image_row-(photo_x-image_center)*.015
        # Keep the reference's photographed temples from extending onto the cheeks.
        projection *= smoother((photo_x-88)/18) * smoother((240-photo_x)/18)
        face_uvs.append((photo_x/319, 1-photo_y/319))
        face_colors.append((projection, stubble, 0, 1))
    face_sections.append(row_points)
cross_sections('Sculpted portrait face',face_sections,steps,face,'Head',face_colors,face_uvs)

def sculpt_ear(sign):
    segments = 36
    sections, pigments = [], []
    outside, inside = rgba('ba8064'), rgba('855340')
    # Bowl, raised rim, and the fold into the skull. The upper half tilts back.
    for radius, offset, shadow in [
        (.03,.004,.55), (.28,.004,.48), (.52,.006,.28), (.68,.011,.08),
        (.82,.014,0), (.96,.009,.015), (1,.002,.035), (.92,-.008,.16),
        (.52,-.012,.24), (.03,-.012,.29)
    ]:
        ring = []
        for i in range(segments):
            theta = i * math.tau / segments
            vertical = radius * math.cos(theta)
            front = radius * math.sin(theta)
            width = .021 * (0.88 + .12 * vertical)
            x = sign * (.098 + offset - .009 * vertical ** 2)
            y = 1.652 + .031 * vertical
            depth = -.016 + width * front - .008 * vertical
            ring.append((x,y,depth))
            shade = min(1, shadow + .13 * max(0, front) * (1-radius))
            pigments.append(tuple(a+(b-a)*shade for a,b in zip(outside,inside)))
        sections.append(ring)
    cross_sections('Modeled ear with a tapered rim',sections,segments,ear,'Head',pigments)
    sweep('Inner ear fold',[(sign*.104,1.632,-.012),(sign*.109,1.642,-.006),
                           (sign*.110,1.654,-.008),(sign*.109,1.664,-.015),
                           (sign*.106,1.670,-.018)], [.0012,.0025,.0029,.0026,.0008],skin,'Head')


for sign in (-1,1):
    sculpt_ear(sign)

# Hair wraps around the head. The front crease and raised sweep give the
# side view a complete profile and keep the haircut recognizable at match scale.
def hair_surface(theta, t):
    facing = math.cos(theta)
    front = max(0, facing)
    s = math.sin(theta)
    # The temple line curves upward in front of the ear, then drops at the nape.
    hairline = 1.615 + .134 * front**1.01
    hairline += .034 * math.exp(-((facing-.02)/.31)**2)
    hairline += .005 * s * front
    base_y = hairline + (1.797-hairline) * math.sin(t*math.pi/2)
    rx, nose_side, back, center = cross_head(base_y)
    radial = math.cos(t*math.pi/2)**.78
    # Shell around every cross-section prevents the forehead or crown from
    # breaking through the silhouette as the head rotates.
    volume = radial * (.0015 + (.007 + .008*front) * smoother(t/.3))
    ripple = (.0005 + .0015*front) * math.sin(18*theta - 32*t) * radial * smoother(t/.22)
    x = (rx + volume + ripple)*s - .007*t**2
    ellipse = max(0, facing)**.64
    depth = (nose_side + volume + ripple)*ellipse if facing>=0 else (back+volume+ripple)*facing
    z = center + depth
    y = base_y + .019*t**2 + (.035+.018*s)*front*math.sin(t*math.pi)**1.25
    if t > .87:
        close = smoother((t-.87)/.13)
        x = (1-close)*x - close*.008
        z = (1-close)*z - close*.008
        y = (1-close)*y + close*1.823
    return x,y,z

hair_rings = [[hair_surface(k*math.tau/92, i/36) for k in range(92)] for i in range(36)]
hair_rings.append([(x+.00008*math.sin(k*math.tau/92),y,z+.00008*math.cos(k*math.tau/92))
                   for k in range(92) for x,y,z in [hair_surface(0,1)]])
hair_colors = []
scalp_tint, hair_tint = rgba('a7735a'), rgba('251c1d')
for row in range(len(hair_rings)):
    t = row / (len(hair_rings)-1)
    for k in range(92):
        a = math.tau*k/92
        tint = .13 + .73 * max(0, math.cos(a))**2
        width = .09 + .14*(1-max(0, math.cos(a)))
        pigment = tint + (1-tint)*smoother(t/width)
        hair_colors.append(tuple(a*(1-pigment)+b*pigment for a,b in zip(scalp_tint,hair_tint)))
cross_sections('Soft swept quiff and tapered sides', hair_rings, 92, hairCap, 'Head', hair_colors)
for i in range(11):
    theta = -1.06 + i*.19
    pts = []
    for j in range(13):
        t = .14 + j*.048
        a = theta + .94 * t
        x,y,z = hair_surface(a,t)
        pts.append((x+.0005*math.sin(a),y+.00045,z+.00055*math.cos(a)))
    sweep('Subtle swept hair texture', pts,
          [.0002 + .00045*math.sin(j*math.pi/12) for j in range(13)],
          hairLight, 'Head', 6)

bpy.ops.object.select_all(action='DESELECT')
for obj in parts:
    obj.select_set(True)
bpy.context.view_layer.objects.active=parts[0]
bpy.ops.object.join()
model=bpy.context.object
model.name='RanveerArena'
model.data.color_attributes.active_color = model.data.color_attributes['Pigment']
model.data.uv_layers.active = model.data.uv_layers['UVMap']
model.data.uv_layers.active.active_render = True
modifier=model.modifiers.new('Fight skeleton','ARMATURE')
modifier.object=rig
model.parent=rig
model.matrix_parent_inverse=rig.matrix_world.inverted()
bpy.context.view_layer.update()
bpy.ops.export_scene.gltf(filepath=str(target), export_format='GLB', export_image_format='JPEG', export_jpeg_quality=94,
    export_animations=False, export_draco_mesh_compression_enable=True,
    export_draco_mesh_compression_level=6,
    export_vertex_color='MATERIAL',export_all_vertex_colors=False,export_attributes=True)
