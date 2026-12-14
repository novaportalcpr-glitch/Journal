import os, secrets, base64
from flask import Flask, request, render_template, redirect, session, abort
from pymongo import MongoClient
from bson import ObjectId
from werkzeug.security import check_password_hash
app=Flask(__name__)
app.secret_key=os.environ['SECRET_KEY']
app.config.update(MAX_CONTENT_LENGTH=10*1024*1024,SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE='Lax',SESSION_COOKIE_SECURE=True)
db=MongoClient(os.environ['MONGO_URI'])['luis_journal']['entries']
def token():
    if 'csrf' not in session: session['csrf']=secrets.token_hex(24)
    return session['csrf']
app.jinja_env.globals['token']=token
@app.before_request
def guard():
    if request.method=='POST' and (not session.get('csrf') or not secrets.compare_digest(session['csrf'],request.form.get('csrf',''))): abort(403)
@app.route('/login',methods=['GET','POST'])
def login():
    if request.method=='POST' and check_password_hash(os.environ['PASSWORD_HASH'],request.form.get('password','')):
        session.clear();session['auth']=True;return redirect('/')
    return render_template('index.html',login=True,error=request.method=='POST')
@app.route('/logout',methods=['POST'])
def logout():
    session.clear();return redirect('/login')
@app.route('/')
def index():
    if not session.get('auth'):return redirect('/login')
    entries=list(db.find().sort('date',-1));return render_template('index.html',entries=entries,login=False)
@app.route('/save',methods=['POST'])
def save():
    if not session.get('auth'):abort(403)
    fields=['symbol','date','status','strategy','reason','lesson']
    data={k:request.form.get(k,'')[:4000] for k in fields}
    if data['status'] not in ['TP Hit','SL Hit','Breakeven','Running']:abort(400)
    for k in ['before','after']:
        f=request.files.get(k)
        if f and f.filename:
            from PIL import Image
            import io
            try:
                im=Image.open(f);im.thumbnail((1600,1600));out=io.BytesIO();im.convert('RGB').save(out,'JPEG',quality=82);data[k]=base64.b64encode(out.getvalue()).decode()
            except Exception:abort(400)
    ident=request.form.get('id')
    if ident:db.update_one({'_id':ObjectId(ident)},{'$set':data})
    else:db.insert_one(data)
    return redirect('/')
@app.route('/delete/<ident>',methods=['POST'])
def delete(ident):
    if not session.get('auth'):abort(403)
    db.delete_one({'_id':ObjectId(ident)});return redirect('/')
