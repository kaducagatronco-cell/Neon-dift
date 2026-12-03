import unittest,time,socket
from expedition import World,WIDTH,HEIGHT
from lan import LAN,clean,encode

class TestExpedition(unittest.TestCase):
    def test_map_and_movement(self):
        self.assertEqual(WIDTH*HEIGHT,25*912*434)
        w=World(seed=3);w.add('0');p=w.players['0'];x=p['x'];w.command('0',{'mx':1,'auto':False})
        for _ in range(20):w.step(.025)
        self.assertGreater(p['x'],x+100)
    def test_objective_and_revival(self):
        w=World(seed=1);w.add('0');w.add('1');p=w.players['0'];q=w.players['1'];q['hp']=0;q['x']=p['x'];q['y']=p['y'];w.goal=[p['x'],p['y']];w.spawn_timer=100
        for _ in range(125):w.step(.025)
        self.assertEqual(w.cleared,1);self.assertGreater(q['hp'],0);self.assertEqual(w.wave,2)
        for _ in range(9):w.goal=[p['x'],p['y']];w.step(.025)
        self.assertEqual(w.status,'win')
    def test_hazards_and_shots(self):
        w=World(seed=4);w.add('0');w.hazard_timer=0;w.step(.025);self.assertEqual(len(w.hazards),1)
        w.command('0',{'fire':True,'ax':1});w.step(.025);self.assertTrue(w.shots)
        self.assertLess(len(encode(w.snapshot())),60000)
    def test_lan_four_players(self):
        host=LAN(True,4,port=0);port=host.socket.getsockname()[1];clients=[LAN(False,ip='127.0.0.1',skin=i,port=port) for i in (1,2,3)];w=World(seed=7)
        try:
            for _ in range(60):
                for c in clients:c.pump()
                host.pump();time.sleep(.01)
                if host.count==4 and all(c.pid for c in clients):break
            self.assertEqual(host.count,4);self.assertTrue(host.start(w,0));self.assertEqual(len(w.players),4)
            x=w.players[clients[0].pid]['x']
            for _ in range(60):
                for c in clients:c.pump(cmd={'mx':1,'auto':False})
                host.pump(w);w.step(.025);time.sleep(.01)
            self.assertTrue(all(c.started and len(c.snapshot['players'])==4 for c in clients));self.assertGreater(w.players[clients[0].pid]['x'],x+50)
            clients[0].close()
            for _ in range(10):host.pump(w);time.sleep(.01)
            self.assertEqual(len(w.players),3)
        finally:
            for c in clients:c.close()
            host.close()
    def test_invalid_input(self):
        self.assertEqual(clean({'mx':float('nan'),'dash':'bad','my':4})['mx'],0);self.assertEqual(clean({'my':4})['my'],1)
if __name__=='__main__':unittest.main()
