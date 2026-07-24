import os, re, sqlite3, time
from collections import defaultdict, deque
from decimal import Decimal, InvalidOperation
from functools import wraps
from pathlib import Path
from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import check_password_hash, generate_password_hash

BASE = Path(__file__).parent
app = Flask(__name__)
app.config.update(SECRET_KEY=os.getenv("SECRET_KEY", "dev-only-change-before-deployment"), SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE")=="1")
csrf = CSRFProtect(app); buckets = defaultdict(deque)
DBPATH = os.getenv("DATABASE_PATH", str(BASE / "instance" / "market.db"))

def db():
    if "db" not in g:
        Path(DBPATH).parent.mkdir(parents=True, exist_ok=True); g.db = sqlite3.connect(DBPATH); g.db.row_factory = sqlite3.Row; g.db.execute("PRAGMA foreign_keys=ON")
    return g.db
@app.teardown_appcontext
def close(_=None):
    if x:=g.pop("db",None): x.close()
def init_db():
    db().executescript('''CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,username TEXT UNIQUE COLLATE NOCASE NOT NULL,password_hash TEXT NOT NULL,bio TEXT NOT NULL DEFAULT '',balance INTEGER NOT NULL DEFAULT 100000,role TEXT NOT NULL DEFAULT 'user' CHECK(role IN('user','admin')),status TEXT NOT NULL DEFAULT 'active' CHECK(status IN('active','suspended')));
CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY,title TEXT NOT NULL,description TEXT NOT NULL,price INTEGER NOT NULL CHECK(price>0),seller_id INTEGER NOT NULL REFERENCES users(id),status TEXT NOT NULL DEFAULT 'active' CHECK(status IN('active','hidden','sold')));
CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY,sender_id INTEGER NOT NULL REFERENCES users(id),receiver_id INTEGER NOT NULL REFERENCES users(id),body TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS reports(id INTEGER PRIMARY KEY,reporter_id INTEGER NOT NULL REFERENCES users(id),target_type TEXT NOT NULL CHECK(target_type IN('user','product')),target_id INTEGER NOT NULL,reason TEXT NOT NULL,UNIQUE(reporter_id,target_type,target_id));
CREATE TABLE IF NOT EXISTS transfers(id INTEGER PRIMARY KEY,sender_id INTEGER NOT NULL REFERENCES users(id),receiver_id INTEGER NOT NULL REFERENCES users(id),amount INTEGER NOT NULL CHECK(amount>0),memo TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);''')
    if not db().execute("SELECT 1 FROM users WHERE username='admin'").fetchone(): db().execute("INSERT INTO users(username,password_hash,role)VALUES(?,?,?)",('admin',generate_password_hash('ChangeMe!12345',method='scrypt'),'admin'))
    db().commit()
def user():
    if "u" not in g and session.get("uid"):
        g.u=db().execute("SELECT * FROM users WHERE id=?",(session['uid'],)).fetchone()
        if not g.u or g.u['status']!='active': session.clear(); g.u=None
    return g.get("u")
@app.context_processor
def ctx(): return {'current_user':user()}
def required(fn):
    @wraps(fn)
    def w(*a,**k):
        if not user(): flash('로그인이 필요합니다.','error'); return redirect(url_for('login'))
        return fn(*a,**k)
    return w
def admin(fn):
    @wraps(fn)
    def w(*a,**k):
        if not user() or user()['role']!='admin': abort(403)
        return fn(*a,**k)
    return w
def limit(n, secs=60):
    def deco(fn):
        @wraps(fn)
        def w(*a,**k):
            q=buckets[f'{request.endpoint}:{session.get("uid",request.remote_addr)}']; now=time.monotonic()
            while q and q[0]<now-secs:q.popleft()
            if len(q)>=n:abort(429)
            q.append(now); return fn(*a,**k)
        return w
    return deco
def clean(v,label,lo=1,hi=500):
    v=(v or '').strip()
    if not lo<=len(v)<=hi: raise ValueError(f'{label}은(는) {lo}~{hi}자로 입력하세요.')
    return v
def amount(v):
    try: x=int(Decimal(v))
    except (InvalidOperation,ValueError): raise ValueError('금액은 정수로 입력하세요.')
    if not 1<=x<=100000000:raise ValueError('금액 범위를 확인하세요.')
    return x

@app.route('/')
def index():
    q=(request.args.get('q') or '').strip(); rows=db().execute("SELECT p.*,u.username FROM products p JOIN users u ON u.id=p.seller_id WHERE p.status='active' AND u.status='active' AND(p.title LIKE ? OR p.description LIKE ?) ORDER BY p.id DESC",(f'%{q}%',f'%{q}%')).fetchall(); return render_template('index.html',products=rows,q=q)
@app.route('/register',methods=['GET','POST'])
@limit(5,300)
def register():
    if request.method=='POST':
        try:
            name=clean(request.form.get('username'),'아이디',3,30); pw=request.form.get('password','')
            if not re.fullmatch(r'[A-Za-z0-9_]+',name):raise ValueError('아이디는 영문, 숫자, 밑줄만 가능합니다.')
            if len(pw)<12 or not re.search('[A-Za-z]',pw) or not re.search(r'\d',pw):raise ValueError('비밀번호는 영문과 숫자를 포함해 12자 이상이어야 합니다.')
            db().execute('INSERT INTO users(username,password_hash)VALUES(?,?)',(name,generate_password_hash(pw,method='scrypt')));db().commit();flash('가입되었습니다.','success');return redirect(url_for('login'))
        except sqlite3.IntegrityError:flash('이미 사용 중인 아이디입니다.','error')
        except ValueError as e:flash(str(e),'error')
    return render_template('register.html')
@app.route('/login',methods=['GET','POST'])
@limit(8,300)
def login():
    if request.method=='POST':
        u=db().execute('SELECT * FROM users WHERE username=?',((request.form.get('username')or'').strip(),)).fetchone()
        if u and u['status']=='active' and check_password_hash(u['password_hash'],request.form.get('password','')):session.clear();session['uid']=u['id'];return redirect(url_for('index'))
        flash('아이디 또는 비밀번호가 올바르지 않습니다.','error')
    return render_template('login.html')
@app.post('/logout')
@required
def logout(): session.clear();return redirect(url_for('index'))
@app.route('/products/new',methods=['GET','POST'])
@required
def product_new():
    if request.method=='POST':
        try: db().execute('INSERT INTO products(title,description,price,seller_id)VALUES(?,?,?,?)',(clean(request.form.get('title'),'상품명',2,80),clean(request.form.get('description'),'설명',2,2000),amount(request.form.get('price')),user()['id']));db().commit();return redirect(url_for('index'))
        except ValueError as e:flash(str(e),'error')
    return render_template('product_form.html')
@app.route('/products/<int:pid>')
def product(pid):
    p=db().execute('SELECT p.*,u.username FROM products p JOIN users u ON u.id=p.seller_id WHERE p.id=?',(pid,)).fetchone()
    if not p or (p['status']=='hidden' and (not user() or user()['role']!='admin')):abort(404)
    return render_template('product_detail.html',product=p)
@app.post('/products/<int:pid>/sold')
@required
def sold(pid):
    ok=db().execute("UPDATE products SET status='sold' WHERE id=? AND seller_id=? AND status='active'",(pid,user()['id'])).rowcount;db().commit();flash('거래 완료 처리했습니다.' if ok else '변경할 수 없습니다.','success' if ok else 'error');return redirect(url_for('product',pid=pid))
@app.route('/messages/<int:other>',methods=['GET','POST'])
@required
@limit(20)
def messages(other):
    o=db().execute("SELECT id,username,status FROM users WHERE id=?",(other,)).fetchone()
    if not o or o['status']!='active' or other==user()['id']:abort(404)
    if request.method=='POST':
        try:db().execute('INSERT INTO messages(sender_id,receiver_id,body)VALUES(?,?,?)',(user()['id'],other,clean(request.form.get('body'),'메시지',1,1000)));db().commit();return redirect(url_for('messages',other=other))
        except ValueError as e:flash(str(e),'error')
    rows=db().execute('SELECT * FROM messages WHERE(sender_id=? AND receiver_id=?)OR(sender_id=? AND receiver_id=?)ORDER BY id',(user()['id'],other,other,user()['id'])).fetchall();return render_template('messages.html',other=o,messages=rows)
@app.post('/report/<kind>/<int:target>')
@required
@limit(5,3600)
def report(kind,target):
    if kind not in ('user','product'):abort(404)
    try:
        d=db();d.execute('INSERT INTO reports(reporter_id,target_type,target_id,reason)VALUES(?,?,?,?)',(user()['id'],kind,target,clean(request.form.get('reason'),'신고 사유',5,500)))
        if d.execute('SELECT COUNT(*) FROM reports WHERE target_type=? AND target_id=?',(kind,target)).fetchone()[0]>=3:
            d.execute("UPDATE products SET status='hidden' WHERE id=?",(target,)) if kind=='product' else d.execute("UPDATE users SET status='suspended' WHERE id=? AND role!='admin'",(target,))
        d.commit();flash('신고가 접수되었습니다.','success')
    except sqlite3.IntegrityError:flash('이미 신고한 대상입니다.','error')
    except ValueError as e:flash(str(e),'error')
    return redirect(request.referrer or url_for('index'))
@app.route('/transfer',methods=['GET','POST'])
@required
@limit(5,3600)
def transfer():
    if request.method=='POST':
        try:
            recipient=clean(request.form.get('receiver'),'받는 사람',3,30); x=amount(request.form.get('amount')); memo=clean(request.form.get('memo'),'메모',1,100);d=db(); r=d.execute('SELECT id,status FROM users WHERE username=?',(recipient,)).fetchone()
            if not r or r['status']!='active' or r['id']==user()['id']:raise ValueError('송금할 수 없는 사용자입니다.')
            d.execute('BEGIN IMMEDIATE')
            if not d.execute('UPDATE users SET balance=balance-? WHERE id=? AND balance>=?',(x,user()['id'],x)).rowcount:d.rollback();raise ValueError('잔액이 부족합니다.')
            d.execute('UPDATE users SET balance=balance+? WHERE id=?',(x,r['id']));d.execute('INSERT INTO transfers(sender_id,receiver_id,amount,memo)VALUES(?,?,?,?)',(user()['id'],r['id'],x,memo));d.commit();flash('송금이 완료되었습니다.','success');return redirect(url_for('transfer'))
        except ValueError as e:flash(str(e),'error')
    rows=db().execute('SELECT t.*,s.username sender,r.username receiver FROM transfers t JOIN users s ON s.id=t.sender_id JOIN users r ON r.id=t.receiver_id WHERE t.sender_id=? OR t.receiver_id=? ORDER BY t.id DESC',(user()['id'],user()['id'])).fetchall();return render_template('transfer.html',transfers=rows)
@app.route('/profile',methods=['GET','POST'])
@required
def profile():
    if request.method=='POST':
        try:
            bio=clean(request.form.get('bio'),'소개글',0,500);pw=request.form.get('new_password','');d=db();d.execute('UPDATE users SET bio=? WHERE id=?',(bio,user()['id']))
            if pw:
                if len(pw)<12 or not re.search('[A-Za-z]',pw) or not re.search(r'\d',pw):raise ValueError('새 비밀번호는 영문과 숫자를 포함해 12자 이상이어야 합니다.')
                d.execute('UPDATE users SET password_hash=? WHERE id=?',(generate_password_hash(pw,method='scrypt'),user()['id']))
            d.commit();flash('프로필을 저장했습니다.','success')
        except ValueError as e:flash(str(e),'error')
    return render_template('profile.html',products=db().execute('SELECT * FROM products WHERE seller_id=?',(user()['id'],)).fetchall())
@app.route('/admin')
@admin
def admin_page():return render_template('admin.html',users=db().execute('SELECT id,username,role,status,balance FROM users').fetchall(),products=db().execute('SELECT p.*,u.username FROM products p JOIN users u ON u.id=p.seller_id').fetchall(),reports=db().execute('SELECT * FROM reports').fetchall())
@app.post('/admin/user/<int:uid>/toggle')
@admin
def user_toggle(uid):
    if uid==user()['id']:abort(400)
    db().execute("UPDATE users SET status=CASE status WHEN 'active' THEN 'suspended' ELSE 'active' END WHERE id=? AND role!='admin'",(uid,));db().commit();return redirect(url_for('admin_page'))
@app.post('/admin/product/<int:pid>/toggle')
@admin
def product_toggle(pid):db().execute("UPDATE products SET status=CASE status WHEN 'hidden' THEN 'active' ELSE 'hidden' END WHERE id=?",(pid,));db().commit();return redirect(url_for('admin_page'))
@app.errorhandler(403)
@app.errorhandler(404)
@app.errorhandler(429)
def err(e):return render_template('error.html',code=e.code),e.code
if __name__=='__main__':
    with app.app_context():init_db()
    app.run(debug=os.getenv('FLASK_DEBUG')=='1')
