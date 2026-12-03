"""Neon Rift II V2.5 - Expedition and LAN co-op."""
import math, socket
import pygame as pg
from classic import Game as Classic, V, W, H, ARENA, BG, WHITE, MUTED, CYAN, PINK, GOLD, GREEN, PURPLE, SKINS, mix, ip, unit, write_save
from expedition import World, WIDTH, HEIGHT, PORT, clamp
from lan import LAN, local_ip, Browser
from updates import Updates

class Game(Classic):
    def __init__(self):
        self.browser=None;self.private=False;self.room_code='';self.room_page=0;self.exp=False;self.net=None;self.world=None;self.snap=None;self.pid='0';self.capacity=2;self.ip_input='';self.message='';self.dash_count=0;self.pulse_count=0;self.cam=V();self.exp_rewarded=False;self.local_pause=False;self.last_event=0
        super().__init__();self.updates=Updates();self.updates.check();pg.display.set_caption('NEON RIFT II | V2.5 EXPEDICAO')
    def close_lan(self):
        if self.browser:self.browser.close();self.browser=None
        if self.net:self.net.close();self.net=None
    def menu(self):
        self.close_lan();self.exp=False;self.world=None;self.snap=None;self.local_pause=False;self.clear_touches();self.record();self.state='menu'
    def exp_menu(self):
        self.close_lan();self.exp=False;self.state='exp_menu';self.message='';self.clear_touches()
    def init_exp(self):
        self.exp=True;self.message='';self.reset();self.clear_touches();self.local_pause=False;self.exp_rewarded=False;self.last_event=0;self.dash_count=0;self.pulse_count=0;self.cam=V();self.state='play'
    def solo(self):
        self.close_lan();self.world=World(self.difficulty);self.world.add('0',self.save['skin']);self.pid='0';self.snap=self.world.snapshot();self.init_exp();self.update_camera();self.save['runs']+=1;self.record()
    def host(self):
        self.close_lan()
        try:self.net=LAN(True,self.capacity,skin=self.save['skin'],private=self.private,name="Expedicao de "+socket.gethostname()[:18])
        except OSError as e:self.message='Nao foi possivel abrir a sala: '+str(e)[:65];return
        self.state='exp_lobby';self.message='';self.world=None;self.host_ip=local_ip()
    def browse(self,code=''):
        self.close_lan();self.room_page=0;self.message=''
        try:self.browser=Browser(code=code)
        except OSError as e:self.message=str(e)[:85];return
        self.state='exp_browser'
    def search_private(self):
        if len(self.room_code)!=6:self.message='Digite 6 numeros.';return
        self.browse(self.room_code)
    def join_room(self,room):
        code=self.browser.code if self.browser else ''
        self.close_lan()
        try:self.net=LAN(False,ip=room['ip'],port=room['port'],skin=self.save['skin'],code=code)
        except OSError as e:self.message='Falha: '+str(e)[:65];return
        self.world=None;self.state='exp_lobby';self.message=''
    def join(self):
        try:socket.inet_aton(self.ip_input)
        except OSError:self.message='Digite um IPv4 valido.';return
        if len(self.ip_input.split('.'))!=4:self.message='Digite os quatro numeros do IP.';return
        code=self.room_code
        self.close_lan()
        try:self.net=LAN(False,ip=self.ip_input,skin=self.save['skin'],code=code)
        except OSError as e:self.message='Falha: '+str(e)[:65];return
        self.world=None;self.state='exp_lobby';self.message=''
    def edit_ip(self,k):
        self.ip_input=self.ip_input[:-1] if k=='<' else (self.ip_input+k)[:15]
    def ip_menu(self):
        self.close_lan();self.message='';self.room_code='';self.state='exp_ip'
    def start_lan(self):
        if not self.net or not self.net.host:return
        self.world=World(self.difficulty)
        if not self.net.start(self.world,self.save['skin']):self.world=None;return
        self.pid='0';self.snap=self.world.snapshot();self.init_exp();self.update_camera();self.save['runs']+=1;self.record()
    def dash_now(self):
        if self.exp:
            if self.state=='play' and not self.local_pause:self.dash_count+=1
        else:super().dash_now()
    def pulse_now(self):
        if self.exp:
            if self.state=='play' and not self.local_pause:self.pulse_count+=1
        else:super().pulse_now()
    def pause_game(self):
        if not self.exp: return super().pause_game()
        if self.state in ('play','pause'):
            self.local_pause=not self.local_pause;self.state='pause' if self.local_pause else 'play';self.clear_touches()
    def command(self):
        if self.local_pause:return {'dash':self.dash_count,'pulse':self.pulse_count,'auto':False}
        keys=pg.key.get_pressed();move=V(int(keys[pg.K_d] or keys[pg.K_RIGHT])-int(keys[pg.K_a] or keys[pg.K_LEFT]),int(keys[pg.K_s] or keys[pg.K_DOWN])-int(keys[pg.K_w] or keys[pg.K_UP]))
        if self.mobile and self.joy.length_squared()>.01:move=self.joy
        aim=V();mouse_fire=not self.mobile and pg.mouse.get_pressed()[0] and ARENA.collidepoint(*self.mouse)
        touch_fire=self.mobile and ('fire' in self.touch_roles.values() or self.touch_aim is not None)
        manual=self.touch_aim if self.mobile else self.mouse if mouse_fire or not self.auto else None
        if manual is not None:aim=unit(V(manual)+self.cam-self.p)
        return {'mx':move.x,'my':move.y,'ax':aim.x,'ay':aim.y,'auto':self.auto and manual is None,'fire':bool(mouse_fire or touch_fire or keys[pg.K_SPACE]),'dash':self.dash_count,'pulse':self.pulse_count}
    def update_camera(self):
        if not self.snap:return
        p=next((p for p in self.snap['players'] if p[0]==self.pid),None)
        if not p:return
        self.p=V(p[1],p[2]);self.hp=p[3];self.dash=p[6];self.pulse_cd=p[7]
        self.cam=V(clamp(self.p.x-ARENA.centerx,-ARENA.left,WIDTH-ARENA.right),clamp(self.p.y-ARENA.centery,-ARENA.top,HEIGHT-ARENA.bottom))
    def update(self,dt):
        if self.state=='exp_browser':
            self.t+=dt
            if self.browser:self.browser.pump()
            return
        if self.state=='exp_lobby':
            self.t+=dt
            if self.net:
                self.net.pump()
                if self.net.error:self.message=self.net.error
                if not self.net.host and self.net.started and self.net.snapshot:
                    self.pid=self.net.pid;self.snap=self.net.snapshot;self.init_exp();self.update_camera();self.save['runs']+=1;self.record()
            return
        if not self.exp:return super().update(dt)
        self.t+=dt
        if self.state=='exp_end':
            if self.net:self.net.pump(self.world,{})
            return
        cmd=self.command()
        if self.world:
            if self.net:self.net.pump(self.world,cmd)
            if not self.local_pause or self.net:
                self.world.command('0',cmd);self.world.step(dt)
            self.snap=self.world.snapshot()
        elif self.net:
            self.net.pump(cmd=cmd)
            if self.net.snapshot:self.snap=self.net.snapshot
            if self.net.error:self.message=self.net.error;self.state='exp_end';return
        if not self.snap:return
        self.update_camera();self.score=self.snap['score'];self.kills=self.snap['kills'];self.wave=self.snap['wave']
        if self.snap['event']!=self.last_event:self.sound('hit');self.last_event=self.snap['event']
        if self.snap['status']!='play':
            self.state='exp_end';self.clear_touches()
            if not self.exp_rewarded:
                self.exp_rewarded=True;self.earned=self.snap['cleared']*20+self.snap['kills']*2+(100 if self.snap['status']=='win' else 0);self.save['credits']+=self.earned;self.save['kills']+=self.kills;self.record()
    def draw(self):
        if self.state not in ('exp_menu','exp_join','exp_lobby','exp_browser','exp_ip') and not self.exp:
            super().draw()
            if self.state=='menu':self.button((680,378,250,56),'EXPEDICAO / LAN',self.exp_menu,PURPLE);self.text(self.updates.status,16,480,485,MUTED,True)
            return
        self.buttons=[];self.background()
        if self.state=='exp_menu':
            self.text('EXPEDICAO',62,480,72,CYAN,True);self.text('Mapa 25x maior  |  10 balizas  |  cooperativo',26,480,126,WHITE,True)
            self.button((300,165,360,48),'EXPLORAR SOLO',self.solo,GREEN)
            self.button((300,226,360,48),f'EQUIPE: {self.capacity} JOGADORES',lambda:setattr(self,'capacity',2+(self.capacity-1)%3),GOLD)
            self.button((90,285,375,48),'CRIAR SALA PUBLICA',lambda:self.open_room(False))
            self.button((495,285,375,48),'CRIAR SALA PRIVADA',lambda:self.open_room(True),PURPLE)
            self.button((90,350,375,48),'BUSCAR SALAS PUBLICAS',lambda:self.browse(),GREEN)
            self.button((495,350,375,48),'ENTRAR POR CODIGO',self.code_menu,GOLD)
            self.button((90,425,375,48),'ENTRAR POR IP (OPCIONAL)',self.ip_menu,MUTED);self.button((495,425,375,48),'VOLTAR',self.menu,MUTED);self.text(self.message,18,480,505,PINK,True)
        elif self.state=='exp_ip':
            self.text('CONEXAO DIRETA',46,480,45,CYAN,True)
            self.text('Alternativa se a busca automatica falhar',24,480,85,WHITE,True)
            self.panel((100,110,370,48));self.text(self.ip_input or '192.168.x.x',32,285,134,GOLD,True)
            self.panel((490,110,370,48));self.text(self.room_code or 'Codigo (opcional)',28,675,134,PURPLE,True)
            for i,k in enumerate('123456789.0<'):
                self.button((100+i%3*122,175+i//3*52,112,44),k,lambda k=k:self.edit_ip(k))
            for i,k in enumerate('1234567890<'):
                self.button((490+i%3*122,175+i//3*52,112,44),k,lambda k=k:self.edit_code(k),PURPLE)
            self.button((100,398,370,48),'CONECTAR',self.join,GREEN)
            self.button((490,398,180,48),'LIMPAR',lambda:(setattr(self,'ip_input',''),setattr(self,'room_code','')),GOLD)
            self.button((680,398,180,48),'VOLTAR',self.exp_menu,MUTED)
            self.text(self.message,20,480,490,PINK,True)
        elif self.state=='exp_join':
            self.text('SALA PRIVADA',46,480,50,CYAN,True);self.text('Digite o codigo de 6 numeros',26,480,98,WHITE,True)
            self.panel((300,125,360,50));self.text(self.room_code or '------',36,480,150,GOLD,True)
            for i,k in enumerate('1234567890<'):
                x=300+(i%3)*120;y=187+(i//3)*51
                self.button((x,y,110,44),k,lambda k=k:self.edit_code(k))
            self.button((680,187,220,50),'BUSCAR',self.search_private,GREEN);self.button((680,250,220,50),'LIMPAR',lambda:setattr(self,'room_code',''),GOLD);self.button((680,313,220,50),'VOLTAR',self.exp_menu,MUTED);self.text(self.message,22,480,470,PINK,True)
        elif self.state=='exp_browser':
            self.text('SALAS NA REDE LOCAL',46,480,50,CYAN,True)
            self.text('Conecte todos ao mesmo Wi-Fi. A lista atualiza sozinha.',22,480,100,WHITE,True)
            rooms=self.browser.rooms() if self.browser else []
            maxpage=max(0,(len(rooms)-1)//4);self.room_page=min(self.room_page,maxpage)
            if not rooms:self.text('Procurando salas... Verifique o Wi-Fi.',26,480,240,MUTED,True)
            for i,r in enumerate(rooms[self.room_page*4:self.room_page*4+4]):
                self.button((140,135+i*62,680,50),f"{r['name']} | {r['count']}/{r['capacity']} | ENTRAR",lambda r=r:self.join_room(r),GREEN)
            self.button((140,405,160,48),'ANTERIOR',lambda:setattr(self,'room_page',max(0,self.room_page-1)),MUTED)
            self.button((400,405,160,48),'VOLTAR',self.exp_menu,MUTED)
            self.button((660,405,160,48),'PROXIMA',lambda:setattr(self,'room_page',min(maxpage,self.room_page+1)),MUTED)
        elif self.state=='exp_lobby':
            self.text('SALA COOPERATIVA',46,480,70,CYAN,True)
            if self.net:
                if self.net.host:
                    self.text(f'CODIGO: {self.net.code}' if self.net.private else 'SALA PUBLICA | VISIVEL NA REDE',36,480,145,GOLD,True);self.text(f'Conectados: {self.net.count}/{self.net.capacity}',36,480,210,WHITE,True);self.text(f'IP alternativo: {self.host_ip}',20,480,245,MUTED,True)
                    if self.net.count==self.net.capacity:self.button((300,278,360,55),'INICIAR EXPEDICAO',self.start_lan,GREEN)
                    else:self.text('Aguardando os demais jogadores...',26,480,300,MUTED,True)
                else:self.text('Conectando...' if self.net.pid is None else f'Na sala: {self.net.count}/{self.net.capacity} | aguarde o anfitriao',26,480,200,WHITE,True)
            self.text(self.message,22,480,370,PINK,True);self.button((300,420,360,50),'CANCELAR',self.exp_menu,MUTED)
        else:self.draw_exp()
    def open_room(self,private):
        self.private=private;self.host()
    def code_menu(self):
        self.room_code='';self.message='';self.state='exp_join'
    def edit_code(self,k):
        self.room_code=self.room_code[:-1] if k=='<' else (self.room_code+k)[:6]
    def draw_exp(self):
        if not self.snap:return
        s=self.snap;c=self.cam;g=self.g;surf=self.canvas
        self.panel(ARENA,(9,18,32),(34,63,85),0)
        oldclip=surf.get_clip();surf.set_clip(pg.Rect(g.point(ARENA.topleft),g.point(ARENA.size)))
        # Draw only visible grid and world objects, never a giant map surface.
        for x in range(int((c.x+ARENA.left)//48)*48,int(c.x+ARENA.right)+48,48):g.line(surf,(19,36,53),(x-c.x,ARENA.top),(x-c.x,ARENA.bottom))
        for y in range(int((c.y+ARENA.top)//48)*48,int(c.y+ARENA.bottom)+48,48):g.line(surf,(19,36,53),(ARENA.left,y-c.y),(ARENA.right,y-c.y))
        for x in range(0,WIDTH+1,912):
            if ARENA.left<=x-c.x<=ARENA.right:g.line(surf,(39,68,95),(x-c.x,ARENA.top),(x-c.x,ARENA.bottom),2)
        for y in range(0,HEIGHT+1,434):
            if ARENA.top<=y-c.y<=ARENA.bottom:g.line(surf,(39,68,95),(ARENA.left,y-c.y),(ARENA.right,y-c.y),2)
        def screen(x,y):return V(x-c.x,y-c.y)
        def visible(p,r=35):return ARENA.left-r<=p.x<=ARENA.right+r and ARENA.top-r<=p.y<=ARENA.bottom+r
        goal=screen(*s['goal']);self.clear_light()
        if visible(goal,80):
            g.circle(surf,(22,68,65),ip(goal),75);g.circle(surf,GREEN,ip(goal),75,2);g.circle(surf,GREEN,ip(goal),20,3);self.text('BALIZA',22,goal.x,goal.y-36,GREEN,True)
        else:
            direction=unit(goal-V(ARENA.center));r=min(390/max(.01,abs(direction.x)),175/max(.01,abs(direction.y)));p=V(ARENA.center)+direction*r;side=direction.rotate(90);g.polygon(surf,GREEN,[ip(p+direction*14),ip(p-direction*10+side*8),ip(p-direction*10-side*8)])
        for x,y,life,r in s['hazards']:
            p=screen(x,y)
            if visible(p,r):g.circle(surf,(72,22,45) if life<5 else (53,45,26),ip(p),r);g.circle(surf,PINK if life<5 else GOLD,ip(p),r,2);self.text('PERIGO' if life<5 else 'ALERTA',22,p.x,p.y,WHITE,True)
        for x,y in s['drops']:
            p=screen(x,y)
            if visible(p):g.circle(surf,GREEN,ip(p),10,2);g.line(surf,GREEN,ip(p-V(5,0)),ip(p+V(5,0)),2);g.line(surf,GREEN,ip(p-V(0,5)),ip(p+V(0,5)),2)
        for kind,x,y,r,hp in s['enemies']:
            p=screen(x,y)
            if not visible(p,r):continue
            col={'hunter':PINK,'gunner':PURPLE,'dart':GREEN,'tank':GOLD,'boss':GOLD}[kind];n={'hunter':3,'gunner':6,'dart':4,'tank':4,'boss':8}[kind]
            pts=[ip(p+V(r,0).rotate(i*360/n+self.t*35)) for i in range(n)];g.polygon(surf,mix(BG,col,.25),pts);g.polygon(surf,col,pts,2);g.circle(surf,col,ip(p),max(3,r//4))
            if hp<1:g.rect(surf,col,(p.x-r,p.y-r-7,max(1,r*2*hp),3))
        for x,y,bad in s['shots']:
            p=screen(x,y)
            if visible(p):g.circle(surf,PINK if bad else CYAN,ip(p),4);g.circle(surf,WHITE,ip(p),2)
        for pid,x,y,hp,skin,aim,dash,pulse,revive in s['players']:
            p=screen(x,y)
            if not visible(p):continue
            if hp>0:self.ship(p,V(aim),SKINS[skin][1],SKINS[skin][3])
            else:g.circle(surf,PINK,ip(p),19,2);self.text(f'REVIVER {revive:.1f}/3',18,p.x,p.y-30,PINK,True)
            self.text('VOCE' if pid==self.pid else 'P'+str(int(pid)+1),18,p.x,p.y+23,WHITE,True)
            g.rect(surf,(35,48,60),(p.x-20,p.y+34,40,4));g.rect(surf,GREEN,(p.x-20,p.y+34,40*hp/100,4))
        self.apply_light();surf.set_clip(oldclip)
        self.text('EXPEDICAO',26,25,10,CYAN);self.text(f'BALIZAS {s["cleared"]}/10  |  {s["kills"]} ABATES',22,25,38,WHITE);self.text(f'PONTOS {s["score"]}',30,480,19,GOLD,True)
        self.text(f'VIDA {int(self.hp)}  |  {len(s["players"])} NAVES',18,650,10,WHITE);g.rect(surf,(38,49,67),(650,32,210,8));g.rect(surf,GREEN,(650,32,210*self.hp/100,8))
        self.text(f'ALVO {int(self.p.distance_to(V(s["goal"])))} m',18,650,48,GREEN)
        # Minimap and objective, independent of camera.
        mx,my,mw,mh=765,87,158,75;g.rect(surf,(10,23,39),(mx,my,mw,mh));g.rect(surf,MUTED,(mx,my,mw,mh),1)
        def mini(x,y):return (mx+x/WIDTH*mw,my+y/HEIGHT*mh)
        g.circle(surf,GREEN,mini(*s['goal']),4)
        for pid,x,y,*rest in s['players']:g.circle(surf,CYAN if pid==self.pid else GOLD,mini(x,y),3)
        if self.mobile and self.state=='play':self.draw_touch()
        if self.state=='pause':
            self.overlay();self.text('PAUSA LOCAL' if self.net else 'PAUSADO',62,480,140,WHITE,True)
            if self.net:self.text('A partida continua para os outros.',26,480,195,GOLD,True)
            self.button((330,250,300,55),'CONTINUAR',self.pause_game);self.button((330,322,300,55),'SAIR DA EXPEDICAO',self.menu,MUTED)
        elif self.state=='exp_end':
            self.overlay();self.text('EXPEDICAO CONCLUIDA' if s['status']=='win' else 'FIM DA EXPEDICAO',46,480,155,GREEN if s['status']=='win' else PINK,True);self.text(self.message or f'{s["score"]} pontos  |  +{self.earned} creditos',26,480,220,WHITE,True);self.button((330,300,300,55),'MENU PRINCIPAL',self.menu)
    def run(self):
        try:super().run()
        finally:self.close_lan()

if __name__=='__main__':Game().run()
