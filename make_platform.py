"""Sample CAD assembly for the aluminium sheet inspection platform.

Run:   python cad/make_platform.py
Needs: pip install cadquery
Writes: cad/inspection-platform-sample.step

This is a SAMPLE. It uses assumed values where the brief has no answer yet.
All sizes are in mm. Z = 0 is the table top. (0, 0) is the frame centre.
Front of the machine is -Y. Left of the machine is -X.

Assumptions used (change them here and run again, or edit in Fusion):
  sheet 200 x 200 x 3, rests on a printed nest ring, underside at Z = 70
  frame 200 x 200, frame top at Z = 26
  X screw on the front rail (Y = -90), motor on the right (+X) face
  Y screw on the left rail (X = -90), motor on the rear (+Y) face
  BO motor 65 x 22 x 18, shaft 5.5 x 9, coupling 14 dia, 24 long
  Tr8 x 2 screws, travel 130 mm, printed nuts, 688ZZ pillow blocks
  bridge columns outside the rear-left and front-right corners
  HC-SR04 face at Z = 113, 40 mm above a 3 mm sheet
"""
import math
import os
import cadquery as cq

# --------------------------------------------------------------------------
# Assumed sample dimensions (mm)
# --------------------------------------------------------------------------
D = dict(
    # sheet
    sheet_w=200.0, sheet_d=200.0, sheet_t=3.0, sheet_z0=70.0,
    # frame
    frame=200.0, block=24.0, rail_w=20.0, frame_z0=6.0, frame_h=20.0,
    leg_d=12.0,
    # nest ring: outer 164, inner 132, 6 thick; 4 posts on the rear and right rails
    ring_out=82.0, ring_in=66.0, ring_z0=64.0, ring_z1=70.0,
    post_size=8.0, post_pos=45.0, post_xy=90.0,
    # guide rods
    rod_d=8.0, rod_z=37.0, rod_off=7.0, rod_min=-80.0, rod_max=84.0,
    # carriage
    car_l=30.0, car_w=30.0, car_z0=30.0, car_h=14.0,
    # lead screws (axis Z = 52, from -80 to +79)
    screw_d=8.0, screw_z=52.0, screw_min=-80.0, screw_max=79.0,
    # pillow blocks (688ZZ), at -66 on each axis, clear of the corner
    pb_l=26.0, pb_w=22.0, pb_bore=16.0, pb_h=20.0, pb_pos=-66.0,
    # BO motor (normal yellow TT)
    mot_l=65.0, mot_w=22.0, mot_h=18.0, shaft_d=5.5, shaft_len=9.0,
    # coupling hubs: motor hub 9, TPU spider 6, screw hub 9 (X 70..94 or Y 70..94)
    cpl_d=14.0, cpl_hub=9.0, cpl_spider=6.0, cpl_start=70.0,
    # bridge
    col_pos=112.0, col=20.0, col_base=36.0, col_base_h=6.0, col_top=176.0,
    beam_w=20.0, beam_h=18.0, cblock=40.0, cblock_z0=168.0,
    sensor_above=40.0, sensor_w=45.0, sensor_d=20.0, sensor_t=4.0,
)
SAMPLE_CAR_X = 25.0   # sample position of the X carriage
SAMPLE_CAR_Y = 25.0   # sample position of the Y carriage

# derived
cpl_a0 = D["cpl_start"] + D["cpl_hub"] + D["cpl_spider"]          # 85
cpl_a1 = cpl_a0 + D["cpl_hub"]                                     # 94
FACE = D["frame"] / 2.0                                            # 100
sheet_top = D["sheet_z0"] + D["sheet_t"]                           # 67
sensor_z = sheet_top + D["sensor_above"]                           # 107


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
def box(x0, x1, y0, y1, z0, z1):
    """Axis-aligned box from corner to corner."""
    return (cq.Workplane("XY")
            .box(x1 - x0, y1 - y0, z1 - z0, centered=False)
            .translate((x0, y0, z0)))


def cyl(axis, start, a, b, length, d):
    """Cylinder. axis 'Z': a=x, b=y. axis 'X': a=y, b=z. axis 'Y': a=x, b=z."""
    s = cq.Workplane("XY").circle(d / 2.0).extrude(length)
    if axis == "Z":
        return s.translate((a, b, start))
    if axis == "X":
        return s.rotate((0, 0, 0), (0, 1, 0), 90).translate((start, a, b))
    return s.rotate((0, 0, 0), (1, 0, 0), -90).translate((a, start, b))


PARTS = []  # (name, shape, colour)


def add(name, shape, rgb):
    PARTS.append((name, shape.val(), rgb))


C_FRAME = (0.30, 0.34, 0.40)    # PETG dark grey
C_SHEET = (0.78, 0.80, 0.83)    # aluminium
C_STEEL = (0.62, 0.64, 0.66)    # rods and screws
C_MOTOR = (0.93, 0.76, 0.20)    # BO motor yellow
C_SENSOR = (0.15, 0.35, 0.75)   # HC-SR04 / edge sensor blue
C_NUT = (0.85, 0.45, 0.15)      # printed nut orange
C_TPU = (0.20, 0.60, 0.30)      # TPU spider green

# --------------------------------------------------------------------------
# Frame
# --------------------------------------------------------------------------
half = FACE                         # 100
blk = D["block"]                    # 24
fz0 = D["frame_z0"]                 # 6
fz1 = fz0 + D["frame_h"]            # 26
bc = half - blk / 2.0               # 88 (block centre)
rw = D["rail_w"]                    # 20
rail_len = D["frame"] - 2 * blk     # 152

for sx, sy, tag in ((1, 1, "RR"), (-1, 1, "RL"), (1, -1, "FR"), (-1, -1, "FL")):
    x0, x1 = sorted((sx * (half - blk), sx * half))
    y0, y1 = sorted((sy * (half - blk), sy * half))
    add("frame_block_" + tag, box(x0, x1, y0, y1, fz0, fz1), C_FRAME)
    add("frame_leg_" + tag,
        cyl("Z", 0.0, sx * bc, sy * bc, fz0, D["leg_d"]), C_FRAME)

r2 = rail_len / 2.0
add("rail_front", box(-r2, r2, -half, -half + rw, fz0, fz1), C_FRAME)
add("rail_rear", box(-r2, r2, half - rw, half, fz0, fz1), C_FRAME)
add("rail_left", box(-half, -half + rw, -r2, r2, fz0, fz1), C_FRAME)
add("rail_right", box(half - rw, half, -r2, r2, fz0, fz1), C_FRAME)

# --------------------------------------------------------------------------
# Sheet, nest ring and its four posts (on the rear and right rails)
# --------------------------------------------------------------------------
add("sheet_aluminium",
    box(-D["sheet_w"] / 2, D["sheet_w"] / 2,
        -D["sheet_d"] / 2, D["sheet_d"] / 2,
        D["sheet_z0"], sheet_top), C_SHEET)

ring = (box(-D["ring_out"], D["ring_out"], -D["ring_out"], D["ring_out"],
            D["ring_z0"], D["ring_z1"])
        .cut(box(-D["ring_in"], D["ring_in"], -D["ring_in"], D["ring_in"],
                 D["ring_z0"] - 1, D["ring_z1"] + 1)))

ps = D["post_size"] / 2.0
pp = D["post_pos"]
posts = (("rear_L", -pp, D["post_xy"], "x"),
         ("rear_R", pp, D["post_xy"], "x"),
         ("right_R", D["post_xy"], pp, "y"),
         ("right_F", D["post_xy"], -pp, "y"))
for tag, px, py, dirn in posts:
    add("nest_post_" + tag,
        box(px - ps, px + ps, py - ps, py + ps, fz1, D["ring_z0"]), C_FRAME)
    if dirn == "x":   # on the rear rail: lug runs in Y from the ring to the post
        lug = box(px - ps, px + ps, D["ring_out"], py + ps,
                  D["ring_z0"], D["ring_z1"])
    else:             # on the right rail: lug runs in X
        lug = box(D["ring_out"], px + ps, py - ps, py + ps,
                  D["ring_z0"], D["ring_z1"])
    ring = ring.union(lug)
add("nest_ring", ring, C_FRAME)

# --------------------------------------------------------------------------
# Guide rods and pillow blocks
# --------------------------------------------------------------------------
sx_axis = -(half - rw / 2.0)   # -90 : Y of the X screw
sy_axis = -(half - rw / 2.0)   # -90 : X of the Y screw
rz = D["rod_z"]
for i, off in enumerate((D["rod_off"], -D["rod_off"]), 1):
    add("guide_rod_x%d" % i,
        cyl("X", D["rod_min"], sx_axis + off, rz,
            D["rod_max"] - D["rod_min"], D["rod_d"]), C_STEEL)
    # Y rods start 2 mm later so the two inner rods do not cross at the corner
    add("guide_rod_y%d" % i,
        cyl("Y", D["rod_min"] + 2.0, sy_axis + off, rz,
            D["rod_max"] - D["rod_min"] - 2.0, D["rod_d"]), C_STEEL)

# X pillow block at X = pb_pos on the front rail
pbx = D["pb_pos"]
pbl2, pbw2, pbh2 = D["pb_l"] / 2.0, D["pb_w"] / 2.0, D["pb_h"] / 2.0
pb_zc = D["screw_z"]
blk_x = (box(pbx - pbl2, pbx + pbl2, sx_axis - pbw2, sx_axis + pbw2,
             pb_zc - pbh2, pb_zc + pbh2)
         .cut(cyl("X", pbx - pbl2 - 1, sx_axis, pb_zc, D["pb_l"] + 2, D["pb_bore"])))
add("pillow_block_x", blk_x, C_FRAME)
add("pillow_riser_x",
    box(pbx - 11, pbx + 11, sx_axis - 2, sx_axis + 2, fz1, pb_zc - pbh2), C_FRAME)

# Y pillow block at Y = pb_pos on the left rail
pby = D["pb_pos"]
blk_y = (box(sy_axis - pbw2, sy_axis + pbw2, pby - pbl2, pby + pbl2,
             pb_zc - pbh2, pb_zc + pbh2)
         .cut(cyl("Y", pby - pbl2 - 1, sy_axis, pb_zc, D["pb_l"] + 2, D["pb_bore"])))
add("pillow_block_y", blk_y, C_FRAME)
add("pillow_riser_y",
    box(sy_axis - 2, sy_axis + 2, pby - 11, pby + 11, fz1, pb_zc - pbh2), C_FRAME)

# --------------------------------------------------------------------------
# Lead screws
# --------------------------------------------------------------------------
add("screw_x",
    cyl("X", D["screw_min"], sx_axis, D["screw_z"],
        D["screw_max"] - D["screw_min"], D["screw_d"]), C_STEEL)
add("screw_y",
    cyl("Y", D["screw_min"], sy_axis, D["screw_z"],
        D["screw_max"] - D["screw_min"], D["screw_d"]), C_STEEL)

# --------------------------------------------------------------------------
# Motors, plates, couplings
#   X motor: on the +X face at the front-right corner (pointing +X)
#   Y motor: on the +Y face at the rear-left corner (pointing +Y)
#   plate 94..100, shaft 91..100, motor hub 85..94, spider 79..85, screw hub 70..79
# --------------------------------------------------------------------------
mz0 = D["screw_z"] - D["mot_h"] / 2.0
mz1 = D["screw_z"] + D["mot_h"] / 2.0

# X motor (right face)
add("motor_x", box(FACE, FACE + D["mot_l"], -100, -78, mz0, mz1), C_MOTOR)
add("motor_plate_x",
    box(cpl_a1, FACE, -94, -78, fz1, mz1)
    .cut(cyl("X", cpl_a1 - 1, sx_axis, D["screw_z"], 8, 12)), C_FRAME)
add("shaft_x",
    cyl("X", FACE - D["shaft_len"], sx_axis, D["screw_z"], D["shaft_len"], D["shaft_d"]),
    C_STEEL)
add("coupling_x_hub_motor",
    cyl("X", cpl_a0, sx_axis, D["screw_z"], cpl_a1 - cpl_a0, D["cpl_d"]), C_FRAME)
add("coupling_x_spider",
    cyl("X", D["screw_max"] - 0.0, sx_axis, D["screw_z"],
        cpl_a0 - D["screw_max"], D["cpl_d"]), C_TPU)
add("coupling_x_hub_screw",
    cyl("X", D["cpl_start"], sx_axis, D["screw_z"],
        D["screw_max"] - D["cpl_start"], D["cpl_d"]), C_FRAME)

# Y motor (rear face)
add("motor_y", box(sy_axis - D["mot_w"] / 2.0, sy_axis + D["mot_w"] / 2.0,
                   FACE, FACE + D["mot_l"], mz0, mz1), C_MOTOR)
add("motor_plate_y",
    box(-94, -78, cpl_a1, FACE, fz1, mz1)
    .cut(cyl("Y", cpl_a1 - 1, sy_axis, D["screw_z"], 8, 12)), C_FRAME)
add("shaft_y",
    cyl("Y", FACE - D["shaft_len"], sy_axis, D["screw_z"], D["shaft_len"], D["shaft_d"]),
    C_STEEL)
add("coupling_y_hub_motor",
    cyl("Y", cpl_a0, sy_axis, D["screw_z"], cpl_a1 - cpl_a0, D["cpl_d"]), C_FRAME)
add("coupling_y_spider",
    cyl("Y", D["screw_max"], sy_axis, D["screw_z"],
        cpl_a0 - D["screw_max"], D["cpl_d"]), C_TPU)
add("coupling_y_hub_screw",
    cyl("Y", D["cpl_start"], sy_axis, D["screw_z"],
        D["screw_max"] - D["cpl_start"], D["cpl_d"]), C_FRAME)

# --------------------------------------------------------------------------
# Carriages, nuts, sensor arms
# --------------------------------------------------------------------------
cz0, cz1 = D["car_z0"], D["car_z0"] + D["car_h"]
cl2, cw2 = D["car_l"] / 2.0, D["car_w"] / 2.0
bore_d = D["rod_d"] + 0.4
arm_top = sheet_top + 11.0          # 78
arm_plate_z0 = arm_top - 4.0        # 74
tip_z = sheet_top + 3.0             # 70 : edge sensor face, 3 mm above sheet


def carriage_x(xc):
    c = box(xc - cl2, xc + cl2, sx_axis - cw2, sx_axis + cw2, cz0, cz1)
    for off in (D["rod_off"], -D["rod_off"]):
        c = c.cut(cyl("X", xc - cl2 - 1, sx_axis + off, rz, D["car_l"] + 2, bore_d))
    add("carriage_x", c, C_FRAME)
    nut = (box(xc - 9, xc + 9, sx_axis - 10, sx_axis + 10, cz1,
               D["screw_z"] + 10)
           .cut(cyl("X", xc - 10, sx_axis, D["screw_z"], 20, D["screw_d"] + 0.2)))
    add("nut_x", nut, C_NUT)
    ax0, ax1 = xc + 3, xc + 11
    arm = (box(ax0, ax1, -104, -100, cz1, arm_top)
           .union(box(ax0, ax1, -104, -92, arm_plate_z0, arm_top)))
    add("sensor_arm_x", arm, C_FRAME)
    add("edge_sensor_x", box(ax0, ax1, -100, -92, tip_z, arm_plate_z0), C_SENSOR)


def carriage_y(yc):
    c = box(sy_axis - cw2, sy_axis + cw2, yc - cl2, yc + cl2, cz0, cz1)
    for off in (D["rod_off"], -D["rod_off"]):
        c = c.cut(cyl("Y", yc - cl2 - 1, sy_axis + off, rz, D["car_l"] + 2, bore_d))
    add("carriage_y", c, C_FRAME)
    nut = (box(sy_axis - 10, sy_axis + 10, yc - 9, yc + 9, cz1,
               D["screw_z"] + 10)
           .cut(cyl("Y", yc - 10, sy_axis, D["screw_z"], 20, D["screw_d"] + 0.2)))
    add("nut_y", nut, C_NUT)
    ay0, ay1 = yc + 3, yc + 11
    arm = (box(-104, -100, ay0, ay1, cz1, arm_top)
           .union(box(-104, -92, ay0, ay1, arm_plate_z0, arm_top)))
    add("sensor_arm_y", arm, C_FRAME)
    add("edge_sensor_y", box(-100, -92, ay0, ay1, tip_z, arm_plate_z0), C_SENSOR)


carriage_x(SAMPLE_CAR_X)
carriage_y(SAMPLE_CAR_Y)

# --------------------------------------------------------------------------
# Bridge columns, beam arms, centre block, HC-SR04 drop bracket
# --------------------------------------------------------------------------
cp = D["col_pos"]
col_half = D["col"] / 2.0
cb_half = D["col_base"] / 2.0
base_z1 = fz1 + D["col_base_h"]          # 32

for sx, sy, tag in ((-1, 1, "RL"), (1, -1, "FR")):
    cx, cy = sx * cp, sy * cp
    add("column_base_" + tag,
        box(cx - cb_half, cx + cb_half, cy - cb_half, cy + cb_half, fz1, base_z1),
        C_FRAME)
    col = (box(cx - col_half, cx + col_half, cy - col_half, cy + col_half,
               base_z1, D["col_top"])
           .cut(box(cx - col_half + 3, cx + col_half - 3,
                    cy - col_half + 3, cy + col_half - 3,
                    base_z1 + 4, D["col_top"] - 2)))
    add("column_" + tag, col, C_FRAME)

span = cp * (2.0 ** 0.5)                       # 158.4 = centre to column centre
cb_diag = D["cblock"] / 2.0 * (2.0 ** 0.5)     # 28.3 = centre to centre block face
arm_len = span - cb_diag                       # 130.1
arm_r = (span + cb_diag) / 2.0                 # 93.3 = arm centre radius
bz_c = D["col_top"] + D["beam_h"] / 2.0
for ang, tag in ((-45.0, "FR"), (135.0, "RL")):
    a = ang * 3.141592653589793 / 180.0
    arm = (cq.Workplane("XY")
           .box(arm_len, D["beam_w"], D["beam_h"], centered=True)
           .rotate((0, 0, 0), (0, 0, 1), ang)
           .translate((arm_r * math.cos(a), arm_r * math.sin(a), bz_c)))
    add("beam_arm_" + tag, arm, C_FRAME)

add("centre_block",
    box(-D["cblock"] / 2.0, D["cblock"] / 2.0, -D["cblock"] / 2.0,
        D["cblock"] / 2.0, D["cblock_z0"], D["col_top"] + D["beam_h"]), C_FRAME)

add("sensor_drop_bracket",
    box(-10, 10, -2, 2, sensor_z + D["sensor_t"], D["cblock_z0"]), C_FRAME)
add("hc_sr04_board",
    box(-D["sensor_w"] / 2.0, D["sensor_w"] / 2.0, -D["sensor_d"] / 2.0,
        D["sensor_d"] / 2.0, sensor_z, sensor_z + D["sensor_t"]), C_SENSOR)

# --------------------------------------------------------------------------
# Export
# --------------------------------------------------------------------------
assy = cq.Assembly(name="sheet_inspection_platform")
lo = [1e9, 1e9, 1e9]
hi = [-1e9, -1e9, -1e9]
for name, shape, rgb in PARTS:
    assy.add(shape, name=name, color=cq.Color(*rgb))
    bb = shape.BoundingBox()
    for i, (a, b) in enumerate(((bb.xmin, bb.xmax), (bb.ymin, bb.ymax), (bb.zmin, bb.zmax))):
        lo[i] = min(lo[i], a)
        hi[i] = max(hi[i], b)

out = "cad/inspection-platform-sample.step"
os.makedirs("cad", exist_ok=True)
assy.export(out)
print("parts:", len(PARTS))
print("multi-solid parts:", [n for n, s, c in PARTS if len(s.Solids()) > 1])
print("bbox: X %.1f..%.1f  Y %.1f..%.1f  Z %.1f..%.1f" % (lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]))
print("size: %.1f x %.1f x %.1f mm" % (hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]))
print("wrote", out)
