import streamlit as st
import base64
import pandas as pd
import spacy
import re
import os
from PIL import Image
import pymysql
import bcrypt
from pdfminer.high_level import extract_text
from pdfminer.pdfparser import PDFSyntaxError
from courses import ds_course, web_course, android_course, ios_course, uiux_course, resume_videos, interview_videos
from datetime import datetime
import math

# Load spaCy model
nlp = spacy.load("en_core_web_sm")

# ---------- Database Setup ----------
def create_connection():
    return pymysql.connect(
        host="localhost",
        user="root",
        password="Vishwa@123",  # change if needed
        database="resume_db1",
        cursorclass=pymysql.cursors.DictCursor
    )

def create_tables():
    conn = create_connection()
    cursor = conn.cursor()

    # Resume table (enhanced with ATS score)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS resumes (
            id INT AUTO_INCREMENT PRIMARY KEY,
            name VARCHAR(255),
            email VARCHAR(255),
            mobile VARCHAR(50),
            skills TEXT,
            pages INT,
            pdf_path VARCHAR(500),
            admin_id INT,
            student_id INT,
            job_description_id INT,
            ats_score DECIMAL(5,2) DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (admin_id) REFERENCES admins(id) ON DELETE SET NULL,
            FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE SET NULL,
            FOREIGN KEY (job_description_id) REFERENCES job_descriptions(id) ON DELETE SET NULL
        )
    """)

    # Admins table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS admins (
            id INT AUTO_INCREMENT PRIMARY KEY,
            username VARCHAR(255) UNIQUE NOT NULL,
            password_hash VARCHAR(255) NOT NULL
        )
    """)

    # Students table (NEW)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS students (
            id INT AUTO_INCREMENT PRIMARY KEY,
            username VARCHAR(255) UNIQUE NOT NULL,
            email VARCHAR(255) UNIQUE NOT NULL,
            password_hash VARCHAR(255) NOT NULL,
            full_name VARCHAR(255),
            mobile VARCHAR(50),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Job descriptions table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS job_descriptions (
            id INT AUTO_INCREMENT PRIMARY KEY,
            admin_id INT NOT NULL,
            job_title VARCHAR(255) NOT NULL,
            company_name VARCHAR(255),
            job_description TEXT NOT NULL,
            required_skills TEXT,
            experience_level VARCHAR(100),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            is_active BOOLEAN DEFAULT TRUE,
            FOREIGN KEY (admin_id) REFERENCES admins(id) ON DELETE CASCADE
        )
    """)

    conn.commit()
    cursor.close()
    conn.close()

# ---------- Password Utilities ----------
def hash_password(password):
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

def check_password(password, hashed):
    return bcrypt.checkpw(password.encode(), hashed.encode())

# ---------- Admin Functions ----------
def insert_admin(username, password):
    conn = create_connection()
    cursor = conn.cursor()
    hashed_password = hash_password(password)
    cursor.execute("INSERT INTO admins (username, password_hash) VALUES (%s, %s)", (username, hashed_password))
    conn.commit()
    cursor.close()
    conn.close()

def verify_admin(username, password):
    conn = create_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM admins WHERE username=%s", (username,))
    admin = cursor.fetchone()
    cursor.close()
    conn.close()
    if admin and check_password(password, admin['password_hash']):
        return admin
    return None

def fetch_admins():
    conn = create_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, username FROM admins")
    admins = cursor.fetchall()
    cursor.close()
    conn.close()
    return admins

# ---------- Student Functions (NEW) ----------
def insert_student(username, email, password, full_name, mobile):
    conn = create_connection()
    cursor = conn.cursor()
    hashed_password = hash_password(password)
    cursor.execute("""
        INSERT INTO students (username, email, password_hash, full_name, mobile) 
        VALUES (%s, %s, %s, %s, %s)
    """, (username, email, hashed_password, full_name, mobile))
    student_id = cursor.lastrowid
    conn.commit()
    cursor.close()
    conn.close()
    return student_id

def verify_student(username, password):
    conn = create_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM students WHERE username=%s OR email=%s", (username, username))
    student = cursor.fetchone()
    cursor.close()
    conn.close()
    if student and check_password(password, student['password_hash']):
        return student
    return None

def get_student_by_id(student_id):
    conn = create_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM students WHERE id=%s", (student_id,))
    student = cursor.fetchone()
    cursor.close()
    conn.close()
    return student

def fetch_student_applications(student_id):
    conn = create_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT r.*, jd.job_title, jd.company_name 
        FROM resumes r 
        LEFT JOIN job_descriptions jd ON r.job_description_id = jd.id 
        WHERE r.student_id=%s 
        ORDER BY r.created_at DESC
    """, (student_id,))
    rows = cursor.fetchall()
    cursor.close()
    conn.close()
    return rows

# ---------- Job Description Functions ----------
def insert_job_description(admin_id, job_title, company_name, job_description, required_skills, experience_level):
    conn = create_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO job_descriptions (admin_id, job_title, company_name, job_description, required_skills, experience_level)
        VALUES (%s, %s, %s, %s, %s, %s)
    """, (admin_id, job_title, company_name, job_description, required_skills, experience_level))
    job_id = cursor.lastrowid
    conn.commit()
    cursor.close()
    conn.close()
    return job_id

def fetch_job_descriptions_by_admin(admin_id):
    conn = create_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM job_descriptions WHERE admin_id=%s AND is_active=1 ORDER BY created_at DESC", (admin_id,))
    jobs = cursor.fetchall()
    cursor.close()
    conn.close()
    return jobs

def fetch_all_active_job_descriptions():
    conn = create_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT jd.*, a.username as admin_name 
        FROM job_descriptions jd 
        JOIN admins a ON jd.admin_id = a.id 
        WHERE jd.is_active=1 
        ORDER BY jd.created_at DESC
    """)
    jobs = cursor.fetchall()
    cursor.close()
    conn.close()
    return jobs

def get_job_description_by_id(job_id):
    conn = create_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM job_descriptions WHERE id=%s", (job_id,))
    job = cursor.fetchone()
    cursor.close()
    conn.close()
    return job

def update_job_description_status(job_id, is_active):
    conn = create_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE job_descriptions SET is_active=%s WHERE id=%s", (is_active, job_id))
    conn.commit()
    cursor.close()
    conn.close()

# ---------- Resume Functions (Enhanced) ----------
def insert_resume(data):
    conn = create_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO resumes (name, email, mobile, skills, pages, pdf_path, admin_id, student_id, job_description_id, ats_score)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """, (data["name"], data["email"], data["mobile_number"],
          ", ".join(data["skills"]), data["no_of_pages"], data["pdf_path"], 
          data.get("admin_id"), data.get("student_id"), data.get("job_description_id"), data.get("ats_score", 0)))
    conn.commit()
    cursor.close()
    conn.close()

def fetch_resumes_by_admin(admin_id):
    conn = create_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT r.*, jd.job_title, jd.company_name, s.username as student_username, s.full_name as student_name
        FROM resumes r 
        LEFT JOIN job_descriptions jd ON r.job_description_id = jd.id 
        LEFT JOIN students s ON r.student_id = s.id
        WHERE r.admin_id=%s 
        ORDER BY r.created_at DESC
    """, (admin_id,))
    rows = cursor.fetchall()
    cursor.close()
    conn.close()
    return rows

def check_existing_application(student_id, job_id):
    """Check if student has already applied to this job"""
    conn = create_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id FROM resumes 
        WHERE student_id=%s AND job_description_id=%s
    """, (student_id, job_id))
    result = cursor.fetchone()
    cursor.close()
    conn.close()
    return result is not None

# ---------- ATS Score Calculation ----------
def calculate_ats_score(resume_skills, resume_text, job_description, required_skills):
    """
    Calculate ATS score based on multiple factors:
    1. Skills match (40%)
    2. Keywords match (30%)
    3. Experience relevance (20%)
    4. Format and structure (10%)
    """
    try:
        total_score = 0
        
        # 1. Skills Match (40 points)
        if required_skills:
            required_skills_list = [skill.strip().lower() for skill in required_skills.split(',')]
            resume_skills_lower = [skill.lower() for skill in resume_skills]
            
            matched_skills = set(resume_skills_lower).intersection(set(required_skills_list))
            skills_score = (len(matched_skills) / len(required_skills_list)) * 40 if required_skills_list else 0
            total_score += min(skills_score, 40)
        
        # 2. Keywords Match (30 points)
        job_keywords = extract_keywords_from_job_description(job_description)
        resume_text_lower = resume_text.lower()
        
        matched_keywords = sum(1 for keyword in job_keywords if keyword in resume_text_lower)
        keyword_score = (matched_keywords / len(job_keywords)) * 30 if job_keywords else 0
        total_score += min(keyword_score, 30)
        
        # 3. Experience Relevance (20 points)
        experience_score = calculate_experience_relevance(resume_text, job_description)
        total_score += experience_score
        
        # 4. Format and Structure (10 points)
        format_score = calculate_format_score(resume_text)
        total_score += format_score
        
        return round(min(total_score, 100), 2)
        
    except Exception as e:
        st.error(f"Error calculating ATS score: {e}")
        return 0

def extract_keywords_from_job_description(job_description):
    """Extract important keywords from job description"""
    # Common job-related keywords to look for
    important_terms = []
    
    # Process with spaCy
    doc = nlp(job_description.lower())
    
    # Extract entities and important nouns
    for token in doc:
        if (token.pos_ in ['NOUN', 'PROPN'] and 
            len(token.text) > 3 and 
            token.text not in ['experience', 'skills', 'knowledge', 'ability']):
            important_terms.append(token.text)
    
    # Extract named entities
    for ent in doc.ents:
        if ent.label_ in ['ORG', 'PRODUCT', 'LANGUAGE', 'EVENT']:
            important_terms.append(ent.text.lower())
    
    return list(set(important_terms))[:20]  # Limit to top 20 keywords

def calculate_experience_relevance(resume_text, job_description):
    """Calculate experience relevance score (max 20 points)"""
    try:
        # Look for years of experience mentions
        exp_pattern = r'(\d+)\+?\s*(?:years?|yrs?)\s*(?:of\s*)?(?:experience|exp)'
        resume_exp = re.findall(exp_pattern, resume_text.lower())
        job_exp = re.findall(exp_pattern, job_description.lower())
        
        score = 10  # Base score
        
        # Bonus for having experience mentioned
        if resume_exp:
            score += 5
            
        # Bonus for matching experience level
        if resume_exp and job_exp:
            resume_years = int(resume_exp[0]) if resume_exp[0].isdigit() else 0
            job_years = int(job_exp[0]) if job_exp[0].isdigit() else 0
            
            if abs(resume_years - job_years) <= 1:
                score += 5
        
        return min(score, 20)
    except:
        return 10

def calculate_format_score(resume_text):
    """Calculate format and structure score (max 10 points)"""
    score = 0
    
    # Check for sections
    sections = ['experience', 'education', 'skills', 'projects']
    for section in sections:
        if section in resume_text.lower():
            score += 2
    
    # Check for contact info
    if re.search(r'[\w\.-]+@[\w\.-]+', resume_text):
        score += 1
    if re.search(r'(\+?\d{1,3}[-.\s]?)?\d{10}', resume_text):
        score += 1
    
    return min(score, 10)

# ---------- Resume Extraction ----------
CS_SKILLS = {
    "python", "java", "c", "c++", "c#", "javascript", "typescript", "go", "rust",
    "ruby", "kotlin", "swift", "php", "scala", "perl",
    "html", "css", "react", "angular", "vue", "bootstrap", "tailwind", "sass", "jquery",
    "node", "express", "django", "flask", "spring", "mysql", "postgresql", "mongodb",
    "oracle", "sqlserver", "redis", "android", "ios", "flutter", "reactnative", "xamarin",
    "tensorflow", "pytorch", "pandas", "numpy", "scikit-learn", "keras", "matplotlib",
    "seaborn", "opencv", "nlp", "data science", "machine learning", "deep learning",
    "docker", "kubernetes", "aws", "azure", "gcp", "jenkins", "git", "github", "ci/cd",
    "linux", "bash", "shell", "vim", "jira", "agile", "scrum", "oop", "rest", "graphql",
    "api", "mvc", "unit testing", "pytest", "figma", "adobe xd", "photoshop", "illustrator",
    "ux", "ui", "tcp", "udp", "firewall", "cybersecurity", "encryption", "vpn", "ssl",
    "networking", "gitlab", "bitbucket", "docker-compose", "ansible", "terraform",
    "powershell", "mongodb atlas", "sqlalchemy", "hadoop", "spark"
}

def pdf_reader(file_path):
    try:
        text = extract_text(file_path)
        return text if text.strip() else ""
    except PDFSyntaxError:
        st.error("⚠️ Unable to read PDF. File may be corrupted.")
        return ""
    except Exception as e:
        st.error(f"⚠️ Error reading PDF: {e}")
        return ""

def extract_name(text, email=None):
    lines = text.split("\n")
    for line in lines[:10]:
        line_clean = line.strip()
        if not line_clean or line_clean.isupper():
            continue
        if email and email in line_clean:
            continue
        if re.search(r'(\+?\d{1,3}[-.\s]?)?\d{10}', line_clean):
            continue
        doc = nlp(line_clean)
        for ent in doc.ents:
            if ent.label_ == "PERSON" and (not email or ent.text not in email):
                candidate_words = ent.text.split()
                if not any(word.lower() in CS_SKILLS for word in candidate_words):
                    return ent.text.strip()
        for chunk in doc.noun_chunks:
            words = [token.text for token in chunk if token.pos_ == "PROPN" and not token.text.isupper()]
            if words:
                return " ".join(words).strip()
    if email:
        return email.split('@')[0].replace('.', ' ').title()
    return "Candidate"

def extract_resume_data(file_path):
    text = pdf_reader(file_path)
    email_match = re.search(r'[\w\.-]+@[\w\.-]+', text)
    phone_match = re.search(r'(\+?\d{1,3}[-.\s]?)?\d{10}', text)
    email = email_match.group(0) if email_match else "NA"
    phone = phone_match.group(0) if phone_match else "NA"
    name = extract_name(text, email)
    skills = list(set([token.text.lower() for token in nlp(text) if token.text.lower() in CS_SKILLS]))
    return {
        "name": name,
        "email": email,
        "mobile_number": phone,
        "no_of_pages": len(text.split("\f")),
        "skills": skills,
        "pdf_path": os.path.abspath(file_path),
        "resume_text": text  # Added for ATS scoring
    }

# ---------- Helper Functions ----------
def display_courses(courses, title):
    with st.expander(title):
        for course in courses:
            st.markdown(f"- [{course[0]}]({course[1]})")

def display_videos(videos, title):
    with st.expander(title):
        for vid in videos:
            st.markdown(f"- [Watch Video]({vid})")

def get_ats_score_color(score):
    """Return color based on ATS score"""
    if score >= 80:
        return "green"
    elif score >= 60:
        return "orange"
    else:
        return "red"

def display_ats_score(score):
    """Display ATS score with color coding"""
    color = get_ats_score_color(score)
    st.markdown(f"### ATS Score: <span style='color: {color}; font-weight: bold;'>{score}%</span>", unsafe_allow_html=True)
    
    if score >= 80:
        st.success("🎉 Excellent! Your resume is highly ATS-compatible.")
    elif score >= 60:
        st.warning("⚠️ Good, but there's room for improvement.")
    else:
        st.error("❌ Your resume needs significant improvement for ATS compatibility.")

# ---------- Streamlit UI (Enhanced with Student Auth) ----------
def main():
    st.set_page_config(page_title="Smart Resume Parser with ATS Scoring", layout="wide")

    # Initialize session states
    if "is_admin_logged_in" not in st.session_state:
        st.session_state.is_admin_logged_in = False
        st.session_state.admin_id = None
        st.session_state.admin_username = None
    
    if "is_student_logged_in" not in st.session_state:
        st.session_state.is_student_logged_in = False
        st.session_state.student_id = None
        st.session_state.student_username = None
        st.session_state.student_data = None

    st.sidebar.image(os.path.join("Logo", "logo2.png"), use_container_width=True)
    role = st.sidebar.selectbox("👤 Select your role", ["Student", "Admin"])

    create_tables()

    # ---------- Student Role (Enhanced with Login/Signup) ----------
    if role == "Student":
        
        # Check if student is logged in
        if not st.session_state.is_student_logged_in:
            auth_mode = st.sidebar.radio("Choose Action", ["Login", "Sign Up"])
            
            # Student Login
            if auth_mode == "Login":
                st.title("🔐 Student Login")
                st.markdown("---")
                
                col1, col2, col3 = st.columns([1, 2, 1])
                with col2:
                    with st.form("student_login_form"):
                        st.subheader("Welcome Back!")
                        username = st.text_input("Username or Email", placeholder="Enter your username or email")
                        password = st.text_input("Password", type="password", placeholder="Enter your password")
                        submit = st.form_submit_button("🚀 Login", use_container_width=True)
                        
                    if submit:
                        if not username or not password:
                            st.error("⚠️ Please fill in all fields")
                        else:
                            student = verify_student(username, password)
                            if student:
                                st.session_state.is_student_logged_in = True
                                st.session_state.student_id = student["id"]
                                st.session_state.student_username = student["username"]
                                st.session_state.student_data = student
                                st.success(f"✅ Welcome back, {student['full_name'] or student['username']}!")
                                st.rerun()
                            else:
                                st.error("❌ Invalid credentials. Please try again.")
            
            # Student Sign Up
            elif auth_mode == "Sign Up":
                st.title("📝 Student Registration")
                st.markdown("---")
                
                col1, col2, col3 = st.columns([1, 2, 1])
                with col2:
                    with st.form("student_signup_form"):
                        st.subheader("Create Your Account")
                        full_name = st.text_input("Full Name *", placeholder="Enter your full name")
                        username = st.text_input("Username *", placeholder="Choose a username")
                        email = st.text_input("Email *", placeholder="your.email@example.com")
                        mobile = st.text_input("Mobile Number", placeholder="+1234567890")
                        password = st.text_input("Password *", type="password", placeholder="Create a strong password")
                        confirm_password = st.text_input("Confirm Password *", type="password", placeholder="Re-enter your password")
                        submit = st.form_submit_button("✅ Create Account", use_container_width=True)
                        
                    if submit:
                        if not username or not email or not password or not full_name:
                            st.error("⚠️ Please fill in all required fields (*)")
                        elif password != confirm_password:
                            st.error("⚠️ Passwords do not match")
                        elif len(password) < 6:
                            st.error("⚠️ Password must be at least 6 characters long")
                        elif not re.match(r"[\w\.-]+@[\w\.-]+\.\w+", email):
                            st.error("⚠️ Please enter a valid email address")
                        else:
                            try:
                                student_id = insert_student(username, email, password, full_name, mobile)
                                st.success("✅ Account created successfully! Please login to continue.")
                                st.balloons()
                            except pymysql.err.IntegrityError as e:
                                if "username" in str(e):
                                    st.error("⚠️ Username already exists. Please choose another.")
                                elif "email" in str(e):
                                    st.error("⚠️ Email already registered. Please use another email or login.")
                                else:
                                    st.error(f"⚠️ Error: {e}")
                            except Exception as e:
                                st.error(f"⚠️ Error creating account: {e}")
        
        else:
            # Student is logged in - Show Dashboard
            st.sidebar.success(f"👋 Welcome, {st.session_state.student_data['full_name'] or st.session_state.student_username}")
            
            # Logout and My Applications buttons
            col1, col2 = st.sidebar.columns(2)
            with col1:
                if st.button("📋 My Applications"):
                    st.session_state.show_applications = True
            with col2:
                if st.button("🚪 Logout"):
                    st.session_state.is_student_logged_in = False
                    st.session_state.student_id = None
                    st.session_state.student_username = None
                    st.session_state.student_data = None
                    if 'selected_job' in st.session_state:
                        del st.session_state.selected_job
                    if 'show_applications' in st.session_state:
                        del st.session_state.show_applications
                    st.rerun()
            
            # Check if we should show applications
            if st.session_state.get('show_applications', False):
                st.title("📋 My Applications")
                
                if st.button("← Back to Job Listings"):
                    st.session_state.show_applications = False
                    st.rerun()
                
                applications = fetch_student_applications(st.session_state.student_id)
                
                if applications:
                    st.success(f"📊 Total Applications: {len(applications)}")
                    
                    for app in applications:
                        with st.expander(f"🏢 {app['job_title']} at {app['company_name']} - Applied on {app['created_at'].strftime('%Y-%m-%d')}"):
                            col1, col2 = st.columns([2, 1])
                            
                            with col1:
                                st.write(f"**Skills Submitted:** {app['skills']}")
                                st.write(f"**Resume Pages:** {app['pages']}")
                                st.write(f"**Email:** {app['email']}")
                                st.write(f"**Mobile:** {app['mobile']}")
                            
                            with col2:
                                # ATS Score display
                                score_color = get_ats_score_color(app['ats_score'])
                                st.markdown(f"**ATS Score:**")
                                st.markdown(f"<span style='color: {score_color}; font-weight: bold; font-size: 24px;'>{app['ats_score']}%</span>", unsafe_allow_html=True)
                                
                                if app['ats_score'] >= 80:
                                    st.success("Excellent Match! 🎉")
                                elif app['ats_score'] >= 60:
                                    st.warning("Good Match ⚠️")
                                else:
                                    st.error("Needs Improvement ❌")
                else:
                    st.info("📭 No applications yet. Start applying to jobs!")
                    if st.button("Browse Jobs"):
                        st.session_state.show_applications = False
                        st.rerun()
                
            else:
                # Show job listings
                st.title("📤 Smart Resume Analysis & ATS Scoring")
                st.markdown(f"### Welcome, {st.session_state.student_data['full_name'] or st.session_state.student_username}! 👋")

                # Show available job descriptions
                st.subheader("🏢 Available Job Opportunities")
                job_descriptions = fetch_all_active_job_descriptions()
                
                if not job_descriptions:
                    st.warning("⚠️ No job descriptions available yet. Please check back later.")
                    return
                
                # Display job descriptions in cards
                cols = st.columns(2)
                selected_job = None
                
                for idx, job in enumerate(job_descriptions):
                    col = cols[idx % 2]
                    with col:
                        with st.container():
                            # Check if already applied
                            already_applied = check_existing_application(st.session_state.student_id, job['id'])
                            
                            st.markdown(f"""
                            <div style="border: 1px solid #ddd; border-radius: 10px; padding: 15px; margin-bottom: 10px;">
                                <h4>{job['job_title']}</h4>
                                <p><strong>Company:</strong> {job['company_name'] or 'Not specified'}</p>
                                <p><strong>Posted by:</strong> {job['admin_name']}</p>
                                <p><strong>Experience:</strong> {job['experience_level'] or 'Not specified'}</p>
                                {"<p style='color: green;'><strong>✅ Already Applied</strong></p>" if already_applied else ""}
                            </div>
                            """, unsafe_allow_html=True)
                            
                            if already_applied:
                                st.info("You have already applied to this position")
                            else:
                                if st.button(f"Apply for {job['job_title']}", key=f"apply_{job['id']}"):
                                    selected_job = job
                                    st.session_state.selected_job = job

                # If a job is selected, show the application form
                if 'selected_job' in st.session_state:
                    job = st.session_state.selected_job
                    
                    # Check again if already applied
                    if check_existing_application(st.session_state.student_id, job['id']):
                        st.warning("⚠️ You have already applied to this position!")
                        if st.button("← Back to Job Listings"):
                            del st.session_state.selected_job
                            st.rerun()
                        return
                    
                    st.success(f"✅ Selected: {job['job_title']} at {job['company_name']}")
                    
                    if st.button("← Back to Job Listings"):
                        del st.session_state.selected_job
                        st.rerun()
                    
                    # Show job details
                    with st.expander("📋 View Job Description", expanded=True):
                        st.write(f"**Job Title:** {job['job_title']}")
                        st.write(f"**Company:** {job['company_name']}")
                        st.write(f"**Experience Level:** {job['experience_level']}")
                        st.write(f"**Required Skills:** {job['required_skills']}")
                        st.write("**Job Description:**")
                        st.write(job['job_description'])

                    st.subheader("📄 Upload Your Resume")
                    uploaded_file = st.file_uploader("Upload PDF only", type=["pdf"])
                    
                    if uploaded_file:
                        save_path = os.path.join("uploaded_resume.pdf")
                        with open(save_path, "wb") as f:
                            f.write(uploaded_file.getbuffer())
                        st.success("✅ Resume uploaded successfully!")
                        
                        # Extract resume data
                        resume_data = extract_resume_data(save_path)
                        resume_data['admin_id'] = job['admin_id']
                        resume_data['student_id'] = st.session_state.student_id
                        resume_data['job_description_id'] = job['id']
                        
                        # Calculate ATS score
                        ats_score = calculate_ats_score(
                            resume_data['skills'],
                            resume_data['resume_text'],
                            job['job_description'],
                            job['required_skills']
                        )
                        resume_data['ats_score'] = ats_score

                        # Show results
                        col1, col2 = st.columns([2, 1])
                        
                        with col1:
                            st.markdown("### 📊 Resume Analysis")
                            st.json({k: v for k, v in resume_data.items() if k != 'resume_text'})
                        
                        with col2:
                            display_ats_score(ats_score)
                            
                            # ATS improvement suggestions
                            st.markdown("### 💡 Improvement Tips")
                            if ats_score < 80:
                                st.write("- Add more relevant keywords from job description")
                                st.write("- Include missing required skills")
                                st.write("- Improve resume structure")
                                if job['required_skills']:
                                    missing_skills = set(job['required_skills'].split(',')) - set(resume_data['skills'])
                                    if missing_skills:
                                        st.write(f"- Consider adding: {', '.join(list(missing_skills)[:5])}")

                        # Save to database
                        insert_resume(resume_data)
                        st.success("💾 Resume analysis saved!")
                        st.balloons()

                        # Resources section
                        st.markdown("### 📚 Recommended Resources")
                        tab1, tab2, tab3 = st.tabs(["Courses", "Resume Help", "Interview Prep"])
                        with tab1:
                            display_courses(ds_course, "💻 Data Science")
                            display_courses(web_course, "🌐 Web Development")
                            display_courses(android_course, "📱 Android")
                            display_courses(ios_course, "🍏 iOS")
                            display_courses(uiux_course, "🎨 UI/UX Design")
                        with tab2:
                            display_videos(resume_videos, "📄 Resume Making Videos")
                        with tab3:
                            display_videos(interview_videos, "💼 Interview Preparation Videos")

    # ---------- Admin Role (Same as before) ----------
    elif role == "Admin":
        auth_mode = st.sidebar.radio("Choose Action", ["Login", "Register"])

        if not st.session_state.is_admin_logged_in:
            # Login
            if auth_mode == "Login":
                st.sidebar.subheader("🔑 Admin Login")
                with st.sidebar.form("login_form"):
                    username = st.text_input("Username")
                    password = st.text_input("Password", type="password")
                    submit = st.form_submit_button("Login")
                if submit:
                    admin = verify_admin(username, password)
                    if admin:
                        st.session_state.is_admin_logged_in = True
                        st.session_state.admin_id = admin["id"]
                        st.session_state.admin_username = admin["username"]
                        st.success(f"Welcome back, {admin['username']}!")
                        st.rerun()
                    else:
                        st.error("❌ Invalid credentials")

            # Register
            elif auth_mode == "Register":
                st.sidebar.subheader("🆕 Register New Admin")
                with st.sidebar.form("register_form"):
                    username = st.text_input("New Username")
                    password = st.text_input("New Password", type="password")
                    confirm = st.text_input("Confirm Password", type="password")
                    submit = st.form_submit_button("Register")
                if submit:
                    if not username or not password:
                        st.error("⚠️ Username and password required")
                    elif password != confirm:
                        st.error("⚠️ Passwords do not match")
                    else:
                        try:
                            insert_admin(username, password)
                            st.success("✅ Admin registered successfully. You can login now.")
                        except pymysql.err.IntegrityError:
                            st.error("⚠️ Username already exists")
                        except Exception as e:
                            st.error(f"⚠️ Error: {e}")

        else:
            # Admin Dashboard
            st.sidebar.success(f"Logged in as {st.session_state.admin_username}")
            if st.sidebar.button("Logout"):
                st.session_state.is_admin_logged_in = False
                st.session_state.admin_id = None
                st.session_state.admin_username = None
                st.rerun()

            st.header(f"👩‍💼 Admin Dashboard — {st.session_state.admin_username}")

            # Tabs for different admin functions
            tab1, tab2, tab3 = st.tabs(["📋 Job Management", "📄 Resume Reviews", "📊 Analytics"])

            # Job Management Tab
            with tab1:
                st.subheader("Job Description Management")
                
                # Add new job description
                with st.expander("➕ Add New Job Description"):
                    with st.form("add_job_form"):
                        job_title = st.text_input("Job Title *", placeholder="e.g., Software Engineer")
                        company_name = st.text_input("Company Name", placeholder="e.g., Tech Corp")
                        experience_level = st.selectbox("Experience Level", 
                                                      ["Fresher", "1-3 years", "3-5 years", "5+ years"])
                        required_skills = st.text_area("Required Skills (comma-separated) *", 
                                                     placeholder="e.g., Python, React, SQL, Git")
                        job_description = st.text_area("Job Description *", height=200,
                                                     placeholder="Detailed job description...")
                        
                        if st.form_submit_button("Add Job Description"):
                            if job_title and job_description and required_skills:
                                try:
                                    job_id = insert_job_description(
                                        st.session_state.admin_id, job_title, company_name, 
                                        job_description, required_skills, experience_level
                                    )
                                    st.success(f"✅ Job description added successfully! (ID: {job_id})")
                                    st.rerun()
                                except Exception as e:
                                    st.error(f"❌ Error adding job description: {e}")
                            else:
                                st.error("⚠️ Please fill all required fields")

                # Display existing job descriptions
                st.subheader("Your Job Descriptions")
                jobs = fetch_job_descriptions_by_admin(st.session_state.admin_id)
                
                if jobs:
                    for job in jobs:
                        with st.expander(f"🏢 {job['job_title']} - {job['company_name']} ({job['created_at'].strftime('%Y-%m-%d')})"):
                            col1, col2 = st.columns([3, 1])
                            with col1:
                                st.write(f"**Experience:** {job['experience_level']}")
                                st.write(f"**Required Skills:** {job['required_skills']}")
                                st.write(f"**Description:** {job['job_description'][:200]}...")
                                st.write(f"**Status:** {'🟢 Active' if job['is_active'] else '🔴 Inactive'}")
                            
                            with col2:
                                if job['is_active']:
                                    if st.button("Deactivate", key=f"deact_{job['id']}"):
                                        update_job_description_status(job['id'], False)
                                        st.rerun()
                                else:
                                    if st.button("Activate", key=f"act_{job['id']}"):
                                        update_job_description_status(job['id'], True)
                                        st.rerun()
                else:
                    st.info("No job descriptions created yet.")

            # Resume Reviews Tab
            with tab2:
                st.subheader("Resume Reviews & ATS Scores")
                rows = fetch_resumes_by_admin(st.session_state.admin_id)
                
                if rows:
                    # Summary stats
                    col1, col2, col3, col4 = st.columns(4)
                    with col1:
                        st.metric("Total Resumes", len(rows))
                    with col2:
                        avg_score = sum(row['ats_score'] for row in rows) / len(rows)
                        st.metric("Avg ATS Score", f"{avg_score:.1f}%")
                    with col3:
                        high_scores = sum(1 for row in rows if row['ats_score'] >= 80)
                        st.metric("High Scores (80%+)", high_scores)
                    with col4:
                        low_scores = sum(1 for row in rows if row['ats_score'] < 60)
                        st.metric("Low Scores (<60%)", low_scores)
                    
                    st.markdown("---")
                    
                    # Resume list
                    for row in rows:
                        with st.expander(f"👤 {row['name']} — {row['email']} — ATS: {row['ats_score']}%"):
                            col1, col2 = st.columns([2, 1])
                            
                            with col1:
                                st.write(f"**Student:** {row.get('student_name') or row.get('student_username') or 'N/A'}")
                                st.write(f"**Applied for:** {row['job_title']} at {row['company_name']}")
                                st.write(f"**Contact:** {row['mobile']}")
                                st.write(f"**Skills:** {row['skills']}")
                                st.write(f"**Pages:** {row['pages']}")
                                st.write(f"**Applied on:** {row['created_at'].strftime('%Y-%m-%d %H:%M')}")
                            
                            with col2:
                                # ATS Score with color
                                score_color = get_ats_score_color(row['ats_score'])
                                st.markdown(f"**ATS Score:** <span style='color: {score_color}; font-weight: bold; font-size: 18px;'>{row['ats_score']}%</span>", unsafe_allow_html=True)
                                
                                # Download resume
                                if row['pdf_path'] and os.path.exists(row['pdf_path']):
                                    with open(row['pdf_path'], "rb") as pdf_file:
                                        st.download_button(
                                            label="⬇️ Download Resume",
                                            data=pdf_file,
                                            file_name=f"{row['name']}_resume.pdf",
                                            mime="application/pdf",
                                            key=f"download_{row['id']}"
                                        )
                                else:
                                    st.warning("⚠️ PDF not found")
                else:
                    st.info("No resumes submitted yet.")

            # Analytics Tab
            with tab3:
                st.subheader("📊 Analytics Dashboard")
                rows = fetch_resumes_by_admin(st.session_state.admin_id)
                jobs = fetch_job_descriptions_by_admin(st.session_state.admin_id)
                
                if rows and jobs:
                    # Create analytics
                    import matplotlib.pyplot as plt
                    import numpy as np
                    
                    # ATS Score Distribution
                    scores = [row['ats_score'] for row in rows]
                    
                    col1, col2 = st.columns(2)
                    
                    with col1:
                        st.write("**ATS Score Distribution**")
                        score_ranges = {
                            "Excellent (80-100%)": len([s for s in scores if s >= 80]),
                            "Good (60-79%)": len([s for s in scores if 60 <= s < 80]),
                            "Poor (0-59%)": len([s for s in scores if s < 60])
                        }
                        
                        for range_name, count in score_ranges.items():
                            percentage = (count / len(scores)) * 100 if scores else 0
                            st.write(f"- {range_name}: {count} ({percentage:.1f}%)")
                    
                    with col2:
                        st.write("**Applications by Job**")
                        job_applications = {}
                        for row in rows:
                            job_title = row['job_title'] or 'Unknown'
                            job_applications[job_title] = job_applications.get(job_title, 0) + 1
                        
                        for job, count in job_applications.items():
                            st.write(f"- {job}: {count} applications")
                    
                    # Recent activity
                    st.write("**Recent Applications**")
                    recent_rows = sorted(rows, key=lambda x: x['created_at'], reverse=True)[:5]
                    for row in recent_rows:
                        st.write(f"- {row['name']} applied for {row['job_title']} (Score: {row['ats_score']}%)")
                
                else:
                    st.info("No data available for analytics yet.")

# ---------- Run App ----------
if __name__ == "__main__":
    main()