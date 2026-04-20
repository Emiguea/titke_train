import os
import secrets
from functools import wraps
from flask import Flask, render_template, jsonify, request, make_response, g
from flask_cors import CORS
from flask_wtf.csrf import CSRFProtect, generate_csrf
from config import Config
from models import db

CSRF_TOKEN_NAME = 'X-CSRFToken'
CSRF_COOKIE_NAME = 'csrf_token'

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    
    app.config['WTF_CSRF_ENABLED'] = True
    app.config['WTF_CSRF_CHECK_DEFAULT'] = False
    app.config['WTF_CSRF_METHODS'] = ['POST', 'PUT', 'DELETE', 'PATCH']
    app.config['WTF_CSRF_HEADERS'] = ['X-CSRFToken', 'X-CSRF-Token']
    
    CORS(app, supports_credentials=True)
    csrf = CSRFProtect(app)
    db.init_app(app)
    
    with app.app_context():
        db.create_all()
    
    def csrf_protected(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if request.method in ['POST', 'PUT', 'DELETE', 'PATCH']:
                token_from_header = request.headers.get(CSRF_TOKEN_NAME) or request.headers.get('X-CSRF-Token')
                token_from_cookie = request.cookies.get(CSRF_COOKIE_NAME)
                
                if not token_from_header or not token_from_cookie:
                    return jsonify({'success': False, 'message': 'CSRF token缺失'}), 403
                
                if not secrets.compare_digest(token_from_header, token_from_cookie):
                    return jsonify({'success': False, 'message': 'CSRF token验证失败'}), 403
            
            return f(*args, **kwargs)
        return decorated_function
    
    def generate_secure_csrf_token():
        return secrets.token_hex(32)
    
    def set_csrf_cookie(response, token):
        response.set_cookie(
            CSRF_COOKIE_NAME,
            token,
            httponly=False,
            samesite='Lax',
            secure=app.config.get('SESSION_COOKIE_SECURE', False),
            max_age=3600 * 24
        )
        return response
    
    from routes.ticket import ticket_bp
    from routes.booking import booking_bp
    from routes.admin import admin_bp
    
    for bp in [ticket_bp, booking_bp, admin_bp]:
        for rule in bp.url_map.iter_rules() if hasattr(bp, 'url_map') else []:
            pass
    
    @app.before_request
    def check_csrf_for_api():
        if request.path.startswith('/api/'):
            if request.method in ['POST', 'PUT', 'DELETE', 'PATCH']:
                token_from_header = request.headers.get(CSRF_TOKEN_NAME) or request.headers.get('X-CSRF-Token')
                token_from_cookie = request.cookies.get(CSRF_COOKIE_NAME)
                
                if not token_from_header or not token_from_cookie:
                    return jsonify({'success': False, 'message': 'CSRF token缺失'}), 403
                
                if not secrets.compare_digest(token_from_header, token_from_cookie):
                    return jsonify({'success': False, 'message': 'CSRF token验证失败'}), 403
    
    @app.after_request
    def add_csrf_cookie(response):
        if not request.cookies.get(CSRF_COOKIE_NAME):
            token = generate_secure_csrf_token()
            response = set_csrf_cookie(response, token)
        return response
    
    @app.route('/')
    def index():
        token = request.cookies.get(CSRF_COOKIE_NAME) or generate_secure_csrf_token()
        response = make_response(render_template('index.html'))
        response = set_csrf_cookie(response, token)
        return response
    
    @app.route('/admin')
    def admin():
        token = request.cookies.get(CSRF_COOKIE_NAME) or generate_secure_csrf_token()
        response = make_response(render_template('admin.html'))
        response = set_csrf_cookie(response, token)
        return response
    
    @app.route('/api/csrf-token', methods=['GET'])
    def get_csrf_token():
        token = request.cookies.get(CSRF_COOKIE_NAME) or generate_secure_csrf_token()
        response = jsonify({'success': True, 'csrf_token': token})
        response = set_csrf_cookie(response, token)
        return response
    
    app.register_blueprint(ticket_bp, url_prefix='/api/ticket')
    app.register_blueprint(booking_bp, url_prefix='/api/booking')
    app.register_blueprint(admin_bp, url_prefix='/api/admin')
    
    return app

app = create_app()

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True, host='0.0.0.0', port=5000)
