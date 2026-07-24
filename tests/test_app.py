import os, tempfile, unittest
os.environ['SECRET_KEY']='test-secret'
from app import app, init_db, buckets

class SecureMarketTest(unittest.TestCase):
    def setUp(self):
        buckets.clear()
        self.tmp=tempfile.NamedTemporaryFile(delete=False); self.tmp.close()
        import app as module; module.DBPATH=self.tmp.name
        app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
        with app.app_context(): init_db()
        self.c=app.test_client()
    def tearDown(self): os.unlink(self.tmp.name)
    def register(self,name='alice',password='StrongPass123'):
        return self.c.post('/register',data={'username':name,'password':password})
    def login(self,name='alice',password='StrongPass123'):
        return self.c.post('/login',data={'username':name,'password':password})
    def test_registration_password_policy(self):
        self.assertIn('12자 이상'.encode(),self.c.post('/register',data={'username':'alice','password':'short'}).data)
        self.assertEqual(self.register().status_code,302)
    def test_xss_is_escaped_in_product(self):
        self.register();self.login();self.c.post('/products/new',data={'title':'<script>alert(1)</script>','description':'safe desc','price':'100'})
        data=self.c.get('/').data;self.assertNotIn(b'<script>alert(1)</script>',data);self.assertIn(b'&lt;script&gt;',data)
    def test_product_owner_required(self):
        self.register('alice');self.login('alice');self.c.post('/products/new',data={'title':'camera','description':'good camera','price':'100'})
        self.c.post('/logout');self.register('bob');self.login('bob');self.assertIn('변경할 수 없습니다.'.encode(),self.c.post('/products/1/sold',follow_redirects=True).data)
    def test_transfer_prevents_overdraft(self):
        self.register('alice');self.register('bob');self.login('alice');data=self.c.post('/transfer',data={'receiver':'bob','amount':'999999','memo':'test'}).data;self.assertIn('잔액이 부족'.encode(),data)

if __name__=='__main__': unittest.main()
