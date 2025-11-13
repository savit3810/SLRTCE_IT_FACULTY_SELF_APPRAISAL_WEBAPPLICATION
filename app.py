from flask import Flask, request, jsonify
from flask_cors import CORS
from flask_pymongo import PyMongo
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta
import jwt
from bson import ObjectId
from functools import wraps

app = Flask(__name__)
CORS(app)

# Configuration
app.config['MONGO_URI'] = 'mongodb://localhost:27017/faculty_appraisal'
app.config['SECRET_KEY'] = 'slrtce-faculty-appraisal-2024-secret-key'
mongo = PyMongo(app)

# Performance: ensure index on email for faster lookups and uniqueness
try:
    mongo.db.users.create_index('email', unique=True)
except Exception:
    # Index creation may fail if already exists; ignore
    pass

# ========== Helper Functions ==========

def serialize_doc(doc):
    if doc is None:
        return None
    doc['_id'] = str(doc['_id'])
    return doc

def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        # Allow CORS preflight requests to pass through
        if request.method == 'OPTIONS':
            return '', 200
        token = request.headers.get('Authorization')
        if not token:
            return jsonify({'message': 'Token is missing'}), 401
        try:
            token = token.split(' ')[1]
            data = jwt.decode(token, app.config['SECRET_KEY'], algorithms=['HS256'])
            current_user = mongo.db.users.find_one({'_id': ObjectId(data['user_id'])})
            if not current_user:
                return jsonify({'message': 'User not found'}), 401
        except jwt.ExpiredSignatureError:
            return jsonify({'message': 'Token has expired'}), 401
        except jwt.InvalidTokenError:
            return jsonify({'message': 'Token is invalid'}), 401
        except Exception as e:
            return jsonify({'message': f'Token error: {str(e)}'}), 401
        return f(current_user, *args, **kwargs)
    return decorated

# ========== API ROUTES ONLY (No HTML pages) ==========

@app.route('/api/auth/signup', methods=['POST'])
def signup():
    try:
        data = request.json or {}
        email = data.get('email')
        password = data.get('password')
        name = data.get('name')
        role = data.get('role', 'faculty')
        if not email or not password:
            return jsonify({'message': 'Email and password are required'}), 400
        existing_user = mongo.db.users.find_one({'email': email})
        if existing_user:
            return jsonify({'message': 'Email already registered'}), 400
        user = {
            'email': email,
            'password': generate_password_hash(password),
            'role': role,
            'partA': {'facultyName': name} if name else {},
            'partB': {},
            'partC': {},
            'partD': {},
            'partE': {},
            'partF': {},
            'extraInfo': {},
            'scores': {
                'departmental': 0,
                'institutional': 0,
                'research': 0,
                'total': 0
            },
            'status': 'draft',
            'submittedAt': None,
            'approvedBy': None,
            'approvedAt': None,
            'rejectedReason': None,
            'createdAt': datetime.utcnow(),
            'updatedAt': datetime.utcnow()
        }
        result = mongo.db.users.insert_one(user)
        return jsonify({'message': 'Account created successfully', 'userId': str(result.inserted_id), 'role': role}), 201
    except Exception as e:
        app.logger.error(f'Signup error: {str(e)}')
        return jsonify({'message': 'Signup failed', 'error': str(e)}), 500

@app.route('/api/auth/login', methods=['POST'])
def login():
    try:
        data = request.json or {}
        email = data.get('email')
        password = data.get('password')
        role = data.get('role')
        if not email or not password:
            return jsonify({'message': 'Email and password are required'}), 400
        user = mongo.db.users.find_one({'email': email})
        if not user or not check_password_hash(user['password'], password):
            return jsonify({'message': 'Invalid email or password'}), 401
        if role and user['role'] != role:
            return jsonify({'message': f'This account is not registered as {role}'}), 401
        token = jwt.encode({
            'user_id': str(user['_id']),
            'role': user['role'],
            'exp': datetime.utcnow() + timedelta(days=7)
        }, app.config['SECRET_KEY'], algorithm='HS256')
        if isinstance(token, bytes):
            token = token.decode('utf-8')
        return jsonify({
            'message': 'Login successful',
            'token': token,
            'role': user['role'],
            'userId': str(user['_id']),
            'name': user.get('partA', {}).get('facultyName', 'User')
        }), 200
    except Exception as e:
        app.logger.error(f'Login error: {str(e)}')
        return jsonify({'message': 'Login failed', 'error': str(e)}), 500

# ... (KEEP ALL YOUR /api/... ROUTES UNCHANGED below)

# Example: Part B
@app.route('/api/forms/part-b', methods=['POST'])
@token_required
def submit_part_b(current_user):
    data = request.json or {}
    # Compute score server-side for robustness
    try:
        itsa = int(data.get('itsa_chairman', 0) or 0)
        domain = int(data.get('domain_incharge', 0) or 0)
        nba = int(data.get('nba_criteria', 0) or 0)
        lecture_pct = int(data.get('lecture_percentage', 0) or 0)
    except ValueError:
        itsa = domain = nba = 0
        lecture_pct = 0

    lecture_score = max(0, min(10, round(lecture_pct / 10)))
    computed = itsa + domain + nba + lecture_score
    score = data.get('totalScore', computed)

    mongo.db.users.update_one(
        {'_id': current_user['_id']},
        {'$set': {
            'partB': {**data, 'computedScore': computed},
            'scores.departmental': score,
            'updatedAt': datetime.utcnow()
         }}
    )
    update_total_score(current_user['_id'])
    return jsonify({'message': 'Part B saved successfully', 'score': score}), 200

# Part C – Save data
@app.route('/api/forms/part-c', methods=['POST'])
@token_required
def submit_part_c(current_user):
    data = request.json or {}
    mongo.db.users.update_one(
        {'_id': current_user['_id']},
        {'$set': {'partC': data, 'updatedAt': datetime.utcnow()}}
    )
    update_total_score(current_user['_id'])
    return jsonify({'message': 'Part C saved successfully'}), 200

# Part D – Save data
@app.route('/api/forms/part-d', methods=['POST'])
@token_required
def submit_part_d(current_user):
    data = request.json or {}
    mongo.db.users.update_one(
        {'_id': current_user['_id']},
        {'$set': {'partD': data, 'updatedAt': datetime.utcnow()}}
    )
    update_total_score(current_user['_id'])
    return jsonify({'message': 'Part D saved successfully'}), 200

# Part E – Save data
@app.route('/api/forms/part-e', methods=['POST'])
@token_required
def submit_part_e(current_user):
    data = request.json or {}
    mongo.db.users.update_one(
        {'_id': current_user['_id']},
        {'$set': {'partE': data, 'updatedAt': datetime.utcnow()}}
    )
    update_total_score(current_user['_id'])
    return jsonify({'message': 'Part E saved successfully'}), 200

# Part F – Save data
@app.route('/api/forms/part-f', methods=['POST'])
@token_required
def submit_part_f(current_user):
    data = request.json or {}
    mongo.db.users.update_one(
        {'_id': current_user['_id']},
        {'$set': {'partF': data, 'updatedAt': datetime.utcnow()}}
    )
    update_total_score(current_user['_id'])
    return jsonify({'message': 'Part F saved successfully'}), 200

# Submit to HOD – mark as submitted
@app.route('/api/forms/submit-to-hod', methods=['POST'])
@token_required
def submit_to_hod(current_user):
    mongo.db.users.update_one(
        {'_id': current_user['_id']},
        {'$set': {'status': 'submitted', 'submittedAt': datetime.utcnow(), 'updatedAt': datetime.utcnow()}}
    )
    return jsonify({'message': 'Form submitted to HOD'}), 200

# ... (COPY ALL REMAINING API ROUTES HERE)

# Current user details
@app.route('/api/user/me', methods=['GET'])
@token_required
def get_current_user(current_user):
    user_serialized = serialize_doc(current_user)
    return jsonify({'user': user_serialized}), 200

# ========== HOD & Notifications (stubs to support dashboard) ==========
@app.route('/api/hod/faculty-submissions', methods=['GET', 'OPTIONS'])
@token_required
def hod_faculty_submissions(current_user):
    # Only HODs can access
    if current_user.get('role') != 'hod':
        return jsonify({'message': 'Forbidden: HOD access required'}), 403

    # TODO: Implement real aggregation of submitted faculty appraisals
    return jsonify({'faculty': []}), 200

@app.route('/api/notifications', methods=['GET', 'OPTIONS'])
@token_required
def notifications(current_user):
    # Basic stub for notifications panel
    return jsonify({'notifications': []}), 200

# ========== Health & Test Endpoints ==========
@app.route('/api/test', methods=['GET'])
def test():
    return jsonify({
        'message': 'Backend API is running!',
        'status': 'success',
        'timestamp': datetime.utcnow().isoformat()
    }), 200

@app.route('/api/health', methods=['GET'])
def health_check():
    try:
        mongo.db.command('ping')
        return jsonify({
            'status': 'healthy',
            'database': 'connected',
            'timestamp': datetime.utcnow().isoformat()
        }), 200
    except Exception as e:
        return jsonify({
            'status': 'unhealthy',
            'error': str(e)
        }), 500

# ========== Helper Functions (unchanged) ==========

def update_total_score(user_id):
    user = mongo.db.users.find_one({'_id': user_id})
    scores = user.get('scores', {})
    total = (
        scores.get('departmental', 0) +
        scores.get('institutional', 0) +
        scores.get('research', 0)
    )
    grade = get_grade(total)
    mongo.db.users.update_one(
        {'_id': user_id},
        {'$set': {
            'scores.total': total,
            'grade': grade
        }}
    )

def get_grade(total_score):
    if total_score >= 301:
        return 'Excellent (Above 75%)'
    elif total_score >= 241:
        return 'Very Good (241-300)'
    elif total_score >= 201:
        return 'Good (201-240)'
    elif total_score >= 161:
        return 'Satisfactory (161-200)'
    else:
        return 'Unsatisfactory (Below 160)'

# ========== Run Server ==========
if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
