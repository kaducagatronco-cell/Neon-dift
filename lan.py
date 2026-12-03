"""LAN transport: host simulates; clients send controls and receive state."""
import socket, json, time, secrets, math
from expedition import PORT

VERSION=24

def local_ip():
    s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
    try:
        s.connect(('192.0.2.1',9)); return s.getsockname()[0]
    except OSError:
        try: return socket.gethostbyname(socket.gethostname())
        except OSError: return '127.0.0.1'
    finally: s.close()

def encode(msg): return json.dumps(msg,separators=(',',':'),allow_nan=False).encode()
def clean(c):
    def number(k):
        try:
            v=float(c.get(k,0)); return max(-1.,min(1.,v)) if math.isfinite(v) else 0.
        except (ValueError,TypeError,OverflowError): return 0.
    def count(k):
        try: return max(0,min(2**31,int(c.get(k,0))))
        except (ValueError,TypeError,OverflowError): return 0
    return {**{k:number(k) for k in ('mx','my','ax','ay')}, **{k:count(k) for k in ('dash','pulse')}, 'fire':bool(c.get('fire')), 'auto':bool(c.get('auto',True))}

class LAN:
    def __init__(self,host,capacity=4,ip=None,skin=0,port=PORT,private=False,code="",name="Neon Rift"):
        self.private=private; self.code=code or (f"{secrets.randbelow(1000000):06d}" if host and private else ""); self.name=name[:36]; self.host=host; self.capacity=capacity; self.skin=skin; self.socket=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
        try:
            self.socket.bind(('0.0.0.0',port if host else 0)); self.socket.setblocking(False)
            if not host: self.socket.connect((ip,port))
        except OSError: self.socket.close(); raise
        self.address=ip; self.token=secrets.token_hex(12); self.peers={}; self.pid='0' if host else None; self.started=False; self.closed=False; self.error=''; self.snapshot=None; self.count=1 if host else 0; self.last_rx=time.monotonic(); self.last_tx=0.; self.seq=0; self.last_seq=-1; self.next_id=1
    def send(self,msg,addr=None):
        if self.closed:return
        try:
            data=encode({'v':VERSION,**msg})
            if len(data)>60000: return
            if self.host: self.socket.sendto(data,addr)
            else: self.socket.send(data)
        except (OSError,ValueError): pass
    def pump(self,world=None,cmd=None):
        if self.closed:return
        now=time.monotonic()
        for _ in range(128):
            try: data,addr=self.socket.recvfrom(65535)
            except BlockingIOError:break
            except OSError:break
            try: m=json.loads(data)
            except (ValueError,UnicodeError,RecursionError):continue
            if not isinstance(m,dict) or m.get('v')!=VERSION:continue
            if self.host:
                token=m.get('token'); kind=m.get('kind')
                if kind=='discover':
                    if not self.started and self.count<self.capacity and (not self.private or m.get('code')==self.code):
                        self.send({'kind':'room','name':self.name,'private':self.private,'count':self.count,'capacity':self.capacity},addr)
                    continue
                if not isinstance(token,str) or len(token)!=24:continue
                peer=self.peers.get(token)
                if kind=='leave' and peer and peer['addr']==addr:
                    if world:world.remove(peer['id'])
                    del self.peers[token];continue
                if kind=='join':
                    if not peer:
                        if self.private and m.get('code')!=self.code:
                            self.send({'kind':'error','message':'Codigo privado incorreto.'},addr);continue
                        if self.started or len(self.peers)>=self.capacity-1:
                            self.send({'kind':'error','message':'Sala cheia ou partida iniciada.'},addr);continue
                        try: skin=max(0,min(11,int(m.get('skin',0))))
                        except (TypeError,ValueError,OverflowError):skin=0
                        peer={'id':str(self.next_id),'addr':addr,'skin':skin,'last':now,'seq':-1};self.next_id+=1;self.peers[token]=peer
                    if peer['addr']!=addr:continue
                    peer['last']=now
                    self.send({'kind':'welcome','id':peer['id'],'count':1+len(self.peers),'capacity':self.capacity},addr)
                elif peer and peer['addr']==addr and kind=='input':
                    peer['last']=now
                    seq=m.get('seq'); c=m.get('cmd')
                    if isinstance(seq,int) and seq>peer['seq'] and isinstance(c,dict):
                        peer['seq']=seq
                        if world:world.command(peer['id'],clean(c))
            else:
                kind=m.get('kind')
                if kind=='welcome':self.pid=m.get('id');self.count=m.get('count',0);self.capacity=m.get('capacity',4);self.last_rx=now
                elif kind=='error':self.error=str(m.get('message','Erro'))[:100]
                elif kind=='lobby':self.count=m.get('count',0);self.last_rx=now
                elif kind=='state' and isinstance(m.get('seq'),int) and m['seq']>self.last_seq and isinstance(m.get('world'),dict):
                    self.last_seq=m['seq'];self.snapshot=m['world'];self.started=True;self.last_rx=now
                elif kind=='close':self.error='O anfitriao encerrou a sala.'
        if self.host:
            for token,peer in list(self.peers.items()):
                age=now-peer['last']
                if age>8:
                    if world:world.remove(peer['id'])
                    del self.peers[token]
                elif age>1 and world:world.command(peer['id'],{})
            self.count=1+len(self.peers)
            if now-self.last_tx>=.05:
                self.last_tx=now;self.seq+=1
                msg={'kind':'state','seq':self.seq,'world':world.snapshot()} if self.started and world else {'kind':'lobby','count':self.count}
                for p in self.peers.values():self.send(msg,p['addr'])
        else:
            if now-self.last_tx>=.05:
                self.last_tx=now;self.seq+=1
                self.send({'kind':'join','token':self.token,'skin':self.skin,'code':self.code} if self.pid is None else {'kind':'input','token':self.token,'seq':self.seq,'cmd':clean(cmd or {})})
            if now-self.last_rx>10 and not self.error:self.error='Sem resposta do anfitriao. Confira a rede Wi-Fi.'
    def start(self,world,skin):
        if not self.host or self.started or self.count!=self.capacity:return False
        world.add('0',skin)
        for p in self.peers.values():world.add(p['id'],p['skin'])
        self.started=True;return True
    def close(self):
        if self.closed:return
        if self.host:
            for p in self.peers.values():self.send({'kind':'close'},p['addr'])
        else:self.send({'kind':'leave','token':self.token})
        self.closed=True;self.socket.close()

class Browser:
    """UDP broadcast discovery. Private rooms only respond to matching code."""
    def __init__(self,code='',port=PORT,targets=None):
        self.code=code;self.port=port;self.targets=targets or ['255.255.255.255'];self.found={};self.last=0
        self.socket=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
        self.socket.setsockopt(socket.SOL_SOCKET,socket.SO_BROADCAST,1)
        self.socket.bind(('0.0.0.0',0));self.socket.setblocking(False)
    def pump(self):
        now=time.monotonic()
        if now-self.last>=.7:
            self.last=now
            for ip in self.targets:
                try:self.socket.sendto(encode({'v':VERSION,'kind':'discover','code':self.code}),(ip,self.port))
                except OSError:pass
        for _ in range(64):
            try:data,addr=self.socket.recvfrom(4096)
            except (BlockingIOError,OSError):break
            try:
                m=json.loads(data)
                if m.get('v')!=VERSION or m.get('kind')!='room' or bool(m.get('private'))!=bool(self.code):continue
                count,capacity=int(m['count']),int(m['capacity'])
                if not 1<=count<capacity<=4:continue
                self.found[addr]={'name':str(m['name'])[:36],'count':count,'capacity':capacity,'ip':addr[0],'port':addr[1],'last':now}
            except (ValueError,TypeError,KeyError,AttributeError,RecursionError):continue
        self.found={a:r for a,r in self.found.items() if now-r['last']<3}
    def rooms(self):return sorted(self.found.values(),key=lambda r:(r['name'],r['ip']))
    def close(self):self.socket.close()
