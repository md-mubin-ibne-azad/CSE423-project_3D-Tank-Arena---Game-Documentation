from OpenGL.GL import *
from OpenGL.GLU import *
from OpenGL.GLUT import *
import math
import random
import sys

# -------------------------
# Config
# -------------------------
camera_pos = (0, 35, 50)
VIEW_FOV = 60
WINDOW_W, WINDOW_H = 1000, 800
ARENA_HALF = 40
#rand_var = 423

# -------------------------t
# Game state
# -------------------------
tank_location = [0.0, 0.0, 0.0]  # x, y (unused), z
tank_heading = 0.0
turret_heading = 0.0
tank_health = 100
tank_lives = 5

shells_player = []
shells_enemies = []
obstacles = []
loot = []
visuals = []
adversaries = []

plane_data = {
    "x": -50.0,
    "y": 12.0,
    "z": 0.0,
    "dir": 1,
    "target": None,
    "missile": None,
}

camera_mode = "third_person"  # third_person | first_person | overhead
game_phase = "menu"  # menu | playing | paused | gameover

missed_shots = 0  # if reaches 10 -> gameover

# Cheats
cheat_auto = False   # auto-aim + auto-fire
cheat_freeze = False  # freeze screen

# -------------------------
# Entities
# -------------------------
class Shell:
    def __init__(self, x, z, angle_deg, owner):
        self.x = x
        self.z = z
        self.angle = angle_deg % 360.0
        self.owner = owner
        # player shells faster
        self.speed = 1.0 if owner == "player" else 0.4

    def advance(self):
        self.x += self.speed * math.sin(math.radians(self.angle))
        self.z += self.speed * math.cos(math.radians(self.angle))


class Opponent:
    def __init__(self, easy=False):
        self.x = random.uniform(-ARENA_HALF + 4, ARENA_HALF - 4)
        self.z = random.uniform(-ARENA_HALF + 4, ARENA_HALF - 4)
        self.health = 60 if easy else 100
        self.cooldown = 0
        self.heading = random.uniform(0, 360.0)
        self.speed = 0.012 if easy else 0.018  # Slower movement

    def step(self):
        dx = tank_location[0] - self.x
        dz = tank_location[2] - self.z
        dist = math.hypot(dx, dz)
        if dist < 12:
            self.heading = math.degrees(math.atan2(dx, dz))
        elif random.random() < 0.02:
            self.heading += random.uniform(-25, 25)

        nx = self.x + self.speed * math.sin(math.radians(self.heading))
        nz = self.z + self.speed * math.cos(math.radians(self.heading))
        # Prevent enemy-tank collision
        if _inside(nx, nz) and not _is_obstacle_at(nx, nz):
            if math.hypot(nx - tank_location[0], nz - tank_location[2]) > 2.0:  # Increase minimum distance
                self.x, self.z = nx, nz

        if self.cooldown > 0:
            self.cooldown -= 1


class LootBox:
    def __init__(self):
        self.x = random.uniform(-ARENA_HALF + 3, ARENA_HALF - 3)
        self.z = random.uniform(-ARENA_HALF + 3, ARENA_HALF - 3)
        self.kind = random.choice(["heal", "speed", "rapid"])


class Spark:
    def __init__(self, x, z, t=15):
        self.x = x
        self.z = z
        self.timer = t


# -------------------------
# Helpers
# -------------------------
def _inside(x, z):
    return -ARENA_HALF + 1 < x < ARENA_HALF - 1 and -ARENA_HALF + 1 < z < ARENA_HALF - 1


def _is_obstacle_at(x, z):
    for ox, oz in obstacles:
        if math.hypot(x - ox, z - oz) < 1.6:
            return True
    return False


def _closest_opponent():
    live = [o for o in adversaries if o.health > 0]
    if not live:
        return None
    return min(live, key=lambda o: math.hypot(tank_location[0] - o.x, tank_location[2] - o.z))


# -------------------------
# Init / Reset
# -------------------------
def _reset_arena():
    global tank_location, tank_heading, turret_heading, tank_health, tank_lives, missed_shots, plane_data
    tank_location = [0.0, 0.0, 0.0]
    tank_heading = 0.0
    turret_heading = 0.0
    tank_health = 150  # More health for player
    tank_lives = 7     # More lives for player
    shells_player.clear()
    shells_enemies.clear()
    visuals.clear()
    adversaries.clear()
    obstacles[:] = [
        (random.uniform(-ARENA_HALF + 3, ARENA_HALF - 3), random.uniform(-ARENA_HALF + 3, ARENA_HALF - 3))
        for _ in range(30)
    ]  # More trees
    loot[:] = [LootBox() for _ in range(6)]
    for _ in range(10):
        adversaries.append(Opponent(easy=True))
    missed_shots = 0
    plane_data = {"x": -50.0, "y": 12.0, "z": 0.0, "dir": 1, "target": None, "missile": None}


def _init_render():
    glClearColor(0.55, 0.75, 0.85, 1.0)
    glEnable(GL_DEPTH_TEST)
    glMatrixMode(GL_PROJECTION)
    glLoadIdentity()
    gluPerspective(VIEW_FOV, WINDOW_W / WINDOW_H, 0.1, 1000.0)


# -------------------------
# Text helper (template-like)
# -------------------------
def draw_text(x, y, text, font=GLUT_BITMAP_HELVETICA_18):
    glColor3f(1.0, 1.0, 1.0)
    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    gluOrtho2D(0, WINDOW_W, 0, WINDOW_H)
    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()
    glRasterPos2f(x, y)
    for b in text.encode("utf-8"):
        glutBitmapCharacter(font, b)
    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)


# -------------------------
# Rendering (draw_shapes)
# -------------------------
def draw_shapes():
    _draw_tank(tank_location[0], tank_location[2], tank_heading, highlight=True)

    for opp in adversaries:
        if opp.health > 0:
            _draw_tank(opp.x, opp.z, opp.heading, highlight=False)

    _draw_boundary()

    # Draw a more natural sun (higher, right side)
    glColor3f(1.0, 0.95, 0.2)
    glPushMatrix()
    glTranslatef(40, 60, -40)
    glutSolidSphere(4.5, 40, 40)
    glPopMatrix()

    # Draw realistic trees (trunk + canopy)
    for ox, oz in obstacles:
        # Trunk
        glColor3f(0.55, 0.27, 0.07)
        glPushMatrix()
        glTranslatef(ox, 0.6, oz)
        glRotatef(-90, 1, 0, 0)
        glutSolidCylinder(0.18, 1.2, 8, 6)
        glPopMatrix()
        # Canopy
        glColor3f(0.1, 0.7, 0.2)
        glPushMatrix()
        glTranslatef(ox, 1.4, oz)
        glutSolidSphere(0.6, 12, 12)
        glPopMatrix()



    # obstacles
    for ox, oz in obstacles:
        glColor3f(0.35, 0.22, 0.1)
        glPushMatrix()
        glTranslatef(ox, 0.2, oz)
        glRotatef(-90, 1, 0, 0)
        glutSolidCylinder(0.6, 1.2, 8, 6)
        glPopMatrix()
        glPushMatrix()
        glTranslatef(ox, 1.2, oz)
        glColor3f(0.1, 0.5, 0.1)
        glutSolidSphere(1.0, 8, 8)
        glPopMatrix()

    # loot
    for l in loot:
        if l.kind == "heal":
            glColor3f(0.1, 0.9, 0.2)
        elif l.kind == "speed":
            glColor3f(0.1, 0.8, 0.9)
        else:
            glColor3f(0.9, 0.1, 0.8)
        glPushMatrix()
        glTranslatef(l.x, 0.3, l.z)
        glutSolidCube(0.9)
        glPopMatrix()

    # shells
    glColor3f(1, 1, 0)
    for s in (shells_player + shells_enemies):
        glPushMatrix()
        glTranslatef(s.x, 0.3, s.z)
        glutSolidSphere(0.18, 8, 8)
        glPopMatrix()

    # visuals
    glColor3f(1.0, 0.5, 0.0)
    for sp in visuals:
        glPushMatrix()
        glTranslatef(sp.x, 0.8, sp.z)
        glutSolidSphere(0.6, 8, 8)
        glPopMatrix()

    # plane
    glColor3f(0.6, 0.6, 0.6)
    glPushMatrix()
    glTranslatef(plane_data["x"], plane_data["y"], plane_data["z"])
    glScalef(3.6, 0.4, 1.8)
    glutSolidCube(1)
    glPopMatrix()

    # plane missile
    if plane_data["missile"] is not None:
        m = plane_data["missile"]
        glPushMatrix()
        glTranslatef(m.x, 0.3, m.z)
        glutSolidSphere(0.22, 8, 8)
        glPopMatrix()


def _draw_tank(x, z, heading, highlight=False):
    glPushMatrix()
    glTranslatef(x, 0.5, z)
    glRotatef(heading, 0, 1, 0)
    if highlight:
        glColor3f(0.0, 0.2, 0.8)
    else:
        glColor3f(0.8, 0.15, 0.15)
    glutSolidCube(1.6)

    glPushMatrix()
    if highlight:
        d = turret_heading - heading
        glRotatef(d, 0, 1, 0)
    glTranslatef(0, 0.6, 0.9)
    glScalef(0.25, 0.25, 1.6)
    glutSolidCube(1)
    glPopMatrix()
    glPopMatrix()


def _draw_boundary():
    glColor3f(0.0, 0.0, 0.0)
    glBegin(GL_LINE_LOOP)
    glVertex3f(-ARENA_HALF, 0.05, -ARENA_HALF)
    glVertex3f(ARENA_HALF, 0.05, -ARENA_HALF)
    glVertex3f(ARENA_HALF, 0.05, ARENA_HALF)
    glVertex3f(-ARENA_HALF, 0.05, ARENA_HALF)
    glEnd()


# -------------------------
# Camera (setupCamera)
# -------------------------
def setupCamera():
    glMatrixMode(GL_PROJECTION)
    glLoadIdentity()
    gluPerspective(VIEW_FOV, WINDOW_W / WINDOW_H, 0.1, 1000.0)
    glMatrixMode(GL_MODELVIEW)
    glLoadIdentity()

    global camera_pos
    if camera_mode == "third_person":
        camx = tank_location[0] - 8.0 * math.sin(math.radians(tank_heading))
        camy = 6.0
        camz = tank_location[2] - 10.0 * math.cos(math.radians(tank_heading))
        gluLookAt(camx, camy, camz, tank_location[0], 0.5, tank_location[2], 0, 1, 0)
        camera_pos = (camx, camy, camz)
    elif camera_mode == "first_person":
        eye_x = tank_location[0]
        eye_y = 1.8
        eye_z = tank_location[2]
        sight_x = tank_location[0] + 10.0 * math.sin(math.radians(turret_heading))
        sight_z = tank_location[2] + 10.0 * math.cos(math.radians(turret_heading))
        gluLookAt(eye_x, eye_y, eye_z, sight_x, eye_y, sight_z, 0, 1, 0)
        camera_pos = (eye_x, eye_y, eye_z)
    else:  # overhead
        gluLookAt(0, 60, 0, 0, 0, 0, 0, 0, -1)
        camera_pos = (0, 60, 0)


# -------------------------
# Update (game_update)
# -------------------------
# -------------------------
# Game state updates for loot timers
# -------------------------
speed_boost_timer = 0
rapid_fire_timer = 0

def game_update(value=0):
    global game_phase, tank_health, missed_shots, turret_heading
    global speed_boost_timer, rapid_fire_timer

    # always schedule next tick
    if game_phase != "playing":
        glutTimerFunc(16, game_update, 0)
        return

    # freeze (cheat)
    if cheat_freeze:
        glutPostRedisplay()
        glutTimerFunc(16, game_update, 0)
        return

    # determine current step speed
    step = 1.2
    if speed_boost_timer > 0:
        step *= 1.5
        speed_boost_timer -= 1

    # player shells
    for sh in shells_player[:]:
        sh.advance()
        hit_enemy = False

        # hit opponent?
        for opp in adversaries:
            if opp.health > 0 and math.hypot(sh.x - opp.x, sh.z - opp.z) < 1.8:
                opp.health -= 50
                hit_enemy = True
                if sh in shells_player:
                    shells_player.remove(sh)
                visuals.append(Spark(sh.x, sh.z, t=20))
                break

        # collisions with obstacles, loot, plane or out-of-bounds
        if not hit_enemy:
            removed = False

            # obstacle
            for ox, oz in obstacles:
                if math.hypot(sh.x - ox, sh.z - oz) < 1.2:
                    if sh in shells_player:
                        shells_player.remove(sh)
                    visuals.append(Spark(sh.x, sh.z, t=12))
                    removed = True
                    break

            # loot box
            if not removed:
                for l in loot:
                    if math.hypot(sh.x - l.x, sh.z - l.z) < 1.0:
                        if sh in shells_player:
                            shells_player.remove(sh)
                        visuals.append(Spark(sh.x, sh.z, t=10))
                        removed = True
                        break

            # plane
            if not removed and math.hypot(sh.x - plane_data["x"], sh.z - plane_data["z"]) < 2.0:
                if sh in shells_player:
                    shells_player.remove(sh)
                visuals.append(Spark(sh.x, sh.z, t=14))
                removed = True

            # out of bounds
            if not removed and not _inside(sh.x, sh.z):
                if sh in shells_player:
                    shells_player.remove(sh)
                removed = True

            # count miss
            if removed:
                missed_shots += 1
                if missed_shots >= 10:
                    game_phase = "gameover"

    # enemy shells hitting player
    for sh in shells_enemies[:]:
        sh.advance()
        if math.hypot(sh.x - tank_location[0], sh.z - tank_location[2]) < 1.6:
            tank_health -= 10
            visuals.append(Spark(sh.x, sh.z, t=18))
            if sh in shells_enemies:
                shells_enemies.remove(sh)
            if tank_health <= 0:
                game_phase = "gameover"
                break
        elif not _inside(sh.x, sh.z):
            if sh in shells_enemies:
                shells_enemies.remove(sh)

    # enemy AI and firing
    for opp in adversaries:
        if opp.health > 0:
            opp.step()
            if _inside(opp.x, opp.z):
                if math.hypot(tank_location[0] - opp.x, tank_location[2] - opp.z) < 14 and opp.cooldown == 0:
                    ang = math.degrees(math.atan2(tank_location[0] - opp.x, tank_location[2] - opp.z))
                    sx = opp.x + 0.8 * math.sin(math.radians(ang))
                    sz = opp.z + 0.8 * math.cos(math.radians(ang))
                    shells_enemies.append(Shell(sx, sz, ang, "enemy"))
                    opp.cooldown = 120

    # plane movement & missile
    plane_data["x"] += 0.15 * plane_data["dir"]
    if abs(plane_data["x"]) > 50:
        plane_data["dir"] *= -1

    if plane_data["target"]:
        tgt = plane_data["target"]
        if plane_data["missile"] is None and tgt and tgt.health > 0:
            ang = math.degrees(math.atan2(tgt.x - plane_data["x"], tgt.z - plane_data["z"]))
            plane_data["missile"] = Shell(plane_data["x"], plane_data["z"], ang, "plane")

    if plane_data["missile"]:
        m = plane_data["missile"]
        m.advance()
        for opp in adversaries:
            if opp.health > 0 and math.hypot(m.x - opp.x, m.z - opp.z) < 2.0:
                opp.health -= 80
                visuals.append(Spark(m.x, m.z, t=30))
                plane_data["missile"] = None
                break
        if plane_data["missile"] and not _inside(m.x, m.z):
            plane_data["missile"] = None

    # visuals decay
    for v in visuals[:]:
        v.timer -= 1
        if v.timer <= 0:
            visuals.remove(v)

    # loot pickup (player touches loot)
    for l in loot[:]:
        if math.hypot(tank_location[0] - l.x, tank_location[2] - l.z) < 1.5:
            if l.kind == "heal":
                tank_health = min(tank_health + 30, 150)
            elif l.kind == "speed":
                speed_boost_timer = 300
            elif l.kind == "rapid":
                rapid_fire_timer = 300
            visuals.append(Spark(l.x, l.z, t=12))
            loot.remove(l)

    # rapid-fire player (if active)
    if rapid_fire_timer > 0:
        rapid_fire_timer -= 1
        if rapid_fire_timer % 6 == 0:  # shoot every few ticks
            sx = tank_location[0] + 1.6 * math.sin(math.radians(turret_heading))
            sz = tank_location[2] + 1.6 * math.cos(math.radians(turret_heading))
            shells_player.append(Shell(sx, sz, turret_heading, "player"))

    # win condition
    if not any(o.health > 0 for o in adversaries):
        game_phase = "gameover"
        visuals.append(Spark(0, 0, t=80))

    # cheat auto-aim + auto-fire
    if cheat_auto:
        target = _closest_opponent()
        if target and target.health > 0:
            dx = target.x - tank_location[0]
            dz = target.z - tank_location[2]
            desired_angle = math.degrees(math.atan2(dx, dz))
            diff = (desired_angle - turret_heading + 540) % 360 - 180
            if abs(diff) > 2:
                turret_heading += 3 * (1 if diff > 0 else -1)
            else:
                turret_heading = desired_angle
                if random.random() < 0.06:
                    sx = tank_location[0] + 1.6 * math.sin(math.radians(turret_heading))
                    sz = tank_location[2] + 1.6 * math.cos(math.radians(turret_heading))
                    shells_player.append(Shell(sx, sz, turret_heading, "player"))

    glutPostRedisplay()
    glutTimerFunc(16, game_update, 0)



# -------------------------
# Input handlers (template names)
# -------------------------
def keyboardListener(key, x, y):
    global tank_heading, tank_location, turret_heading, camera_mode, game_phase, cheat_auto, cheat_freeze

    ch = key.decode("utf-8") if isinstance(key, bytes) else key
    step = 1.2  # faster tank movement

    # Start / Restart
    if (game_phase == "menu" or game_phase == "gameover") and ch.lower() == "s":
        _reset_arena()
        game_phase = "playing"
        return

    # Quit (works with FreeGLUT)
    if (game_phase == "menu" or game_phase == "gameover") and ch.lower() == "q":
        try:
            glutLeaveMainLoop()
        except Exception:
            sys.exit(0)
        return

    if game_phase == "paused" and ch.lower() == "p":
        game_phase = "playing"
        return

    if game_phase == "playing":
        if ch == "a":
            tank_heading -= 6.0
        elif ch == "d":
            tank_heading += 6.0
        elif ch == "w":
            nx = tank_location[0] + step * math.sin(math.radians(tank_heading))
            nz = tank_location[2] + step * math.cos(math.radians(tank_heading))
            if _inside(nx, nz) and not _is_obstacle_at(nx, nz):
                tank_location[0], tank_location[2] = nx, nz
        elif ch == "s":
            nx = tank_location[0] - step * math.sin(math.radians(tank_heading))
            nz = tank_location[2] - step * math.cos(math.radians(tank_heading))
            if _inside(nx, nz) and not _is_obstacle_at(nx, nz):
                tank_location[0], tank_location[2] = nx, nz
        elif ch == " ":
            sx = tank_location[0] + 1.6 * math.sin(math.radians(turret_heading))
            sz = tank_location[2] + 1.6 * math.cos(math.radians(turret_heading))
            shells_player.append(Shell(sx, sz, turret_heading, "player"))
        elif ch.lower() == "c":
            cheat_auto = not cheat_auto
        elif ch.lower() == "v":
            cheat_freeze = not cheat_freeze
        elif ch.lower() == "p":
            game_phase = "paused"
        elif ch.lower() == "f":
            plane_data["target"] = _closest_opponent()


def specialKeyListener(key, x, y):
    global turret_heading, camera_pos
    if game_phase == "playing":
        if key == GLUT_KEY_LEFT:
            turret_heading -= 5.0
        elif key == GLUT_KEY_RIGHT:
            turret_heading += 5.0

    cx, cy, cz = camera_pos
    if key == GLUT_KEY_UP:
        cy += 1.0
    elif key == GLUT_KEY_DOWN:
        cy -= 1.0
    elif key == GLUT_KEY_HOME:
        cx -= 1.0
    elif key == GLUT_KEY_END:
        cx += 1.0
    camera_pos = (cx, cy, cz)


def mouseListener(button, state, x, y):
    if game_phase != "playing":
        return
    if button == GLUT_LEFT_BUTTON and state == GLUT_DOWN:
        sx = tank_location[0] + 1.6 * math.sin(math.radians(turret_heading))
        sz = tank_location[2] + 1.6 * math.cos(math.radians(turret_heading))
        shells_player.append(Shell(sx, sz, turret_heading, "player"))
    if button == GLUT_RIGHT_BUTTON and state == GLUT_DOWN:
        plane_data["target"] = _closest_opponent()


# -------------------------
# Display (showScreen)
# -------------------------
def showScreen():
    glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
    glLoadIdentity()
    glViewport(0, 0, WINDOW_W, WINDOW_H)

    setupCamera()
    draw_shapes()


    # HUD and overlays (all upper left)
    margin_top = WINDOW_H - 40
    line_height = 24
    draw_text(10, margin_top, f"Health: {tank_health}")
    draw_text(10, margin_top - line_height, f"Missed Shots: {missed_shots}/10")
    remaining = len([o for o in adversaries if o.health > 0])
    draw_text(10, margin_top - 2 * line_height, f"Enemies Remaining: {remaining}")
    draw_text(10, margin_top - 3 * line_height, f"Cheat Auto: {'ON' if cheat_auto else 'OFF'}    Freeze: {'ON' if cheat_freeze else 'OFF'}")

    overlay_y = margin_top - 5 * line_height
    if game_phase == "menu":
        draw_text(10, overlay_y, "Press 'S' to Start, 'Q' to Quit")
    elif game_phase == "paused":
        draw_text(10, overlay_y, "PAUSED - Press 'P' to Resume")
    elif game_phase == "gameover":
        if remaining == 0:
            draw_text(10, overlay_y, "You Won! Press 'S' to Restart or 'Q' to Quit")
        else:
            reason = "Health reached 0" if tank_health <= 0 else ("Missed 10 shots" if missed_shots >= 10 else "Game Over")
            draw_text(10, overlay_y, f"Game Over: {reason}")
            draw_text(10, overlay_y - line_height, "Press 'S' to Restart or 'Q' to Quit")

    glutSwapBuffers()


# -------------------------
# Main
# -------------------------
def main():
    glutInit()
    glutInitDisplayMode(GLUT_DOUBLE | GLUT_RGB | GLUT_DEPTH)
    glutInitWindowSize(WINDOW_W, WINDOW_H)
    glutInitWindowPosition(20, 20)
    glutCreateWindow(b"3D Tank Arena - Final")
    _init_render()

    glutDisplayFunc(showScreen)
    glutKeyboardFunc(keyboardListener)
    glutSpecialFunc(specialKeyListener)
    glutMouseFunc(mouseListener)

    _reset_arena()
    glutTimerFunc(16, game_update, 0)
    glutMainLoop()


if __name__ == "__main__":
    main()
