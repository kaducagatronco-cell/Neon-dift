"""Optional release check. Does not execute or install downloaded code."""
import json, re, threading, urllib.request
from pathlib import Path
VERSION=(2,5,0)
class Updates:
    def __init__(self):self.status='Atualizacoes: repositorio nao configurado';self.url='';self.running=False
    def check(self):
        if self.running:return
        try:repo=Path(__file__).with_name('release_repo.txt').read_text().strip()
        except OSError:return
        if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',repo):return
        self.running=True;self.status='Consultando atualizacoes...'
        def task():
            try:
                req=urllib.request.Request('https://api.github.com/repos/'+repo+'/releases/latest',headers={'User-Agent':'NeonRift2','Accept':'application/vnd.github+json'})
                with urllib.request.urlopen(req,timeout=5) as r: data=json.loads(r.read(1000000))
                match=re.fullmatch(r'v?(\d+)\.(\d+)\.(\d+)',data['tag_name'])
                if not match:raise ValueError('tag')
                if tuple(map(int,match.groups()))>VERSION:
                    self.url='https://github.com/'+repo+'/releases/latest';self.status='Nova versao: '+data['tag_name']+' (ver Releases)'
                else:self.status='Jogo atualizado'
            except Exception:self.status='Atualizacoes: indisponivel (jogo offline OK)'
            finally:self.running=False
        threading.Thread(target=task,daemon=True).start()
