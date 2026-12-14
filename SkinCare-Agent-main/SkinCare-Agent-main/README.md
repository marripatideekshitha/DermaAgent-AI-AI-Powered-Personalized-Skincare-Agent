# 🌿 SkinCare Agent (AI SkinCare Advisor)

An intelligent, full-stack AI skincare consultation and diagnostic web application built with **Django**, **OpenCV**, and **Generative AI** (Gemini / OpenAI). 

SkinCare Agent evaluates face images in real-time, validates image quality and facial clarity, runs computer vision diagnostics to generate visual heatmaps, and provides tailored skincare routines and product recommendations.

---

## ✨ Features

- 📸 **Camera & File Upload**: Real-time webcam capture or photo upload with client-side preview.
- 🔍 **Strict Image Quality Validation**: Validates image brightness, exposure, blur (Laplacian variance), and facial clarity before processing.
- 🧠 **Multi-Model AI Diagnosis**: Uses Generative AI (Google Gemini / OpenAI) to analyze skin concerns (acne, hyperpigmentation, redness, dryness, pores, etc.).
- 🗺️ **Computer Vision Diagnostic Overlays**: Generates dynamic heatmaps and pinpoint coordinate markers for detected blemishes and skin zones using OpenCV and NumPy.
- 🧴 **Personalized Regimen & Recommendations**:
  - Step-by-step Morning (AM) & Evening (PM) routines.
  - Active ingredient suggestions (e.g., Niacinamide, Salicylic Acid, Retinoids, Hyaluronic Acid).
  - Product recommendations tailored to user skin type and concerns.
  - Dietary and lifestyle suggestions for long-term skin health.
- 📊 **Admin / API Inspection Dashboard**:
  - Interactive telemetry dashboard accessible at `/api/`.
  - Live inspection of latency, detected faces, prompt audits, and API logs.
  - REST API endpoint for headless integration.

---

## 🏗️ Project Structure

```text
SkinCare-Agent/
├── skincare_ai/
│   ├── analyzer/                  # Core application
│   │   ├── ai_service.py          # AI integration, CV diagnostics & validation
│   │   ├── views.py               # Views & API controllers
│   │   ├── urls.py                # App routing
│   │   ├── static/analyzer/       # CSS, JS, and styling assets
│   │   └── templates/analyzer/    # HTML templates (Home, Upload, Results, API Dashboard)
│   ├── skincare_ai/               # Django project configuration
│   │   ├── settings.py
│   │   ├── urls.py
│   │   ├── wsgi.py
│   │   └── asgi.py
│   ├── manage.py
│   ├── requirements.txt
│   └── .env.example
├── .gitignore
└── README.md
```

---

## 🚀 Getting Started

### 1. Prerequisites
- Python 3.10+
- Git

### 2. Clone the Repository
```bash
git clone https://github.com/charankumarmuppala/SkinCare-Agent.git
cd SkinCare-Agent/skincare_ai
```

### 3. Create a Virtual Environment
```bash
# Windows
python -m venv venv
venv\Scripts\activate

# macOS / Linux
python3 -m venv venv
source venv/bin/activate
```

### 4. Install Dependencies
```bash
pip install -r requirements.txt
```

### 5. Configure Environment Variables
Create a `.env` file in the `skincare_ai/` directory (or copy from `.env.example`):
```bash
cp .env.example .env
```
Add your API key inside `.env`:
```ini
AI_API_KEY=your_gemini_or_openai_api_key_here
```

### 6. Run Migrations & Start Server
```bash
python manage.py migrate
python manage.py runserver
```

Open your browser at `http://127.0.0.1:8000/`.

---

## 📡 API Endpoints

- **`GET /`** — Landing page
- **`GET /upload/`** — Image upload & skin consultation form
- **`POST /upload/`** — Submit image and preferences for full AI analysis
- **`GET /api/`** — Admin inspection & telemetry dashboard
- **`POST /api/`** — Headless JSON REST API for skin analysis

---

## 🔒 Security
- Sensitive files such as `.env` and SQLite database files (`db.sqlite3`) are ignored in `.gitignore`.
- Never commit active API keys to public repositories.

---

## 📄 License
This project is open-source under the MIT License.
