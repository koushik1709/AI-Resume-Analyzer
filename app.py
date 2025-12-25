"""}
AI Resume Analyzer - Main Flask Application
Author: Koushik
Description: AI-powered resume analysis system using NLP and ML
"""

from flask import Flask, render_template, request, jsonify
import os
from werkzeug.utils import secure_filename
import PyPDF2
import re
import spacy
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import json

app = Flask(__name__)

# Configuration
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size
ALLOWED_EXTENSIONS = {'pdf', 'docx', 'txt'}

# Load spaCy model
try:
    nlp = spacy.load('en_core_web_sm')
except:
    print("Warning: spaCy model not found. Install with: python -m spacy download en_core_web_sm")

# Ensure upload folder exists
if not os.path.exists(app.config['UPLOAD_FOLDER']):
    os.makedirs(app.config['UPLOAD_FOLDER'])

def allowed_file(filename):
    """Check if file extension is allowed"""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def extract_text_from_pdf(pdf_path):
    """Extract text from PDF file"""
    text = ""
    try:
        with open(pdf_path, 'rb') as file:
            pdf_reader = PyPDF2.PdfReader(file)
            for page in pdf_reader.pages:
                text += page.extract_text()
    except Exception as e:
        print(f"Error extracting PDF: {e}")
    return text

def extract_email(text):
    """Extract email address from text"""
    email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
    emails = re.findall(email_pattern, text)
    return emails[0] if emails else None

def extract_phone(text):
    """Extract phone number from text"""
    phone_pattern = r'(\+\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}'
    phones = re.findall(phone_pattern, text)
    return phones[0] if phones else None

def extract_skills(text):
    """Extract technical skills from text using NLP"""
    # Common technical skills database
    tech_skills = [
        'Python', 'Java', 'JavaScript', 'C++', 'C#', 'Ruby', 'Go', 'Rust', 'TypeScript',
        'React', 'Angular', 'Vue', 'Node.js', 'Django', 'Flask', 'Spring', 'Express',
        'MySQL', 'PostgreSQL', 'MongoDB', 'Redis', 'Oracle', 'SQL Server',
        'AWS', 'Azure', 'GCP', 'Docker', 'Kubernetes', 'Jenkins', 'Git', 'CI/CD',
        'Machine Learning', 'Deep Learning', 'NLP', 'Computer Vision', 'TensorFlow',
        'PyTorch', 'scikit-learn', 'Pandas', 'NumPy', 'Matplotlib',
        'HTML', 'CSS', 'Bootstrap', 'Tailwind', 'REST API', 'GraphQL',
        'Agile', 'Scrum', 'JIRA', 'Linux', 'Windows', 'macOS'
    ]
    
    found_skills = []
    text_lower = text.lower()
    
    for skill in tech_skills:
        if skill.lower() in text_lower:
            found_skills.append(skill)
    
    return list(set(found_skills))  # Remove duplicates

def calculate_ats_score(resume_text, keywords=None):
    """
    Calculate ATS (Applicant Tracking System) compatibility score
    Score is based on:
    - Presence of key sections
    - Skills density
    - Keyword matching (if job description provided)
    - Format compliance
    """
    score = 0
    max_score = 100
    
    # Section detection (40 points)
    sections = {
        'experience': ['experience', 'work history', 'employment'],
        'education': ['education', 'degree', 'university', 'college'],
        'skills': ['skills', 'technical skills', 'competencies'],
        'projects': ['projects', 'portfolio']
    }
    
    text_lower = resume_text.lower()
    sections_found = 0
    
    for section, keywords_list in sections.items():
        if any(keyword in text_lower for keyword in keywords_list):
            sections_found += 1
    
    section_score = (sections_found / len(sections)) * 40
    score += section_score
    
    # Skills density (30 points)
    skills = extract_skills(resume_text)
    skill_score = min(len(skills) * 3, 30)
    score += skill_score
    
    # Contact information (10 points)
    email = extract_email(resume_text)
    phone = extract_phone(resume_text)
    contact_score = (10 if email else 0) + (5 if phone else 0)
    score += min(contact_score, 10)
    
    # Length and content (20 points)
    word_count = len(resume_text.split())
    if 300 <= word_count <= 1000:
        score += 20
    elif word_count > 1000:
        score += 15
    else:
        score += 10
    
    return min(int(score), max_score)

def match_with_job_description(resume_text, jd_text):
    """Calculate similarity between resume and job description"""
    try:
        vectorizer = TfidfVectorizer()
        vectors = vectorizer.fit_transform([resume_text, jd_text])
        similarity = cosine_similarity(vectors[0:1], vectors[1:2])[0][0]
        return round(similarity * 100, 2)
    except:
        return 0

def generate_suggestions(resume_text, ats_score):
    """Generate improvement suggestions based on analysis"""
    suggestions = []
    
    # Check for email
    if not extract_email(resume_text):
        suggestions.append("Add a professional email address")
    
    # Check for phone
    if not extract_phone(resume_text):
        suggestions.append("Include a contact phone number")
    
    # Check skills
    skills = extract_skills(resume_text)
    if len(skills) < 5:
        suggestions.append("Add more technical skills relevant to your field")
    
    # Check word count
    word_count = len(resume_text.split())
    if word_count < 300:
        suggestions.append("Expand your resume with more details about your experience")
    elif word_count > 1500:
        suggestions.append("Consider condensing your resume to 1-2 pages")
    
    # Check for action verbs
    action_verbs = ['developed', 'created', 'managed', 'led', 'designed', 'implemented', 'achieved']
    if not any(verb in resume_text.lower() for verb in action_verbs):
        suggestions.append("Use strong action verbs to describe your achievements")
    
    # Check for quantifiable achievements
    numbers = re.findall(r'\d+%?', resume_text)
    if len(numbers) < 3:
        suggestions.append("Add quantifiable achievements (e.g., 'Increased efficiency by 30%')")
    
    if ats_score < 60:
        suggestions.append("Improve ATS compatibility by adding more relevant keywords")
    
    return suggestions

@app.route('/')
def index():
    """Home page"""
    return render_template('index.html')

@app.route('/analyze', methods=['POST'])
def analyze_resume():
    """Analyze uploaded resume"""
    if 'resume' not in request.files:
        return jsonify({'error': 'No file uploaded'}), 400
    
    file = request.files['resume']
    
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400
    
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        
        # Extract text based on file type
        if filename.endswith('.pdf'):
            resume_text = extract_text_from_pdf(filepath)
        elif filename.endswith('.txt'):
            with open(filepath, 'r', encoding='utf-8') as f:
                resume_text = f.read()
        else:
            return jsonify({'error': 'Unsupported file format'}), 400
        
        # Perform analysis
        email = extract_email(resume_text)
        phone = extract_phone(resume_text)
        skills = extract_skills(resume_text)
        ats_score = calculate_ats_score(resume_text)
        suggestions = generate_suggestions(resume_text, ats_score)
        
        # Get job description if provided
        jd_text = request.form.get('job_description', '')
        match_score = 0
        if jd_text:
            match_score = match_with_job_description(resume_text, jd_text)
        
        # Clean up uploaded file
        os.remove(filepath)
        
        return jsonify({
            'success': True,
            'ats_score': ats_score,
            'email': email,
            'phone': phone,
            'skills': skills,
            'suggestions': suggestions,
            'match_score': match_score,
            'word_count': len(resume_text.split())
        })
    
    return jsonify({'error': 'Invalid file type'}), 400

@app.route('/health')
def health():
    """Health check endpoint"""
    return jsonify({'status': 'healthy', 'service': 'AI Resume Analyzer'})

if __name__ == '__main__':
    print("\n" + "="*50)
    print("  AI Resume Analyzer - Starting Server")
    print("  Access at: http://localhost:5000")
    print("="*50 + "\n")
    app.run(debug=True, host='0.0.0.0', port=5000)
