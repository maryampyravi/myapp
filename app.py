import os
from flask import Flask, render_template, request, redirect, session, url_for, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, timedelta
from werkzeug.utils import secure_filename
from datetime import datetime,timedelta,timezone

# تنظیمات آپلود
UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {  'png', 'jpg', 'jpeg', 'gif',
    'txt', 'pdf',
    'mp4', 'webm', 'mov', 'avi', 'mkv'}

app = Flask(__name__)

# تنظیم مسیر ذخیره‌سازی
#UPLOAD_FOLDER = 'f:/copy/uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
# **افزایش محدودیت اندازه فایل (مثلاً 100 مگابایت = 100 * 1024 * 1024 بایت)**
app.config['MAX_CONTENT_LENGTH'] = 100 * 1024 * 1024 
app.secret_key = 'secret-key-change-this'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///app.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# اطمینان از وجود پوشه آپلود
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

db = SQLAlchemy(app)

# دیکشنری برای پیگیری "فعالیت" کاربران (شبه بلادرنگ بدون JS)
# کلید: نام کاربری، مقدار: زمان آخرین درخواست (datetime)
active_users = {}

# --- مدل‌های پایگاه داده ---
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(80), nullable=False)

class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), nullable=False)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.now(timezone.utc))

class File(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    uploader = db.Column(db.String(80), nullable=False)
    filename = db.Column(db.String(255), nullable=False)
    original_filename = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.now(timezone.utc))

# ایجاد جداول و کاربر اولیه
with app.app_context():
    db.create_all()
    if not User.query.filter_by(username='admin').first():
        admin = User(username='admin', password='1234')
        db.session.add(admin)
        db.session.commit()

# --- توابع کمکی ---
def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# --- مسیرها ---
@app.route('/', methods=['GET', 'POST'])
def login():
    # هنگام ورود، زمان فعالیت کاربر را ثبت می کنیم
    if request.method == 'POST':
        user = User.query.filter_by(username=request.form['username'], password=request.form['password']).first()
        if user:
            session['username'] = user.username
            active_users[user.username] =datetime.now(timezone.utc) 
            return redirect(url_for('chat'))
        else:
            return render_template('login.html', error='نام کاربری یا رمز عبور اشتباه است.')
    return render_template('login.html')

@app.route('/chat', methods=['GET', 'POST'])
def chat():
    if 'username' not in session:
        return redirect(url_for('login'))
    
    current_user = session['username']
    
    # به‌روزرسانی زمان فعالیت کاربر فعلی
    active_users[current_user] =datetime.now(timezone.utc) 

    # --- مدیریت ارسال پیام یا فایل ---
    if request.method == 'POST':


# بررسی اینکه آیا فایل ویدیو ارسال شده است
        if 'video_file' in request.files:
            video_file = request.files['video_file']
            
            if video_file.filename != '':
                # اجرای منطق ذخیره ویدیو
                filename = secure_filename(video_file.filename)
                video_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                video_file.save(video_path)
                
                # **(مرحله ۳: اطلاع‌رسانی به سیستم چت)**
                # در اینجا باید یک پیام چت ایجاد کنید که "کاربر X فایل ویدیو آپلود کرد" 
                # و آدرس آن فایل را در تاریخچه چت ثبت کنید.
                
                return redirect(url_for('chat'))


        if 'file' in request.files and request.files['file'].filename != '':
            # 1. ارسال فایل
            file = request.files['file']
            if file and allowed_file(file.filename):
                # نام فایل را یونیک می کنیم تا تداخل پیش نیاید
                original_filename = file.filename
                extension = original_filename.rsplit('.', 1)[1].lower()
                unique_filename = f"{datetime.now().strftime('%Y%m%d%H%M%S')}_{current_user}.{extension}"
                filepath = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
                file.save(filepath)

                # ثبت در پایگاه داده
                new_file = File(
                    uploader=current_user,
                    filename=unique_filename,
                    original_filename=original_filename
                )
                db.session.add(new_file)
                db.session.commit()
                # ثبت پیام در چت
                msg_content = f"فایل جدید: {original_filename} آپلود شد."
                msg = Message(username=current_user, content=msg_content)
                db.session.add(msg)
                db.session.commit()
        
        elif 'message' in request.form:
            # 2. ارسال پیام متنی
            content = request.form['message'].strip()
            if content:
                msg = Message(username=current_user, content=content)
                db.session.add(msg)
                db.session.commit()
        
        # بعد از هر ارسال، ریدایرکت می‌کنیم تا صفحه رفرش شود
        return redirect(url_for('chat'))
    
    # --- نمایش اطلاعات ---
    
    # پیام‌ها
    messages = Message.query.order_by(Message.created_at.desc()).all()
    
    # لیست فایل‌ها
    files = File.query.order_by(File.created_at.desc()).all()

    # کاربران فعال (آن‌هایی که در 5 دقیقه اخیر فعال بوده‌اند)
    now_utc_aware = datetime.now(timezone.utc)
    active_limit = now_utc_aware - timedelta(minutes=5)
    
    # فیلتر کردن کاربرانی که در 5 دقیقه اخیر فعال بوده‌اند
    current_active_users = [
        user for user, last_seen in active_users.items() 
        if last_seen > active_limit
        
    ]
    
    # اگر کاربری پیام یا فایلی ارسال کند، زمان فعالیتش به‌روز می‌شود
    
    return render_template(
        'chat.html', 
        messages=messages, 
        username=current_user, 
        active_users=current_active_users,
        files=files
    )

@app.route('/download/<filename>')
def download_file(filename):
    if 'username' not in session:
        return redirect(url_for('login'))
    # مطمئن می شویم که فایل در پوشه مجاز است
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

@app.route('/logout')
def logout():
    # هنگام خروج، کاربر را از لیست فعالان حذف می‌کنیم
    if session['username'] in active_users:
        del active_users[session['username']]
    session.pop('username', None)    
    return redirect(url_for('login'))



@app.route('/uploads/<filename>')
def serve_video(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

port=int(os.environ.get("PORT",5000))

if __name__ == '__main__':
    app.run(host="0.0.0.0",port=port)

    