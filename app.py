import os
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, send_file
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import csv

# Simple local Flask app for NESC WebApp
ADMIN_PASSWORD = os.environ.get('NESC_ADMIN_PASS', 'changeme')
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_PATH = os.path.join(BASE_DIR, 'nesc.db')

app = Flask(__name__)
@app.route('/')
def home():
    return render_template('index.html')

@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/contact')
def contact():
    return render_template('contact.html')

@app.route('/admin')
def admin():
    return render_template('admin.html')

@app.route('/payment')
def payment():
    return render_template('payment.html')

@app.route('/payment-success')
def payment_success():
    return render_template('payment_success.html')

app.secret_key = os.environ.get('NESC_SECRET_KEY', 'supersecretlocal')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + DB_PATH
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

class Participant(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    fullname = db.Column(db.String(200), nullable=False)
    email = db.Column(db.String(200), nullable=False)
    phone = db.Column(db.String(80), nullable=False)
    age = db.Column(db.Integer, nullable=False)
    region = db.Column(db.String(80), nullable=False)
    platform = db.Column(db.String(80), nullable=False)
    gamer_tag = db.Column(db.String(120), nullable=False)
    payment_status = db.Column(db.String(30), default='pending')  # pending / paid / failed
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'fullname': self.fullname,
            'email': self.email,
            'phone': self.phone,
            'age': self.age,
            'region': self.region,
            'platform': self.platform,
            'gamer_tag': self.gamer_tag,
            'payment_status': self.payment_status,
            'created_at': self.created_at.isoformat()
        }

@app.before_first_request
def create_tables():
    db.create_all()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/contact', methods=['GET','POST'])
def contact():
    sent = False
    if request.method == 'POST':
        # in production, send email / store message
        sent = True
        flash('Message received. We will get back to you.', 'success')
    return render_template('contact.html', sent=sent)

@app.route('/register', methods=['POST'])
def register():
    data = request.form
    fullname = data.get('fullname')
    email = data.get('email')
    phone = data.get('phone')
    age = data.get('age')
    region = data.get('region')
    platform = data.get('platform')
    gamer_tag = data.get('gamer_tag')

    # Basic validation
    if not (fullname and email and phone and age and region and platform and gamer_tag):
        flash('Please fill all fields', 'danger')
        return redirect(url_for('index'))

    p = Participant(
        fullname=fullname,
        email=email,
        phone=phone,
        age=int(age),
        region=region,
        platform=platform,
        gamer_tag=gamer_tag,
        payment_status='pending'
    )
    db.session.add(p)
    db.session.commit()

    return redirect(url_for('payment_page', pid=p.id))

@app.route('/payment/<int:pid>')
def payment_page(pid):
    participant = Participant.query.get_or_404(pid)
    return render_template('payment.html', participant=participant)

@app.route('/payment/simulate/<int:pid>', methods=['POST'])
def simulate_payment(pid):
    participant = Participant.query.get_or_404(pid)
    participant.payment_status = 'paid'
    db.session.commit()
    flash('Payment marked as paid (simulation).', 'success')
    return redirect(url_for('payment_success', pid=pid))

@app.route('/payment/success/<int:pid>')
def payment_success(pid):
    participant = Participant.query.get_or_404(pid)
    return render_template('payment_success.html', participant=participant)

# Admin routes (simple password-protected via form)
@app.route('/admin', methods=['GET','POST'])
def admin():
    if request.method == 'POST':
        pwd = request.form.get('password')
        if pwd != ADMIN_PASSWORD:
            flash('Incorrect admin password', 'danger')
            return redirect(url_for('admin'))
    participants = Participant.query.order_by(Participant.created_at.desc()).all()
    total = Participant.query.count()
    paid_count = Participant.query.filter_by(payment_status='paid').count()
    revenue = paid_count * 20000  # ₦20,000 per paid registration
    return render_template('admin.html', participants=participants, total=total, paid_count=paid_count, revenue=revenue)

@app.route('/admin/mark/<int:pid>/<status>', methods=['POST'])
def admin_mark(pid, status):
    if status not in ('paid','pending','failed'):
        return jsonify({'error':'invalid status'}), 400
    participant = Participant.query.get_or_404(pid)
    participant.payment_status = status
    db.session.commit()
    return jsonify({'ok':True})

@app.route('/admin/export')
def admin_export():
    participants = Participant.query.order_by(Participant.created_at.desc()).all()
    csv_path = os.path.join(BASE_DIR, 'participants_export.csv')
    with open(csv_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['id','fullname','email','phone','age','region','platform','gamer_tag','payment_status','created_at'])
        for p in participants:
            writer.writerow([p.id,p.fullname,p.email,p.phone,p.age,p.region,p.platform,p.gamer_tag,p.payment_status,p.created_at.isoformat()])
    return send_file(csv_path, as_attachment=True)

if __name__ == '__main__':
    app.run(debug=True)
