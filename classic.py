"""NEON RIFT - jogo de arena espacial, offline, Python/Pygame."""
import math
import random
import json
import os
import sys
from pathlib import Path
from array import array
from functools import lru_cache
import pygame as pg

W, H = 960, 540
ANDROID = (sys.platform == 'android' or 'ANDROID_ARGUMENT' in os.environ
           or 'ANDROID_PRIVATE' in os.environ or 'P4A_BOOTSTRAP' in os.environ)
MOBILE = ANDROID or os.environ.get('NEON_TOUCH') == '1' or '--touch' in sys.argv

V = pg.Vector2
BG = (8, 13, 29)
WHITE = (231, 243, 255)
MUTED = (135, 160, 192)
CYAN = (65, 231, 255)
PINK = (255, 91, 145)
GOLD = (255, 206, 103)
GREEN = (89, 241, 168)
PURPLE = (165, 115, 255)
ARENA = pg.Rect(24, 82, 912, 434)
SAVE = Path(os.getenv('ANDROID_PRIVATE') or os.getenv('LOCALAPPDATA') or Path.home()) / 'NeonRift2' / 'save.json'
OLD_SAVE = SAVE.parent.parent / 'NeonRift' / 'save.json'
SKINS = [
    ('Original', CYAN, 0, 0), ('Solar', GOLD, 120, 1),
    ('Venom', GREEN, 180, 2), ('Nebula', PURPLE, 240, 3),
    ('Crimson', PINK, 320, 1), ('Glacial', (150,210,255), 400, 2),
    ('Phantom', (235,240,255), 500, 3), ('Inferno', (255,115,60), 650, 0),
    ('Jade', (30,230,155), 800, 1), ('Royal', (210,125,255), 1000, 2),
    ('Prisma', (255,170,230), 1250, 3), ('Eclipse', (150,170,255), 1600, 1),
]
MODES = ['CAMPANHA', 'INFINITO', 'CHEFOES']
LIMITS = [20, None, 8]

def read_save():
    defaults={'best':0,'mute':False,'credits':0,'owned':[0],'skin':0,'wins':0,'runs':0,'kills':0,'wave':0,'endless':0,'bosswins':0}
    try:
        source=SAVE if SAVE.exists() else OLD_SAVE
        data=json.loads(source.read_text(encoding='utf8'))
        for k in ('best','credits','wins','runs','kills','wave','endless','bosswins'):
            defaults[k]=max(0,int(data.get(k,0)))
        defaults['mute']=bool(data.get('mute',False))
        defaults['owned']=sorted({0}|{int(i) for i in data.get('owned',[]) if 0<=int(i)<len(SKINS)})
        skin=int(data.get('skin',0)); defaults['skin']=skin if skin in defaults['owned'] else 0
    except (OSError, ValueError, TypeError, AttributeError): pass
    return defaults

def write_save(data):
    try:
        SAVE.parent.mkdir(parents=True,exist_ok=True)
        temp = SAVE.with_suffix('.tmp')
        temp.write_text(json.dumps(data),encoding='utf8')
        temp.replace(SAVE)
    except OSError:
        pass

def unit(p):
    return p.normalize() if p.length_squared() > 0.001 else V(1,0)

def ip(p): return round(p.x),round(p.y)
def clamp(x,a,b): return max(a,min(b,x))
def mix(a,b,t): return tuple(int(x+(y-x)*t) for x,y in zip(a,b))

def synth(freq, seconds, end=None, volume=.25, noise=0):
    sr=22050
    n=int(sr*seconds)
    wave=array('h'); phase=0; rng=random.Random(20)
    for i in range(n):
        t=i/n
        phase+=2*math.pi*(freq+( (end or freq)-freq)*t)/sr
        env=min(1,i/90)*(1-t)**2
        s=(math.sin(phase)*.8+math.sin(phase*2)*.2)*(1-noise)+rng.uniform(-1,1)*noise
        wave.append(int(clamp(s*env*volume,-1,1)*32767))
    return pg.mixer.Sound(buffer=wave.tobytes())

class ScaledDraw:
    """Render logical coordinates as native-resolution pixels."""
    def __init__(self, scale): self.s=scale
    def point(self,p): return tuple(round(v*self.s) for v in p)
    def width(self,w): return max(1,round(w*self.s)) if w else 0
    def rect(self,surf,col,rect,width=0,border_radius=0):
        x,y,w,h=rect
        return pg.draw.rect(surf,col,(round(x*self.s),round(y*self.s),max(0,round(w*self.s)),max(0,round(h*self.s))),self.width(width),border_radius=self.width(border_radius))
    def circle(self,surf,col,center,radius,width=0):
        return pg.draw.circle(surf,col,self.point(center),self.width(radius),self.width(width))
    def line(self,surf,col,start,end,width=1):
        return pg.draw.line(surf,col,self.point(start),self.point(end),self.width(width))
    def polygon(self,surf,col,points,width=0):
        return pg.draw.polygon(surf,col,[self.point(p) for p in points],self.width(width))

class Game:
    def __init__(self):
        pg.mixer.pre_init(22050,-16,1,512)
        pg.init()
        pg.display.set_caption('NEON RIFT II | V2.2 HD')
        self.mobile=MOBILE
        self.full=self.mobile
        try:
            self.display=pg.display.set_mode((0,0),pg.FULLSCREEN) if self.mobile else pg.display.set_mode((1100,620),pg.RESIZABLE)
        except pg.error:
            self.display=pg.display.set_mode((0,0) if self.mobile else (960,540))
        self.clock=pg.time.Clock()
        self.render_mode=0
        self.fps_target=60
        self.effects=not self.mobile
        self.render_key=None
        self.fps_value=0
        self.fps_timer=0
        self.save=read_save()
        self.sounds={}
        if pg.mixer.get_init():
            try:
                for name,args in {'shot':(720,.12,210,.12,.08),'hit':(145,.13,70,.23,.35),'boom':(95,.38,38,.3,.55),'dash':(180,.24,750,.2,.1),'pick':(550,.25,980,.17,0),'wave':(330,.5,660,.2,0),'click':(450,.09,600,.15,0),'hurt':(140,.3,60,.27,.2)}.items():
                    self.sounds[name]=synth(*args)
            except pg.error: self.sounds={}
        rng=random.Random(81)
        self.stars=[(rng.randrange(W),rng.randrange(H),rng.choice((1,1,1,2)),rng.random()*6.28) for _ in range(155)]
        self.state='menu'; self.running=True; self.buttons=[]; self.mouse=V(-100,-100); self.t=0
        self.difficulty=1; self.auto=True; self.mode=0; self.shop_msg=""; self.shop_page=0
        self.touch_points={}
        self.touch_roles={}
        self.joy_center=V(105,432)
        self.joy=V()
        self.touch_aim=None
        self.last_finger_ms=-10000
        self.reset(); self.prepare_render(); self.draw()
    def prepare_render(self):
        rw,rh,x,y=self.viewport()
        limit=(None,1080,720)[self.render_mode]
        height=min(rh,limit) if limit else rh
        width=max(1,round(height*W/H))
        if height==rh: width=rw
        key=(id(self.display),self.display.get_size(),rw,rh,x,y,width,height,self.effects)
        if key==self.render_key: return
        self.render_key=key
        self.direct=(width,height)==(rw,rh)
        self.target=self.display.subsurface((x,y,rw,rh))
        self.canvas=self.target if self.direct else pg.Surface((width,height)).convert()
        self.g=ScaledDraw(min(width/W,height/H))
        self.light=pg.Surface((width,height),pg.SRCALPHA) if self.effects else None
        self.overlay_layer=pg.Surface((width,height),pg.SRCALPHA)
        self.overlay_layer.fill((5,10,23,205))
        self.fonts={n:pg.font.Font(None,max(1,round(n*self.g.s))) for n in (18,22,26,30,36,46,62,92)}
        self.render_text.cache_clear()
        self.backdrop=pg.Surface((width,height)).convert()
        self.backdrop.fill(BG)
        for y in range(0,H,4):
            col=mix((8,13,29),(16,25,49),math.sin(y/H*math.pi)*.72)
            self.g.rect(self.backdrop,col,(0,y,W,4))
        for x,y,r,phase in self.stars:
            c=int(65+25*math.sin(phase)); self.g.circle(self.backdrop,(c,c+20,c+45),(x,y),r)
        self.display.fill((0,0,0))
    @lru_cache(maxsize=256)
    def render_text(self,text,size,col):
        return self.fonts[size].render(text,True,col)
    def clear_light(self):
        if self.light is not None: self.light.fill((0,0,0,0))
    def apply_light(self):
        if self.light is not None: self.canvas.blit(self.light,(0,0),special_flags=pg.BLEND_RGBA_ADD)
    def cycle_quality(self):
        self.render_mode=(self.render_mode+1)%3
    def cycle_fps(self):
        self.fps_target={30:60,60:90,90:120,120:30}[self.fps_target]
    def toggle_effects(self): self.effects=not self.effects
    def sound(self,name):
        if not self.save['mute'] and name in self.sounds: self.sounds[name].play()
    def reset(self):
        self.p=V(W/2,H/2+30); self.aim=V(1,0); self.hp=100; self.maxhp=100
        self.shield=0; self.speed=240; self.damage=24; self.rate=.19; self.multishot=1
        self.cool=0; self.dash=0; self.dashing=0; self.inv=0
        self.score=0; self.kills=0; self.wave=0; self.enemies=[]; self.bullets=[]; self.hostile=[]; self.drops=[]; self.particles=[]
        self.spawn=[]; self.spawn_timer=0; self.inter=0; self.banner=0; self.shake=0; self.combo=0; self.combo_time=0
        self.elapsed=0; self.upgrades=[]; self.last_move=V(1,0)
        self.earned=0; self.run_kills=0; self.finished=False; self.pierce=0; self.crit=0; self.regen=0; self.dash_reload=2.3; self.pulse=0; self.pulse_cd=0
    def start(self):
        self.clear_touches(); self.reset(); self.state='play'; self.save['runs']+=1; self.next_wave(); self.sound('click'); self.record()
    def next_wave(self):
        self.wave+=1; self.banner=2.2; self.inter=0; self.spawn_timer=.3
        count=min(36,4+2*self.wave)
        pool=['chaser']*4+(['gunner']*2 if self.wave>=2 else [])+(['tank'] if self.wave>=3 else [])+(['dart']*2 if self.wave>=4 else [])
        if self.wave>=6: pool+=['splitter']*2
        if self.wave>=8: pool+=['sniper']*2
        if self.wave>=11: pool+=['orbiter']*2
        self.spawn=[random.choice(pool) for _ in range(count)]
        bosses=['boss','warden','hydra','overlord']
        if self.mode==2:
            self.spawn=[bosses[(self.wave-1)%4]]+['dart']*min(8,self.wave)
        elif self.wave%5==0:
            self.spawn.insert(0,bosses[(self.wave//5-1)%4])
        self.sound('wave')
    def enemy(self,kind):
        side=random.randrange(4)
        pos=V(random.randint(42,918),94 if side==0 else 499) if side<2 else V(42 if side==2 else 918,random.randint(94,499))
        if pos.distance_to(self.p)<140: pos=V(W-pos.x,590-pos.y)
        hp,spd,r,col={'chaser':(34,85,13,PINK),'gunner':(48,62,14,PURPLE),'tank':(115,45,21,GOLD),'dart':(26,155,11,GREEN),'boss':(700,40,40,GOLD),'splitter':(72,78,17,(255,140,90)),'sniper':(60,48,15,(255,105,195)),'orbiter':(85,105,16,(100,180,255)),'warden':(880,48,43,PURPLE),'hydra':(1050,55,44,GREEN),'overlord':(1400,58,48,PINK)}[kind]
        scale=(1+(self.wave-1)*.105)*[.75,1,1.4][self.difficulty]
        if self.mode==2: scale*=.8
        return {'kind':kind,'p':pos,'hp':hp*scale,'max':hp*scale,'speed':spd*(1+.025*self.wave)*[.83,1,1.15][self.difficulty],'r':r,'color':col,'shot':random.uniform(.5,1.5),'phase':random.random()*6.28}
    def burst(self,p,col,n=12,power=150):
        for _ in range(n if self.effects else max(1,n//3)):
            a=random.uniform(0,math.tau); life=random.uniform(.15,.55)
            self.particles.append([V(p),V(math.cos(a),math.sin(a))*random.uniform(30,power),life,life,col,random.randint(1,4)])
        cap=450 if self.effects else 120
        if len(self.particles)>cap: self.particles=self.particles[-cap:]
    def hurt(self,d):
        if self.inv>0: return
        self.inv=.65; self.shake=7; self.sound('hurt'); self.burst(self.p,PINK,18)
        used=min(self.shield,d); self.shield-=used; self.hp=max(0,self.hp-d+used)
        if self.hp<=0:
            self.state='over'; self.clear_touches(); self.finish(False)
    def record(self):
        self.save['best']=max(self.score,self.save['best']); write_save(self.save)
    def award(self,n):
        self.earned+=n; self.save['credits']+=n
    def finish(self,won):
        if self.finished: return
        self.finished=True
        if won:
            self.save['wins' if self.mode==0 else 'bosswins']+=1
            self.award(200 if self.mode==0 else 150)
        self.record()
    def skin_color(self): return SKINS[self.save['skin']][1]
    def select_skin(self,i):
        name,col,cost,shape=SKINS[i]
        if i in self.save['owned']:
            self.save['skin']=i; self.shop_msg=name+' equipada.'
        elif self.save['credits']>=cost:
            self.save['credits']-=cost; self.save['owned'].append(i); self.save['skin']=i; self.shop_msg=name+' desbloqueada!'; self.sound('pick')
        else: self.shop_msg='Creditos insuficientes.'
        self.record()
    def pulse_now(self):
        if self.state!='play' or self.pulse_cd>0: return
        self.pulse_cd=12; self.pulse=.45; self.hostile.clear(); self.sound('boom')
        for e in self.enemies: e['hp']=max(1,e['hp']-self.damage*1.8)
        self.burst(self.p,self.skin_color(),45,330)
    def fire(self):
        if self.cool>0: return
        self.cool=self.rate; self.sound('shot')
        for i in range(self.multishot):
            a=self.aim.rotate((i-(self.multishot-1)/2)*11)
            self.bullets.append({'p':self.p+a*19,'v':a*610,'life':1.25,'pierce':self.pierce,'hit_ids':[],'damage':self.damage*(2 if random.random()<self.crit else 1)})
        self.burst(self.p+self.aim*19,self.skin_color(),3,55)
    def upgrade_choices(self):
        pool=[('CANHAO','+25% de dano','damage'),('TURBO','+15% de velocidade','speed'),('CADENCIA','Tiros 15% mais rapidos','rate'),('BLINDAGEM','+25 de vida maxima e cura','hp'),('ESCUDO','+45 de escudo (max. 100)','shield'),('REPARO','Recupera toda a vida','heal')]
        if self.multishot<5: pool.append(('MULTITIRO','+1 projetil por disparo','multi'))
        if self.pierce<3: pool.append(('PERFURACAO','Atravessa +1 inimigo','pierce'))
        if self.crit<.45: pool.append(('CRITICO','+10% chance de dano duplo','crit'))
        if self.dash_reload>1: pool.append(('IMPULSO','Dash recarrega mais rapido','dash'))
        if self.regen<3: pool.append(('REGENERACAO','+1 vida por segundo','regen'))
        self.upgrades=random.sample(pool,3); self.state='upgrade'; self.clear_touches(); self.record()
    def choose(self,key):
        if key=='damage': self.damage*=1.25
        elif key=='speed': self.speed=min(420,self.speed*1.15)
        elif key=='rate': self.rate=max(.065,self.rate*.85)
        elif key=='hp': self.maxhp+=25; self.hp=min(self.maxhp,self.hp+25)
        elif key=='shield': self.shield=min(100,self.shield+45)
        elif key=='heal': self.hp=self.maxhp
        elif key=='multi': self.multishot+=1
        elif key=='pierce': self.pierce+=1
        elif key=='crit': self.crit+=.1
        elif key=='dash': self.dash_reload=max(.8,self.dash_reload*.8)
        elif key=='regen': self.regen+=1
        self.clear_touches(); self.state='play'; self.hostile.clear(); self.next_wave(); self.sound('pick')
    def dash_now(self):
        if self.state=='play' and self.dash<=0:
            self.dash=self.dash_reload; self.dashing=.17; self.inv=max(self.inv,.23); self.sound('dash'); self.burst(self.p,CYAN,22,210)
    def update(self,dt):
        self.t+=dt
        for q in self.particles[:]:
            q[0]+=q[1]*dt; q[1]*=max(0,1-3*dt); q[2]-=dt
            if q[2]<=0: self.particles.remove(q)
        if self.state!='play': return
        self.elapsed+=dt
        for name in ('cool','dash','dashing','inv','banner','shake','combo_time','pulse','pulse_cd'):
            setattr(self,name,max(0,getattr(self,name)-dt*(22 if name=='shake' else 1)))
        self.hp=min(self.maxhp,self.hp+self.regen*dt)
        if self.combo_time<=0: self.combo=0
        keys=pg.key.get_pressed()
        move=V(int(keys[pg.K_d] or keys[pg.K_RIGHT])-int(keys[pg.K_a] or keys[pg.K_LEFT]),int(keys[pg.K_s] or keys[pg.K_DOWN])-int(keys[pg.K_w] or keys[pg.K_UP]))
        if self.mobile and self.joy.length_squared()>0.01:
            move=V(self.joy)
        if move.length_squared(): self.last_move=unit(move)
        if self.dashing>0:
            self.p+=self.last_move*760*dt; self.burst(self.p,CYAN,2,60)
        elif move.length_squared(): self.p+=move*min(1,1/max(.001,move.length()))*self.speed*dt
        self.p.x=clamp(self.p.x,ARENA.left+15,ARENA.right-15); self.p.y=clamp(self.p.y,ARENA.top+15,ARENA.bottom-15)
        nearest=min(self.enemies,key=lambda e:e['p'].distance_squared_to(self.p),default=None)
        mouse_fire=not self.mobile and pg.mouse.get_pressed()[0] and ARENA.collidepoint(self.mouse.x,self.mouse.y)
        touch_fire=self.mobile and ('fire' in self.touch_roles.values() or self.touch_aim is not None)
        if self.mobile and self.touch_aim is not None: self.aim=unit(self.touch_aim-self.p)
        elif touch_fire and nearest: self.aim=unit(nearest['p']-self.p)
        elif mouse_fire: self.aim=unit(self.mouse-self.p)
        elif self.auto and nearest: self.aim=unit(nearest['p']-self.p)
        elif not self.mobile and not self.auto and ARENA.collidepoint(self.mouse.x,self.mouse.y): self.aim=unit(self.mouse-self.p)
        elif move.length_squared(): self.aim=unit(move)
        if mouse_fire or touch_fire or keys[pg.K_SPACE] or (self.auto and nearest): self.fire()
        self.spawn_timer-=dt
        if self.spawn and self.spawn_timer<=0:
            self.enemies.append(self.enemy(self.spawn.pop(0))); self.spawn_timer=max(.23,.72-self.wave*.025)
        for e in self.enemies[:]:
            delta=self.p-e['p']; dist=delta.length(); direction=unit(delta); kind=e['kind']
            movement=direction
            if kind in ('gunner','boss','warden','hydra','overlord','sniper','orbiter'):
                want={'gunner':180,'sniper':290,'orbiter':125}.get(kind,140)
                movement=direction*(1 if dist>want+35 else -1 if dist<want-35 else 0)+direction.rotate(90)*.38*math.sin(self.elapsed+e['phase'])
                e['shot']-=dt
                if e['shot']<=0:
                    phase=e['hp']/e['max']<.5
                    patterns={'gunner':[0],'sniper':[0],'orbiter':[-18,18],'boss':[-25,-12,0,12,25],'warden':list(range(0,360,45)), 'hydra':[-45,-30,-15,0,15,30,45], 'overlord':list(range(0,360,30))}
                    e['shot']=(1.8 if kind in ('gunner','sniper') else 1.2 if kind=='orbiter' else 1.0)*(.72 if phase else 1)
                    for a in patterns[kind]:
                        speed=330 if kind=='sniper' else 190 if kind in ('gunner','warden','overlord') else 240
                        self.hostile.append({'p':e['p']+direction.rotate(a)*e['r'],'v':direction.rotate(a+ (self.elapsed*20 if kind in ('warden','overlord') else 0))*speed,'life':4})
            for other in self.enemies:
                if other is e: continue
                d=e['p']-other['p']; d2=d.length_squared()
                if .0001<d2<(e['r']+other['r']+6)**2: movement+=d/math.sqrt(d2)*.8
            e['p']+=movement*e['speed']*dt
            e['p'].x=clamp(e['p'].x,ARENA.left+e['r'],ARENA.right-e['r']); e['p'].y=clamp(e['p'].y,ARENA.top+e['r'],ARENA.bottom-e['r'])
            if dist<e['r']+13:
                self.hurt(22 if kind in ('boss','warden','hydra','overlord') else 13); e['p']-=direction*18
        for b in self.bullets[:]:
            b['p']+=b['v']*dt; b['life']-=dt
            hit=next((e for e in self.enemies if all(e is not previous for previous in b['hit_ids']) and e['p'].distance_squared_to(b['p'])<(e['r']+5)**2),None)
            if hit:
                hit['hp']-=b['damage']; self.burst(b['p'],hit['color'],5,80); b['hit_ids'].append(hit)
                if b['pierce']<=0: self.bullets.remove(b)
                else: b['pierce']-=1
                if hit['hp']<=0:
                    self.enemies.remove(hit); self.kills+=1; self.save['kills']+=1; self.combo+=1; self.combo_time=2.4
                    if hit['kind']=='splitter':
                        for a in (-1,1):
                            child=self.enemy('chaser'); child['p']=V(hit['p'])+V(a*18,0); child['hp']*=.65; child['max']=child['hp']; self.enemies.append(child)
                    if hit['kind'] in ('boss','warden','hydra','overlord'): self.award(35)
                    self.score+=int((300 if hit['kind'] in ('boss','warden','hydra','overlord') else 100)*(1+min(10,self.combo-1)*.1))
                    self.burst(hit['p'],hit['color'],38 if hit['kind'] in ('boss','warden','hydra','overlord') else 18,240); self.sound('boom'); self.shake=5
                    if random.random()<.24 or hit['kind'] in ('boss','warden','hydra','overlord'): self.drops.append([V(hit['p']),random.choice(['heal','shield']),11.0])
                else: self.sound('hit')
            elif b['life']<=0 or not ARENA.inflate(18,18).collidepoint(*b['p']): self.bullets.remove(b)
        for b in self.hostile[:]:
            b['p']+=b['v']*dt; b['life']-=dt
            if b['p'].distance_squared_to(self.p)<17**2:
                self.hurt(11); self.hostile.remove(b)
            elif b['life']<=0 or not ARENA.inflate(20,20).collidepoint(*b['p']): self.hostile.remove(b)
        for d in self.drops[:]:
            d[2]-=dt; delta=self.p-d[0]
            if delta.length()<90: d[0]+=unit(delta)*190*dt
            if delta.length()<21:
                if d[1]=='heal': self.hp=min(self.maxhp,self.hp+20)
                else: self.shield=min(100,self.shield+20)
                self.score+=25; self.drops.remove(d); self.sound('pick')
            elif d[2]<=0: self.drops.remove(d)
        if self.state=='play' and not self.spawn and not self.enemies:
            self.inter+=dt
            if self.inter>1.4:
                self.score+=250*self.wave
                self.award(12+3*self.wave+5*self.difficulty)
                self.save['wave']=max(self.wave,self.save['wave'])
                if self.mode==1: self.save['endless']=max(self.wave,self.save['endless'])
                self.record()
                if LIMITS[self.mode] is not None and self.wave>=LIMITS[self.mode]: self.state='win'; self.clear_touches(); self.finish(True)
                else: self.upgrade_choices()
    def text(self,text,size,x,y,col=WHITE,center=False):
        surf=self.render_text(str(text),size,tuple(col)); rect=surf.get_rect()
        if center: rect.center=self.g.point((x,y))
        else: rect.topleft=self.g.point((x,y))
        self.canvas.blit(surf,rect)
    def panel(self,rect,fill=(16,26,49),border=(45,67,99),radius=12):
        self.g.rect(self.canvas,fill,rect,border_radius=radius); self.g.rect(self.canvas,border,rect,1,border_radius=radius)
    def button(self,rect,label,action,accent=CYAN):
        r=pg.Rect(rect); hover=r.collidepoint(*self.mouse)
        self.panel(r,mix((18,30,54),accent,.18 if hover else .06),accent if hover else mix(accent,BG,.55))
        self.text(label,26,r.centerx,r.centery,WHITE if hover else accent,True); self.buttons.append((r,action))
    def glow(self,p,r,c):
        if self.light is None: return
        for factor,alpha in [(2.6,13),(1.7,23),(1.25,40)]:
            self.g.circle(self.light,(*c,alpha),ip(p),max(1,int(r*factor)))
    def background(self):
        self.canvas.blit(self.backdrop,(0,0))
    def ship(self,p,d,col=None,shape=None):
        col=col or self.skin_color(); shape=SKINS[self.save['skin']][3] if shape is None else shape
        side=d.rotate(90)
        templates=[[(21,0),(-12,13),(-6,0),(-12,-13)],[(23,0),(0,8),(-17,17),(-10,0),(-17,-17),(0,-8)],[(18,0),(8,15),(-13,12),(-21,0),(-13,-12),(8,-15)],[(24,0),(-4,7),(-10,19),(-18,14),(-10,0),(-18,-14),(-10,-19),(-4,-7)]]
        pts=[p+d*x+side*y for x,y in templates[shape]]
        self.glow(p,17,col); self.g.polygon(self.canvas,mix(BG,col,.28),[ip(a) for a in pts]); self.g.polygon(self.canvas,col,[ip(a) for a in pts],2)
        self.g.circle(self.canvas,WHITE,ip(p+d*3),4)
        flame=p-d*(15+5*math.sin(self.t*28)); self.g.line(self.canvas,GOLD,ip(p-d*7),ip(flame),3)
    def arena_draw(self):
        theme=[CYAN,PURPLE,GREEN,PINK][((max(1,self.wave)-1)//5)%4]
        self.panel(ARENA,mix(BG,theme,.045),mix(BG,theme,.35),10)
        grid=mix(BG,theme,.11)
        for x in range(40,930,36): self.g.line(self.canvas,grid,(x,88),(x,510))
        for y in range(96,510,36): self.g.line(self.canvas,grid,(30,y),(930,y))
        for corner in [(28,86),(932,86),(28,512),(932,512)]: self.g.circle(self.canvas,CYAN,corner,3)
        self.clear_light(); offset=V(random.uniform(-self.shake,self.shake),random.uniform(-self.shake,self.shake)) if self.state=='play' else V()
        for d in self.drops:
            p=d[0]+offset; c=GREEN if d[1]=='heal' else CYAN; self.glow(p,10,c)
            self.g.circle(self.canvas,c,ip(p),10,2); self.g.line(self.canvas,c,ip(p-V(5,0)),ip(p+V(5,0)),2); self.g.line(self.canvas,c,ip(p-V(0,5)),ip(p+V(0,5)),2)
        for e in self.enemies:
            p=e['p']+offset; r=e['r']; c=e['color']; sides={'chaser':3,'gunner':6,'tank':4,'dart':4,'boss':8,'splitter':5,'sniper':3,'orbiter':7,'warden':6,'hydra':9,'overlord':10}[e['kind']]
            points=[ip(p+V(r,0).rotate(i*360/sides+self.t*25+e['phase']*40)) for i in range(sides)]
            self.glow(p,r,c); self.g.polygon(self.canvas,mix(c,BG,.70),points); self.g.polygon(self.canvas,c,points,2); self.g.circle(self.canvas,c,ip(p),max(3,r//4))
            if e['hp']<e['max'] or e['kind'] in ('boss','warden','hydra','overlord'):
                self.g.rect(self.canvas,(35,40,59),(p.x-r,p.y-r-9,r*2,4)); self.g.rect(self.canvas,c,(p.x-r,p.y-r-9,max(1,r*2*e['hp']/e['max']),4))
        for collection,c in [(self.bullets,self.skin_color()),(self.hostile,PINK)]:
            for b in collection:
                p=b['p']+offset; self.glow(p,5,c); self.g.line(self.canvas,c,ip(p),ip(p-unit(b['v'])*11),3); self.g.circle(self.canvas,WHITE,ip(p),3)
        if self.inv<=0 or int(self.t*20)%2==0: self.ship(self.p+offset,self.aim)
        if self.shield>0: self.g.circle(self.canvas,CYAN,ip(self.p+offset),23,1)
        for p,v,life,total,c,r in self.particles:
            self.g.circle(self.canvas,mix(BG,c,life/total),ip(p+offset),max(1,int(r*life/total)))
        if self.pulse>0: self.g.circle(self.canvas,self.skin_color(),ip(self.p+offset),max(1,int((.45-self.pulse)*1000)),3)
        self.apply_light()
        self.text('NEON RIFT II',26,25,13,CYAN); self.text(f'ONDA {self.wave:02d}/'+str(LIMITS[self.mode] or 'INF'),22,25,43,MUTED)
        self.text(f'{self.score:06d}',36,480,24,WHITE,True); self.text(f'{self.kills} abates  |  combo x{self.combo}',18,480,50,MUTED,True)
        self.text(f'VIDA {int(self.hp)}/{self.maxhp}  +{int(self.shield)} ESC',18,650 if self.mobile else 698,13)
        self.g.rect(self.canvas,(38,49,67),(650 if self.mobile else 698,35,220 if self.mobile else 236,9),border_radius=4); self.g.rect(self.canvas,GREEN,(650 if self.mobile else 698,35,int((220 if self.mobile else 236)*self.hp/self.maxhp),9),border_radius=4)
        self.text(('DASH OK' if self.dash<=0 else f'DASH {self.dash:.1f}s')+' | '+('E: PULSO OK' if self.pulse_cd<=0 else f'E: {self.pulse_cd:.1f}s'),18,650 if self.mobile else 698,50,CYAN)
        if self.banner>0:
            boss_names=['GUARDIAO','WARDEN','HYDRA','OVERLORD']
            boss_round=self.wave%5==0 or self.mode==2
            index=(self.wave-1)%4 if self.mode==2 else (self.wave//5-1)%4
            self.text(boss_names[index] if boss_round else f'ONDA {self.wave}',46,W/2,110,GOLD if boss_round else WHITE,True)
        if not self.spawn and not self.enemies: self.text('SETOR LIMPO!',36,W/2,145,GREEN,True)
    def overlay(self):
        self.canvas.blit(self.overlay_layer,(0,0))
    def toggle_mute(self): self.save['mute']=not self.save['mute']; write_save(self.save)
    def toggle_full(self):
        if self.mobile: return
        self.full=not self.full; self.render_key=None; self.display=pg.display.set_mode((0,0) if self.full else (1100,620),pg.FULLSCREEN if self.full else pg.RESIZABLE)
    def menu(self): self.clear_touches(); self.record(); self.state='menu'
    def draw(self):
        self.buttons=[]; self.background()
        if self.state=='menu':
            self.text('ARCADE  /  SOBREVIVENCIA ESPACIAL',22,480,36,MUTED,True)
            self.text('NEON RIFT II',92,480,98,CYAN,True); self.text('ASCENSAO  /  NOVOS SETORES E CHEFOES',22,480,151,WHITE,True)
            self.clear_light(); self.ship(V(155,265),V(1,-.15).normalize()); self.apply_light()
            self.button((330,180,300,48),'JOGAR',self.start)
            self.button((330,237,300,40),'MODO: '+MODES[self.mode],lambda:setattr(self,'mode',(self.mode+1)%3),GREEN)
            self.button((330,286,300,40),'DIFICULDADE: '+['FACIL','NORMAL','DIFICIL'][self.difficulty],lambda:setattr(self,'difficulty',(self.difficulty+1)%3),GOLD)
            self.button((330,335,300,40),'MIRA: '+('AUTOMATICA' if self.auto else 'MANUAL'),lambda:setattr(self,'auto',not self.auto),PURPLE)
            self.button((330,384,145,40),'SOM: '+('OFF' if self.save['mute'] else 'ON'),self.toggle_mute)
            if self.mobile:
                self.button((485,384,145,40),'GRAFICOS',lambda:setattr(self,'state','graphics'),GREEN)
            else: self.button((485,384,145,40),'GRAFICOS',lambda:setattr(self,'state','graphics'),GREEN)
            self.button((330,433,145,40),'HANGAR',lambda:setattr(self,'state','shop'),GOLD)
            self.button((485,433,145,40),'SAIR',lambda:setattr(self,'running',False),MUTED)
            self.text(f'RECORDE {self.save["best"]:06d}',26,805,224,GOLD,True)
            self.text(f'{self.save["credits"]} CREDITOS',26,805,258,GREEN,True)
            self.text(f'{self.save["wins"]} campanhas vencidas',22,805,293,MUTED,True)
            self.text(f'Infinito: onda {self.save["endless"]}',22,805,320,MUTED,True)
            self.text('Joystick: mover' if self.mobile else 'WASD / setas: mover',22,155,316,MUTED,True)
            self.text('Toque / mira automatica' if self.mobile else 'Mouse / espaco: atirar',22,155,343,MUTED,True)
            self.text('Botoes: dash e pulso' if self.mobile else 'Shift: dash | E: pulso',22,155,370,MUTED,True)
            self.text('Jogue com o celular na horizontal' if self.mobile else 'Esc: pausa | F11: tela cheia',22,480,510,MUTED,True)
        elif self.state=='graphics':
            self.text('GRAFICOS E DESEMPENHO',46,480,72,CYAN,True)
            w,h=self.canvas.get_size()
            self.text(f'Render: {w} x {h}   |   FPS: {self.fps_value}',26,480,125,WHITE,True)
            self.button((300,165,360,48),'RESOLUCAO: '+['NATIVA','1080p','720p'][self.render_mode],self.cycle_quality)
            self.button((300,228,360,48),f'LIMITE FPS: {self.fps_target}',self.cycle_fps,GREEN)
            self.button((300,291,360,48),'EFEITOS: '+('COMPLETOS' if self.effects else 'LEVE'),self.toggle_effects,GOLD)
            if not self.mobile: self.button((300,354,360,48),'TELA CHEIA / JANELA',self.toggle_full)
            self.button((300,430,360,48),'VOLTAR',self.menu,MUTED)
        elif self.state=='shop':
            self.text('HANGAR / SKINS',46,480,36,CYAN,True)
            self.text(f'Creditos: {self.save["credits"]}   |   {len(self.save["owned"])}/12 naves',26,480,75,GOLD,True)
            self.clear_light()
            for j in range(6):
                i=self.shop_page*6+j; name,col,cost,shape=SKINS[i]; x=65+(j%3)*280; y=100+(j//3)*175
                self.panel((x,y,270,165),border=col if i==self.save['skin'] else (45,67,99))
                self.text(name,30,x+135,y+22,col,True); self.ship(V(x+135,y+72),V(1,0),col,shape)
                label='EQUIPADA' if i==self.save['skin'] else 'EQUIPAR' if i in self.save['owned'] else f'COMPRAR: {cost}'
                self.button((x+20,y+112,230,39),label,lambda i=i:self.select_skin(i),col)
            self.apply_light()
            self.text(self.shop_msg,22,480,459,WHITE,True)
            self.button((65,480,180,40),'VOLTAR',lambda:setattr(self,'state','menu'),MUTED)
            self.button((715,480,180,40),f'PAGINA {self.shop_page+1}/2',lambda:setattr(self,'shop_page',1-self.shop_page),GOLD)
        else:
            self.arena_draw()
            if self.mobile and self.state=='play': self.draw_touch()
            if self.state=='pause':
                self.overlay(); self.text('PAUSADO',62,480,135,WHITE,True)
                self.button((340,205,280,50),'CONTINUAR',lambda:setattr(self,'state','play'))
                self.button((340,270,280,50),'SOM: '+('OFF' if self.save['mute'] else 'ON'),self.toggle_mute)
                self.button((340,335,280,50),'MENU PRINCIPAL',self.menu,MUTED)
            elif self.state=='upgrade':
                self.overlay(); self.text('SETOR LIBERADO',62,480,136,GREEN,True); self.text('Escolha uma melhoria para a nave',26,480,187,MUTED,True)
                for i,(title,desc,key) in enumerate(self.upgrades):
                    x=89+i*264; self.panel((x,238,254,148),(19,34,57),CYAN)
                    self.text(title,30,x+127,269,CYAN,True); self.text(desc,22,x+127,310,WHITE,True)
                    self.button((x+12,334,230,40),f'ESCOLHER [{i+1}]',lambda k=key:self.choose(k))
            elif self.state in ('over','win'):
                self.overlay(); self.text('VITORIA!' if self.state=='win' else 'NAVE DESTRUIDA',62,480,135,GREEN if self.state=='win' else PINK,True)
                self.text(f'Pontos: {self.score}  |  Onda: {self.wave}  |  Abates: {self.kills}',30,480,210,WHITE,True)
                self.text(f'Recorde: {self.save["best"]}  |  +{self.earned} creditos',26,480,246,GOLD,True)
                self.button((330,292,300,54),'JOGAR NOVAMENTE',self.start)
                self.button((330,360,300,50),'MENU PRINCIPAL',self.menu,MUTED)
    TOUCH_DASH=V(793,458)
    TOUCH_PULSE=V(884,375)
    TOUCH_FIRE=V(884,470)
    TOUCH_PAUSE=pg.Rect(889,8,62,53)

    def clear_touches(self):
        self.touch_points.clear(); self.touch_roles.clear()
        self.joy=V(); self.joy_center=V(105,432); self.touch_aim=None

    def pause_game(self):
        if self.state=='play':
            self.state='pause'; self.clear_touches(); self.record()
        elif self.state=='pause':
            self.clear_touches(); self.state='play'

    def click_menu(self,p):
        for r,action in self.buttons:
            if r.collidepoint(*p):
                self.sound('click'); action(); self.buttons=[]; break

    def finger_down(self,fid,p):
        if self.state!='play':
            self.click_menu(p); return
        if self.TOUCH_PAUSE.collidepoint(*p):
            self.pause_game(); return
        if not ARENA.collidepoint(*p): return
        self.touch_points[fid]=V(p)
        if p.distance_to(self.TOUCH_DASH)<=41:
            self.touch_roles[fid]='dash'; self.dash_now()
        elif p.distance_to(self.TOUCH_PULSE)<=41:
            self.touch_roles[fid]='pulse'; self.pulse_now()
        elif p.distance_to(self.TOUCH_FIRE)<=42:
            self.touch_roles[fid]='fire'
        elif p.x<W*.48 and 'joy' not in self.touch_roles.values():
            self.touch_roles[fid]='joy'
            self.joy_center=V(p)
            self.finger_move(fid,p)
        elif p.x>=W*.48 and 'aim' not in self.touch_roles.values():
            self.touch_roles[fid]='aim'; self.touch_aim=V(p)

    def finger_move(self,fid,p):
        if fid not in self.touch_points: return
        self.touch_points[fid]=V(p)
        if self.touch_roles.get(fid)=='joy':
            d=p-self.joy_center
            self.joy=V() if d.length()<5 else d/max(54,d.length())
        elif self.touch_roles.get(fid)=='aim': self.touch_aim=V(p)

    def finger_up(self,fid):
        role=self.touch_roles.pop(fid,None)
        self.touch_points.pop(fid,None)
        if role=='joy': self.joy=V(); self.joy_center=V(105,432)
        elif role=='aim': self.touch_aim=None

    def draw_touch(self):
        layer=self.canvas
        center=self.joy_center if 'joy' in self.touch_roles.values() else V(105,432)
        self.g.circle(layer,(8,18,35),ip(center),65)
        self.g.circle(layer,mix(BG,CYAN,.48),ip(center),65,2)
        self.g.circle(layer,mix(BG,CYAN,.65),ip(center+self.joy*49),25)
        for pos,label,ready,col in ((self.TOUCH_DASH,'DASH',self.dash<=0,CYAN),
                (self.TOUCH_PULSE,'PULSO',self.pulse_cd<=0,PURPLE),
                (self.TOUCH_FIRE,'TIRO',True,GOLD)):
            self.g.circle(layer,(8,18,35),ip(pos),39)
            self.g.circle(layer,mix(BG,col,.85 if ready else .30),ip(pos),39,2)
        self.g.rect(layer,(8,18,35),self.TOUCH_PAUSE,border_radius=8)
        self.g.rect(layer,CYAN,self.TOUCH_PAUSE,2,border_radius=8)
        for pos,label in ((self.TOUCH_DASH,'DASH' if self.dash<=0 else f'{self.dash:.1f}s'),
                (self.TOUCH_PULSE,'PULSO' if self.pulse_cd<=0 else f'{self.pulse_cd:.1f}s'),(self.TOUCH_FIRE,'TIRO')):
            self.text(label,22,pos.x,pos.y,WHITE,True)
        self.text('II',30,self.TOUCH_PAUSE.centerx,self.TOUCH_PAUSE.centery,WHITE,True)

    def viewport(self):
        dw,dh=self.display.get_size(); scale=min(dw/W,dh/H); rw,rh=max(1,int(W*scale)),max(1,int(H*scale)); return rw,rh,(dw-rw)//2,(dh-rh)//2
    def pointer(self,pos):
        rw,rh,x,y=self.viewport(); return V((pos[0]-x)*W/rw,(pos[1]-y)*H/rh)
    def run(self):
        while self.running:
            dt=min(self.clock.tick(self.fps_target)/1000,.10)
            self.fps_timer+=dt
            if self.fps_timer>=.5:
                self.fps_value=round(self.clock.get_fps()); self.fps_timer=0
            self.mouse=self.pointer(pg.mouse.get_pos())
            for ev in pg.event.get():
                if ev.type==pg.QUIT: self.running=False
                elif ev.type==pg.VIDEORESIZE:
                    self.render_key=None
                    if not self.full: self.display=pg.display.set_mode((max(480,ev.w),max(270,ev.h)),pg.RESIZABLE)
                    else: self.display=pg.display.get_surface()
                elif ev.type==pg.KEYDOWN:
                    if ev.key==pg.K_F11: self.toggle_full()
                    elif ev.key in (pg.K_LSHIFT,pg.K_RSHIFT): self.dash_now()
                    elif ev.key==pg.K_e: self.pulse_now()
                    elif ev.key in (pg.K_ESCAPE,getattr(pg,'K_AC_BACK',-1)):
                        if self.state in ('play','pause'): self.pause_game()
                        elif self.state in ('over','win','shop','graphics','exp_menu','exp_join','exp_browser','exp_ip','exp_lobby','exp_end'): self.menu()
                    elif ev.key==pg.K_RETURN and self.state=='menu': self.start()
                    elif self.state=='upgrade' and ev.key in (pg.K_1,pg.K_2,pg.K_3): self.choose(self.upgrades[ev.key-pg.K_1][2])
                elif self.mobile and ev.type in (pg.FINGERDOWN,pg.FINGERMOTION,pg.FINGERUP):
                    self.last_finger_ms=pg.time.get_ticks()
                    dw,dh=self.display.get_size(); p=self.pointer((ev.x*dw,ev.y*dh))
                    if ev.type==pg.FINGERDOWN: self.finger_down(ev.finger_id,p)
                    elif ev.type==pg.FINGERMOTION: self.finger_move(ev.finger_id,p)
                    else: self.finger_up(ev.finger_id)
                elif ev.type in (pg.MOUSEBUTTONDOWN,pg.MOUSEBUTTONUP,pg.MOUSEMOTION):
                    # SDL emulates mouse events from fingers; ignore duplicates.
                    if self.mobile:
                        if getattr(ev,'touch',False) or pg.time.get_ticks()-self.last_finger_ms<350: continue
                        if ev.type==pg.MOUSEBUTTONDOWN and ev.button==1: self.finger_down('mouse',self.pointer(ev.pos))
                        elif ev.type==pg.MOUSEMOTION: self.finger_move('mouse',self.pointer(ev.pos))
                        elif ev.type==pg.MOUSEBUTTONUP and ev.button==1: self.finger_up('mouse')
                    elif ev.type==pg.MOUSEBUTTONDOWN and ev.button==1: self.click_menu(self.pointer(ev.pos))
                elif ev.type in (getattr(pg,'WINDOWFOCUSLOST',-1),getattr(pg,'APP_WILLENTERBACKGROUND',-2),getattr(pg,'APP_DIDENTERBACKGROUND',-3)):
                    self.clear_touches()
                    if self.state=='play': self.pause_game()
                    else: self.record()
            self.prepare_render()
            # Split long frames to keep collision and movement stable.
            steps=max(1,math.ceil(dt/.025))
            for _ in range(steps): self.update(dt/steps)
            self.draw()
            if self.state=='play': self.text(f'{self.fps_value} FPS',18,32,65,MUTED)
            if not self.direct: pg.transform.scale(self.canvas,self.target.get_size(),self.target)
            pg.display.flip()
        self.record(); pg.quit()

if __name__=='__main__': Game().run()
