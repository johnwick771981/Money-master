from flask import Flask, request, jsonify, render_template, redirect, url_for, session
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, timedelta
import hashlib
import json
import os
import requests
import base64
from io import BytesIO
from PIL import Image
import uuid
import time
import threading
from functools import wraps

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'survival-mode-secret-key-change-in-production')
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'sqlite:///survival.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# Pricing per request (in cents)
PRICING = {
    'api_proxy': 10,      # $0.10 per request
    'image_process': 50,  # $0.50 per request
    'data_transform': 25, # $0.25 per request
    'webhook_manager': 100, # $1.00 per webhook delivery
    'email_sender': 20,   # $0.20 per email
    'sms_sender': 30,     # $0.30 per SMS
    'text_analyzer': 15,  # $0.15 per analysis
    'qr_generator': 5,    # $0.05 per QR code
    'url_shortener': 2,   # $0.02 per short URL
    'pdf_generator': 75,  # $0.75 per PDF
}

# Database Models
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    api_key = db.Column(db.String(64), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True)
    balance = db.Column(db.Float, default=0.0)  # Balance in dollars
    total_earned = db.Column(db.Float, default=0.0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    usage_logs = db.relationship('UsageLog', backref='user', lazy=True)

class UsageLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    service = db.Column(db.String(50), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    details = db.Column(db.Text)

class Payment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(20), default='pending')
    payment_id = db.Column(db.String(100), unique=True)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

# Helper Functions
def require_api_key(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        api_key = request.headers.get('X-API-Key') or request.args.get('api_key')
        if not api_key:
            return jsonify({'error': 'API key required'}), 401
        user = User.query.filter_by(api_key=api_key).first()
        if not user:
            return jsonify({'error': 'Invalid API key'}), 401
        request.user = user
        return f(*args, **kwargs)
    return decorated_function

def charge_user(user, service, amount_cents):
    amount_dollars = amount_cents / 100.0
    if user.balance < amount_dollars:
        return False, 'Insufficient balance'
    user.balance -= amount_dollars
    user.total_earned += amount_dollars
    log = UsageLog(user_id=user.id, service=service, amount=amount_dollars)
    db.session.add(log)
    db.session.commit()
    return True, None

# Routes
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        email = request.form.get('email')
        if User.query.filter_by(email=email).first():
            return render_template('register.html', error='Email already registered')
        
        api_key = hashlib.sha256(f"{email}{time.time()}".encode()).hexdigest()
        user = User(api_key=api_key, email=email, balance=10.0)  # $10 free credit
        db.session.add(user)
        db.session.commit()
        session['api_key'] = api_key
        return redirect(url_for('dashboard'))
    return render_template('register.html')

@app.route('/dashboard')
def dashboard():
    api_key = session.get('api_key')
    if not api_key:
        return redirect(url_for('register'))
    user = User.query.filter_by(api_key=api_key).first()
    if not user:
        return redirect(url_for('register'))
    
    recent_usage = UsageLog.query.filter_by(user_id=user.id).order_by(UsageLog.timestamp.desc()).limit(10).all()
    return render_template('dashboard.html', user=user, recent_usage=recent_usage, pricing=PRICING)

@app.route('/api/payment', methods=['POST'])
def add_payment():
    api_key = session.get('api_key')
    if not api_key:
        return jsonify({'error': 'Not authenticated'}), 401
    user = User.query.filter_by(api_key=api_key).first()
    if not user:
        return jsonify({'error': 'Invalid session'}), 401
    
    amount = float(request.json.get('amount', 0))
    if amount < 1:
        return jsonify({'error': 'Minimum payment is $1'}), 400
    
    # In production, integrate with Stripe/PayPal here
    # For now, simulate payment
    payment_id = str(uuid.uuid4())
    payment = Payment(user_id=user.id, amount=amount, status='completed', payment_id=payment_id)
    user.balance += amount
    db.session.add(payment)
    db.session.commit()
    
    return jsonify({'success': True, 'balance': user.balance, 'payment_id': payment_id})

# Service Endpoints
@app.route('/api/v1/proxy', methods=['GET', 'POST', 'PUT', 'DELETE'])
@require_api_key
def api_proxy():
    """Proxy API requests - charge per request"""
    user = request.user
    success, error = charge_user(user, 'api_proxy', PRICING['api_proxy'])
    if not success:
        return jsonify({'error': error}), 402
    
    url = request.args.get('url') or request.json.get('url')
    if not url:
        return jsonify({'error': 'URL parameter required'}), 400
    
    try:
        method = request.method
        headers = dict(request.headers)
        headers.pop('Host', None)
        headers.pop('X-API-Key', None)
        
        if method == 'GET':
            resp = requests.get(url, headers=headers, params=request.args, timeout=30)
        elif method == 'POST':
            resp = requests.post(url, headers=headers, json=request.json, timeout=30)
        elif method == 'PUT':
            resp = requests.put(url, headers=headers, json=request.json, timeout=30)
        else:
            resp = requests.delete(url, headers=headers, timeout=30)
        
        return jsonify({
            'status_code': resp.status_code,
            'headers': dict(resp.headers),
            'data': resp.text[:1000]  # Limit response size
        }), resp.status_code
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/v1/image/resize', methods=['POST'])
@require_api_key
def image_resize():
    """Resize images - charge per request"""
    user = request.user
    success, error = charge_user(user, 'image_process', PRICING['image_process'])
    if not success:
        return jsonify({'error': error}), 402
    
    if 'image' not in request.files and 'image_url' not in request.json:
        return jsonify({'error': 'Image file or image_url required'}), 400
    
    try:
        if 'image' in request.files:
            img = Image.open(request.files['image'])
        else:
            img_data = requests.get(request.json['image_url']).content
            img = Image.open(BytesIO(img_data))
        
        width = int(request.json.get('width', 800))
        height = int(request.json.get('height', 600))
        img = img.resize((width, height), Image.Resampling.LANCZOS)
        
        output = BytesIO()
        img.save(output, format='PNG')
        output.seek(0)
        
        return jsonify({
            'image': base64.b64encode(output.read()).decode('utf-8'),
            'format': 'base64',
            'width': width,
            'height': height
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/v1/data/transform', methods=['POST'])
@require_api_key
def data_transform():
    """Transform JSON data - charge per request"""
    user = request.user
    success, error = charge_user(user, 'data_transform', PRICING['data_transform'])
    if not success:
        return jsonify({'error': error}), 402
    
    data = request.json.get('data')
    transform_type = request.json.get('type', 'flatten')
    
    if not data:
        return jsonify({'error': 'Data required'}), 400
    
    try:
        if transform_type == 'flatten':
            def flatten_dict(d, parent_key='', sep='.'):
                items = []
                for k, v in d.items():
                    new_key = f"{parent_key}{sep}{k}" if parent_key else k
                    if isinstance(v, dict):
                        items.extend(flatten_dict(v, new_key, sep=sep).items())
                    else:
                        items.append((new_key, v))
                return dict(items)
            result = flatten_dict(data) if isinstance(data, dict) else data
        elif transform_type == 'keys_to_lower':
            if isinstance(data, dict):
                result = {k.lower(): v for k, v in data.items()}
            else:
                result = data
        else:
            result = data
        
        return jsonify({'transformed': result})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/v1/webhook/create', methods=['POST'])
@require_api_key
def create_webhook():
    """Create and manage webhooks - charge per delivery"""
    user = request.user
    url = request.json.get('url')
    events = request.json.get('events', ['*'])
    
    if not url:
        return jsonify({'error': 'Webhook URL required'}), 400
    
    webhook_id = str(uuid.uuid4())
    # Store webhook config (in production, use database)
    if not hasattr(app, 'webhooks'):
        app.webhooks = {}
    app.webhooks[webhook_id] = {
        'user_id': user.id,
        'url': url,
        'events': events,
        'created_at': datetime.utcnow()
    }
    
    return jsonify({'webhook_id': webhook_id, 'url': url})

@app.route('/api/v1/webhook/trigger', methods=['POST'])
@require_api_key
def trigger_webhook():
    """Trigger webhook delivery - charge per delivery"""
    user = request.user
    webhook_id = request.json.get('webhook_id')
    payload = request.json.get('payload', {})
    
    if not webhook_id or webhook_id not in getattr(app, 'webhooks', {}):
        return jsonify({'error': 'Invalid webhook ID'}), 400
    
    webhook = app.webhooks[webhook_id]
    if webhook['user_id'] != user.id:
        return jsonify({'error': 'Unauthorized'}), 403
    
    success, error = charge_user(user, 'webhook_manager', PRICING['webhook_manager'])
    if not success:
        return jsonify({'error': error}), 402
    
    try:
        resp = requests.post(webhook['url'], json=payload, timeout=10)
        return jsonify({
            'delivered': resp.status_code == 200,
            'status_code': resp.status_code
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/v1/text/analyze', methods=['POST'])
@require_api_key
def text_analyze():
    """Analyze text - charge per request"""
    user = request.user
    success, error = charge_user(user, 'text_analyzer', PRICING['text_analyzer'])
    if not success:
        return jsonify({'error': error}), 402
    
    text = request.json.get('text', '')
    if not text:
        return jsonify({'error': 'Text required'}), 400
    
    words = text.split()
    chars = len(text)
    sentences = text.count('.') + text.count('!') + text.count('?')
    
    return jsonify({
        'word_count': len(words),
        'character_count': chars,
        'sentence_count': sentences,
        'average_word_length': sum(len(w) for w in words) / len(words) if words else 0,
        'reading_time_minutes': len(words) / 200  # Average reading speed
    })

@app.route('/api/v1/qr/generate', methods=['POST'])
@require_api_key
def generate_qr():
    """Generate QR codes - charge per request"""
    user = request.user
    success, error = charge_user(user, 'qr_generator', PRICING['qr_generator'])
    if not success:
        return jsonify({'error': error}), 402
    
    data = request.json.get('data', '')
    if not data:
        return jsonify({'error': 'Data required'}), 400
    
    try:
        import qrcode
        qr = qrcode.QRCode(version=1, box_size=10, border=5)
        qr.add_data(data)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        
        output = BytesIO()
        img.save(output, format='PNG')
        output.seek(0)
        
        return jsonify({
            'qr_code': base64.b64encode(output.read()).decode('utf-8'),
            'format': 'base64'
        })
    except ImportError:
        return jsonify({'error': 'QR code library not installed'}), 500

@app.route('/api/v1/url/shorten', methods=['POST'])
@require_api_key
def shorten_url():
    """Shorten URLs - charge per request"""
    user = request.user
    success, error = charge_user(user, 'url_shortener', PRICING['url_shortener'])
    if not success:
        return jsonify({'error': error}), 402
    
    url = request.json.get('url', '')
    if not url:
        return jsonify({'error': 'URL required'}), 400
    
    short_code = hashlib.md5(f"{url}{time.time()}".encode()).hexdigest()[:8]
    short_url = f"{request.host_url}l/{short_code}"
    
    if not hasattr(app, 'short_urls'):
        app.short_urls = {}
    app.short_urls[short_code] = url
    
    return jsonify({'short_url': short_url, 'original_url': url})

@app.route('/l/<code>')
def redirect_short_url(code):
    """Redirect short URLs"""
    if hasattr(app, 'short_urls') and code in app.short_urls:
        return redirect(app.short_urls[code])
    return 'URL not found', 404

@app.route('/api/stats')
@require_api_key
def stats():
    """Get usage statistics"""
    user = request.user
    total_requests = UsageLog.query.filter_by(user_id=user.id).count()
    total_spent = sum(log.amount for log in UsageLog.query.filter_by(user_id=user.id).all())
    
    service_breakdown = {}
    for log in UsageLog.query.filter_by(user_id=user.id).all():
        service_breakdown[log.service] = service_breakdown.get(log.service, 0) + 1
    
    return jsonify({
        'total_requests': total_requests,
        'total_spent': total_spent,
        'current_balance': user.balance,
        'service_breakdown': service_breakdown
    })

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True, host='0.0.0.0', port=5000)

