"""Authoritative cooperative expedition simulation, no Pygame dependency."""
import math, random
WIDTH, HEIGHT = 4560, 2170
PORT = 37623

def clamp(v,a,b): return max(a,min(b,v))
def norm(x,y):
    d=math.hypot(x,y)
    return (x/d,y/d) if d>0.001 else (0.,0.)
def distance(a,b): return math.hypot(a['x']-b['x'],a['y']-b['y'])

class World:
    def __init__(self, difficulty=1, seed=None):
        self.rng=random.Random(seed); self.difficulty=difficulty; self.players={}; self.inputs={}; self.enemies=[]; self.shots=[]; self.drops=[]; self.hazards=[]
        self.time=0.; self.wave=1; self.score=0; self.kills=0; self.cleared=0; self.spawn_timer=1.; self.hazard_timer=12.; self.status='play'; self.next_id=0
        self.goal=self.new_goal(); self.event=0
    def new_goal(self):
        return [self.rng.randint(240,WIDTH-240),self.rng.randint(200,HEIGHT-200)]
    def add(self, pid, skin=0):
        self.players[pid]={'id':pid,'x':WIDTH/2+(int(pid)%4-1.5)*75,'y':HEIGHT/2,'hp':100.,'maxhp':100,'aim':[1,0],'skin':max(0,min(11,int(skin))),'cool':0.,'dash':0.,'boost':0.,'pulse':0.,'inv':0.,'revive':0.,'lastdash':0,'lastpulse':0,'damage':24.,'speed':250.}
        self.inputs[pid]={}
    def remove(self,pid): self.players.pop(pid,None); self.inputs.pop(pid,None)
    def command(self,pid,cmd):
        if pid in self.players: self.inputs[pid]=cmd
    def spawn(self,target):
        if len(self.enemies)>=48: return
        a=self.rng.random()*math.tau; r=self.rng.uniform(310,480)
        kind=self.rng.choice(['hunter','hunter','gunner','dart','tank'] if self.wave>=2 else ['hunter','hunter','dart'])
        if self.wave%5==0 and not any(e['kind']=='boss' for e in self.enemies) and self.cleared<self.wave and self.rng.random()<.23: kind='boss'
        hp,speed,rad={'hunter':(40,95,13),'gunner':(65,68,16),'dart':(30,155,11),'tank':(125,47,22),'boss':(550,55,40)}[kind]
        hp*= (1+.12*(self.wave-1))*(.8,1,1.35)[self.difficulty]*(1+.23*(len(self.players)-1))
        self.next_id+=1
        self.enemies.append(dict(id=self.next_id,x=clamp(target['x']+math.cos(a)*r,25,WIDTH-25),y=clamp(target['y']+math.sin(a)*r,25,HEIGHT-25),kind=kind,hp=hp,maxhp=hp,speed=speed,r=rad,cool=self.rng.random()+.5))
    def damage_player(self,p,n):
        if p['inv']<=0 and p['hp']>0:
            p['hp']=max(0,p['hp']-n); p['inv']=.65; p['revive']=0.
    def step(self,dt):
        if self.status!='play': return
        dt=clamp(dt,0,.05); self.time+=dt
        for pid,p in self.players.items():
            for k in ('cool','dash','boost','pulse','inv'): p[k]=max(0,p[k]-dt)
            if p['hp']<=0: continue
            c=self.inputs.get(pid,{})
            x,y=norm(c.get('mx',0),c.get('my',0)); moving=bool(x or y)
            if 'dash' in c and c['dash']!=p['lastdash']:
                p['lastdash']=c['dash']
                if p['dash']<=0: p['dash']=2.3; p['boost']=.18; p['inv']=.3
            if 'pulse' in c and c['pulse']!=p['lastpulse']:
                p['lastpulse']=c['pulse']
                if p['pulse']<=0:
                    p['pulse']=12.; p['inv']=max(.35,p['inv']); self.event+=1
                    self.shots=[b for b in self.shots if not b['bad'] or distance(b,p)>290]
                    for e in self.enemies:
                        if distance(e,p)<290: e['hp']-=55
            if p['boost']>0 and not moving: x,y=p['aim']
            p['x']=clamp(p['x']+x*dt*(760 if p['boost']>0 else p['speed']),16,WIDTH-16)
            p['y']=clamp(p['y']+y*dt*(760 if p['boost']>0 else p['speed']),16,HEIGHT-16)
            nearest=min(self.enemies,key=lambda e:distance(e,p),default=None)
            ax,ay=norm(c.get('ax',0),c.get('ay',0)); auto=c.get('auto',True)
            if auto and nearest and distance(nearest,p)<720: ax,ay=norm(nearest['x']-p['x'],nearest['y']-p['y'])
            if ax or ay: p['aim']=[ax,ay]
            elif moving: p['aim']=[x,y]
            if (c.get('fire') or (auto and nearest and distance(nearest,p)<720)) and p['cool']<=0 and len(self.shots)<240:
                p['cool']=.19; ax,ay=p['aim']; self.shots.append(dict(x=p['x']+ax*20,y=p['y']+ay*20,vx=ax*620,vy=ay*620,life=1.2,bad=False,owner=pid,damage=p['damage']))
        alive=[p for p in self.players.values() if p['hp']>0]
        if not alive:
            self.status='over'; return
        for p in self.players.values():
            if p['hp']<=0:
                p['revive']=p['revive']+dt if any(distance(p,a)<90 for a in alive) else max(0,p['revive']-dt)
                if p['revive']>=3: p['hp']=50.; p['inv']=2.; p['revive']=0.
        self.spawn_timer-=dt
        if self.spawn_timer<=0:
            self.spawn(self.rng.choice(alive)); self.spawn_timer=max(.45,1.55-.09*self.wave)/min(1.8,1+.22*(len(alive)-1))
        self.hazard_timer-=dt
        if self.hazard_timer<=0:
            a=self.rng.choice(alive); self.hazards.append({'x':clamp(a['x']+self.rng.randint(-240,240),80,WIDTH-80),'y':clamp(a['y']+self.rng.randint(-240,240),80,HEIGHT-80),'life':8.,'r':95}); self.hazard_timer=10.
        for h in self.hazards[:]:
            h['life']-=dt
            if h['life']<=0: self.hazards.remove(h); continue
            if h['life']<5:
                for p in alive:
                    if distance(p,h)<h['r']: self.damage_player(p,9)
        for e in self.enemies:
            if e['hp']<=0: continue
            p=min(alive,key=lambda a:distance(a,e)); d=distance(p,e); dx,dy=norm(p['x']-e['x'],p['y']-e['y'])
            if e['kind'] in ('gunner','boss'):
                e['cool']-=dt
                if e['cool']<=0 and d<650 and len(self.shots)<220:
                    angles=(-.3,0,.3) if e['kind']=='boss' else (0,)
                    for angle in angles:
                        a=math.atan2(dy,dx)+angle; self.shots.append(dict(x=e['x'],y=e['y'],vx=math.cos(a)*225,vy=math.sin(a)*225,life=3,bad=True,owner='',damage=12))
                    e['cool']=1.1 if e['kind']=='boss' else 1.8
                if d<180: dx,dy=-dx,-dy
            e['x']=clamp(e['x']+dx*e['speed']*dt,10,WIDTH-10); e['y']=clamp(e['y']+dy*e['speed']*dt,10,HEIGHT-10)
            if d<e['r']+15: self.damage_player(p,18 if e['kind']=='boss' else 12)
        for b in self.shots[:]:
            b['x']+=b['vx']*dt; b['y']+=b['vy']*dt; b['life']-=dt
            if b['life']<=0 or not (0<=b['x']<=WIDTH and 0<=b['y']<=HEIGHT): self.shots.remove(b); continue
            targets=alive if b['bad'] else self.enemies
            for e in targets:
                if e['hp']>0 and distance(e,b)<(16 if b['bad'] else e['r']+4):
                    if b['bad']: self.damage_player(e,b['damage'])
                    else: e['hp']-=b['damage']
                    self.shots.remove(b); break
        for e in self.enemies[:]:
            if e['hp']<=0:
                self.enemies.remove(e); self.kills+=1; self.score+=500 if e['kind']=='boss' else 100; self.event+=1
                if self.rng.random()<.28 or e['kind']=='boss': self.drops.append(dict(x=e['x'],y=e['y'],life=25.))
        for d in self.drops[:]:
            d['life']-=dt
            p=min(alive,key=lambda a:distance(a,d))
            if distance(p,d)<25: p['hp']=min(p['maxhp'],p['hp']+22); self.drops.remove(d)
            elif d['life']<=0: self.drops.remove(d)
        if any(math.hypot(p['x']-self.goal[0],p['y']-self.goal[1])<75 for p in alive):
            self.cleared+=1; self.wave+=1; self.score+=400; self.goal=self.new_goal(); self.event+=1
            for p in alive: p['hp']=min(p['maxhp'],p['hp']+15); p['damage']+=3; p['speed']=min(390,p['speed']+5)
            if self.cleared>=10: self.status='win'
    def snapshot(self):
        # Compact, bounded UDP datagram; visual fields only, quantized coordinates.
        return {'status':self.status,'time':round(self.time,2),'wave':self.wave,'score':self.score,'kills':self.kills,'cleared':self.cleared,'goal':self.goal,'event':self.event,
            'players':[[p['id'],round(p['x'],1),round(p['y'],1),round(p['hp'],1),p['skin'],[round(v,3) for v in p['aim']],round(p['dash'],1),round(p['pulse'],1),round(p['revive'],1)] for p in self.players.values()],
            'enemies':[[e['kind'],round(e['x'],1),round(e['y'],1),e['r'],round(max(0,e['hp'])/e['maxhp'],2)] for e in self.enemies],
            'shots':[[round(b['x']),round(b['y']),b['bad']] for b in self.shots], 'drops':[[round(d['x']),round(d['y'])] for d in self.drops], 'hazards':[[round(h['x']),round(h['y']),round(h['life'],1),h['r']] for h in self.hazards]}
