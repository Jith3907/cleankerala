from flask import Flask, render_template, request, redirect, url_for, flash, session
from functools import wraps
from config import Config
from models import db, User, Complaint
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.config.from_object(Config)

db.init_app(app)

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to access this page.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

@app.route('/')
def home():
    return render_template('home.html')

@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/contact')
def contact():
    return render_template('contact.html')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        full_name = request.form.get('full_name')
        email = request.form.get('email')
        phone = request.form.get('phone')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')

        if not full_name or not email or not phone or not password or not confirm_password:
            flash('Please fill out all required fields.', 'danger')
            return redirect(url_for('signup'))

        if password != confirm_password:
            flash('Passwords do not match.', 'danger')
            return redirect(url_for('signup'))

        existing_user = User.query.filter_by(email=email).first()
        if existing_user:
            flash('Email already exists. Please log in.', 'danger')
            return redirect(url_for('login'))

        hashed_password = generate_password_hash(password)
        new_user = User(
            full_name=full_name,
            email=email,
            phone=phone,
            password_hash=hashed_password,
            role="citizen"
        )
        db.session.add(new_user)
        db.session.commit()

        flash('Registration successful! Please log in.', 'success')
        return redirect(url_for('login'))

    return render_template('signup.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')

        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password_hash, password):
            session['user_id'] = user.id
            session['user_name'] = user.full_name
            session['user_role'] = user.role
            flash('Login successful!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid email or password.', 'danger')

    return render_template('login.html')

@app.route('/dashboard')
@login_required
def dashboard():
    user = User.query.get(session['user_id'])
    # Fetch top 5 users ordered by green_points descending for leaderboard
    top_users = User.query.order_by(User.green_points.desc()).limit(5).all()
    return render_template('dashboard.html', 
                          user_name=user.full_name, 
                          green_points=user.green_points,
                          top_users=top_users)

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('home'))

@app.route('/report-complaint', methods=['GET', 'POST'])
@login_required
def report_complaint():
    if request.method == 'POST':
        waste_type = request.form.get('waste_type', '').strip()
        location = request.form.get('location', '').strip()
        description = request.form.get('description', '').strip()
        image_url = request.form.get('image_url', '').strip()

        # Validation
        if not waste_type or not location or not description:
            flash('Please fill in all required fields.', 'danger')
            return render_template('report_complaint.html')

        try:
            new_complaint = Complaint(
                user_id=session['user_id'],
                waste_type=waste_type,
                location=location,
                description=description,
                image_url=image_url if image_url else None
            )
            db.session.add(new_complaint)
            
            # Award points to the user
            user = User.query.get(session['user_id'])
            if user:
                user.green_points += 10
            
            db.session.commit()
            flash('Complaint reported successfully! You earned 10 Green Points.', 'success')
            return redirect(url_for('dashboard'))
        except Exception as e:
            db.session.rollback()
            flash('An error occurred while reporting. Please try again.', 'danger')
            return render_template('report_complaint.html')
    return render_template('report_complaint.html')

@app.route('/my-complaints')
@login_required
def my_complaints():
    user_id = session.get('user_id')
    # Fetch complaints for the logged-in user, ordered by newest first
    complaints = Complaint.query.filter_by(user_id=user_id).order_by(Complaint.created_at.desc()).all()
    return render_template('my_complaints.html', complaints=complaints)

@app.route('/admin/complaints')
def admin_complaints():
    if 'user_id' not in session:
        flash('Please log in to access this page.', 'warning')
        return redirect(url_for('login'))
    
    user = User.query.get(session['user_id'])
    
    # Check if user exists and has admin role
    if not user or user.role != 'admin':
        flash('Access denied. Admins only.', 'danger')
        return redirect(url_for('dashboard'))
    
    # Fetch all complaints from all users, newest first
    all_complaints = Complaint.query.order_by(Complaint.created_at.desc()).all()
    
    # Calculate statistics
    total_complaints = len(all_complaints)
    pending_complaints = Complaint.query.filter_by(status="Pending").count()
    resolved_complaints = Complaint.query.filter_by(status="Resolved").count()
    total_users = User.query.count()

    return render_template('admin_complaints.html', 
                          complaints=all_complaints,
                          total_complaints=total_complaints,
                          pending_complaints=pending_complaints,
                          resolved_complaints=resolved_complaints,
                          total_users=total_users)

@app.route('/admin/complaints/<int:complaint_id>/resolve', methods=['POST'])
def resolve_complaint(complaint_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    user = User.query.get(session['user_id'])
    # Check if user exists and has admin role
    if not user or user.role != 'admin':
        flash('Access denied. Admins only.', 'danger')
        return redirect(url_for('dashboard'))
    
    complaint = Complaint.query.get(complaint_id)
    if complaint:
        complaint.status = "Resolved"
        db.session.commit()
        flash('Complaint marked as resolved.', 'success')
    else:
        flash('Complaint not found.', 'danger')
    
    return redirect(url_for('admin_complaints'))

@app.route('/make-me-admin')
def make_me_admin():
    if 'user_id' not in session:
        flash('Please log in first.', 'warning')
        return redirect(url_for('login'))
    
    user = User.query.get(session['user_id'])
    if user:
        user.role = "admin"
        # Also update the session to reflect the new role immediately
        session['user_role'] = "admin"
        db.session.commit()
        flash('You are now an admin.', 'success')
    else:
        flash('User not found.', 'danger')
        
    return redirect(url_for('dashboard'))

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)
