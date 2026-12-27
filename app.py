import os
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session
from werkzeug.utils import secure_filename
from supabase import create_client, Client

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'school_secret_key_9988')

# Login Credentials
ADMIN_USERNAME = os.environ.get('ADMIN_USERNAME', 'admin')
ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD', 'school123')

# Supabase Connection
SUPABASE_URL = os.environ.get('SUPABASE_URL')
SUPABASE_KEY = os.environ.get('SUPABASE_KEY')
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)
BUCKET_NAME = 'school-docs'

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('logged_in'):
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

@app.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        if request.form['username'] == ADMIN_USERNAME and request.form['password'] == ADMIN_PASSWORD:
            session['logged_in'] = True
            return redirect(url_for('index'))
        else:
            error = "Galat Username ya Password!"
    return render_template('login.html', error=error)

@app.route('/logout')
def logout():
    session.pop('logged_in', None)
    return redirect(url_for('login'))

@app.route('/', methods=['GET', 'POST'])
@login_required
def index():
    if request.method == 'POST':
        adm_no = request.form['admission_no']
        name = request.form['name']
        s_class = request.form['student_class']
        father = request.form['father_name']

        def upload_to_cloud(file_key, doc_type):
            file = request.files.get(file_key)
            if file and file.filename != '':
                ext = os.path.splitext(file.filename)[1]
                filename = secure_filename(f"{adm_no}_{doc_type}{ext}")
                file_bytes = file.read()
                supabase.storage.from_(BUCKET_NAME).upload(
                    path=filename,
                    file=file_bytes,
                    file_options={"content-type": file.content_type, "upsert": "true"}
                )
                return filename
            return ""

        photo_path = upload_to_cloud('photo', 'Photo')
        aadhaar_path = upload_to_cloud('aadhaar', 'Aadhaar')
        dob_path = upload_to_cloud('dob', 'DOB')

        data = {
            "admission_no": adm_no,
            "name": name,
            "student_class": s_class,
            "father_name": father,
            "photo_path": photo_path,
            "aadhaar_path": aadhaar_path,
            "dob_path": dob_path
        }
        supabase.table('students').upsert(data).execute()
        return redirect(url_for('search', q=adm_no))

    return render_template('index.html')

@app.route('/search', methods=['GET'])
@login_required
def search():
    query = request.args.get('q', '')
    student = None
    if query:
        response = supabase.table('students').select("*").eq('admission_no', query).execute()
        if response.data:
            row = response.data[0]
            # Private files ke liye 1 ghante ka secure temporary link banana
            def get_temp_url(path):
                if path:
                    res = supabase.storage.from_(BUCKET_NAME).create_signed_url(path, 3600)
                    return res.get('signedURL', '')
                return ''

            student = {
                'admission_no': row['admission_no'],
                'name': row['name'],
                'student_class': row['student_class'],
                'father_name': row['father_name'],
                'photo_url': get_temp_url(row['photo_path']),
                'aadhaar_url': get_temp_url(row['aadhaar_path']),
                'dob_url': get_temp_url(row['dob_path'])
            }
    return render_template('search.html', student=student, query=query)

if __name__ == '__main__':
    app.run(debug=True)