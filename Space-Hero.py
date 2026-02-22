from OpenGL.GL import *
from OpenGL.GLUT import *
from OpenGL.GLU import *
import random
import math
import time


#CONSTANTS
WINDOW_WIDTH = 1000
WINDOW_HEIGHT = 800
GAME_AREA_WIDTH = 800
GAME_AREA_HEIGHT = 600
PLAYER_SIZE = 25
ENEMY_SIZE = 20
PROJECTILE_SIZE = 8
BOSS_SIZE = 60
SMALL_BULLET_SIZE = PROJECTILE_SIZE * 0.60

STATE_COUNTDOWN = 0
STATE_PLAYING = 1
STATE_GAME_OVER = 2

ENEMY_SPAWN_BASE = 0.007
ENEMY_SPAWN_SCALE = 0.004
ENEMY_SPEED_BASE = 1.0
ENEMY_SPEED_PER_LEVEL = 0.12
ENEMY_MAX_ON_SCREEN = 4
MIN_SPAWN_GAP = 100

BOSS_HP = {5: 30, 10: 55, 15: 75}
BOSS_SPEED = {5: 0.7, 10: 0.8, 15: 1.0}
BOSS_SHOOT_INTERVAL = {5: 2.0, 10: 8.0, 15: 2.5}

BOMB_GRAVITY = -6.0
PLAYER_PROJECTILE_COOLDOWN = 0.3

#GLOBAL VARIABLES

game_state = STATE_COUNTDOWN
countdown_timer = 3.0
game_time = 0.0
score = 0
level = 1
lives = 5
highest_score = 0
cheat_mode = False
game_speed = 1.0
level_change_time = 0.0
next_level_score = 12.0

player_x = 0.0
player_y = -280.0
player_z = 0.0
player_speed = 5.0
keys_pressed = {'up': False, 'down': False, 'left': False, 'right': False}
key_timers = {'up': 0.0, 'down': 0.0, 'left': 0.0, 'right': 0.0}
KEY_ACTIVE_DURATION = 0.1

enemies = []
enemy_projectiles = []
player_projectiles = []
bonus_bombs = []
last_player_shot = 0.0
bonus_bomb_levels_spawned = set()

MAX_BOMBS = 3
bomb_inventory = 0
last_player_bomb_throw = 0.0
BOMB_THROW_COOLDOWN = 0.6
bomb_message = ""
bomb_message_timer = 0.0

bosses = []
boss_projectiles = []
boss_minions = []
recent_defeated_boss_type = None
post_boss_cooldown = 0.0
boss_lock_level = None
game_victory = False

boss_hit_particles = []
PARTICLE_LIFETIME = 0.6
PARTICLE_GRAVITY = -9.8
PARTICLE_COUNT_ON_HIT = 14

stars = []
STAR_SPEED = 40.0
SCORE_FILE = "last_score.txt"

canyon_left = -GAME_AREA_WIDTH/2
canyon_right = GAME_AREA_WIDTH/2

#UTILITY FUNCTIONS

def load_last_score():
    try:
        with open(SCORE_FILE, "r") as f:
            return float(f.read().strip())
    except:
        return 0.0

def save_last_score(score):
    try:
        with open(SCORE_FILE, "w") as f:
            f.write(str(int(score)))
    except:
        pass

def generate_stars():
    global stars
    stars = []
    for i in range(100):
        stars.append({
            'x': random.uniform(-GAME_AREA_WIDTH/2, GAME_AREA_WIDTH/2),
            'y': random.uniform(-GAME_AREA_HEIGHT/1.5, GAME_AREA_HEIGHT/1.5),
            'z': random.uniform(-10, 10),
            'size': random.uniform(1, 3),
            'speed': random.uniform(20, 80),
            'color': random.choice([(1,1,1), (1,0,0), (0,0,1), (0,1,0), (1,1,0)])
        })

def update_stars(dt):
    global stars
    if bosses:
        return
    for s in stars:
        s['y'] -= STAR_SPEED * dt * game_speed
        if s['y'] < -GAME_AREA_HEIGHT/2 - 20:
            s['y'] = GAME_AREA_HEIGHT/2 + 20
            s['x'] = random.uniform(-GAME_AREA_WIDTH/2, GAME_AREA_WIDTH/2)


#boss locking and victory state
boss_lock_level = None  # ensure level progression is locked until boss defeated
game_victory = False


#DRAWING HELPER FUNCTIONS

def draw_torus(inner_radius, outer_radius, sides, rings):
    for i in range(rings):
        for j in range(sides):
            #calculate angles
            u1 = (i / rings) * 2 * math.pi
            u2 = ((i + 1) / rings) * 2 * math.pi
            v1 = (j / sides) * 2 * math.pi
            v2 = ((j + 1) / sides) * 2 * math.pi
            
            #calculate vertices for this quad
            def torus_vertex(u, v):
                x = (outer_radius + inner_radius * math.cos(v)) * math.cos(u)
                y = (outer_radius + inner_radius * math.cos(v)) * math.sin(u)
                z = inner_radius * math.sin(v)
                return (x, y, z)
            
            v00 = torus_vertex(u1, v1)
            v01 = torus_vertex(u1, v2)
            v10 = torus_vertex(u2, v1)
            v11 = torus_vertex(u2, v2)
            
            glBegin(GL_QUADS)
            glVertex3f(*v00)
            glVertex3f(*v01)
            glVertex3f(*v11)
            glVertex3f(*v10)
            glEnd()

def draw_lines(vertices, thickness=1.0):

    if len(vertices) < 2:
        return
    
    glBegin(GL_QUADS)
    
    for i in range(0, len(vertices) - 1, 2):
        if i + 1 >= len(vertices):
            break
            
        x1, y1, z1 = vertices[i]
        x2, y2, z2 = vertices[i + 1]
        
        #calculate line direction
        dx = x2 - x1
        dy = y2 - y1
        length = math.sqrt(dx*dx + dy*dy)
        
        if length == 0:
            continue
            
        #normalize direction
        dx /= length
        dy /= length
        
        #calculate perpendicular offset for thickness
        offset_x = -dy * thickness / 2.0
        offset_y = dx * thickness / 2.0
        
        #draw quad representing the line
        glVertex3f(x1 + offset_x, y1 + offset_y, z1)  #top left
        glVertex3f(x1 - offset_x, y1 - offset_y, z1)  #bottom left
        glVertex3f(x2 - offset_x, y2 - offset_y, z2)  #bottom right
        glVertex3f(x2 + offset_x, y2 + offset_y, z2)  #top right
    
    glEnd()

def draw_circle_outline(radius, segments=48, thickness=0.5):
    glBegin(GL_QUADS)
    for i in range(segments):
        angle1 = (i / segments) * 2 * math.pi
        angle2 = ((i + 1) / segments) * 2 * math.pi
        
        #calculate inner and outer points
        cos1 = math.cos(angle1)
        sin1 = math.sin(angle1)
        cos2 = math.cos(angle2)
        sin2 = math.sin(angle2)
        
        #inner radius (slightly smaller)
        inner_rad = radius - thickness/2
        #outer radius (slightly larger)
        outer_rad = radius + thickness/2
        
        #four vertices for this quad segment
        glVertex3f(inner_rad * cos1, inner_rad * sin1, 0)  #inner point 1
        glVertex3f(inner_rad * cos2, inner_rad * sin2, 0)  #inner point 2
        glVertex3f(outer_rad * cos2, outer_rad * sin2, 0)  #outer point 2
        glVertex3f(outer_rad * cos1, outer_rad * sin1, 0)  #outer point 1
    glEnd()

def draw_disk(outer_radius, slices):
    glPushMatrix()
    glRotatef(90, 0, 1, 0) 
    #cone with zero height at top forms a flat disk
    gluCylinder(gluNewQuadric(), outer_radius, 0.0001, 0, slices, 5)
    glPopMatrix()
    

def draw_text(x, y, text, font=None):
    try:
        if font is None:
            font = GLUT_BITMAP_HELVETICA_18
        glColor3f(1, 1, 1)
        glMatrixMode(GL_PROJECTION)
        glPushMatrix()
        glLoadIdentity()
        gluOrtho2D(0, WINDOW_WIDTH, 0, WINDOW_HEIGHT)
        glMatrixMode(GL_MODELVIEW)
        glPushMatrix()
        glLoadIdentity()
        glRasterPos2f(x, y)
        for ch in text:
            try:
                glutBitmapCharacter(font, ord(ch))
            except:
                pass
        glPopMatrix()
        glMatrixMode(GL_PROJECTION)
        glPopMatrix()
        glMatrixMode(GL_MODELVIEW)
    except:
        pass

def draw_stars():
    glPointSize(2)
    for star in stars:
        glPushMatrix()
        glTranslatef(star['x'], star['y'], star['z'])
        glColor3f(*star['color'])
        glBegin(GL_POINTS)
        glVertex3f(0, 0, 0)
        glEnd()
        glPopMatrix()


#PLAYER AND COMBAT

def draw_player():
    glPushMatrix()
    glTranslatef(player_x, player_y, player_z)
    
    glColor3f(0.2, 0.8, 1.0)
    glRotatef(-90, 1, 0, 0)
    gluCylinder(gluNewQuadric(), PLAYER_SIZE/2, 0, PLAYER_SIZE, 12, 1)
   
    glColor3f(0.0, 0.6, 1.0)
    draw_disk(PLAYER_SIZE/2, 12)
    
    glColor3f(0.1, 0.7, 0.9)
    glPopMatrix()
    glPushMatrix()
    glTranslatef(player_x, player_y, player_z)
    
    glPushMatrix()
    glTranslatef(-PLAYER_SIZE * 0.7, 0, 0)
    glScalef(0.2, 1.0, 0.5)
    glutSolidCube(PLAYER_SIZE)
    glPopMatrix()
    
    glPushMatrix()
    glTranslatef(PLAYER_SIZE * 0.7, 0, 0)
    glScalef(0.2, 1.0, 0.5)
    glutSolidCube(PLAYER_SIZE)
    glPopMatrix()
    
    #left wing as cone
    glPushMatrix()
    glTranslatef(-PLAYER_SIZE * 0.8, PLAYER_SIZE * 0.2, 0)
    glRotatef(180, 0, 1, 0)  #point backward
    glRotatef(-90, 0, 0, 1)  #angle upward
    gluCylinder(gluNewQuadric(), PLAYER_SIZE/6, 0, PLAYER_SIZE/3, 6, 1)
    glPopMatrix()

    #right wing as cone
    glPushMatrix()
    glTranslatef(PLAYER_SIZE * 0.8, PLAYER_SIZE * 0.2, 0)
    glRotatef(180, 0, 1, 0)  #point backward
    glRotatef(30, 0, 0, 1)   #angle upward
    gluCylinder(gluNewQuadric(), PLAYER_SIZE/6, 0, PLAYER_SIZE/3, 6, 1)
    glPopMatrix()
    
    t = time.time()
    thruster_pulse = 0.8 + 0.2 * math.sin(t * 10.0)
    glColor3f(1.0, 0.5 * thruster_pulse, 0.0)
    glTranslatef(0, -PLAYER_SIZE * 0.8, 0)
    glRotatef(-90, 1, 0, 0)
    gluCylinder(gluNewQuadric(), PLAYER_SIZE/4 * thruster_pulse, 0, PLAYER_SIZE/2 * thruster_pulse, 8, 1)
    glPopMatrix()

def draw_enemy(enemy):
    glPushMatrix()
    glTranslatef(enemy['x'], enemy['y'], enemy['z'])
    
    size = ENEMY_SIZE
    if enemy['type'] == 'large':
        size = ENEMY_SIZE * 1.5
    elif enemy['type'] == 'small':
        size = ENEMY_SIZE * 0.7

    if enemy['type'] == 'large':
        #large enemy sphere with smaller sphere eyes
        glColor3f(0.2, 0.4, 1.0)
        gluSphere(gluNewQuadric(), size/2, 16, 16)
        glColor3f(1.0, 1.0, 1.0) #white eyes
        glPushMatrix()
        glTranslatef(size/4, -15+size/4, size/4)
        gluSphere(gluNewQuadric(), size/8, 8, 8)
        glPopMatrix()
        glPushMatrix()
        glTranslatef(-size/4, -15+size/4, size/4)
        gluSphere(gluNewQuadric(), size/8, 8, 8)
        glPopMatrix()

    elif enemy['type'] == 'medium':
        #medium enemy: a torus with a sphere in the middle (flying saucer)
        glColor3f(*enemy['color'])
        draw_torus(size/3, size/2.5, 12, 12)
        glColor3f(1.0, 1.0, 0.0)
        gluSphere(gluNewQuadric(), size/3, 10, 10)

    else:
        #small enemies: boss minion
        glColor3f(*enemy['color'])

        if enemy.get('shape') == 'sphere':
            gluSphere(gluNewQuadric(), size * 0.6, 14, 14)

        #small enemies base: cones
        else:
            glRotatef(90, 1, 0, 0)
            gluCylinder(gluNewQuadric(), size/2, 0, size, 10, 1)
            draw_disk(size/2, 10)

    glPopMatrix()

def draw_boss(boss):
    glPushMatrix()
    glTranslatef(boss['x'], boss['y'], boss['z'])

    flash = boss.get('hit_flash_timer', 0) > 0

    #Level 5 boss (octopus boss)
    if boss['type'] == 5:
        base = (0.8, 0.2, 0.8)
        color = (1.0, 1.0, 1.0) if flash else base
        glColor3f(*color)
        gluSphere(gluNewQuadric(), BOSS_SIZE, 20, 20)
        # "tentacles" (spikes)
        for i in range(8):
            angle = i * 45
            glPushMatrix()
            glRotatef(angle, 0, 0, 1)
            glTranslatef(BOSS_SIZE * 0.7, 0, 0)
            tent_color = (1.0, 0.8, 1.0) if flash else (0.6, 0.1, 0.6)
            glColor3f(*tent_color)
            gluCylinder(gluNewQuadric(), BOSS_SIZE/6, BOSS_SIZE/8, BOSS_SIZE * 0.8, 10, 1)
            glPopMatrix()
        #knives (4 main triangles)
        glColor3f(0.9, 0.9, 0.9)
        for i in range(4):
            angle = i * 90
            glPushMatrix()
            glRotatef(angle, 0, 0, 1)
            glTranslatef(BOSS_SIZE * 1.2, 0, 0)
            glRotatef(90, 0, 1, 0)
            gluCylinder(gluNewQuadric(), BOSS_SIZE/10, 0, BOSS_SIZE/2, 6, 1)
            glPopMatrix()
        #additional white triangles for flower pattern between main triangles
        glColor3f(1.0, 1.0, 1.0)
        for i in range(4):
            angle = 45 + i * 90
            glPushMatrix()
            glRotatef(angle, 0, 0, 1)
            glTranslatef(BOSS_SIZE * 1.2, 0, 0)
            glRotatef(90, 0, 1, 0)
            gluCylinder(gluNewQuadric(), BOSS_SIZE/10, 0, BOSS_SIZE/2, 6, 1)
            glPopMatrix()

    #level 10 boss (laser boss)
    elif boss['type'] == 10:
        flash = boss.get('hit_flash_timer', 0) > 0
        t = time.time()

        #pulse for effects (0..1)
        pulse = 0.5 + 0.5 * math.sin(t * 4.0)

        # base body (dark)
        base_color = (0.08, 0.08, 0.10)   #very dark, hostile
        flash_color = (1.0, 1.0, 1.0)

        glColor3f(*(flash_color if flash else base_color))
        gluSphere(gluNewQuadric(), BOSS_SIZE * 1.30, 26, 26)

        #subtle shield
        shell_shade = 0.12 + 0.05 * pulse
        glColor3f(shell_shade, shell_shade, shell_shade + 0.02)
        gluSphere(gluNewQuadric(), BOSS_SIZE * 1.15, 24, 24)

        # glowing red core
        core_r = 0.75 + 0.25 * pulse
        glColor3f(1.0, 0.10, 0.10)  # red hot
        gluSphere(gluNewQuadric(), BOSS_SIZE * (0.62 + 0.04 * pulse), 18, 18)

        # a smaller brighter core so it looks like its glowing
        glColor3f(1.0, 0.20 * core_r, 0.20 * core_r)
        gluSphere(gluNewQuadric(), BOSS_SIZE * (0.40 + 0.03 * pulse), 16, 16)

        #pulsing danger aura
        glPushMatrix()
        glRotatef((t * 80) % 360, 0, 0, 1)
        glColor3f(1.0, 0.25 + 0.35 * pulse, 0.0)
        radius = BOSS_SIZE * (1.95 + 0.12 * pulse)
        draw_circle_outline(radius, segments=48, thickness=0.5)
        glPopMatrix()

        glPushMatrix()
        glRotatef((-t * 120) % 360, 0, 0, 1)
        glColor3f(1.0, 0.10 + 0.25 * pulse, 0.0)
        radius = BOSS_SIZE * (2.20 + 0.10 * pulse)
        draw_circle_outline(radius, segments=48, thickness=0.5)
        glPopMatrix()

        # laser emitters with glow tips
        for i in range(4):
            angle = i * 90
            glPushMatrix()
            glRotatef(angle, 0, 0, 1)
            glTranslatef(BOSS_SIZE * 1.10, 0, 0)
            glRotatef(90, 0, 1, 0)

            #emitter body (dark red metal)
            glColor3f(0.35, 0.05, 0.05)
            gluCylinder(gluNewQuadric(), BOSS_SIZE / 4, BOSS_SIZE / 4, BOSS_SIZE / 2, 14, 1)

            #glowing tip (warns player that its gonna shoot a laser)
            tip_glow = 0.6 + 0.4 * pulse
            glColor3f(1.0, 0.15 * tip_glow, 0.15 * tip_glow)
            glTranslatef(0, 0, BOSS_SIZE / 2)
            draw_disk(BOSS_SIZE / 4, 14)

            glPopMatrix()
        for i in range(4):
            angle = i * 90
            glPushMatrix()
            glRotatef(angle, 0, 0, 1)
            glTranslatef(BOSS_SIZE * 1.0, 0, 0)
            glRotatef(90, 0, 1, 0)
            gluCylinder(gluNewQuadric(), BOSS_SIZE/4, BOSS_SIZE/4, BOSS_SIZE/2, 10, 1) #emitters are cylinders
            glColor3f(0.0, 1.0, 0.0) #green tip
            glTranslatef(0, 0, BOSS_SIZE/2)
            draw_disk(BOSS_SIZE/4, 10)
            glPopMatrix()

    #level 15 boss (bomb boss)
    elif boss['type'] == 15:
        base = (0.8, 0.4, 0.0)
        color = (1.0, 1.0, 1.0) if flash else base
        glColor3f(*color)
        draw_torus(BOSS_SIZE/4, BOSS_SIZE * 1.5, 20, 20)
        glColor3f(0.5, 0.2, 0.0) #darker orange
        for i in range(6):
            angle = i * 60
            glPushMatrix()
            glRotatef(angle, 0, 0, 1)
            glTranslatef(BOSS_SIZE * 1.3, 0, 0)
            glRotatef(90, 0, 1, 0)
            gluCylinder(gluNewQuadric(), BOSS_SIZE/4, BOSS_SIZE/4, BOSS_SIZE/2, 10, 1) #launchers are cylinders
            glColor3f(1.0, 0.6, 0.0)
            glTranslatef(0, 0, BOSS_SIZE/2)
            draw_disk(BOSS_SIZE/4, 10)
            glPopMatrix()

    #phase visuals
    phase = boss.get('phase_state', 1)
    rot = (time.time() * 120) % 360
    if phase >= 2:
        #rotating cubes ring
        glColor3f(1.0, 0.6, 0.2) if not flash else glColor3f(1.0,1.0,1.0)
        for i in range(8):
            angle = rot + i * 45
            glPushMatrix()
            glRotatef(angle, 0, 0, 1)
            glTranslatef(BOSS_SIZE * 1.8, 0, 0)
            glRotatef(rot, 0, 0, 1)
            glutSolidCube(BOSS_SIZE/6)
            glPopMatrix()
    if phase >= 3:
        #pulsing ring
        pulse = 1.0 + 0.2 * math.sin(time.time() * 6.0)
        glColor3f(1.0, 0.3, 0.3) if not flash else glColor3f(1.0,1.0,1.0)
        radius = BOSS_SIZE * 2.3 * pulse
        draw_circle_outline(radius, segments=20, thickness=0.5)

    glPopMatrix()

def draw_projectile(proj):
    if proj.get('type') in ('laser', 'laser_warning'):
        x = proj.get('x', 0.0)
        y = proj.get('y', 0.0)
        w = proj.get('width', 28)
        halfw = w / 2.0
        col = proj.get('color', (1.0, 0.2, 0.2))

        if proj.get('type') == 'laser':
            if proj.get('boss_y') is not None:
                y = proj.get('boss_y')
            if proj.get('boss_x') is not None:
                x = proj.get('boss_x')

        glPushMatrix()
        glColor3f(*col)

        bottom = -GAME_AREA_HEIGHT / 2
        if proj.get('type') == 'laser_warning':
            # Create vertices for two vertical lines
            vertices = [
                (x - halfw, y, 0), (x - halfw, bottom, 0),  #left line
                (x + halfw, y, 0), (x + halfw, bottom, 0)   #right line
            ]
            draw_lines(vertices, thickness=1.0)
        else:
            glBegin(GL_QUADS)
            glVertex3f(x - halfw, y, 0)
            glVertex3f(x + halfw, y, 0)
            glVertex3f(x + halfw, bottom, 0)
            glVertex3f(x - halfw, bottom, 0)
            glEnd()

        glPopMatrix()
        return

    #water bomb (level 15) (we failed to get the water animation right)
    if proj.get('type') == 'bomb' and proj.get('style') == 'water':
        x, y, z = proj['x'], proj['y'], proj['z']
        s = proj.get('size', PROJECTILE_SIZE * 2) * 3.5

        t = time.time()
        phase = proj.get('anim_phase', 0.0) + t * 5.5

        glPushMatrix()
        glTranslatef(x, y, z)

        #pulse + spin
        pulse = 1.0 + 0.14 * math.sin(phase)
        glRotatef((t * 200) % 360, 0, 0, 1)

        #water color animation
        c1 = 0.55 + 0.20 * math.sin(phase * 0.9)
        c2 = 0.75 + 0.20 * math.sin(phase * 1.1)

        #outer ring (BIG)
        glColor3f(0.15, c1, 1.0)
        draw_torus(s * 0.22 * pulse, s * 0.75, 20, 26)

        #inner ring
        glColor3f(0.25, c2, 1.0)
        draw_torus(s * 0.14 * pulse, s * 0.45, 18, 22)

        #core bubble
        glColor3f(0.35, 0.9, 1.0)
        gluSphere(gluNewQuadric(), s * 0.30, 16, 16)

        glPopMatrix()
        return


    #special rendering for bombs (non-water)
    if proj.get('type') == 'bomb' and proj.get('style') != 'water':
        x, y, z = proj.get('x', 0.0), proj.get('y', 0.0), proj.get('z', 0.0)
        s = proj.get('size', PROJECTILE_SIZE * 4)
        glPushMatrix()
        glTranslatef(x, y, z)
        if proj.get('owner') == 'player':
            #player thrown bomb 
            glColor3f(1.0, 0.3, 0.0)
            gluSphere(gluNewQuadric(), s, 24, 20)
            glColor3f(1.0, 0.6, 0.1)
            draw_torus(s * 0.15, s * 0.8, 16, 16)
            glColor3f(1.0, 0.9, 0.3)
            gluSphere(gluNewQuadric(), s * 0.4, 16, 12)
        else:
            #boss bomb bluish, darker than player;s
            glColor3f(0.2, 0.6, 1.0)
            gluSphere(gluNewQuadric(), s * 0.85, 18, 12)
            glColor3f(0.95, 0.7, 0.25)
            draw_torus(s * 0.25, s * 0.7, 12, 12)
        glPopMatrix()
        return

    glPushMatrix()
    glTranslatef(proj['x'], proj['y'], proj['z'])
    
    if proj.get('type') == 'bomb':
        bomb_size = proj.get('size', PROJECTILE_SIZE * 4)
        glColor3f(1.0, 0.4, 0.0)
        gluSphere(gluNewQuadric(), bomb_size, 20, 16)
        glColor3f(1.0, 0.7, 0.2)
        draw_torus(bomb_size * 0.15, bomb_size * 0.8, 16, 16)
    elif proj.get('type') == 'knife':
        #level 5 boss knives
        glColor3f(*proj.get('color', (1.0, 1.0, 1.0)))
        glRotatef(90, 1, 0, 0)  #points to player
        gluCylinder(
            gluNewQuadric(),
            PROJECTILE_SIZE * 0.6,   #base radius
            0,                       #tip
            PROJECTILE_SIZE * 1.8,   #length
            8,
            1
        )
        draw_disk(PROJECTILE_SIZE * 0.6, 8)
    else:
        glColor3f(*proj.get('color', (1.0, 1.0, 1.0)))
        gluSphere(gluNewQuadric(), SMALL_BULLET_SIZE, 10, 10)

    glPopMatrix()
    
def draw_bonus_bomb(bomb):
    glPushMatrix()
    glTranslatef(bomb['x'], bomb['y'], bomb['z'])

    #outer ring (like Boss Level 15)
    glColor3f(0.2, 0.6, 1.0)
    draw_torus(
        bomb['size'] * 0.30,   #inner radius (controls gap size)
        bomb['size'] * 0.25,          #outer radius
        20,                    #sides
        20                     #rings
    )

    #inner glowing ring 
    glColor3f(0.4, 0.8, 1.0)
    draw_torus(
        bomb['size'] * 0.20,   #smaller inner ring
        bomb['size'] * 0.55,
        16,
        16
    )

    glPopMatrix()

#Particle system

def spawn_particles(x, y, color=(1.0, 0.7, 0.2), count=PARTICLE_COUNT_ON_HIT):
    global boss_hit_particles
    for i in range(count):
        ang = random.uniform(0, 2 * math.pi)
        speed = random.uniform(1.0, 6.0)
        vx = math.cos(ang) * speed
        vy = math.sin(ang) * speed
        boss_hit_particles.append({'x': x + random.uniform(-6, 6), 'y': y + random.uniform(-6, 6), 'vx': vx, 'vy': vy, 'life': PARTICLE_LIFETIME, 'color': color, 'size': random.uniform(3, 8)})


def update_particles(dt):
    global boss_hit_particles
    for p in boss_hit_particles[:]:
        p['vx'] *= 0.995
        p['vy'] += PARTICLE_GRAVITY * dt * 0.2
        p['x'] += p['vx'] * dt * 60
        p['y'] += p['vy'] * dt * 60
        p['life'] -= dt
        if p['life'] <= 0:
            boss_hit_particles.remove(p)


def draw_particles():
    if not boss_hit_particles:
        return
    glPointSize(2)
    for p in boss_hit_particles[:]:
        glColor3f(*p['color'])
        glBegin(GL_QUADS)
        s = p['size']
        glVertex3f(p['x']-s, p['y']-s, 0)
        glVertex3f(p['x']+s, p['y']-s, 0)
        glVertex3f(p['x']+s, p['y']+s, 0)
        glVertex3f(p['x']-s, p['y']+s, 0)
        glEnd()

#GAME LOGIC FUNCTIONS

def update_countdown(dt):
    global countdown_timer, game_state
    countdown_timer -= dt
    if countdown_timer <= 0:
        game_state = STATE_PLAYING
        countdown_timer = 3.0

def update_player(dt):
    global player_x, player_y, keys_pressed, key_timers

    #clear expired keys
    current_time = time.time()
    for key in ['up', 'down', 'left', 'right']:
        if keys_pressed[key] and current_time > key_timers[key]:
            keys_pressed[key] = False

    #player boundaries
    min_x = -GAME_AREA_WIDTH/2 + PLAYER_SIZE/2 + 8
    max_x = GAME_AREA_WIDTH/2 - PLAYER_SIZE/2 - 8

    max_y = GAME_AREA_HEIGHT / 2 - PLAYER_SIZE
    min_y = -GAME_AREA_HEIGHT / 2 + PLAYER_SIZE

    if keys_pressed['left']:
        player_x -= player_speed * dt * 60
    if keys_pressed['right']:
        player_x += player_speed * dt * 60
    if keys_pressed['up']:
        player_y += player_speed * dt * 60
    if keys_pressed['down']:
        player_y -= player_speed * dt * 60

    #constrain inside fixed play area
    player_x = max(min_x, min(max_x, player_x))
    player_y = max(min_y, min(max_y, player_y))

#ENEMIES AND UI

def get_stage_enemy_types(level):
    if 1 <= level <= 4:
        return ['small']
    elif 6 <= level <= 9:
        return ['small', 'medium']
    elif 11 <= level <= 14:
        return ['small', 'medium', 'large']
    else:
        return []

def spawn_enemies(dt):
    global enemies
    
    #spawn basic enemies at top, moving down
    spawn_chance = ENEMY_SPAWN_BASE + max(0, (level - 2)) * ENEMY_SPAWN_SCALE
    if level == 1:
        spawn_chance *= 0.35
    if bosses:
        return

    if len(enemies) >= ENEMY_MAX_ON_SCREEN:
        return

    if random.random() < spawn_chance * game_speed * 0.6:
        minx = -GAME_AREA_WIDTH/2 + 30
        maxx = GAME_AREA_WIDTH/2 - 30
        attempts = 6
        chosen = None
        for _ in range(attempts):
            x = random.uniform(minx, maxx)
            close = False
            for e in enemies:
                if abs(e['x'] - x) < MIN_SPAWN_GAP:
                    close = True
                    break
            if not close:
                chosen = x
                break
        if chosen is None:
            chosen = random.uniform(minx, maxx)

        stage_types = get_stage_enemy_types(level)         
        if not stage_types:
            return

        enemy_type = random.choice(stage_types)

        speed = (ENEMY_SPEED_BASE + max(0, (level - 2)) * ENEMY_SPEED_PER_LEVEL) * game_speed
        enemies.append({
            'x': chosen,
            'y': GAME_AREA_HEIGHT/2,
            'z': 0,
            'type': enemy_type,
            'speed': speed,
            'shoot_timer': random.uniform(0, BOSS_SHOOT_INTERVAL.get(5, 2.0)),
            'color': (0.2, 0.4, 1.0) if enemy_type == 'large' else (1.0, 0.2, 0.2) if random.random() > 0.5 else (0.2, 0.2, 1.0)
        })

def update_enemies(dt):
    global enemies, enemy_projectiles
    
    for enemy in enemies[:]:
        enemy['y'] -= enemy['speed'] * dt * 60
        
        #enemies start attacking only after level 2 starts
        if level >= 2:
            enemy['shoot_timer'] += dt
            if enemy['shoot_timer'] > 2.0 and random.random() < 0.22:
                enemy['shoot_timer'] = 0.0
                enemy_projectiles.append({
                    'x': enemy['x'],
                    'y': enemy['y'],
                    'z': enemy['z'],
                    'vx': 0,
                    'vy': -4.0 * game_speed,
                    'vz': 0,
                    'color': (1.0, 0.0, 0.0)
                })
        
        if enemy['y'] < -GAME_AREA_HEIGHT/2 - 50:
            if enemy in enemies:
                enemies.remove(enemy)

def spawn_bosses():
    global bosses, boss_lock_level
    
    #level 5 boss (spiky ball boss)
    if level == 5 and not any(b['type'] == 5 for b in bosses):
        bosses.append({
            'x': 0,
            'y': GAME_AREA_HEIGHT/2 + 50,
            'z': 0,
            'type': 5,
            'health': BOSS_HP.get(5, 10),
            'move_timer': 0.0,
            'shoot_timer': 0.0,
            'speed': BOSS_SPEED.get(5, 1.5) * game_speed,
            'retreat_y': GAME_AREA_HEIGHT/4,
            'approach_y': max(player_y + 140, -GAME_AREA_HEIGHT/2 + 120),
            'vert_dir': -1,
            'vert_speed': BOSS_SPEED.get(5, 1.5) * 0.9 * game_speed,
            'vert_pause': 0.0,
            'orbit_center_x' : 0.0,
            'orbit_center_y' : GAME_AREA_HEIGHT/2+50,
            'orbit_radius' : 260.0,
        })
        boss_lock_level = 5
    
    #level 10 boss (laser boss)
    if level == 10 and not any(b['type'] == 10 for b in bosses):
        bosses.append({
            'x': 0,
            'y': GAME_AREA_HEIGHT/2 + 50,
            'z': 0,
            'type': 10,
            'health': BOSS_HP.get(10, 20),
            'laser_timer': 0.0,
            'minion_timer': 0.0,
            'speed': BOSS_SPEED.get(10, 1.0) * game_speed,
            'retreat_y': GAME_AREA_HEIGHT/4,
            'approach_y': max(player_y + 140, -GAME_AREA_HEIGHT/2 + 120),
            'vert_dir': -1,
            'vert_speed': BOSS_SPEED.get(10, 1.0) * 0.9 * game_speed,
            'vert_pause': 0.0
        })
        boss_lock_level = 10
    
    #level 15 boss (bomb boss)
    if level == 15 and not any(b['type'] == 15 for b in bosses):
        bosses.append({
            'x': 0,
            'y': GAME_AREA_HEIGHT/2 + 50,
            'z': 0,
            'type': 15,
            'health': BOSS_HP.get(15, 30),
            'bomb_timer': 0.0,
            'minion_timer': 0.0,
            'move_timer': 0.0,
            'speed': BOSS_SPEED.get(15, 1.2) * game_speed,
            'retreat_y': GAME_AREA_HEIGHT/4,
            'approach_y': max(player_y + 140, -GAME_AREA_HEIGHT/2 + 120),
            'vert_dir': -1,
            'vert_speed': BOSS_SPEED.get(15, 1.2) * 0.9 * game_speed,
            'vert_pause': 0.0,
            'large_spawn_timer': 0.0,
            'large_spawn_cooldown': random.uniform(4.0, 8.0),
            'max_large_minions': 3
        })
        boss_lock_level = 15


#BOSS HANDLERS

def handle_boss_type_5(boss, dt):

    global boss_projectiles
    boss['move_timer'] += dt
    boss['shoot_timer'] += dt

    boss['phase'] += dt * 1.5
    boss['x'] += math.sin(boss['phase']) * 1.2 * dt * 60
    boss['y'] += math.sin(boss['phase']) * 0.3 * dt * 60

    #dash (random)
    if boss['dash_cooldown'] <= 0 and random.random() < 0.02:
        boss['dash_timer'] = 0.25
        boss['dash_dir'] = math.copysign(1.0, player_x - boss['x']) if player_x != boss['x'] else 1.0
        boss['dash_cooldown'] = 1.8
        boss['intangible'] = True

    if boss['dash_timer'] > 0:
        boss['x'] += boss.get('dash_dir', 1.0) * 8.0 * dt * 60
        boss['dash_timer'] -= dt
        if boss['dash_timer'] <= 0.0:
            boss['intangible'] = False
    boss['dash_cooldown'] = max(0.0, boss['dash_cooldown'] - dt)

    #dash warning knife attack
    if boss['shoot_timer'] > BOSS_SHOOT_INTERVAL.get(5, 2.0) and boss.get('dash_warning', 0.0) <= 0.0 and boss['dash_cooldown'] <= 0.0:
        boss['shoot_timer'] = 0.0
        boss['dash_warning'] = 0.45
        boss['dash_target_x'] = player_x
        boss['dash_cooldown'] = 1.8
        spawn_particles(boss['x'], boss['y'] + 6, color=(1.0,0.4,0.2), count=6)

    #process dash warning
    if boss.get('dash_warning', 0.0) > 0.0:
        boss['dash_warning'] = max(0.0, boss.get('dash_warning', 0.0) - dt)
        if boss.get('dash_warning', 0.0) == 0.0:
            boss['dash_timer'] = 0.25
            boss['dash_dir'] = math.copysign(1.0, boss.get('dash_target_x', boss['x']) - boss['x']) if boss.get('dash_target_x') is not None else 1.0
            spawn_particles(boss['x'] + 10 * boss['dash_dir'], boss['y'], color=(1.0,0.6,0.3), count=8)

            for i in range(3):
                ang = math.atan2(player_y - boss['y'], player_x - boss['x']) + random.uniform(-0.25, 0.25)
                speed = 6.0 * game_speed
                boss_projectiles.append({
                    'x': boss['x'] + math.cos(ang) * (BOSS_SIZE * 0.6),
                    'y': boss['y'] + math.sin(ang) * (BOSS_SIZE * 0.6),
                    'z': 0,
                    'vx': math.cos(ang) * speed,
                    'vy': math.sin(ang) * speed,
                    'vz': 0,
                    'color': (1.0,0.6,0.2),
                    'damage': 1,
                    'size': PROJECTILE_SIZE * 1.1,
                    'type': 'knife'
                })
            boss['intangible'] = True


def handle_boss_type_10(boss, dt):
    global boss_projectiles, boss_minions
    boss['laser_timer'] += dt
    boss['minion_timer'] += dt

    boss['orbit_phase'] += dt * 0.9

    #handles boss orbit
    cx = boss.get('orbit_center_x', 0.0)
    r = boss.get('orbit_radius', 220.0)

    boss['x'] = cx + math.cos(boss['orbit_phase']) * r
    boss['y'] += math.sin(boss['orbit_phase'] * 0.9) * 0.35 * dt * 60

    #handles laser
    if boss['laser_timer'] > BOSS_SHOOT_INTERVAL.get(10, 3.0) and boss.get('telegraph_timer',0.0) <= 0.0 and not boss.get('queued_shot'):
        boss['laser_timer'] = 0.0

        laser_width = 28
        locked_x = boss['x']

        boss['queued_shot'] = {
            'type': 'laser',
            'duration': 0.75,
            'width': laser_width,
            'x': locked_x,
            'color' : (1.0, 0.2, 0.2)
        }

        boss['telegraph_timer'] = 0.1

        boss_projectiles.append({
            'type': 'laser_warning',
            'x': locked_x,
            'y': boss['y'],
            'z': 0,
            'time_left': boss['telegraph_timer'],
            'width': laser_width,
            'color': (1.0, 0.3, 0.3)
        })

        spawn_particles(boss['x'], boss['y'], color=(1.0,0.2,0.2), count=16)

    #minions spawn after every 3sec
    if boss['minion_timer'] > 3.0:
        boss['minion_timer'] = 0.0
        for i in range(3):
            angle = random.uniform(0, 360)
            rad = math.radians(angle)
            boss_minions.append({
                'x': boss['x'] + math.cos(rad) * 100,
                'y': boss['y'] + math.sin(rad) * 100,
                'z': 0,
                'speed': 1.35 * game_speed,
                'type': 'small',
                'color': (0.8, 0.5, 0.2),
            })


def handle_boss_type_15(boss, dt):
    
    global boss_minions, enemies, level, game_speed
    boss['bomb_timer'] += dt
    boss['minion_timer'] += dt
    boss['move_timer'] += dt

    #small horizontal tracking
    dx = player_x - boss['x']
    if abs(dx) > 0.1:
        boss['x'] += (dx / abs(dx)) * 0.9 * dt * 60

    boss['phase'] += dt * 1.0
    boss['y'] += math.sin(boss['phase'] * 0.7) * 0.4 * dt * 60

    #boss hops around
    if boss['hop_timer'] <= 0 and random.random() < 0.015:
        boss['hop_timer'] = 0.4
        boss['hop_dir_x'] = math.copysign(1.0, player_x - boss['x']) if player_x != boss['x'] else 1.0
    if boss['hop_timer'] > 0:
        boss['x'] += boss.get('hop_dir_x', 1.0) * 10.0 * dt * 60
        boss['hop_timer'] -= dt

    if boss['bomb_timer'] > BOSS_SHOOT_INTERVAL.get(15, 2.5) and boss.get('telegraph_timer',0.0) <= 0.0 and not boss.get('queued_shot'):
        boss['bomb_timer'] = 0.0
        dy = player_y - boss['y']
        dist = math.sqrt(dx*dx + dy*dy)
        if dist > 0.1:
            vx = (dx / dist) * 2.2
            vy = (dy / dist) * 2.2
            boss['queued_shot'] = {
                'type': 'bomb',
                'vx': vx,
                'vy': vy,
                'damage': 2,
                'size': PROJECTILE_SIZE * 1.1,
                'style': 'water',
                'anim_phase': random.uniform(0, 2 * math.pi),
            }
            boss['telegraph_timer'] = 0.6
            spawn_particles(boss['x'], boss['y'], color=(0.2,0.6,1.0), count=10)
    #boss spawns a minion every 4 sec
    if boss['minion_timer'] > 4.0:
        boss['minion_timer'] = 0.0
        available = max(0, 2 - len(boss_minions))
        for i in range(available):
            angle = random.uniform(0, 360)
            rad = math.radians(angle)
            boss_minions.append({
                'x': boss['x'] + math.cos(rad) * 120,
                'y': boss['y'] + math.sin(rad) * 120,
                'z': 0,
                'speed': 2.5 * game_speed,
                'type': 'small',
                'color': (0.8, 0.5, 0.2),
                'shape' : 'sphere'
            })

    #occasionally spawn large enemies as reinforcements (level 15 boss special)
    boss.setdefault('large_spawn_timer', 0.0)
    boss.setdefault('large_spawn_cooldown', boss.get('large_spawn_cooldown', 6.0))
    boss.setdefault('max_large_minions', boss.get('max_large_minions', 3))

    boss['large_spawn_timer'] += dt
    if boss['large_spawn_timer'] > boss['large_spawn_cooldown']:
        boss['large_spawn_timer'] = 0.0
        #only spawn if below cap
        current_large = sum(1 for e in enemies if e.get('type') == 'large')
        if current_large < boss['max_large_minions']:
            sx = boss['x'] + random.uniform(-100, 100)
            sy = boss['y'] - (BOSS_SIZE * 0.6)
            speed = (ENEMY_SPEED_BASE + max(0, (level-2)) * ENEMY_SPEED_PER_LEVEL) * 0.7 * game_speed
            enemies.append({
                'x': sx,
                'y': sy,
                'z': 0,
                'type': 'large',
                'speed': speed,
                'shoot_timer': random.uniform(0, BOSS_SHOOT_INTERVAL.get(5, 2.0)),
                'color': (0.2, 0.4, 1.0)
            })
            spawn_particles(sx, sy, color=(0.2, 0.6, 1.0), count=12)
            boss['large_spawn_cooldown'] = random.uniform(4.0, 9.0)


def update_bosses(dt):
    global bosses, boss_projectiles, boss_minions

    try:
        for boss in bosses[:]:
            #decrement flash timer
            boss['hit_flash_timer'] = max(0.0, boss.get('hit_flash_timer', 0.0) - dt)
            boss.setdefault('phase', random.random() * 2 * math.pi)
            boss.setdefault('dash_timer', 0.0)
            boss.setdefault('dash_cooldown', 0.0)
            boss.setdefault('hop_timer', 0.0)
            boss.setdefault('orbit_phase', boss.get('phase', 0.0))

            #ensure boss does not reach player at bottom of screen - safeish zone, boss can still do non melee damage
            boss.setdefault('retreat_y', GAME_AREA_HEIGHT/3)
            boss.setdefault('approach_y', max(player_y + 140, -GAME_AREA_HEIGHT/2 + 120))
            boss.setdefault('vert_dir', boss.get('vert_dir', -1))
            boss.setdefault('vert_speed', boss.get('vert_speed', boss.get('speed',1.0) * 0.9 * game_speed))
            boss.setdefault('vert_pause', boss.get('vert_pause', 0.0))

            if boss['vert_pause'] > 0.0:
                boss['vert_pause'] = max(0.0, boss['vert_pause'] - dt)
            else:
                boss['y'] += boss['vert_dir'] * boss['vert_speed'] * dt * 60

                if boss['vert_dir'] < 0 and boss['y'] <= boss['approach_y'] + 4:
                    boss['y'] = boss['approach_y']
                    boss['vert_dir'] = 1
                    boss['vert_pause'] = 0.4
                #if moving up and reached retreat point near top, reverse to approach
                elif boss['vert_dir'] > 0 and boss['y'] >= boss['retreat_y'] - 4:
                    boss['y'] = boss['retreat_y']
                    boss['vert_dir'] = -1
                    boss['vert_pause'] = 0.6

            #after arriving at target_y, boss shoots player with some telegraphing

            if boss.get('telegraph_timer', 0.0) > 0.0:
                boss['telegraph_timer'] = max(0.0, boss.get('telegraph_timer', 0.0) - dt)
                if boss.get('telegraph_timer', 0.0) == 0.0 and boss.get('queued_shot'):
                    shot = boss.pop('queued_shot')
                    if shot.get('type') == 'target':
                        boss_projectiles.append({
                            'x': boss['x'],
                            'y': boss['y'],
                            'z': boss['z'],
                            'vx': shot['vx'],
                            'vy': shot['vy'],
                            'vz': 0,
                            'color': shot.get('color', (1.0,0.5,0.0)),
                            'damage': shot.get('damage', 1),
                            'size': shot.get('size', PROJECTILE_SIZE)
                        })
                    elif shot.get('type') == 'radial':
                        for a in range(shot.get('count', 4)):
                            ang = a * (360.0 / shot.get('count', 4)) * math.pi / 180.0
                            boss_projectiles.append({
                                'x': boss['x'],
                                'y': boss['y'],
                                'z': boss['z'],
                                'vx': math.cos(ang) * shot.get('speed', 4.0),
                                'vy': math.sin(ang) * shot.get('speed', 4.0),
                                'vz': 0,
                                'color': shot.get('color', (0.0,1.0,0.0)),
                                'damage': shot.get('damage', 1),
                                'size': shot.get('size', PROJECTILE_SIZE)
                            })
                    elif shot.get('type') == 'laser':
                        boss_projectiles.append({
                            'type': 'laser',
                            'x': shot['x'],
                            'y': boss['y'],
                            'z': boss['z'],
                            'time_left': shot.get('duration', 0.75),
                            'width': shot.get('width', 28),
                            'color': shot.get('color', (1.0, 0.2, 0.2)),
                            'boss_x': boss['x'],
                            'boss_y': boss['y']
                        })

                    elif shot.get('type') == 'bomb':
                        boss_projectiles.append({
                            'x': boss['x'],
                            'y': boss['y'],
                            'z': boss['z'],
                            'vx': shot['vx'],
                            'vy': shot['vy'],
                            'vz': 0,
                            'color': shot.get('color', (0.2,0.6,1.0)),
                            'damage': shot.get('damage', 2),
                            'size': shot.get('size', PROJECTILE_SIZE*2),
                            'type': 'bomb',

                            'style': shot.get('style', 'normal'),
                            'anim_phase': shot.get('anim_phase', random.uniform(0, 2 * math.pi)),
                        })
                    #visual flash for shot execution
                    spawn_particles(boss['x'], boss['y'], color=(1.0,0.8,0.4), count=8)

            #boss type specific behavior
            if boss['type'] == 5:
                handle_boss_type_5(boss, dt)
            elif boss['type'] == 10:
                handle_boss_type_10(boss, dt)
            elif boss['type'] == 15:
                handle_boss_type_15(boss, dt)

            #~ambient~ particles in final phase 
            if boss.get('phase_state', 1) >= 3 and random.random() < 0.03:
                spawn_particles(boss['x'] + random.uniform(-10,10), boss['y'] + random.uniform(-10,10), color=(1.0,0.2,0.2), count=6)

            min_y = -GAME_AREA_HEIGHT/2 + 60
            max_y = GAME_AREA_HEIGHT/2 - 40
            if boss['y'] < min_y:
                boss['y'] = min_y
            if boss['y'] > max_y:
                boss['y'] = max_y

        #if boss is dead, progress to next stage
        if not bosses:
            global boss_lock_level, game_victory, game_state
            boss_lock_level = None
            #if level 15 boss is dead, player wins
            if level >= 15:
                game_victory = True
                game_state = STATE_GAME_OVER
    except Exception as e:
        pass

def update_projectiles(dt):
    global enemy_projectiles, player_projectiles, boss_projectiles
    
    for proj in enemy_projectiles[:]:
        proj['x'] += proj['vx'] * dt * 60
        proj['y'] += proj['vy'] * dt * 60
        if proj['y'] < -GAME_AREA_HEIGHT/2:
            enemy_projectiles.remove(proj)
    
    for proj in player_projectiles[:]:
        proj['y'] += proj['speed'] * dt * 60
        if proj['y'] > GAME_AREA_HEIGHT/2:
            player_projectiles.remove(proj)
    
    #boss projectiles
    for proj in boss_projectiles[:]:
        if proj.get('type') in ('laser', 'laser_warning'):
            if bosses:
                for boss in bosses:
                    if boss['type'] == 10:
                        proj['boss_y'] = boss['y']
                        proj['boss_x'] = boss['x']
                        break
            proj['time_left'] = proj.get('time_left', 0.0) - dt
            if proj['time_left'] <= 0:
                if proj in boss_projectiles:
                    boss_projectiles.remove(proj)
            continue

        #bombs follow projectile motion (gravity affects vy)
        if proj.get('type') == 'bomb':
            proj['vy'] = proj.get('vy', 0.0) + BOMB_GRAVITY * dt

        #use safe get() so non kinematic projectiles don't raise KeyError
        proj['x'] = proj.get('x', 0.0) + proj.get('vx', 0.0) * dt * 60
        proj['y'] = proj.get('y', 0.0) + proj.get('vy', 0.0) * dt * 60
        margin = 100 if proj.get('owner') == 'player' else 0
        if proj['y'] < -GAME_AREA_HEIGHT/2 - margin or proj['y'] > GAME_AREA_HEIGHT/2 + margin or abs(proj['x']) > GAME_AREA_WIDTH/2 + margin:
            if proj in boss_projectiles:
                boss_projectiles.remove(proj)

def update_boss_minions(dt):
    global boss_minions

    try:
        for minion in boss_minions[:]:

            #give minion a fixed velocity at players last direction
            if 'vx' not in minion or 'vy' not in minion:
                dx = player_x - minion['x']
                dy = player_y - minion['y']
                dist = math.sqrt(dx*dx + dy*dy)
                if dist < 0.001:
                    dist = 0.001

                speed = minion.get('speed', 1.2) * 0.75

                #aims slightly OFF the player so we can dodge
                ang = math.atan2(dy, dx) + random.uniform(-0.55, 0.55)

                minion['vx'] = math.cos(ang) * speed
                minion['vy'] = math.sin(ang) * speed

            minion['x'] += minion['vx'] * dt * 60
            minion['y'] += minion['vy'] * dt * 60

            if (minion['y'] < -GAME_AREA_HEIGHT/2 - 120 or
                minion['y'] >  GAME_AREA_HEIGHT/2 + 120 or
                minion['x'] < -GAME_AREA_WIDTH/2 - 120 or
                minion['x'] >  GAME_AREA_WIDTH/2 + 120):
                if minion in boss_minions:
                    boss_minions.remove(minion)

    except Exception as e:
        pass

def update_bonus_bombs(dt):
    global bonus_bombs
    
    for bomb in bonus_bombs[:]:
        bomb['y'] -= bomb['speed'] * dt * 60
        bomb['size'] += 0.5 * dt * 60
        if bomb['y'] < -GAME_AREA_HEIGHT/2:
            bonus_bombs.remove(bomb)

def check_collisions():
    global lives, enemies, enemy_projectiles, player_projectiles, bosses, boss_projectiles, boss_minions, bonus_bombs, game_state, score, boss_lock_level, level, next_level_score, game_victory, recent_defeated_boss_type, post_boss_cooldown
    
    if game_state != STATE_PLAYING:
        return
    
    try:
        score_gain = 0
        
        #player colliding with enemies
        for enemy in enemies[:]:
            dx = player_x - enemy['x']
            dy = player_y - enemy['y']
            dist = math.sqrt(dx*dx + dy*dy)
            enemy_size = ENEMY_SIZE * (1.5 if enemy['type'] == 'large' else 0.7 if enemy['type'] == 'small' else 1.0)
            if dist < PLAYER_SIZE + enemy_size:
                take_damage()
                if enemy in enemies:
                    enemies.remove(enemy)
        
        #player colliding with enemy projectiles
        for proj in enemy_projectiles[:]:
            dx = player_x - proj['x']
            dy = player_y - proj['y']
            dist = math.sqrt(dx*dx + dy*dy)
            if dist < PLAYER_SIZE + PROJECTILE_SIZE:
                take_damage()
                if proj in enemy_projectiles:
                    enemy_projectiles.remove(proj)
        
        #player collisiding with bosses
        for boss in bosses[:]:
            dx = player_x - boss['x']
            dy = player_y - boss['y']
            dist = math.sqrt(dx*dx + dy*dy)
            #if boss is intangible, body collisions ignored
            if boss.get('intangible', False):
                pass
            else:
                if dist < PLAYER_SIZE + BOSS_SIZE:
                    take_damage()
                    boss['health'] -= 1
                    if boss['health'] <= 0:
                        if boss in bosses:
                            bosses.remove(boss)
                        #mark the defeated boss for centralized handling below
                        recent_defeated_boss_type = boss.get('type')
                        boss_lock_level = None
                        score_gain += 100
                        #life bonus on boss defeat (max lives is 5)
                        if lives < 5:
                            lives += 1
                            spawn_particles(player_x, player_y, color=(0.8, 0.3, 0.9), count=12)
            
        
        #player colliding w/ boss projectiles (lasers handled as beam overlap)
        for proj in boss_projectiles[:]:
            if proj.get('type') == 'laser':
                if cheat_mode:
                    continue
                #laser is a vertical beam centered at proj['x'], from proj['y'] down to bottom
                beam_x = proj.get('x', 0.0)
                beam_top_y = proj.get('y', GAME_AREA_HEIGHT/2)
                beam_bottom_y = -GAME_AREA_HEIGHT/2
                halfw = proj.get('width', 28) / 2.0

                #checks player inside beam width
                inside_x = abs(player_x - beam_x) <= (halfw + PLAYER_SIZE * 0.45)

                #cheks player within beam vertical range (below beam start)
                inside_y = (beam_bottom_y <= player_y <= beam_top_y)

                if inside_x and inside_y:
                    #DIE IMMEDIATELY
                    lives = 0
                    save_last_score(score)
                    game_state = STATE_GAME_OVER

                continue

            if proj.get('type') == 'laser_warning':
                #warnings are harmless until fired; they can be shot to cancel the upcoming laser
                continue

            #handles the bullet type projectiles
            dx = player_x - proj['x']
            dy = player_y - proj['y']
            proj_size = proj.get('size', PROJECTILE_SIZE)
            dist = math.sqrt(dx*dx + dy*dy)
            if dist < PLAYER_SIZE + proj_size:
                take_damage()
                if proj in boss_projectiles:
                    boss_projectiles.remove(proj)

        #player colliding w/ boss minions
        for minion in boss_minions[:]:
            dx = player_x - minion['x']
            dy = player_y - minion['y']
            dist = math.sqrt(dx*dx + dy*dy)
            if dist < PLAYER_SIZE + ENEMY_SIZE:
                take_damage()
                if minion in boss_minions:
                    boss_minions.remove(minion)

        #player bullets colliding w/ enemies
        proj_to_remove = []
        enemies_to_remove = []
        
        for proj in player_projectiles[:]:
            if proj in proj_to_remove:
                continue
            
            for enemy in enemies[:]:
                if enemy in enemies_to_remove:
                    continue
                dx = proj['x'] - enemy['x']
                dy = proj['y'] - enemy['y']
                dist = math.sqrt(dx*dx + dy*dy)
                enemy_size = ENEMY_SIZE * (1.5 if enemy['type'] == 'large' else 0.7 if enemy['type'] == 'small' else 1.0)
                
                if dist < PROJECTILE_SIZE + enemy_size:
                    if enemy not in enemies_to_remove:
                        enemies_to_remove.append(enemy)
                    if proj not in proj_to_remove:
                        proj_to_remove.append(proj)
                    score_gain += 3
                    break

            if proj not in proj_to_remove:
                for minion in boss_minions[:]:
                    dx = proj['x'] - minion['x']
                    dy = proj['y'] - minion['y']
                    dist = math.sqrt(dx*dx + dy*dy)

                    minion_radius = ENEMY_SIZE * 0.75

                    if dist < (PROJECTILE_SIZE + minion_radius):
                        if proj not in proj_to_remove:
                            proj_to_remove.append(proj)
                        if minion in boss_minions:
                            boss_minions.remove(minion)

                        score_gain += 10
                        spawn_particles(minion['x'], minion['y'], color=(1.0, 0.9, 0.3), count=10)
                        break
            
            if proj not in proj_to_remove:
                for boss in bosses[:]:
                    dx = proj['x'] - boss['x']
                    dy = proj['y'] - boss['y']
                    dist = math.sqrt(dx*dx + dy*dy)
                    if dist < PROJECTILE_SIZE + BOSS_SIZE:
                        dmg = proj.get('damage', 1)
                        #bombs do more damage to bosses
                        if proj.get('type') == 'bomb':
                            dmg = proj.get('damage', 20)  # Use bombs damage value
                        # boss at lvl 10 takes less damage during red circle (phase 3)
                        if boss['type'] in (5,10) and boss.get('phase_state', 1) == 3:
                            dmg = max(2, dmg // 2)  #half damage 
                        boss['health'] -= dmg
                        boss['hit_flash_timer'] = 0.18
                        spawn_particles(boss['x'], boss['y'], color=(1.0,0.6,0.2), count=PARTICLE_COUNT_ON_HIT)
                        #phase transitions based on HP percentage, less hp, greater phase
                        maxhp = BOSS_HP.get(boss['type'], 10)
                        pct = boss['health'] / maxhp if maxhp > 0 else 0
                        if pct < 0.66:
                            boss['phase_state'] = 2
                        if pct < 0.33:
                            boss['phase_state'] = 3
                        if proj not in proj_to_remove:
                            proj_to_remove.append(proj)
                        if boss['health'] <= 0:
                            if boss in bosses:
                                bosses.remove(boss)
                            #mark boss as defeated; centralized handler below will increment level
                            recent_defeated_boss_type = boss.get('type')
                            boss_lock_level = None
                            score_gain += 200
                            #life bonus on boss defeat (max 5)
                            if lives < 5:
                                lives += 1
                                spawn_particles(player_x, player_y, color=(0.8, 0.3, 0.9), count=12)

                            #if final boss (15) set victory state, game win
                            if boss['type'] == 15:
                                game_victory = True
                                game_state = STATE_GAME_OVER
                        break
        
        #player shots can destroy incoming bullets
        for p in player_projectiles[:]:
            #against enemy bullets
            for ep in enemy_projectiles[:]:
                dx = p['x'] - ep['x']
                dy = p['y'] - ep['y']
                dist = math.sqrt(dx*dx + dy*dy)
                ep_size = ep.get('size', PROJECTILE_SIZE)
                if dist < PROJECTILE_SIZE + ep_size:
                    if p not in proj_to_remove:
                        proj_to_remove.append(p)
                    if ep in enemy_projectiles:
                        enemy_projectiles.remove(ep)
                    spawn_particles(p['x'], p['y'], color=(1.0,1.0,0.6), count=4)
                    break

            #against boss bullets
            for bp in boss_projectiles[:]:
                # Lasers: collide on horizontal overlap
                if bp.get('type') in ('laser', 'laser_warning'):
                    halfw = bp.get('width', PROJECTILE_SIZE) / 2.0
                    #if players shot is horizontally in the beam and below the beam source then cancel it
                    if abs(p['x'] - bp['x']) < halfw + PROJECTILE_SIZE and p['y'] < bp['y']:
                        if p not in proj_to_remove:
                            proj_to_remove.append(p)
                        if bp in boss_projectiles:
                            boss_projectiles.remove(bp)
                        spawn_particles(p['x'], p['y'], color=(1.0,0.6,0.6), count=6)
                        break

                dx = p['x'] - bp['x']
                dy = p['y'] - bp['y']
                dist = math.sqrt(dx*dx + dy*dy)
                bp_size = bp.get('size', PROJECTILE_SIZE)
                if dist < PROJECTILE_SIZE + bp_size:
                    if p not in proj_to_remove:
                        proj_to_remove.append(p)
                    if bp in boss_projectiles:
                        boss_projectiles.remove(bp)
                    spawn_particles(p['x'], p['y'], color=(1.0,0.6,0.6), count=6)
                    break

        for proj in proj_to_remove:
            if proj in player_projectiles:
                player_projectiles.remove(proj)

        for enemy in enemies_to_remove:
            if enemy in enemies:
                enemies.remove(enemy)
        
        #player bombs vs enemies and bosses
        for proj in boss_projectiles[:]:
            if proj.get('type') == 'bomb' and proj.get('owner') == 'player':
                for enemy in enemies[:]:
                    dx = proj['x'] - enemy['x']
                    dy = proj['y'] - enemy['y']
                    dist = math.sqrt(dx*dx + dy*dy)
                    enemy_size = ENEMY_SIZE * (1.5 if enemy['type'] == 'large' else 0.7 if enemy['type'] == 'small' else 1.0)
                    if dist < proj.get('size', PROJECTILE_SIZE*2) + enemy_size:
                        if proj in boss_projectiles:
                            boss_projectiles.remove(proj)
                        if enemy in enemies:
                            enemies.remove(enemy)
                        score_gain += 25
                        spawn_particles(enemy['x'], enemy['y'], color=(1.0, 0.5, 0.1), count=18)
                        break

                for boss in bosses[:]:
                    dx = proj['x'] - boss['x']
                    dy = proj['y'] - boss['y']
                    dist = math.sqrt(dx*dx + dy*dy)
                    if dist < proj.get('size', PROJECTILE_SIZE*2) + BOSS_SIZE:
                        boss['health'] -= proj.get('damage', 8)
                        if proj in boss_projectiles:
                            boss_projectiles.remove(proj)
                        spawn_particles(boss['x'], boss['y'], color=(1.0,0.6,0.2), count=PARTICLE_COUNT_ON_HIT*2)
                        if boss['health'] <= 0:
                            if boss in bosses:
                                bosses.remove(boss)
                            recent_defeated_boss_type = boss.get('type')
                            boss_lock_level = None
                            score_gain += 200
                            #awards life (cap 5) on boss defeat
                            if lives < 5:
                                lives += 1
                                spawn_particles(player_x, player_y, color=(0.8, 0.3, 0.9), count=12)
                            if boss['type'] == 15:
                                game_victory = True
                                game_state = STATE_GAME_OVER
                        break

        #player vs bonus bombs
        for bomb in bonus_bombs[:]:
            dx = player_x - bomb['x']
            dy = player_y - bomb['y']
            dist = math.sqrt(dx*dx + dy*dy)
            if dist < PLAYER_SIZE + bomb['size']:
                take_damage()
                enemies.clear()
                enemy_projectiles.clear()
                if bomb in bonus_bombs:
                    bonus_bombs.remove(bomb)
        #player projectiles vs bonus bombs (bonus bomb dies in 2/3 bullets), and adds bomb to player
        for p in player_projectiles[:]:
            for bomb in bonus_bombs[:]:
                dx = p['x'] - bomb['x']
                dy = p['y'] - bomb['y']
                dist = math.sqrt(dx*dx + dy*dy)

                if dist < PROJECTILE_SIZE + bomb['size']:
                    bomb['hp'] = bomb.get('hp', 3) - 1
                    if p in player_projectiles:
                        player_projectiles.remove(p)

                    spawn_particles(bomb['x'], bomb['y'], color=(0.2, 0.8, 1.0), count=6)

                    if bomb['hp'] <= 0:
                        if bomb in bonus_bombs:
                            bonus_bombs.remove(bomb)
                        score += 8
                        #life bonus on bomb destroy (max 5)
                        if lives < 5:
                            lives += 1
                            spawn_particles(player_x, player_y, color=(0.2, 0.9, 0.6), count=10)
                        #give the player the bomb (inventory) capped at 3
                        global bomb_inventory
                        if bomb_inventory < MAX_BOMBS:
                            bomb_inventory += 1
                            spawn_particles(player_x, player_y, color=(0.1, 0.8, 0.9), count=10)
                    break
        #if a boss was just defeated advance to next level inetad of jumping (fixed)
        if recent_defeated_boss_type is not None:
            defeated_type = recent_defeated_boss_type
            recent_defeated_boss_type = None
            #if final boss defeated
            if defeated_type == 15:
                save_last_score(score)
                game_victory = True
                game_state = STATE_GAME_OVER
            else:
                #advance to next level instead of score gain causing a jump to the next stage (fixed)
                level += 1
                boss_lock_level = None
                next_level_score = score + score_gain + 5.0
                post_boss_cooldown = 2.0

        score += score_gain
    except Exception as e:
        pass

def take_damage():
    global lives, game_state
    
    if cheat_mode:
        return
    
    lives -= 1
    if lives <= 0:
        save_last_score(score)
        game_state = STATE_GAME_OVER

def update_score(dt):
    global score, level, game_speed, highest_score, bonus_bomb_levels_spawned, level_change_time, boss_lock_level, next_level_score, post_boss_cooldown, bomb_message_timer

    #if a boss lock is active pause score progression so we don't accidentally skip levels
    if boss_lock_level is not None:
        level = boss_lock_level
        game_speed = 1.0 + (level - 1) * 0.1
        return

    #if boss just died, no auto level for a few seconds
    if post_boss_cooldown > 0.0:
        post_boss_cooldown = max(0.0, post_boss_cooldown - dt)
        return

    #decrement message timers
    if bomb_message_timer > 0.0:
        bomb_message_timer = max(0.0, bomb_message_timer - dt)
        if bomb_message_timer <= 0.0:
            bomb_message = ""  #clear message when timer expires

    #normal score progression
    score += dt * 0.5

    #increment one level at a time when threshold is reached
    if score >= next_level_score and level < 15:
        level += 1
        #prevents autolevel by setting threshold relative to score
        next_level_score = score + 12.0
        game_speed = 1.0 + (level - 1) * 0.1
        level_change_time = score
        #perks on getting to next stage
        global lives
        if level in (5, 10):
            if lives < 5:
                lives += 1

    if score > highest_score:
        highest_score = score

    if level in [4, 9, 14] and level not in bonus_bomb_levels_spawned:
        bonus_bomb_levels_spawned.add(level)
        bonus_bombs.append({
            'x': random.uniform(canyon_left + 30, canyon_right - 30),
            'y': GAME_AREA_HEIGHT/2,
            'z': 0,
            'speed': 3.0,
            'size': 15,
            'level': level,
            'hp': 3
        })

def player_shoot():
    global player_projectiles, last_player_shot
    
    if game_state != STATE_PLAYING:
        return
    
    current_time = time.time()
    if current_time - last_player_shot < PLAYER_PROJECTILE_COOLDOWN:
        return
    
    last_player_shot = current_time

    #triple shot unlocked at stage 2
    if level >= 6:
        offsets = [0, -14, 14]
        for dx in offsets:
            player_projectiles.append({
                'x': player_x + dx,
                'y': player_y,
                'z': player_z,
                'speed': 12.0,
                'color': (1.0, 1.0, 1.0),  
                'damage': 3
            })
    else:
        player_projectiles.append({
            'x': player_x,
            'y': player_y,
            'z': player_z,
            'speed': 12.0,
            'color': (1.0, 1.0, 1.0),
            'damage': 3
        })


def player_throw_bomb():
    #inventory te bomb thakle bomb felbe
    global bomb_inventory, last_player_bomb_throw, player_projectiles, bomb_message, bomb_message_timer

    if game_state != STATE_PLAYING:
        return

    current_time = time.time()
    if current_time - last_player_bomb_throw < BOMB_THROW_COOLDOWN:
        bomb_message = "Bomb ready soon"
        bomb_message_timer = 0.9
        return

    if bomb_inventory <= 0:
        bomb_message = "No bombs!"
        bomb_message_timer = 1.2
        spawn_particles(player_x, player_y, color=(0.9,0.2,0.2), count=6)
        return

    bomb_inventory -= 1
    last_player_bomb_throw = current_time

    #large bullet that acts as bomb
    player_projectiles.append({
        'x': player_x,
        'y': player_y,
        'z': player_z,
        'speed': 12.0,
        'color': (1.0, 0.4, 0.0),
        'damage': 20,
        'type': 'bomb',
        'size': PROJECTILE_SIZE * 4  #large size
    })
    
    bomb_message = "Bomb thrown!"
    bomb_message_timer = 1.2
    spawn_particles(player_x, player_y, color=(1.0,0.7,0.2), count=28)


#INPUT HANDLERS

def keyboardListener(key, x, y):
    global game_state, lives, cheat_mode
    
    key = key.decode('utf-8').lower()
    
    if key == 'r':
        reset_game()
        return
    
    if key == 'c':
        cheat_mode = not cheat_mode
        if cheat_mode:
            lives += 5

    
    if key == 'b':
        player_throw_bomb()
        return

    if key == ' ':
        player_shoot()

def specialKeyListener(key, x, y):
    global keys_pressed, key_timers
    
    if game_state != STATE_PLAYING:
        return

    #makes sure keys only stay active for the duration specified
    current_time = time.time()
    if key == GLUT_KEY_UP:
        keys_pressed['up'] = True
        key_timers['up'] = current_time + KEY_ACTIVE_DURATION
        keys_pressed['down'] = False  #clear opposite
    elif key == GLUT_KEY_DOWN:
        keys_pressed['down'] = True
        key_timers['down'] = current_time + KEY_ACTIVE_DURATION
        keys_pressed['up'] = False
    elif key == GLUT_KEY_LEFT:
        keys_pressed['left'] = True
        key_timers['left'] = current_time + KEY_ACTIVE_DURATION
        keys_pressed['right'] = False
    elif key == GLUT_KEY_RIGHT:
        keys_pressed['right'] = True
        key_timers['right'] = current_time + KEY_ACTIVE_DURATION
        keys_pressed['left'] = False

def mouseListener(button, state, x, y):
    if button == GLUT_LEFT_BUTTON and state == GLUT_DOWN:
        player_shoot()

# DISPLAY


def setupCamera():
    #top down orthographic view
    glMatrixMode(GL_PROJECTION)
    glLoadIdentity()
    glOrtho(-GAME_AREA_WIDTH/2, GAME_AREA_WIDTH/2, 
            -GAME_AREA_HEIGHT/2, GAME_AREA_HEIGHT/2, 
            -500, 500)
    glMatrixMode(GL_MODELVIEW)
    glLoadIdentity()
    gluLookAt(0, -212, 212, 0, 0, 0, 0, 1, 0)

def showScreen():
    global game_time
    
    try:
        current_time = time.time()
        if not hasattr(showScreen, 'last_time'):
            showScreen.last_time = current_time
        dt = current_time - showScreen.last_time
        showScreen.last_time = current_time
        dt = min(dt, 0.1)
        dt = max(dt, 0.001)  #prevents zero or negative dt
        
        if game_state == STATE_COUNTDOWN:
            update_countdown(dt)
        elif game_state == STATE_PLAYING:
            game_time += dt
            update_player(dt)
            update_stars(dt)
            spawn_enemies(dt)
            update_enemies(dt)
            spawn_bosses()
            update_bosses(dt)
            update_projectiles(dt)
            update_boss_minions(dt)
            update_bonus_bombs(dt)
            check_collisions()
            update_score(dt)
        
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        glLoadIdentity()
        glViewport(0, 0, WINDOW_WIDTH, WINDOW_HEIGHT)
        
        setupCamera()
        
        if game_state == STATE_PLAYING or game_state == STATE_COUNTDOWN:
            try:
                #background color per level
                if game_state == STATE_PLAYING or game_state == STATE_COUNTDOWN:
                    if level < 5:
                        glClearColor(0.05, 0.05, 0.15, 1.0)
                    elif level % 5 == 0:
                        glClearColor(0.15, 0.05, 0.1, 1.0)
                    elif level < 10:
                        glClearColor(0.05, 0.1, 0.15, 1.0)
                    else:
                        glClearColor(0.08, 0.15, 0.12, 1.0)
                else:
                    glClearColor(0.0, 0.0, 0.0, 1.0)
                
                glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)

                draw_stars()
                draw_player()
                
                if game_state == STATE_PLAYING:
                    for enemy in enemies[:]:
                        try:
                            draw_enemy(enemy)
                        except:
                            pass
                    
                    for boss in bosses[:]:
                        try:
                            draw_boss(boss)
                        except:
                            pass
                    
                    for minion in boss_minions[:]:
                        try:
                            draw_enemy(minion)
                        except:
                            pass
                    
                    for proj in enemy_projectiles[:]:
                        try:
                            draw_projectile(proj)
                        except:
                            pass
                    
                    for proj in player_projectiles[:]:
                        try:
                            draw_projectile(proj)
                        except:
                            pass
                    
                    for proj in boss_projectiles[:]:
                        try:
                            draw_projectile(proj)
                        except:
                            pass
                    
                    for bomb in bonus_bombs[:]:
                        try:
                            draw_bonus_bomb(bomb)
                        except:
                            pass
            except:
                pass
        
        draw_ui()
        glutSwapBuffers()
    except Exception as e:
        pass
        glutSwapBuffers()

def draw_ui():
    #score at top left
    draw_text(10, WINDOW_HEIGHT - 30, f"Score: {int(score)}")
    draw_text(10, WINDOW_HEIGHT - 60, f"Level: {level}")
    draw_text(10, WINDOW_HEIGHT - 90, f"High Score: {int(highest_score)}")
    
    if cheat_mode:
        draw_text(10, WINDOW_HEIGHT - 120, "CHEAT MODE ON", GLUT_BITMAP_HELVETICA_18)
    
    #lives as red bars at bottom right
    bar_width = 30
    bar_height = 10
    bar_spacing = 15
    start_x = WINDOW_WIDTH - 50
    start_y = 30
    for i in range(lives):
        glMatrixMode(GL_PROJECTION)
        glPushMatrix()
        glLoadIdentity()
        gluOrtho2D(0, WINDOW_WIDTH, 0, WINDOW_HEIGHT)
        glMatrixMode(GL_MODELVIEW)
        glPushMatrix()
        glLoadIdentity()
        glColor3f(1.0, 0.0, 0.0)
        glBegin(GL_QUADS)
        x = start_x
        y = start_y + i * bar_spacing
        glVertex3f(x, y, 0)
        glVertex3f(x + bar_width, y, 0)
        glVertex3f(x + bar_width, y + bar_height, 0)
        glVertex3f(x, y + bar_height, 0)
        glEnd()
        glPopMatrix()
        glMatrixMode(GL_PROJECTION)
        glPopMatrix()
        glMatrixMode(GL_MODELVIEW)

    #bomb inventory UI (different color)
    for i in range(bomb_inventory):
        glMatrixMode(GL_PROJECTION)
        glPushMatrix()
        glLoadIdentity()
        gluOrtho2D(0, WINDOW_WIDTH, 0, WINDOW_HEIGHT)
        glMatrixMode(GL_MODELVIEW)
        glPushMatrix()
        glLoadIdentity()
        glColor3f(0.15, 0.9, 0.6)
        glBegin(GL_QUADS)
        x = start_x + 40
        y = start_y + i * bar_spacing
        glVertex3f(x, y, 0)
        glVertex3f(x + bar_width, y, 0)
        glVertex3f(x + bar_width, y + bar_height, 0)
        glVertex3f(x, y + bar_height, 0)
        glEnd()
        glPopMatrix()
        glMatrixMode(GL_PROJECTION)
        glPopMatrix()
        glMatrixMode(GL_MODELVIEW)

    if bomb_message_timer > 0.0 and bomb_message:
        text_width = len(bomb_message) * 7
        draw_text(WINDOW_WIDTH/2 - text_width/2, WINDOW_HEIGHT - 140, bomb_message, GLUT_BITMAP_HELVETICA_18)
    
    if game_state == STATE_COUNTDOWN:
        countdown_text = f"{int(countdown_timer) + 1}"
        if countdown_timer <= 0.5:
            countdown_text = "GO!"
        draw_text(WINDOW_WIDTH/2 - 50, WINDOW_HEIGHT/2, countdown_text, GLUT_BITMAP_HELVETICA_18)
    
    elif game_state == STATE_GAME_OVER:
        if game_victory:
            draw_text(WINDOW_WIDTH/2 - 120, WINDOW_HEIGHT/2 + 50, "YOU WIN! - Game Complete", GLUT_BITMAP_HELVETICA_18)
        else:
            draw_text(WINDOW_WIDTH/2 - 100, WINDOW_HEIGHT/2 + 50, "GAME OVER", GLUT_BITMAP_HELVETICA_18)
        draw_text(WINDOW_WIDTH/2 - 80, WINDOW_HEIGHT/2, f"Final Score: {int(score)}", GLUT_BITMAP_HELVETICA_18)
        draw_text(WINDOW_WIDTH/2 - 60, WINDOW_HEIGHT/2 - 30, "Press R to Restart", GLUT_BITMAP_HELVETICA_18)
    
    if game_state == STATE_PLAYING and level > 1:
        if score - level_change_time < 2.0:
            draw_text(WINDOW_WIDTH/2 - 80, WINDOW_HEIGHT/2, f"LEVEL {level}!", GLUT_BITMAP_HELVETICA_18)

    #boss UI: health bar and message
    if bosses:
        #find primary boss (first)
        boss = bosses[0]
        #top center boss indicator
        draw_text(WINDOW_WIDTH/2 - 60, WINDOW_HEIGHT - 30, f"BOSS: Level {boss['type']}", GLUT_BITMAP_HELVETICA_18)
        bar_w = 300
        bar_h = 16
        cx = WINDOW_WIDTH/2 - bar_w/2
        cy = WINDOW_HEIGHT - 50

        #outer
        glMatrixMode(GL_PROJECTION)
        glPushMatrix()
        glLoadIdentity()
        gluOrtho2D(0, WINDOW_WIDTH, 0, WINDOW_HEIGHT)
        glMatrixMode(GL_MODELVIEW)
        glPushMatrix()
        glLoadIdentity()

        glColor3f(0.2, 0.2, 0.2)
        glBegin(GL_QUADS)
        glVertex3f(cx, cy, 0)
        glVertex3f(cx + bar_w, cy, 0)
        glVertex3f(cx + bar_w, cy + bar_h, 0)
        glVertex3f(cx, cy + bar_h, 0)
        glEnd()

        hp = boss.get('health', 0)
        maxhp = BOSS_HP.get(boss['type'], max(1, hp))
        pct = max(0.0, min(1.0, hp / maxhp))
        #health color changes when low
        if pct > 0.5:
            glColor3f(0.0, 0.8, 0.0)
        elif pct > 0.2:
            glColor3f(1.0, 0.7, 0.0)
        else:
            #flash red when critical
            t = time.time() % 0.6
            if t < 0.3:
                glColor3f(1.0, 0.0, 0.0)
            else:
                glColor3f(0.6, 0.0, 0.0)

        glBegin(GL_QUADS)
        glVertex3f(cx + 4, cy + 4, 0)
        glVertex3f(cx + 4 + (bar_w - 8) * pct, cy + 4, 0)
        glVertex3f(cx + 4 + (bar_w - 8) * pct, cy + bar_h - 4, 0)
        glVertex3f(cx + 4, cy + bar_h - 4, 0)
        glEnd()

        glPopMatrix()
        glMatrixMode(GL_PROJECTION)
        glPopMatrix()
        glMatrixMode(GL_MODELVIEW)

        #HP + phase indicator (for boss)
        hp = boss.get('health', 0)
        maxhp = BOSS_HP.get(boss['type'], max(1, hp))
        draw_text(WINDOW_WIDTH/2 + 160, WINDOW_HEIGHT - 44, f"{int(max(0,hp))}/{int(maxhp)}", GLUT_BITMAP_HELVETICA_18)
        phase = boss.get('phase_state', 1)
        draw_text(WINDOW_WIDTH/2 + 120, WINDOW_HEIGHT - 64, f"PHASE {phase}", GLUT_BITMAP_HELVETICA_18)


def idle():
    glutPostRedisplay()

def reset_game():
    global game_state, countdown_timer, game_time, score, level, lives, game_speed
    global player_x, player_y, player_z
    global enemies, enemy_projectiles, player_projectiles, bosses, boss_projectiles, boss_minions, bonus_bombs
    global keys_pressed, key_timers, bonus_bomb_levels_spawned, last_player_shot, level_change_time, next_level_score
    global bomb_inventory, last_player_bomb_throw, bomb_message, bomb_message_timer
    
    game_state = STATE_COUNTDOWN
    countdown_timer = 3.0
    game_time = 0.0
    score = 0
    level = 1
    lives = 5
    game_speed = 1.0
    player_x = 0.0
    player_y = -280.0
    player_z = 0.0
    keys_pressed = {'up': False, 'down': False, 'left': False, 'right': False}
    key_timers = {'up': 0.0, 'down': 0.0, 'left': 0.0, 'right': 0.0}
    bonus_bomb_levels_spawned = set()
    last_player_shot = 0.0
    level_change_time = 0.0
    bomb_inventory = 0
    last_player_bomb_throw = 0.0
    bomb_message = ""
    bomb_message_timer = 0.0
    #set initial score threshold
    next_level_score = 12.0
    
    enemies = []
    enemy_projectiles = []
    player_projectiles = []
    bosses = []
    boss_projectiles = []
    boss_minions = []
    bonus_bombs = []
    #reset boss and victory state
    global boss_lock_level, game_victory
    boss_lock_level = None
    game_victory = False

# MAIN FUNCTION

def main():
    global highest_score
    highest_score = load_last_score()
    
    glutInit()
    glutInitDisplayMode(GLUT_DOUBLE | GLUT_RGB | GLUT_DEPTH)
    glutInitWindowSize(WINDOW_WIDTH, WINDOW_HEIGHT)
    glutInitWindowPosition(0, 0)
    wind = glutCreateWindow(b"Space Hero")
    
    glEnable(GL_DEPTH_TEST)
    glClearColor(0.0, 0.0, 0.0, 1.0)  
    
    generate_stars()
    
    glutDisplayFunc(showScreen)
    glutKeyboardFunc(keyboardListener)
    glutSpecialFunc(specialKeyListener)
    glutMouseFunc(mouseListener)
    glutIdleFunc(idle)
    
    glutMainLoop()


if __name__ == "__main__":
    main()
