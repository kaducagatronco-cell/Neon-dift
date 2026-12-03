import unittest,time
from lan import LAN,Browser

class Rooms(unittest.TestCase):
    def check(self,private):
        host=LAN(True,2,port=0,private=private,code='482913' if private else '')
        port=host.socket.getsockname()[1]
        browsers=[Browser(code=k,port=port,targets=['127.0.0.1']) for k in ('','482913','000000')]
        clients=[]
        try:
            for _ in range(25):
                for b in browsers:b.pump()
                host.pump();time.sleep(.01)
            self.assertEqual([len(b.rooms()) for b in browsers],[0,1,0] if private else [1,0,0])
            if private:
                bad=LAN(False,ip='127.0.0.1',port=port,code='000000');clients.append(bad)
                for _ in range(20):bad.pump();host.pump();time.sleep(.01)
                self.assertEqual(host.count,1);self.assertTrue(bad.error)
            good=LAN(False,ip='127.0.0.1',port=port,code=host.code);clients.append(good)
            for _ in range(25):good.pump();host.pump();time.sleep(.01)
            self.assertEqual(host.count,2);self.assertIsNotNone(good.pid)
        finally:
            for c in clients:c.close()
            for b in browsers:b.close()
            host.close()
    def test_public(self):self.check(False)
    def test_private(self):self.check(True)
if __name__=='__main__':unittest.main()
