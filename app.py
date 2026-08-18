# ============================================
# APP INITIALIZATION - FIXED VERSION
# ============================================
import os
from flask import Flask, render_template, request, jsonify, session
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, timedelta
from sqlalchemy import func, and_
import json

app = Flask(__name__)
app.secret_key = 'patient_health_tracker_secret_key_2024'

# FIX: Ensure instance folder exists
instance_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'instance')
if not os.path.exists(instance_path):
    os.makedirs(instance_path)
    print(f"✅ Created instance folder at: {instance_path}")

# FIX: Use absolute path for database
db_path = os.path.join(instance_path, 'health_tracker.db')
app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{db_path}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(days=7)

# Initialize database
db = SQLAlchemy(app)

# ============================================
# DATABASE MODELS
# ============================================

class User(db.Model):
    """User model for authentication"""
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)  # In production, use hashed passwords
    age = db.Column(db.Integer)
    gender = db.Column(db.String(20))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime)
    
    # Relationship with health data
    health_data = db.relationship('HealthData', backref='user', lazy=True, cascade='all, delete-orphan')
    
    def to_dict(self):
        return {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'age': self.age,
            'gender': self.gender,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'last_login': self.last_login.isoformat() if self.last_login else None
        }

class HealthData(db.Model):
    """Health metrics data model"""
    __tablename__ = 'health_data'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    date = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Vital signs
    heart_rate = db.Column(db.Integer)
    blood_pressure_systolic = db.Column(db.Integer)
    blood_pressure_diastolic = db.Column(db.Integer)
    temperature = db.Column(db.Float)
    oxygen_saturation = db.Column(db.Integer)
    
    # Body measurements
    weight = db.Column(db.Float)
    height = db.Column(db.Float)
    bmi = db.Column(db.Float)
    
    # Activity
    steps = db.Column(db.Integer)
    calories_burned = db.Column(db.Integer)
    active_minutes = db.Column(db.Integer)
    sleep_hours = db.Column(db.Float)
    sleep_quality = db.Column(db.Integer)  # 1-10 scale
    
    # Mood & Symptoms
    mood = db.Column(db.String(20))
    energy_level = db.Column(db.Integer)  # 1-10 scale
    stress_level = db.Column(db.Integer)  # 1-10 scale
    symptoms = db.Column(db.Text)  # JSON array of symptoms
    
    # Notes
    notes = db.Column(db.Text)
    medications = db.Column(db.Text)  # JSON array of medications
    water_intake = db.Column(db.Integer)  # in ml
    
    def to_dict(self):
        return {
            'id': self.id,
            'date': self.date.isoformat() if self.date else None,
            'heart_rate': self.heart_rate,
            'blood_pressure': f"{self.blood_pressure_systolic}/{self.blood_pressure_diastolic}" if self.blood_pressure_systolic and self.blood_pressure_diastolic else None,
            'blood_pressure_systolic': self.blood_pressure_systolic,
            'blood_pressure_diastolic': self.blood_pressure_diastolic,
            'temperature': self.temperature,
            'oxygen_saturation': self.oxygen_saturation,
            'weight': self.weight,
            'height': self.height,
            'bmi': self.bmi,
            'steps': self.steps,
            'calories_burned': self.calories_burned,
            'active_minutes': self.active_minutes,
            'sleep_hours': self.sleep_hours,
            'sleep_quality': self.sleep_quality,
            'mood': self.mood,
            'energy_level': self.energy_level,
            'stress_level': self.stress_level,
            'symptoms': json.loads(self.symptoms) if self.symptoms else [],
            'notes': self.notes,
            'medications': json.loads(self.medications) if self.medications else [],
            'water_intake': self.water_intake
        }

class HealthGoal(db.Model):
    """User health goals"""
    __tablename__ = 'health_goals'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    goal_type = db.Column(db.String(50))  # weight_loss, steps, sleep, etc.
    target_value = db.Column(db.Float)
    current_value = db.Column(db.Float)
    start_date = db.Column(db.DateTime, default=datetime.utcnow)
    target_date = db.Column(db.DateTime)
    achieved = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'goal_type': self.goal_type,
            'target_value': self.target_value,
            'current_value': self.current_value,
            'start_date': self.start_date.isoformat() if self.start_date else None,
            'target_date': self.target_date.isoformat() if self.target_date else None,
            'achieved': self.achieved
        }

# Create all tables
with app.app_context():
    db.create_all()
    print("✅ Database tables created successfully")

# ============================================
# HELPER FUNCTIONS
# ============================================

def calculate_bmi(weight, height):
    """Calculate BMI from weight (kg) and height (m)"""
    if not weight or not height or height == 0:
        return None
    return round(weight / (height * height), 1)

def get_bmi_category(bmi):
    """Get BMI category"""
    if not bmi:
        return 'Unknown'
    if bmi < 18.5:
        return 'Underweight'
    elif bmi < 25:
        return 'Normal'
    elif bmi < 30:
        return 'Overweight'
    else:
        return 'Obese'

def calculate_health_score(health_data):
    """Calculate overall health score based on multiple metrics"""
    score = 0
    max_score = 100
    
    # Heart rate (60-100 bpm is normal)
    if health_data.heart_rate:
        if 60 <= health_data.heart_rate <= 100:
            score += 20
        elif 50 <= health_data.heart_rate <= 110:
            score += 10
    
    # Blood pressure (120/80 is normal)
    if health_data.blood_pressure_systolic and health_data.blood_pressure_diastolic:
        if health_data.blood_pressure_systolic < 120 and health_data.blood_pressure_diastolic < 80:
            score += 20
        elif health_data.blood_pressure_systolic < 130 and health_data.blood_pressure_diastolic < 85:
            score += 10
    
    # BMI (18.5-25 is normal)
    if health_data.bmi:
        if 18.5 <= health_data.bmi <= 25:
            score += 15
        elif 17 <= health_data.bmi <= 27:
            score += 7
    
    # Sleep (7-9 hours is good)
    if health_data.sleep_hours:
        if 7 <= health_data.sleep_hours <= 9:
            score += 15
        elif 6 <= health_data.sleep_hours <= 10:
            score += 7
    
    # Steps (10,000 steps is target)
    if health_data.steps:
        if health_data.steps >= 10000:
            score += 15
        elif health_data.steps >= 5000:
            score += 7
    
    # Mood/Energy
    if health_data.mood:
        mood_score = {'great': 15, 'good': 10, 'okay': 5, 'bad': 0, 'terrible': -5}
        score += mood_score.get(health_data.mood.lower(), 0)
    
    return min(max(score, 0), max_score)

# ============================================
# ROUTE HANDLERS
# ============================================

@app.route('/')
def index():
    """Serve the main dashboard page"""
    return render_template('index.html')

# ============================================
# AUTHENTICATION ENDPOINTS
# ============================================

@app.route('/api/register', methods=['POST'])
def register():
    """Register a new user"""
    try:
        data = request.get_json()
        
        # Validate required fields
        if not data.get('username') or not data.get('email'):
            return jsonify({'error': 'Username and email are required'}), 400
        
        # Check if user exists
        if User.query.filter_by(username=data['username']).first():
            return jsonify({'error': 'Username already exists'}), 400
        
        if User.query.filter_by(email=data['email']).first():
            return jsonify({'error': 'Email already registered'}), 400
        
        # In production, hash the password
        user = User(
            username=data['username'],
            email=data['email'],
            password=data.get('password', 'default_password'),  # In production: hash this
            age=data.get('age'),
            gender=data.get('gender')
        )
        
        db.session.add(user)
        db.session.commit()
        
        # Store user in session
        session['user_id'] = user.id
        session.permanent = True
        
        return jsonify({
            'message': 'User registered successfully',
            'user': user.to_dict()
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@app.route('/api/login', methods=['POST'])
def login():
    """Login user"""
    try:
        data = request.get_json()
        
        if not data.get('username'):
            return jsonify({'error': 'Username required'}), 400
        
        user = User.query.filter_by(username=data['username']).first()
        
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        # In production, verify password hash
        if data.get('password') and user.password != data['password']:
            return jsonify({'error': 'Invalid password'}), 401
        
        # Update last login
        user.last_login = datetime.utcnow()
        db.session.commit()
        
        # Store user in session
        session['user_id'] = user.id
        session.permanent = True
        
        return jsonify({
            'message': 'Login successful',
            'user': user.to_dict()
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/logout', methods=['POST'])
def logout():
    """Logout user"""
    session.clear()
    return jsonify({'message': 'Logged out successfully'})

@app.route('/api/current_user', methods=['GET'])
def get_current_user():
    """Get current logged in user"""
    if 'user_id' not in session:
        return jsonify({'error': 'Not logged in'}), 401
    
    user = User.query.get(session['user_id'])
    if not user:
        session.clear()
        return jsonify({'error': 'User not found'}), 404
    
    return jsonify({'user': user.to_dict()})

# ============================================
# HEALTH DATA ENDPOINTS
# ============================================

@app.route('/api/health_data', methods=['POST'])
def log_health_data():
    """Log new health data entry"""
    try:
        if 'user_id' not in session:
            return jsonify({'error': 'Please login first'}), 401
        
        data = request.get_json()
        user_id = session['user_id']
        
        # Create health data entry
        health_entry = HealthData(
            user_id=user_id,
            heart_rate=data.get('heart_rate'),
            blood_pressure_systolic=data.get('blood_pressure_systolic'),
            blood_pressure_diastolic=data.get('blood_pressure_diastolic'),
            temperature=data.get('temperature'),
            oxygen_saturation=data.get('oxygen_saturation'),
            weight=data.get('weight'),
            height=data.get('height'),
            steps=data.get('steps'),
            calories_burned=data.get('calories_burned'),
            active_minutes=data.get('active_minutes'),
            sleep_hours=data.get('sleep_hours'),
            sleep_quality=data.get('sleep_quality'),
            mood=data.get('mood'),
            energy_level=data.get('energy_level'),
            stress_level=data.get('stress_level'),
            symptoms=json.dumps(data.get('symptoms', [])),
            notes=data.get('notes'),
            medications=json.dumps(data.get('medications', [])),
            water_intake=data.get('water_intake')
        )
        
        # Calculate BMI if weight and height provided
        if health_entry.weight and health_entry.height:
            health_entry.bmi = calculate_bmi(health_entry.weight, health_entry.height)
        
        db.session.add(health_entry)
        db.session.commit()
        
        return jsonify({
            'message': 'Health data logged successfully',
            'entry_id': health_entry.id,
            'bmi': health_entry.bmi,
            'bmi_category': get_bmi_category(health_entry.bmi)
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@app.route('/api/health_data', methods=['GET'])
def get_health_data():
    """Get health data for current user with filters"""
    try:
        if 'user_id' not in session:
            return jsonify({'error': 'Please login first'}), 401
        
        days = request.args.get('days', 30, type=int)
        limit = request.args.get('limit', 50, type=int)
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        
        query = HealthData.query.filter_by(user_id=session['user_id'])
        
        # Apply date filters
        if start_date:
            try:
                start = datetime.fromisoformat(start_date)
                query = query.filter(HealthData.date >= start)
            except:
                pass
        
        if end_date:
            try:
                end = datetime.fromisoformat(end_date)
                query = query.filter(HealthData.date <= end)
            except:
                pass
        else:
            # Default to last X days
            cutoff = datetime.utcnow() - timedelta(days=days)
            query = query.filter(HealthData.date >= cutoff)
        
        # Order by date
        query = query.order_by(HealthData.date.desc()).limit(limit)
        
        entries = query.all()
        
        return jsonify({
            'entries': [entry.to_dict() for entry in entries],
            'count': len(entries),
            'filters': {
                'days': days,
                'limit': limit,
                'start_date': start_date,
                'end_date': end_date
            }
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/health_data/<int:entry_id>', methods=['PUT'])
def update_health_data(entry_id):
    """Update a health data entry"""
    try:
        if 'user_id' not in session:
            return jsonify({'error': 'Please login first'}), 401
        
        entry = HealthData.query.get(entry_id)
        
        if not entry:
            return jsonify({'error': 'Entry not found'}), 404
        
        if entry.user_id != session['user_id']:
            return jsonify({'error': 'Unauthorized'}), 403
        
        data = request.get_json()
        
        # Update fields
        for key, value in data.items():
            if hasattr(entry, key):
                if key in ['symptoms', 'medications']:
                    setattr(entry, key, json.dumps(value))
                else:
                    setattr(entry, key, value)
        
        # Recalculate BMI if weight or height changed
        if 'weight' in data or 'height' in data:
            entry.bmi = calculate_bmi(entry.weight, entry.height)
        
        db.session.commit()
        
        return jsonify({
            'message': 'Entry updated successfully',
            'entry': entry.to_dict()
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@app.route('/api/health_data/<int:entry_id>', methods=['DELETE'])
def delete_health_data(entry_id):
    """Delete a health data entry"""
    try:
        if 'user_id' not in session:
            return jsonify({'error': 'Please login first'}), 401
        
        entry = HealthData.query.get(entry_id)
        
        if not entry:
            return jsonify({'error': 'Entry not found'}), 404
        
        if entry.user_id != session['user_id']:
            return jsonify({'error': 'Unauthorized'}), 403
        
        db.session.delete(entry)
        db.session.commit()
        
        return jsonify({'message': 'Entry deleted successfully'})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

# ============================================
# STATISTICS & ANALYTICS ENDPOINTS
# ============================================

@app.route('/api/stats', methods=['GET'])
def get_stats():
    """Get comprehensive health statistics"""
    try:
        if 'user_id' not in session:
            return jsonify({'error': 'Please login first'}), 401
        
        user_id = session['user_id']
        days = request.args.get('days', 30, type=int)
        
        # Get all data for the user
        cutoff = datetime.utcnow() - timedelta(days=days)
        data = HealthData.query.filter(
            and_(
                HealthData.user_id == user_id,
                HealthData.date >= cutoff
            )
        ).all()
        
        if not data:
            return jsonify({'message': 'No data available', 'stats': {}})
        
        # Calculate statistics
        stats = {
            'total_entries': len(data),
            'date_range': {
                'start': min(d.date for d in data).isoformat() if data else None,
                'end': max(d.date for d in data).isoformat() if data else None
            },
            'heart_rate': {},
            'blood_pressure': {},
            'weight': {},
            'bmi': {},
            'steps': {},
            'sleep': {},
            'mood': {},
            'water_intake': {}
        }
        
        # Helper function to calculate stats
        def calculate_metric_stats(values):
            if not values:
                return {}
            valid = [v for v in values if v is not None]
            if not valid:
                return {}
            return {
                'average': round(sum(valid) / len(valid), 1),
                'max': max(valid),
                'min': min(valid),
                'median': sorted(valid)[len(valid) // 2],
                'count': len(valid)
            }
        
        # Heart rate
        stats['heart_rate'] = calculate_metric_stats([d.heart_rate for d in data])
        
        # Blood pressure systolic
        stats['blood_pressure'] = {
            'systolic': calculate_metric_stats([d.blood_pressure_systolic for d in data]),
            'diastolic': calculate_metric_stats([d.blood_pressure_diastolic for d in data])
        }
        
        # Weight
        stats['weight'] = calculate_metric_stats([d.weight for d in data])
        
        # BMI
        stats['bmi'] = calculate_metric_stats([d.bmi for d in data])
        
        # Steps
        stats['steps'] = calculate_metric_stats([d.steps for d in data])
        
        # Sleep
        stats['sleep'] = calculate_metric_stats([d.sleep_hours for d in data])
        
        # Mood distribution
        mood_counts = {}
        for d in data:
            if d.mood:
                mood_counts[d.mood] = mood_counts.get(d.mood, 0) + 1
        stats['mood']['distribution'] = mood_counts
        stats['mood']['most_common'] = max(mood_counts.items(), key=lambda x: x[1])[0] if mood_counts else None
        
        # Water intake
        stats['water_intake'] = calculate_metric_stats([d.water_intake for d in data])
        
        # Calculate health score trends
        stats['health_scores'] = []
        for entry in data:
            score = calculate_health_score(entry)
            stats['health_scores'].append({
                'date': entry.date.isoformat(),
                'score': score
            })
        
        return jsonify(stats)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/trends', methods=['GET'])
def get_trends():
    """Get trend data for specific metrics"""
    try:
        if 'user_id' not in session:
            return jsonify({'error': 'Please login first'}), 401
        
        metric = request.args.get('metric', 'heart_rate')
        days = request.args.get('days', 30, type=int)
        
        cutoff = datetime.utcnow() - timedelta(days=days)
        data = HealthData.query.filter(
            and_(
                HealthData.user_id == session['user_id'],
                HealthData.date >= cutoff
            )
        ).order_by(HealthData.date.asc()).all()
        
        # Map metric to attribute
        metric_map = {
            'heart_rate': 'heart_rate',
            'weight': 'weight',
            'bmi': 'bmi',
            'steps': 'steps',
            'sleep_hours': 'sleep_hours',
            'calories_burned': 'calories_burned',
            'water_intake': 'water_intake',
            'energy_level': 'energy_level',
            'stress_level': 'stress_level'
        }
        
        attr = metric_map.get(metric)
        if not attr:
            return jsonify({'error': 'Invalid metric'}), 400
        
        # Extract data
        trend_data = []
        for entry in data:
            value = getattr(entry, attr)
            if value is not None:
                trend_data.append({
                    'date': entry.date.isoformat(),
                    'value': value
                })
        
        return jsonify({
            'metric': metric,
            'data': trend_data,
            'count': len(trend_data)
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ============================================
# HEALTH GOALS ENDPOINTS
# ============================================

@app.route('/api/goals', methods=['GET'])
def get_goals():
    """Get user's health goals"""
    try:
        if 'user_id' not in session:
            return jsonify({'error': 'Please login first'}), 401
        
        goals = HealthGoal.query.filter_by(user_id=session['user_id']).all()
        return jsonify({'goals': [goal.to_dict() for goal in goals]})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/goals', methods=['POST'])
def create_goal():
    """Create a new health goal"""
    try:
        if 'user_id' not in session:
            return jsonify({'error': 'Please login first'}), 401
        
        data = request.get_json()
        
        goal = HealthGoal(
            user_id=session['user_id'],
            goal_type=data.get('goal_type'),
            target_value=data.get('target_value'),
            current_value=data.get('current_value'),
            target_date=datetime.fromisoformat(data['target_date']) if data.get('target_date') else None
        )
        
        db.session.add(goal)
        db.session.commit()
        
        return jsonify({
            'message': 'Goal created successfully',
            'goal': goal.to_dict()
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@app.route('/api/goals/<int:goal_id>', methods=['PUT'])
def update_goal(goal_id):
    """Update a health goal"""
    try:
        if 'user_id' not in session:
            return jsonify({'error': 'Please login first'}), 401
        
        goal = HealthGoal.query.get(goal_id)
        
        if not goal or goal.user_id != session['user_id']:
            return jsonify({'error': 'Goal not found'}), 404
        
        data = request.get_json()
        
        for key, value in data.items():
            if hasattr(goal, key):
                setattr(goal, key, value)
        
        db.session.commit()
        
        return jsonify({
            'message': 'Goal updated successfully',
            'goal': goal.to_dict()
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

# ============================================
# EXPORT ENDPOINTS
# ============================================

@app.route('/api/export_data', methods=['GET'])
def export_data():
    """Export user's health data as JSON"""
    try:
        if 'user_id' not in session:
            return jsonify({'error': 'Please login first'}), 401
        
        user = User.query.get(session['user_id'])
        data = HealthData.query.filter_by(user_id=session['user_id']).order_by(HealthData.date.asc()).all()
        
        export = {
            'user': user.to_dict(),
            'entries': [entry.to_dict() for entry in data],
            'export_date': datetime.utcnow().isoformat(),
            'total_entries': len(data)
        }
        
        return jsonify(export)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ============================================
# ERROR HANDLERS
# ============================================

@app.errorhandler(404)
def not_found(error):
    return jsonify({'error': 'Resource not found'}), 404

@app.errorhandler(500)
def server_error(error):
    return jsonify({'error': 'Internal server error'}), 500

# ============================================
# MAIN EXECUTION
# ============================================

if __name__ == '__main__':
    print("=" * 60)
    print("🏥 Patient Health Tracker")
    print("=" * 60)
    print(f"📊 Database: {app.config['SQLALCHEMY_DATABASE_URI']}")
    print("🚀 Server running on http://127.0.0.1:5000")
    print("=" * 60)
    app.run(debug=True, host='0.0.0.0', port=5000)