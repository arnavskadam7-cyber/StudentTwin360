# StudentTwin360 🎓

### AI-Powered Student Digital Twin & Academic Intelligence Platform

![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)
![Machine Learning](https://img.shields.io/badge/Machine%20Learning-Orange)
![Generative AI](https://img.shields.io/badge/Generative%20AI-4285F4)
![RAG](https://img.shields.io/badge/RAG-8A2BE2)
![Status](https://img.shields.io/badge/Status-In%20Development-yellow)

## 📌 Project Overview

StudentTwin360 is an AI-powered academic intelligence platform designed to create a digital representation of a student's academic journey.

The platform combines Data Engineering, Machine Learning, Predictive Analytics, Retrieval-Augmented Generation (RAG), and Academic Automation to support students and faculty through intelligent insights and personalized academic assistance.

## 🎯 Problem Statement

Educational institutions often manage academic records, attendance, assignments, learning resources, and student performance across disconnected systems.

StudentTwin360 aims to unify academic information, identify at-risk students, provide personalized learning assistance, and reduce repetitive academic tasks.

## 🚀 Core Features

### Data Engineering
- Data extraction, transformation and preprocessing
- OULAD dataset integration
- Missing value and duplicate handling
- Primary and foreign key validation
- Automated data quality reporting
- PostgreSQL database integration

### Machine Learning & Predictive Analytics
- Academic risk prediction
- Student performance analysis
- Feature engineering
- Multiple model evaluation and comparison
- Feature importance analysis
- Early identification of academically at-risk students

### Generative AI & RAG
- Gemini-powered AI assistant
- PDF-based question answering
- Multi-document retrieval
- Semantic search
- Vector-based information retrieval
- Subject-specific academic assistance
- Context-aware conversations

### Student Portal
- Personalized academic dashboard
- Academic performance monitoring
- Learning resource assistance
- AI-powered study assistant
- Academic risk insights

### Faculty Portal
- Student performance monitoring
- Academic evaluation workflows
- Marks management
- Feedback and review assistance

## 🔮 Planned Enhancements

- Microsoft Teams integration using Microsoft Graph API
- Institutional ERP integration
- Automated answer sheet evaluation
- Automated assignment assessment
- KT alerts and academic notifications
- Advanced personalized learning recommendations

## 🏗️ System Architecture

```mermaid
flowchart TD
    A[Academic Data Sources] --> B[Data Engineering Pipeline]
    B --> C[Data Cleaning and Validation]
    C --> D[Database Layer]
    D --> E[Machine Learning Engine]
    D --> F[Academic Information Retrieval]
    G[Learning Documents] --> F
    F --> H[RAG and Gemini AI]
    E --> I[Application Layer]
    H --> I
    I --> J[Student Portal]
    I --> K[Faculty Portal]
```

## 🛠️ Technology Stack

| Domain | Technologies |
|---|---|
| Programming | Python, JavaScript |
| Frontend | HTML, CSS, JavaScript |
| Database | PostgreSQL, SQLite |
| Data Engineering | Pandas, NumPy |
| Machine Learning | Scikit-learn, XGBoost |
| Generative AI | Google Gemini |
| AI Architecture | RAG, Semantic Search |
| Document Processing | PyPDF |
| Version Control | Git, GitHub |
| Development Environment | VS Code |

## 📂 Repository Structure

```text
StudentTwin360/
├── TwinSprint/
│   ├── Twin360/
│   ├── README.md
│   ├── requirements.txt
│   └── Application modules
├── data_pipeline/
│   ├── Data cleaning scripts
│   ├── Data validation scripts
│   └── Data quality reporting
├── database/
│   └── connection.py
├── .gitignore
├── requirements.txt
└── README.md
```

## 📊 Dataset

The project uses the Open University Learning Analytics Dataset (OULAD) for academic data analysis and machine learning experimentation.

Dataset source:
https://analyse.kmi.open.ac.uk/open_dataset

## ⚙️ Getting Started

### Clone the repository

```bash
git clone https://github.com/arnavskadam7-cyber/StudentTwin360.git
cd StudentTwin360
```

### Create a virtual environment

```bash
python -m venv .venv
```

### Activate the virtual environment (Windows)

```bash
.venv\Scripts\activate
```

### Install dependencies

```bash
pip install -r requirements.txt
```

Configure the required database credentials and AI API keys using environment variables.

Refer to the README files inside the TwinSprint directory for application-specific setup.

Local databases, private datasets and trained model artifacts are excluded from the repository. Additional setup may be required to run the complete application.

## 🔐 Data Privacy & Security

- Environment-based credential configuration
- Exclusion of local database files
- Exclusion of private academic documents
- Separation of application code and sensitive data

## 🎓 Academic Information

- **Project:** StudentTwin360
- **Category:** Final Year Capstone Project
- **Specialization:** Honors in Next Generation Artificial Intelligence
- **Institution:** Vidyalankar Institute of Technology, Mumbai
- **Department:** Electronics and Computer Science
- **Graduation Year:** 2027

## 👨‍💻 Developer

**Arnav Kadam**

Final Year Electronics and Computer Science Engineering Student

Areas of Interest:
- Data Engineering
- Data Analytics
- Data Science
- Machine Learning
- Generative AI
- AI Automation
- Software Development

GitHub: https://github.com/arnavskadam7-cyber

## 📈 Project Status

🚧 Actively under development.

StudentTwin360 is an academic research and engineering initiative focused on building an intelligent, data-driven educational ecosystem.

---

**StudentTwin360 — Transforming Academic Data into Intelligent Academic Decisions.**
## 📸 Application Screenshots

![Application Preview 1](screenshots/Screenshot%20%28377%29.png)

![Application Preview 2](screenshots/Screenshot%20%28378%29.png)

![Application Preview 3](screenshots/Screenshot%20%28379%29.png)

![Application Preview 4](screenshots/Screenshot%20%28380%29.png)

![Application Preview 5](screenshots/Screenshot%20%28381%29.png)

![Application Preview 6](screenshots/Screenshot%20%28382%29.png)

![Application Preview 7](screenshots/Screenshot%20%28383%29.png)

![Application Preview 8](screenshots/Screenshot%20%28384%29.png)

![Application Preview 9](screenshots/Screenshot%20%28385%29.png)

![Application Preview 10](screenshots/Screenshot%20%28386%29.png)

![Application Preview 11](screenshots/Screenshot%20%28387%29.png)

