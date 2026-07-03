# ============================================================
# YASH WORLD - Premium Survey Application
# Flask Version - Run with: python app.py
# ============================================================

import os
import json
from datetime import datetime
from werkzeug.utils import secure_filename
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, session, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps

# ============================================================
# APP CONFIGURATION
# ============================================================

app = Flask(__name__)
app.config['SECRET_KEY'] = 'yash-world-secret-key-2024'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///survey.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# File upload configuration
UPLOAD_FOLDER = 'media'
ALLOWED_IMAGES = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
ALLOWED_VIDEOS = {'mp4', 'webm', 'mov', 'avi', 'mkv'}
ALLOWED_AUDIO = {'mp3', 'wav', 'ogg', 'm4a', 'mp4', 'aac', 'flac'}

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 100 * 1024 * 1024  # 100MB max

# Create all necessary folders
def create_folders():
    folders = [
        'media',
        'media/images',
        'media/videos',
        'media/audio',
        'media/background_music',
        'media/questions/images',
        'media/questions/videos',
        'media/questions/audio',
        'media/options/images',
        'media/options/videos',
        'media/answers/images',
        'media/answers/videos',
        'media/answers/audio',
        'media/feedback/images',
        'media/feedback/videos',
        'media/feedback/audio',
        'media/final_feedback/images',
        'media/final_feedback/videos',
        'media/final_feedback/audio',
        'media/typing_texts',
        'static',
        'static/css',
        'static/js',
        'templates',
    ]
    for folder in folders:
        os.makedirs(folder, exist_ok=True)

create_folders()

# ============================================================
# DATABASE MODELS
# ============================================================

db = SQLAlchemy(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class TypingText(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    text = db.Column(db.Text, nullable=False)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class BackgroundMusic(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    filename = db.Column(db.String(200), nullable=False)
    file_path = db.Column(db.String(500), nullable=False)
    duration = db.Column(db.Integer, default=0)
    order = db.Column(db.Integer, default=0)
    is_active = db.Column(db.Boolean, default=True)
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)

class Question(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    type = db.Column(db.String(20), nullable=False)
    text = db.Column(db.Text, nullable=False)
    marks = db.Column(db.Integer, default=1)
    order = db.Column(db.Integer, default=0)
    
    image = db.Column(db.String(500))
    video = db.Column(db.String(500))
    audio = db.Column(db.String(500))
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class QuestionOption(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    question_id = db.Column(db.Integer, db.ForeignKey('question.id', ondelete='CASCADE'), nullable=False)
    text = db.Column(db.String(500), nullable=False)
    is_correct = db.Column(db.Boolean, default=False)
    order = db.Column(db.Integer, default=0)
    
    image = db.Column(db.String(500))
    video = db.Column(db.String(500))
    
    question = db.relationship('Question', backref='options')

class TwoMarksAnswer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    question_id = db.Column(db.Integer, db.ForeignKey('question.id', ondelete='CASCADE'), nullable=False, unique=True)
    answer_text = db.Column(db.Text, nullable=False)
    explanation = db.Column(db.Text, nullable=False)
    
    image = db.Column(db.String(500))
    video = db.Column(db.String(500))
    audio = db.Column(db.String(500))
    
    question = db.relationship('Question', backref='two_marks_answer', uselist=False)

class UserResponse(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    question_id = db.Column(db.Integer, db.ForeignKey('question.id'), nullable=False)
    text_response = db.Column(db.Text)
    marks_earned = db.Column(db.Float, default=0)
    is_revealed = db.Column(db.Boolean, default=False)
    
    submitted_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    user = db.relationship('User', backref='responses')
    question = db.relationship('Question', backref='responses')

# Many-to-many relationship for selected options
user_response_options = db.Table('user_response_options',
    db.Column('user_response_id', db.Integer, db.ForeignKey('user_response.id')),
    db.Column('question_option_id', db.Integer, db.ForeignKey('question_option.id'))
)

class FinalFeedback(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, unique=True)
    rating = db.Column(db.String(20))
    liked = db.Column(db.Text)
    improvements = db.Column(db.Text)
    recommend = db.Column(db.String(20))
    additional = db.Column(db.Text)
    
    submitted_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    user = db.relationship('User', backref='final_feedback')

# ============================================================
# FILE UPLOAD HELPERS
# ============================================================

def get_file_extension(filename):
    return filename.rsplit('.', 1)[1].lower() if '.' in filename else ''

def is_allowed_image(filename):
    return get_file_extension(filename) in ALLOWED_IMAGES

def is_allowed_video(filename):
    return get_file_extension(filename) in ALLOWED_VIDEOS

def is_allowed_audio(filename):
    return get_file_extension(filename) in ALLOWED_AUDIO

def save_file(file, subfolder, allowed_extensions):
    if not file or file.filename == '':
        return None
    
    extension = get_file_extension(file.filename)
    if extension not in allowed_extensions:
        return None
    
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    secure_name = secure_filename(file.filename)
    filename = f"{timestamp}_{secure_name}"
    
    folder_path = os.path.join(app.config['UPLOAD_FOLDER'], subfolder)
    os.makedirs(folder_path, exist_ok=True)
    
    file_path = os.path.join(folder_path, filename)
    file.save(file_path)
    
    return os.path.join(subfolder, filename).replace('\\', '/')

def save_image(file, subfolder='images'):
    return save_file(file, subfolder, ALLOWED_IMAGES)

def save_video(file, subfolder='videos'):
    return save_file(file, subfolder, ALLOWED_VIDEOS)

def save_audio(file, subfolder='audio'):
    return save_file(file, subfolder, ALLOWED_AUDIO)

# ============================================================
# LOGIN MANAGER
# ============================================================

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Admin required decorator
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            flash('You need admin access for this page.', 'danger')
            return redirect(url_for('survey'))
        return f(*args, **kwargs)
    return decorated_function

# ============================================================
# ROUTES - AUTHENTICATION
# ============================================================

@app.route('/')
def index():
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('survey'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            login_user(user)
            return redirect(url_for('survey'))
        else:
            flash('Invalid username or password', 'danger')
    
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    # Clear session when logging out
    session.clear()
    return redirect(url_for('login'))

# ============================================================
# ROUTES - USER SURVEY
# ============================================================

@app.route('/survey')
@login_required
def survey():
    # Check if any content exists
    has_typing_text = TypingText.query.filter_by(is_active=True).first() is not None
    has_questions = Question.query.count() > 0
    has_music = BackgroundMusic.query.filter_by(is_active=True).first() is not None
    
    # Get typing text
    typing_text = TypingText.query.filter_by(is_active=True).order_by(TypingText.created_at.desc()).first()
    
    # Get questions
    questions = Question.query.order_by(Question.order).all()
    responses = UserResponse.query.filter_by(user_id=current_user.id).all()
    responded_ids = [r.question_id for r in responses]
    
    # Check if user has seen typing page
    seen_typing = session.get('seen_typing', False)
    
    # Force show typing page if there's typing text and user hasn't seen it
    show_typing = has_typing_text and not seen_typing
    
    # If no content at all
    if not has_typing_text and not has_questions and not has_music:
        return render_template('survey.html', 
            is_completely_empty=True,
            has_typing_text=False,
            has_questions=False,
            has_music=False,
            typing_text='',
            questions=[],
            current_index=0,
            total=0,
            responses=responses,
            progress=0,
            show_typing_page=False,
            seen_typing=True
        )
    
    # Get current question index
    current_index = request.args.get('index', 0, type=int)
    total_questions = len(questions)
    
    # If no questions, show typing page only (if exists)
    if total_questions == 0:
        return render_template('survey.html', 
            is_completely_empty=False,
            has_typing_text=bool(typing_text),
            has_questions=False,
            has_music=has_music,
            typing_text=typing_text.text if typing_text else '',
            questions=[],
            current_index=0,
            total=0,
            responses=responses,
            progress=0,
            show_typing_page=show_typing,
            seen_typing=seen_typing
        )
    
    # If user hasn't seen typing text and there is typing text, show it first
    if show_typing:
        return render_template('survey.html',
            is_completely_empty=False,
            has_typing_text=True,
            has_questions=True,
            has_music=has_music,
            question=None,
            questions=questions,
            current_index=0,
            total=total_questions,
            responded_ids=responded_ids,
            user_response=None,
            two_marks_answer=None,
            music_tracks=BackgroundMusic.query.filter_by(is_active=True).order_by(BackgroundMusic.order).all(),
            progress=0,
            selected_options=[],
            typing_text=typing_text.text if typing_text else '',
            show_typing_page=True,
            seen_typing=seen_typing
        )
    
    # Handle question navigation
    if current_index >= total_questions:
        if len(responses) >= total_questions:
            return redirect(url_for('final_feedback'))
        else:
            for i, q in enumerate(questions):
                if q.id not in responded_ids:
                    current_index = i
                    break
    
    question = questions[current_index] if current_index < total_questions else None
    two_marks_answer = None
    if question and question.type == 'two_marks':
        two_marks_answer = TwoMarksAnswer.query.filter_by(question_id=question.id).first()
    
    user_response = None
    if question:
        user_response = UserResponse.query.filter_by(
            user_id=current_user.id, 
            question_id=question.id
        ).first()
    
    music_tracks = BackgroundMusic.query.filter_by(is_active=True).order_by(BackgroundMusic.order).all()
    
    selected_options = []
    if user_response:
        selected_options = db.session.query(QuestionOption.id).join(
            user_response_options, 
            QuestionOption.id == user_response_options.c.question_option_id
        ).filter(
            user_response_options.c.user_response_id == user_response.id
        ).all()
        selected_options = [opt[0] for opt in selected_options]
    
    progress = ((current_index + 1) / total_questions * 100) if total_questions > 0 else 0
    
    return render_template('survey.html',
        is_completely_empty=False,
        has_typing_text=bool(typing_text),
        has_questions=True,
        has_music=has_music,
        question=question,
        questions=questions,
        current_index=current_index,
        total=total_questions,
        responded_ids=responded_ids,
        user_response=user_response,
        two_marks_answer=two_marks_answer,
        music_tracks=music_tracks,
        progress=progress,
        selected_options=selected_options,
        typing_text=typing_text.text if typing_text else '',
        show_typing_page=False,
        seen_typing=True
    )

@app.route('/seen_typing', methods=['POST'])
@login_required
def seen_typing():
    session['seen_typing'] = True
    return jsonify({'success': True})

@app.route('/save_response', methods=['POST'])
@login_required
def save_response():
    data = request.get_json()
    
    question_id = data.get('question_id')
    selected_options = data.get('selected_options', [])
    text_response = data.get('text_response', '')
    question_type = data.get('question_type', '')
    is_revealed = data.get('is_revealed', False)
    
    question = Question.query.get(question_id)
    if not question:
        return jsonify({'error': 'Question not found'}), 404
    
    marks_earned = 0
    if question_type == 'survey':
        marks_earned = 1 if selected_options else 0
    elif question_type == 'quiz':
        correct_options = QuestionOption.query.filter_by(question_id=question_id, is_correct=True).all()
        correct_ids = [opt.id for opt in correct_options]
        if selected_options:
            if all(opt_id in correct_ids for opt_id in selected_options) and len(selected_options) == len(correct_ids):
                marks_earned = 1
    elif question_type == 'two_marks':
        marks_earned = 2 if is_revealed else 0
    
    user_response = UserResponse.query.filter_by(
        user_id=current_user.id,
        question_id=question_id
    ).first()
    
    if user_response:
        user_response.marks_earned = marks_earned
        user_response.is_revealed = is_revealed
        user_response.text_response = text_response
        
        db.session.execute(
            user_response_options.delete().where(
                user_response_options.c.user_response_id == user_response.id
            )
        )
        
        if selected_options:
            for opt_id in selected_options:
                db.session.execute(
                    user_response_options.insert().values(
                        user_response_id=user_response.id,
                        question_option_id=opt_id
                    )
                )
    else:
        user_response = UserResponse(
            user_id=current_user.id,
            question_id=question_id,
            marks_earned=marks_earned,
            is_revealed=is_revealed,
            text_response=text_response
        )
        db.session.add(user_response)
        db.session.flush()
        
        if selected_options:
            for opt_id in selected_options:
                db.session.execute(
                    user_response_options.insert().values(
                        user_response_id=user_response.id,
                        question_option_id=opt_id
                    )
                )
    
    db.session.commit()
    
    return jsonify({
        'success': True,
        'marks_earned': marks_earned,
        'is_revealed': is_revealed
    })

@app.route('/final_feedback', methods=['GET', 'POST'])
@login_required
def final_feedback():
    if request.method == 'POST':
        feedback = FinalFeedback.query.filter_by(user_id=current_user.id).first()
        if not feedback:
            feedback = FinalFeedback(user_id=current_user.id)
            db.session.add(feedback)
        
        feedback.rating = request.form.get('rating', '')
        feedback.liked = request.form.get('liked', '')
        feedback.improvements = request.form.get('improvements', '')
        feedback.recommend = request.form.get('recommend', '')
        feedback.additional = request.form.get('additional', '')
        
        db.session.commit()
        return redirect(url_for('summary'))
    
    return render_template('survey.html', show_final_feedback=True)

@app.route('/summary')
@login_required
def summary():
    responses = UserResponse.query.filter_by(user_id=current_user.id).all()
    total_marks = sum(r.marks_earned for r in responses)
    
    for response in responses:
        response.options = db.session.query(QuestionOption).join(
            user_response_options,
            QuestionOption.id == user_response_options.c.question_option_id
        ).filter(
            user_response_options.c.user_response_id == response.id
        ).all()
    
    questions = Question.query.all()
    possible_marks = sum(q.marks for q in questions)
    
    final_feedback = FinalFeedback.query.filter_by(user_id=current_user.id).first()
    
    return render_template('survey.html',
        show_summary=True,
        responses=responses,
        total_marks=total_marks,
        possible_marks=possible_marks,
        final_feedback=final_feedback,
        questions=questions
    )

# ============================================================
# ADMIN ROUTES
# ============================================================

@app.route('/admin/dashboard')
@login_required
@admin_required
def admin_dashboard():
    total_users = User.query.count()
    total_questions = Question.query.count()
    total_responses = UserResponse.query.count()
    total_feedback = FinalFeedback.query.count()
    
    question_types = db.session.query(
        Question.type,
        db.func.count(Question.id)
    ).group_by(Question.type).all()
    
    recent_responses = UserResponse.query.order_by(
        UserResponse.submitted_at.desc()
    ).limit(10).all()
    
    typing_text = TypingText.query.filter_by(is_active=True).order_by(TypingText.created_at.desc()).first()
    
    return render_template('admin_panel.html',
        section='dashboard',
        total_users=total_users,
        total_questions=total_questions,
        total_responses=total_responses,
        total_feedback=total_feedback,
        question_types=question_types,
        recent_responses=recent_responses,
        typing_text=typing_text.text if typing_text else ''
    )

@app.route('/admin/typing-text', methods=['GET', 'POST'])
@login_required
@admin_required
def admin_typing_text():
    if request.method == 'POST':
        text = request.form.get('typing_text', '').strip()
        if text:
            TypingText.query.update({TypingText.is_active: False})
            new_text = TypingText(text=text, is_active=True)
            db.session.add(new_text)
            db.session.commit()
            flash('Typing text updated successfully!', 'success')
        else:
            flash('Please enter some text.', 'danger')
        return redirect(url_for('admin_typing_text'))
    
    typing_texts = TypingText.query.order_by(TypingText.created_at.desc()).all()
    active_text = TypingText.query.filter_by(is_active=True).first()
    
    return render_template('admin_panel.html', 
        section='typing_text',
        typing_texts=typing_texts,
        active_text=active_text
    )

@app.route('/admin/typing-text/<int:text_id>/activate')
@login_required
@admin_required
def admin_activate_typing_text(text_id):
    TypingText.query.update({TypingText.is_active: False})
    text = TypingText.query.get_or_404(text_id)
    text.is_active = True
    db.session.commit()
    flash('Typing text activated!', 'success')
    return redirect(url_for('admin_typing_text'))

@app.route('/admin/typing-text/<int:text_id>/delete', methods=['POST'])
@login_required
@admin_required
def admin_delete_typing_text(text_id):
    text = TypingText.query.get_or_404(text_id)
    db.session.delete(text)
    db.session.commit()
    flash('Typing text deleted!', 'success')
    return redirect(url_for('admin_typing_text'))

@app.route('/admin/questions')
@login_required
@admin_required
def admin_questions():
    questions = Question.query.order_by(Question.order).all()
    return render_template('admin_panel.html', section='questions', questions=questions)

@app.route('/admin/questions/add', methods=['GET', 'POST'])
@login_required
@admin_required
def admin_add_question():
    if request.method == 'POST':
        question = Question()
        question.type = request.form.get('type')
        question.text = request.form.get('text')
        question.marks = int(request.form.get('marks', 1))
        question.order = int(request.form.get('order', 0))
        
        if 'image' in request.files:
            path = save_image(request.files['image'], 'questions/images')
            if path:
                question.image = path
        
        if 'video' in request.files:
            path = save_video(request.files['video'], 'questions/videos')
            if path:
                question.video = path
        
        if 'audio' in request.files:
            path = save_audio(request.files['audio'], 'questions/audio')
            if path:
                question.audio = path
        
        db.session.add(question)
        db.session.flush()
        
        # Handle options for Survey and Quiz questions
        if question.type in ['survey', 'quiz']:
            option_texts = request.form.getlist('option_text[]')
            option_images = request.files.getlist('option_image[]')
            option_videos = request.files.getlist('option_video[]')
            correct_answers = request.form.getlist('is_correct[]')
            
            for i, text in enumerate(option_texts):
                if text.strip():
                    option = QuestionOption(
                        question_id=question.id,
                        text=text.strip(),
                        is_correct=(str(i) in correct_answers),
                        order=i
                    )
                    
                    if i < len(option_images) and option_images[i] and option_images[i].filename:
                        path = save_image(option_images[i], 'options/images')
                        if path:
                            option.image = path
                    
                    if i < len(option_videos) and option_videos[i] and option_videos[i].filename:
                        path = save_video(option_videos[i], 'options/videos')
                        if path:
                            option.video = path
                    
                    db.session.add(option)
        
        # Handle 2 Marks answer
        elif question.type == 'two_marks':
            answer_text = request.form.get('answer_text', '')
            explanation = request.form.get('explanation', '')
            
            if answer_text:
                answer = TwoMarksAnswer(
                    question_id=question.id,
                    answer_text=answer_text,
                    explanation=explanation
                )
                
                if 'answer_image' in request.files and request.files['answer_image'].filename:
                    path = save_image(request.files['answer_image'], 'answers/images')
                    if path:
                        answer.image = path
                
                if 'answer_video' in request.files and request.files['answer_video'].filename:
                    path = save_video(request.files['answer_video'], 'answers/videos')
                    if path:
                        answer.video = path
                
                if 'answer_audio' in request.files and request.files['answer_audio'].filename:
                    path = save_audio(request.files['answer_audio'], 'answers/audio')
                    if path:
                        answer.audio = path
                
                db.session.add(answer)
        
        db.session.commit()
        flash('Question added successfully!', 'success')
        return redirect(url_for('admin_questions'))
    
    return render_template('admin_panel.html', section='add_question')

@app.route('/admin/questions/<int:question_id>/edit', methods=['GET', 'POST'])
@login_required
@admin_required
def admin_edit_question(question_id):
    question = Question.query.get_or_404(question_id)
    
    if request.method == 'POST':
        question.type = request.form.get('type')
        question.text = request.form.get('text')
        question.marks = int(request.form.get('marks', 1))
        question.order = int(request.form.get('order', 0))
        
        if 'image' in request.files and request.files['image'].filename:
            path = save_image(request.files['image'], 'questions/images')
            if path:
                question.image = path
        
        if 'video' in request.files and request.files['video'].filename:
            path = save_video(request.files['video'], 'questions/videos')
            if path:
                question.video = path
        
        if 'audio' in request.files and request.files['audio'].filename:
            path = save_audio(request.files['audio'], 'questions/audio')
            if path:
                question.audio = path
        
        db.session.commit()
        flash('Question updated successfully!', 'success')
        return redirect(url_for('admin_questions'))
    
    options = QuestionOption.query.filter_by(question_id=question_id).order_by(QuestionOption.order).all()
    two_marks_answer = TwoMarksAnswer.query.filter_by(question_id=question_id).first()
    
    return render_template('admin_panel.html',
        section='edit_question',
        question=question,
        options=options,
        two_marks_answer=two_marks_answer
    )

@app.route('/admin/questions/<int:question_id>/delete', methods=['POST'])
@login_required
@admin_required
def admin_delete_question(question_id):
    question = Question.query.get_or_404(question_id)
    
    # First delete all related options
    QuestionOption.query.filter_by(question_id=question_id).delete()
    
    # Delete the two marks answer if exists
    TwoMarksAnswer.query.filter_by(question_id=question_id).delete()
    
    # Now delete the question
    db.session.delete(question)
    db.session.commit()
    
    flash('Question deleted successfully!', 'success')
    return redirect(url_for('admin_questions'))

@app.route('/admin/options/add', methods=['POST'])
@login_required
@admin_required
def admin_add_option():
    question_id = request.form.get('question_id', type=int)
    text = request.form.get('text')
    is_correct = request.form.get('is_correct') == 'on'
    order = int(request.form.get('order', 0))
    
    option = QuestionOption(
        question_id=question_id,
        text=text,
        is_correct=is_correct,
        order=order
    )
    
    if 'image' in request.files:
        path = save_image(request.files['image'], 'options/images')
        if path:
            option.image = path
    
    if 'video' in request.files:
        path = save_video(request.files['video'], 'options/videos')
        if path:
            option.video = path
    
    db.session.add(option)
    db.session.commit()
    flash('Option added successfully!', 'success')
    return redirect(url_for('admin_edit_question', question_id=question_id))

@app.route('/admin/options/<int:option_id>/delete', methods=['POST'])
@login_required
@admin_required
def admin_delete_option(option_id):
    option = QuestionOption.query.get_or_404(option_id)
    question_id = option.question_id
    db.session.delete(option)
    db.session.commit()
    flash('Option deleted successfully!', 'success')
    return redirect(url_for('admin_edit_question', question_id=question_id))

@app.route('/admin/two-marks-answer/add', methods=['POST'])
@login_required
@admin_required
def admin_add_two_marks_answer():
    question_id = request.form.get('question_id', type=int)
    answer_text = request.form.get('answer_text')
    explanation = request.form.get('explanation')
    
    existing = TwoMarksAnswer.query.filter_by(question_id=question_id).first()
    if existing:
        existing.answer_text = answer_text
        existing.explanation = explanation
        answer = existing
    else:
        answer = TwoMarksAnswer(
            question_id=question_id,
            answer_text=answer_text,
            explanation=explanation
        )
        db.session.add(answer)
    
    if 'image' in request.files:
        path = save_image(request.files['image'], 'answers/images')
        if path:
            answer.image = path
    
    if 'video' in request.files:
        path = save_video(request.files['video'], 'answers/videos')
        if path:
            answer.video = path
    
    if 'audio' in request.files:
        path = save_audio(request.files['audio'], 'answers/audio')
        if path:
            answer.audio = path
    
    db.session.commit()
    flash('Answer saved successfully!', 'success')
    return redirect(url_for('admin_edit_question', question_id=question_id))

@app.route('/admin/music')
@login_required
@admin_required
def admin_music():
    tracks = BackgroundMusic.query.order_by(BackgroundMusic.order).all()
    return render_template('admin_panel.html', section='music', tracks=tracks)

@app.route('/admin/music/add', methods=['POST'])
@login_required
@admin_required
def admin_add_music():
    title = request.form.get('title')
    order = int(request.form.get('order', 0))
    is_active = request.form.get('is_active') == 'on'
    
    if 'file' not in request.files:
        flash('No file uploaded!', 'danger')
        return redirect(url_for('admin_music'))
    
    file = request.files['file']
    if file.filename == '':
        flash('No file selected!', 'danger')
        return redirect(url_for('admin_music'))
    
    path = save_audio(file, 'background_music')
    if not path:
        flash('Invalid file format! Supported: mp3, wav, ogg, m4a, mp4', 'danger')
        return redirect(url_for('admin_music'))
    
    track = BackgroundMusic(
        title=title,
        filename=file.filename,
        file_path=path,
        order=order,
        is_active=is_active
    )
    
    db.session.add(track)
    db.session.commit()
    flash('Music track added successfully!', 'success')
    return redirect(url_for('admin_music'))

@app.route('/admin/music/<int:track_id>/delete', methods=['POST'])
@login_required
@admin_required
def admin_delete_music(track_id):
    track = BackgroundMusic.query.get_or_404(track_id)
    db.session.delete(track)
    db.session.commit()
    flash('Track deleted successfully!', 'success')
    return redirect(url_for('admin_music'))

@app.route('/admin/music/<int:track_id>/toggle', methods=['POST'])
@login_required
@admin_required
def admin_toggle_music(track_id):
    track = BackgroundMusic.query.get_or_404(track_id)
    track.is_active = not track.is_active
    db.session.commit()
    flash('Track status updated!', 'success')
    return redirect(url_for('admin_music'))

@app.route('/admin/responses')
@login_required
@admin_required
def admin_responses():
    responses = UserResponse.query.order_by(UserResponse.submitted_at.desc()).all()
    
    for response in responses:
        response.options = db.session.query(QuestionOption).join(
            user_response_options,
            QuestionOption.id == user_response_options.c.question_option_id
        ).filter(
            user_response_options.c.user_response_id == response.id
        ).all()
    
    return render_template('admin_panel.html', section='responses', responses=responses)

@app.route('/admin/users')
@login_required
@admin_required
def admin_users():
    users = User.query.all()
    return render_template('admin_panel.html', section='users', users=users)

@app.route('/media/<path:filename>')
def serve_media(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

# ============================================================
# DATABASE INITIALIZATION
# ============================================================

def init_db():
    with app.app_context():
        db.drop_all()
        db.create_all()
        
        # Create admin user
        admin = User.query.filter_by(username='admin').first()
        if not admin:
            admin = User(username='admin', is_admin=True)
            admin.set_password('admin123')
            db.session.add(admin)
            db.session.commit()
            print("✅ Admin user created: admin / admin123")
        
        # Create test user (lory)
        lory = User.query.filter_by(username='lory').first()
        if not lory:
            lory = User(username='lory', is_admin=False)
            lory.set_password('lory')
            db.session.add(lory)
            db.session.commit()
            print("✅ Test user created: lory / lory")
        
        print("\n" + "="*50)
        print("🚀 YASH WORLD Survey Application")
        print("="*50)
        print("📍 Server running at: http://localhost:5000")
        print("🔑 Admin Login: admin / admin123")
        print("👤 User Login: lory / lory")
        print("⚠️  EVERYTHING IS EMPTY BY DEFAULT!")
        print("📝 Admin must add Typing Text first!")
        print("="*50 + "\n")

# ============================================================
# RUN THE APPLICATION
# ============================================================

if __name__ == '__main__':
    init_db()
    app.run(debug=True, host='0.0.0.0', port=5000)