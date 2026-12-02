"""
Synthetic VIT Vellore Seed Data Generator.
All user accounts, projects, and activity records created here are CLEARLY MARKED
with is_synthetic_seed = 1 for demonstration and testing only. No real student data is stored.
Institutional taxonomy (17 schools, 13 research centres) reflects verified public VIT Vellore records.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.app.database import atomic_write, db_session, run_migrations
from backend.app.security import hash_password, utc_now_iso

# All 17 Verified Official VIT Vellore Academic Schools
VIT_VELLORE_SCHOOLS = [
    ("SAS", "School of Advanced Sciences"),
    ("SBST", "School of Bio Sciences and Technology"),
    ("SCE", "School of Civil Engineering"),
    ("SCHEME", "School of Chemical Engineering"),
    ("SCOPE", "School of Computer Science and Engineering"),
    ("SCORE", "School of Computer Science Engineering and Information Systems"),
    ("SELECT", "School of Electrical Engineering"),
    ("SENSE", "School of Electronics Engineering"),
    ("SHINE", "School of Healthcare Science and Engineering"),
    ("SMEC", "School of Mechanical Engineering"),
    ("SSL", "School of Social Sciences and Languages"),
    ("HOT", "School of Hotel and Tourism Management"),
    ("VAIAL", "VIT School of Agricultural Innovations and Advanced Learning"),
    ("VITBS", "VIT Business School"),
    ("VSIGN", "VIT School of Design"),
    ("VSMART", "VIT School of Media, Arts and Technology"),
    ("VSPARC", "School of Architecture"),
]

# Verified VIT Vellore Degree Programme Codes
VIT_PROGRAMMES = [
    ("SCOPE", "BCE", "B.Tech. Computer Science and Engineering", "UG", 4),
    ("SCORE", "BIT", "B.Tech. Information Technology", "UG", 4),
    ("SCORE", "MIS", "Integrated M.Tech. Software Engineering", "INTEGRATED", 5),
    ("SCOPE", "MID", "Integrated M.Tech. CSE (Data Science)", "INTEGRATED", 5),
    ("SENSE", "BEC", "B.Tech. Electronics and Communication Engineering", "UG", 4),
    ("SELECT", "BEE", "B.Tech. Electrical and Electronics Engineering", "UG", 4),
    ("SMEC", "BME", "B.Tech. Mechanical Engineering", "UG", 4),
    ("SCHEME", "BCM", "B.Tech. Chemical Engineering", "UG", 4),
    ("SBST", "BBT", "B.Tech. Biotechnology", "UG", 4),
    ("SBST", "MSI", "Integrated M.Sc. Biotechnology", "INTEGRATED", 5),
    ("SCE", "BCL", "B.Tech. Civil Engineering", "UG", 4),
    ("VITBS", "MBA", "Master of Business Administration", "PG", 2),
    ("VITBS", "BBA", "Bachelor of Business Administration", "UG", 3),
    ("VSIGN", "BDS", "B.Des. Industrial Design", "UG", 4),
    ("VSPARC", "BAR", "B.Arch. Architecture", "UG", 5),
    ("SAS", "MDS", "M.Sc. Data Science", "PG", 2),
    ("SCOPE", "PHD", "Ph.D. Research Programme", "PHD", 4),
]

# All 13 Verified Official VIT Vellore Research Centres + VIT-TBI
VIT_RESEARCH_CENTRES = [
    ("ARC", "Automotive Research Centre", "Powertrain, EV systems, autonomous vehicles", "https://vit.ac.in/research/centers-list"),
    ("CFM", "Centre for Functional Materials", "Smart nanomaterials, sensors, energy storage", "https://vit.ac.in/research/centers-list"),
    ("CNBT", "Centre for NanoBiotechnology", "Nanomedicine, biosensors, drug delivery", "https://vit.ac.in/research/centers-list"),
    ("CO2", "CO2 Research and Green Technologies Centre", "Carbon capture, clean fuels, green processes", "https://vit.ac.in/research/centers-list"),
    ("CBCMT", "Centre for Biomaterials, Cellular and Molecular Theranostics", "Biomaterials, diagnostics, tissue engineering", "https://vit.ac.in/research/centers-list"),
    ("CNET", "Centre for Net Zero Technologies", "Renewable microgrids, decarbonization", "https://vit.ac.in/research/centers-list"),
    ("CCE", "Centre for Clean Environment", "Water remediation, environmental engineering", "https://vit.ac.in/research/centers-list"),
    ("CIMR", "Centre for Innovative Manufacturing Research", "Additive manufacturing, Industry 4.0, robotics", "https://vit.ac.in/research/centers-list"),
    ("CNR", "Centre for Nanotechnology Research", "MEMS, nanoelectronics, thin films", "https://vit.ac.in/research/centers-list"),
    ("CBST", "Centre for Bio Separation Technology", "Downstream bioprocessing, chromatography", "https://vit.ac.in/research/centers-list"),
    ("CDMM", "Centre for Disaster Mitigation and Management", "Remote sensing, GIS, hazard modelling", "https://vit.ac.in/research/centers-list"),
    ("C-FAIR", "Centre for Artificial Intelligence Research", "Applied AI, computer vision, trustworthy ML", "https://vit.ac.in/research/centers-list"),
    ("V-SPACE", "VIT Semiconductor Prototyping, Assembly, Characterization & Engineering Centre", "VLSI prototyping, SMT lines, commercial PCB assembly", "https://vit.ac.in/vspace"),
    ("VIT-TBI", "VIT Technology Business Incubator", "Student & faculty deep-tech startup incubation (DST/BIRAC/MeitY)", "https://vit.ac.in/si-2022-23-sdg7-assistance-to-low-carbon-innovation"),
]

SKILLS_SEED = [
    ("Python", "TECHNICAL"), ("PyTorch", "TECHNICAL"), ("Computer Vision", "TECHNICAL"),
    ("FastAPI", "TECHNICAL"), ("PostgreSQL", "TECHNICAL"), ("React", "TECHNICAL"),
    ("TypeScript", "TECHNICAL"), ("Embedded C", "TECHNICAL"), ("STM32 / ESP32", "TECHNICAL"),
    ("PCB Design", "TECHNICAL"), ("VLSI / Verilog", "TECHNICAL"), ("SolidWorks / CAD", "TECHNICAL"),
    ("ANSYS FEA", "TECHNICAL"), ("ROS2", "TECHNICAL"), ("Chemical Compound Analysis", "DOMAIN"),
    ("Laboratory Procedures", "DOMAIN"), ("Dataset Validation", "RESEARCH"), ("Bioinformatics", "DOMAIN"),
    ("Molecular Docking", "DOMAIN"), ("CRISPR / Wet Lab", "DOMAIN"), ("Financial Modeling", "DOMAIN"),
    ("Market Research", "NON_TECHNICAL"), ("UI/UX Design", "NON_TECHNICAL"), ("Figma", "TOOL"),
    ("Scientific Writing", "RESEARCH"), ("Literature Review", "RESEARCH"), ("Docker", "TOOL"),
    ("Git & GitHub", "TOOL"), ("Product Management", "NON_TECHNICAL"), ("Statistical Analysis", "RESEARCH"),
]


def seed_database(db_path: str | None = None) -> None:
    run_migrations(db_path)
    demo_pw = hash_password("DemoPass@2026")
    now = utc_now_iso()

    with db_session(db_path) as conn:
        if conn.execute("SELECT COUNT(*) FROM users WHERE is_synthetic_seed = 1").fetchone()[0] > 0:
            print("Database already contains synthetic seed data; skipping duplicate seed.")
            return

        with atomic_write(conn):
            school_ids = {}
            for code, name in VIT_VELLORE_SCHOOLS:
                conn.execute("INSERT OR IGNORE INTO academic_schools (code, name) VALUES (?, ?)", (code, name))
                school_ids[code] = conn.execute("SELECT id FROM academic_schools WHERE code = ?", (code,)).fetchone()["id"]

            prog_ids = {}
            for sc_code, pcode, pname, lvl, dur in VIT_PROGRAMMES:
                conn.execute(
                    "INSERT OR IGNORE INTO degree_programmes (school_id, code, name, level, duration_years) VALUES (?, ?, ?, ?, ?)",
                    (school_ids[sc_code], pcode, pname, lvl, dur),
                )
                prog_ids[pcode] = conn.execute("SELECT id FROM degree_programmes WHERE code = ?", (pcode,)).fetchone()["id"]

            centre_ids = {}
            for code, name, focus, url in VIT_RESEARCH_CENTRES:
                conn.execute(
                    "INSERT OR IGNORE INTO research_centres (code, name, focus_area, website_url) VALUES (?, ?, ?, ?)",
                    (code, name, focus, url),
                )
                centre_ids[code] = conn.execute("SELECT id FROM research_centres WHERE code = ?", (code,)).fetchone()["id"]

            skill_ids = {}
            for sname, scat in SKILLS_SEED:
                conn.execute("INSERT OR IGNORE INTO skills (name, category) VALUES (?, ?)", (sname, scat))
                skill_ids[sname] = conn.execute("SELECT id FROM skills WHERE name = ?", (sname,)).fetchone()["id"]

            # 12 Clearly Labeled Synthetic Demo Accounts covering all 8 roles
            demo_users = [
                # (key, email, name, role, reg_no, school, prog, yr, grad, verif, headline, bio, skills, interests, hours)
                ("cs_student", "aarav.sharma2023@vitstudent.ac.in", "Aarav Sharma [Demo]", "UG_STUDENT", "23BCE0142", "SCOPE", "BCE", 3, 2027, "ADMIN_VERIFIED",
                 "3rd Year B.Tech CSE — Computer Vision & Backend Systems",
                 "Building applied ML pipelines and looking to collaborate with Chemical Engineering and Biotech peers on real lab datasets.",
                 ["Python", "PyTorch", "Computer Vision", "FastAPI", "PostgreSQL", "Git & GitHub"],
                 ["AI for Scientific Discovery", "Medical Imaging", "Interdisciplinary ML"], 10),
                ("chem_student", "ananya.iyer2023@vitstudent.ac.in", "Ananya Iyer [Demo]", "UG_STUDENT", "23BCM0084", "SCHEME", "BCM", 3, 2027, "ADMIN_VERIFIED",
                 "B.Tech Chemical Engineering — Process Safety & Spectroscopy",
                 "Experienced in laboratory compound synthesis, FTIR/spectroscopy validation, and green chemical processes.",
                 ["Chemical Compound Analysis", "Laboratory Procedures", "Dataset Validation", "Literature Review", "Scientific Writing"],
                 ["Green Chemistry", "AI-assisted Compound Screening", "CO2 Capture"], 8),
                ("biotech_student", "rohan.menon2024@vitstudent.ac.in", "Rohan Menon [Demo]", "UG_STUDENT", "24BBT0119", "SBST", "BBT", 2, 2028, "EMAIL_ONLY",
                 "B.Tech Biotechnology — Molecular Docking & Wet Lab",
                 "Seeking AI/ML and software collaborators to automate antimicrobial peptide screening for our Innovative Design Project.",
                 ["Bioinformatics", "Molecular Docking", "CRISPR / Wet Lab", "Python", "Scientific Writing"],
                 ["Computational Biology", "Biosensors", "Drug Discovery"], 8),
                ("mech_student", "karthik.rajan2023@vitstudent.ac.in", "Karthik Rajan [Demo]", "UG_STUDENT", "23BME0215", "SMEC", "BME", 3, 2027, "ADMIN_VERIFIED",
                 "B.Tech Mechanical Engineering — CAD, FEA & Autonomous Rovers",
                 "Designing lightweight robotic chassis in SolidWorks/ANSYS; eager to partner with SENSE electronics and SCOPE autonomy teams.",
                 ["SolidWorks / CAD", "ANSYS FEA", "ROS2", "Embedded C"],
                 ["Autonomous Robotics", "Smart Mobility", "Mechatronics"], 12),
                ("ece_student", "meera.nair2023@vitstudent.ac.in", "Meera Nair [Demo]", "UG_STUDENT", "23BEC0318", "SENSE", "BEC", 3, 2027, "ADMIN_VERIFIED",
                 "B.Tech ECE — Embedded Firmware, STM32 & PCB Prototyping",
                 "Working on low-power IoT sensor nodes and custom PCB layouts; excited about V-SPACE semiconductor prototyping.",
                 ["Embedded C", "STM32 / ESP32", "PCB Design", "VLSI / Verilog", "Python"],
                 ["Edge IoT", "Semiconductor Prototyping", "Wearable Health Sensors"], 10),
                ("design_student", "diya.kapoor2024@vitstudent.ac.in", "Diya Kapoor [Demo]", "UG_STUDENT", "24BDS0041", "VSIGN", "BDS", 2, 2028, "ADMIN_VERIFIED",
                 "B.Des. Industrial & UI/UX Design — Accessible Systems",
                 "Designing human-centered interfaces and ergonomic hardware enclosures for hackathons and interdisciplinary startups.",
                 ["UI/UX Design", "Figma", "Product Management", "Market Research"],
                 ["WCAG Accessibility", "Civic Tech", "Hardware UX"], 10),
                ("mba_student", "vikram.patel2025@vitstudent.ac.in", "Vikram Patel [Demo]", "PG_STUDENT", "25MBA0052", "VITBS", "MBA", 2, 2027, "ADMIN_VERIFIED",
                 "MBA Business Analytics — FinTech & Startup Validation",
                 "Leading market validation and financial modeling for a campus agri-fintech venture; seeking full-stack developers.",
                 ["Financial Modeling", "Market Research", "Product Management", "Statistical Analysis"],
                 ["FinTech Analytics", "VIT-TBI Venture Creation", "AgriTech"], 10),
                ("phd_scholar", "priya.venkat2022@vitstudent.ac.in", "Priya Venkatesh [Demo]", "PHD_SCHOLAR", "22PHD0194", "SBST", "PHD", 4, 2027, "ADMIN_VERIFIED",
                 "Ph.D. Research Scholar (CNBT) — Nanobiosensors & Diagnostics",
                 "Recruiting undergraduate research assistants from SENSE and SCOPE for a point-of-care biosensor device.",
                 ["Bioinformatics", "Laboratory Procedures", "Scientific Writing", "Literature Review", "Dataset Validation"],
                 ["Point-of-Care Diagnostics", "Nanobiotechnology", "Biomedical Signal Processing"], 15),
                ("faculty_cfair", "dr.suresh.kumar@vit.ac.in", "Dr. Suresh Kumar [Demo]", "FACULTY", "FAC1042", "SCOPE", None, None, None, "ADMIN_VERIFIED",
                 "Professor, SCOPE & Centre for AI Research (C-FAIR)",
                 "Leading DST-funded research on trustworthy computer vision for healthcare and chemical spectroscopy.",
                 ["PyTorch", "Computer Vision", "Scientific Writing"],
                 ["Trustworthy AI", "Healthcare ML", "Multimodal Spectroscopy"], 6),
                ("faculty_vspace", "dr.lakshmi.narayanan@vit.ac.in", "Dr. Lakshmi Narayanan [Demo]", "FACULTY", "FAC1188", "SENSE", None, None, None, "ADMIN_VERIFIED",
                 "Associate Professor, SENSE & V-SPACE Semiconductor Centre",
                 "Supervising undergraduate and postgraduate teams on FPGA/VLSI prototyping and smart sensor PCBs.",
                 ["VLSI / Verilog", "PCB Design", "STM32 / ESP32"],
                 ["Semiconductor Prototyping", "Embedded Biomedical Sensors", "Edge AI Hardware"], 6),
                ("dept_admin", "hod.scope.demo@vit.ac.in", "Dept. Admin — SCOPE [Demo]", "DEPT_ADMIN", "EMP2001", "SCOPE", None, None, None, "ADMIN_VERIFIED",
                 "Department Administrator (SCOPE)", "Manages identity reviews and school analytics.", [], [], 5),
                ("univ_admin", "admin.nexus@vit.ac.in", "University Admin [Demo]", "UNIV_ADMIN", "EMP1001", "SCOPE", None, None, None, "ADMIN_VERIFIED",
                 "University Platform Administrator", "Oversees governance, DPDP compliance, and platform analytics.", [], [], 5),
                ("moderator", "mod.safety@vit.ac.in", "Safety Moderator [Demo]", "MODERATOR", "EMP3001", "SSL", None, None, None, "ADMIN_VERIFIED",
                 "Community Trust & Safety Moderator", "Reviews reported listings and appeals.", [], [], 5),
                ("alumni_user", "neha.verma2020@vitalum.ac.in", "Neha Verma [Demo]", "ALUMNI", "20BCE0511", "SCOPE", "BCE", 4, 2024, "ADMIN_VERIFIED",
                 "VIT Vellore Alumna (2024) — ML Systems Engineer",
                 "Mentoring student Capstone and hackathon teams on production MLOps.",
                 ["Python", "Docker", "FastAPI", "PyTorch"], ["MLOps", "Mentorship"], 4),
            ]

            uids = {}
            for row in demo_users:
                key, email, name, role, reg, sc, prog, yr, grad, verif, headline, bio, sks, ints, hrs = row
                cur = conn.execute(
                    """
                    INSERT INTO users (email, password_hash, full_name, role, status, email_verified, email_verified_at, last_reverified_at, is_synthetic_seed)
                    VALUES (?, ?, ?, ?, 'ACTIVE', 1, ?, ?, 1)
                    """,
                    (email, demo_pw, name, role, now, now),
                )
                uid = cur.lastrowid
                uids[key] = uid
                conn.execute(
                    """
                    INSERT INTO institutional_identities (user_id, registration_number, school_id, programme_id, academic_year, graduation_year, verification_level, verified_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (uid, reg, school_ids.get(sc), prog_ids.get(prog) if prog else None, yr, grad, verif, now if verif == "ADMIN_VERIFIED" else None),
                )
                if role == "FACULTY":
                    rc = centre_ids["C-FAIR"] if key == "faculty_cfair" else centre_ids["V-SPACE"]
                    conn.execute(
                        """
                        INSERT INTO faculty_profiles (user_id, designation, cabin_location, research_centre_id, research_areas, lab_facilities, accepting_mentees, accepting_ra, bio)
                        VALUES (?, ?, ?, ?, ?, ?, 1, 1, ?)
                        """,
                        (
                            uid,
                            "Professor" if key == "faculty_cfair" else "Associate Professor",
                            "SJT 512-A" if key == "faculty_cfair" else "TT 304-B",
                            rc,
                            json.dumps(ints),
                            json.dumps(["GPU Compute Cluster", "Spectroscopy Dataset"] if key == "faculty_cfair" else ["V-SPACE SMT Line", "FPGA Testbench"]),
                            bio,
                        ),
                    )
                else:
                    conn.execute(
                        """
                        INSERT INTO student_profiles (user_id, headline, bio, research_interests, open_to_collaboration, availability_hours_week, preferred_categories)
                        VALUES (?, ?, ?, ?, 1, ?, ?)
                        """,
                        (uid, headline, bio, json.dumps(ints), hrs, json.dumps(["INTERDISCIPLINARY_INNOVATION", "RESEARCH_ASSISTANTSHIP", "HACKATHON"])),
                    )
                for s in sks:
                    if s in skill_ids:
                        conn.execute("INSERT OR IGNORE INTO user_skills (user_id, skill_id) VALUES (?, ?)", (uid, skill_ids[s]))
                conn.execute("INSERT INTO notification_preferences (user_id) VALUES (?)", (uid,))
                conn.execute("INSERT INTO dpdp_consents (user_id, purpose, granted) VALUES (?, 'ACADEMIC_COLLABORATION', 1)", (uid,))

            # Seed 6 Rich Interdisciplinary Projects (including the exact Chemical + AI example!)
            projects_seed = [
                {
                    "owner": "cs_student",
                    "title": "AI-Based Chemical Compound Image Classification",
                    "short_summary": "Cross-school SCOPE + SCHEME computer vision pipeline to classify chemical compound micrographs and validate lab assay datasets.",
                    "detailed_description": "We are building an explainable deep learning classifier to identify crystal structures and chemical compounds from optical microscopy images, reducing manual verification time in undergraduate labs.",
                    "problem_statement": "Manual inspection of compound micrographs in SCHEME labs is slow and error-prone across large batches.",
                    "proposed_solution": "Combine PyTorch Vision Transformers with SCHEME domain-validated labelling protocols and a FastAPI review workbench.",
                    "category": "INTERDISCIPLINARY_INNOVATION",
                    "domains": ["Computer Vision", "Chemical Engineering", "Scientific ML"],
                    "objectives": ["Curate 2,000+ validated compound images", "Train explainable Grad-CAM classifier", "Publish open benchmark paper"],
                    "deliverables": ["Validated dataset", "PyTorch model weights", "FastAPI inference service", "Research manuscript"],
                    "stage": "PROTOTYPING",
                    "team_size": 5,
                    "beginner_friendly": 0,
                    "hours": 10,
                    "duration": 16,
                    "deadline": "2027-02-28",
                    "work_mode": "HYBRID",
                    "location": "SJT & SMV Chemical Lab, VIT Vellore",
                    "lab": "Optical microscope access in SMV (SCHEME)",
                    "mentor": "faculty_cfair",
                    "endorsement": "INDEPENDENT_STUDENT",
                    "visibility": "VERIFIED_UNIVERSITY",
                    "school": "SCOPE",
                    "centre": "C-FAIR",
                    "roles": [
                        ("Chemical Engineering Specialist", "Validate compound taxonomy, laboratory imaging protocols, and dataset annotations.", 2, ["Chemical Compound Analysis", "Laboratory Procedures", "Dataset Validation"], ["SCHEME", "SAS"], "INTERMEDIATE", ["Which lab analytical techniques (FTIR/microscopy) have you used?"]),
                        ("Machine Learning Engineer", "Train and evaluate PyTorch computer vision models with Grad-CAM explainability.", 1, ["Python", "PyTorch", "Computer Vision"], ["SCOPE", "SCORE"], "INTERMEDIATE", ["Link a PyTorch or CV repo you built."]),
                        ("Backend Developer", "Build versioned FastAPI endpoints and PostgreSQL dataset review schema.", 1, ["FastAPI", "PostgreSQL", "Docker"], ["SCOPE", "SCORE"], "BEGINNER", ["Have you built REST APIs with relational databases?"]),
                        ("Research & Documentation Contributor", "Lead literature review, methodology section, and IEEE/Springer manuscript formatting.", 1, ["Literature Review", "Scientific Writing"], ["SCHEME", "SCOPE", "SBST"], "ANY", ["Have you written a technical report or survey paper?"]),
                    ],
                },
                {
                    "owner": "faculty_vspace",
                    "title": "V-SPACE Edge-AI Biosensor PCB & Firmware Platform",
                    "short_summary": "Faculty-supervised SENSE + SBST + SCOPE research assistantship developing low-power wearable electrochemical sensors at V-SPACE.",
                    "detailed_description": "Official lab research project designing a 4-layer SMT sensor board fabricated at VIT's V-SPACE facility, paired with tinyML anomaly detection for point-of-care diagnostics.",
                    "problem_statement": "Conventional lab biosensors require bulky benchtop potentiostats unsuitable for field clinics.",
                    "proposed_solution": "Miniaturized STM32 + analog front-end PCB with on-device inference and mobile telemetry.",
                    "category": "FACULTY_LED_RESEARCH",
                    "domains": ["Semiconductor Prototyping", "Biosensors", "Embedded Systems"],
                    "objectives": ["Complete 4-layer PCB layout", "Validate biosensor calibration with SBST", "Submit IEEE Sensors journal paper"],
                    "deliverables": ["Fabricated V-SPACE PCB", "STM32 firmware", "Calibration dataset"],
                    "stage": "RESEARCH_ACTIVE",
                    "team_size": 5,
                    "beginner_friendly": 0,
                    "hours": 12,
                    "duration": 24,
                    "deadline": "2027-03-15",
                    "work_mode": "IN_PERSON",
                    "location": "V-SPACE & TT Building, VIT Vellore",
                    "lab": "V-SPACE SMT Prototyping Line & CNBT Wet Lab",
                    "mentor": "faculty_vspace",
                    "endorsement": "INSTITUTION_FUNDED",
                    "visibility": "VERIFIED_UNIVERSITY",
                    "school": "SENSE",
                    "centre": "V-SPACE",
                    "roles": [
                        ("Embedded Firmware & PCB Engineer", "Design STM32 firmware and KiCad/Altium layout for V-SPACE fabrication.", 2, ["Embedded C", "STM32 / ESP32", "PCB Design"], ["SENSE", "SELECT"], "INTERMEDIATE", ["Describe any PCB or microcontroller project you completed."]),
                        ("Biomedical / Wet-Lab Research Assistant", "Run biosensor calibration assays and document biological repeatability.", 1, ["Laboratory Procedures", "Bioinformatics", "Dataset Validation"], ["SBST", "SHINE"], "BEGINNER", ["Are you available for 6 hrs/week in TT/SMV labs?"]),
                    ],
                },
                {
                    "owner": "mech_student",
                    "title": "Autonomous Campus Solar Inspection Rover (MDP / Capstone)",
                    "short_summary": "SMEC + SENSE + SCOPE interdisciplinary rover for thermal inspection of rooftop solar panels across VIT Vellore blocks.",
                    "detailed_description": "Combining a lightweight CAD-optimized rover chassis with ROS2 navigation and thermal hotspot detection.",
                    "problem_statement": "Manual rooftop inspection of campus solar arrays is hazardous and infrequent.",
                    "proposed_solution": "Modular wheeled rover with thermal camera, ESP32 motor controller, and ROS2 path planning.",
                    "category": "MULTIDISCIPLINARY_PROJECT",
                    "domains": ["Robotics", "Clean Energy", "Embedded Systems"],
                    "objectives": ["Finalize SolidWorks chassis", "Integrate ROS2 SLAM", "Field-test on GD Naidu block"],
                    "deliverables": ["Working rover prototype", "Thermal anomaly dashboard"],
                    "stage": "PROTOTYPING",
                    "team_size": 4,
                    "beginner_friendly": 1,
                    "hours": 8,
                    "duration": 14,
                    "deadline": "2027-02-20",
                    "work_mode": "IN_PERSON",
                    "location": "GDN Mechanical Workshop, VIT Vellore",
                    "lab": "GDN Fabrication Workshop",
                    "mentor": None,
                    "endorsement": "INDEPENDENT_STUDENT",
                    "visibility": "VERIFIED_UNIVERSITY",
                    "school": "SMEC",
                    "centre": "CIMR",
                    "roles": [
                        ("Electronics & Motor Control Lead", "Wire ESP32/STM32 motor drivers, battery BMS, and thermal sensor telemetry.", 1, ["Embedded C", "STM32 / ESP32", "PCB Design"], ["SENSE", "SELECT"], "BEGINNER", ["Have you worked with PWM motor controllers or LiPo BMS?"]),
                        ("ROS2 & Vision Engineer", "Implement obstacle avoidance and thermal hotspot tagging.", 1, ["Python", "ROS2", "Computer Vision"], ["SCOPE", "SCORE"], "INTERMEDIATE", ["Share any ROS2 or OpenCV experience."]),
                    ],
                },
                {
                    "owner": "mba_student",
                    "title": "KisanLedger — Agri-FinTech Credit Risk & Yield Analytics Startup",
                    "short_summary": "VIT BS + VAIAL + SCOPE student startup preparing for VIT-TBI NIDHI PRAYAS grant application.",
                    "detailed_description": "Building a multilingual smallholder credit-scoring and crop-price advisory web platform combining agricultural yield indices with financial modeling.",
                    "problem_statement": "Smallholder farmers in Vellore district lack transparent cash-flow documentation for formal micro-credit.",
                    "proposed_solution": "Mobile-first yield & ledger app with alternative credit risk scoring and Tamil/English voice summaries.",
                    "category": "STARTUP_IDEA",
                    "domains": ["FinTech", "AgriTech", "Product Development"],
                    "objectives": ["Complete 30 farmer interviews via VAIAL", "Build clickable MVP", "Pitch to VIT-TBI panel"],
                    "deliverables": ["MVP web app", "Financial risk model", "VIT-TBI grant deck"],
                    "stage": "IDEATION",
                    "team_size": 4,
                    "beginner_friendly": 1,
                    "hours": 10,
                    "duration": 20,
                    "deadline": "2027-03-01",
                    "work_mode": "HYBRID",
                    "location": "VIT-TBI / TT Building",
                    "lab": "",
                    "mentor": None,
                    "endorsement": "INDEPENDENT_STUDENT",
                    "visibility": "APPLICATION_ONLY",
                    "school": "VITBS",
                    "centre": "VIT-TBI",
                    "roles": [
                        ("Full-Stack Developer", "Build responsive web frontend and FastAPI/PostgreSQL backend.", 1, ["React", "TypeScript", "FastAPI", "PostgreSQL"], ["SCOPE", "SCORE"], "INTERMEDIATE", ["Share a deployed app or GitHub project."]),
                        ("UI/UX & Accessibility Designer", "Design low-literacy friendly mobile workflows in Figma.", 1, ["UI/UX Design", "Figma"], ["VSIGN", "VSMART"], "BEGINNER", ["Share your Figma or portfolio link."]),
                    ],
                },
                {
                    "owner": "biotech_student",
                    "title": "DeepDock-AMR — AI Screening of Antimicrobial Peptides (graVITas Hackathon)",
                    "short_summary": "SBST + SCOPE team building an open-source peptide docking & toxicity predictor for graVITas / DevJams.",
                    "detailed_description": "Rapid 36-hour hackathon sprint continuing into an Innovative Design Project to predict antimicrobial efficacy against drug-resistant pathogens.",
                    "problem_statement": "Wet-lab screening of candidate peptides is costly and slow without computational pre-filtering.",
                    "proposed_solution": "Graph/sequence ML scorer paired with clean web visualization for SBST researchers.",
                    "category": "HACKATHON",
                    "domains": ["Bioinformatics", "Machine Learning", "Healthcare"],
                    "objectives": ["Build inference prototype for DevJams", "Validate top 10 peptides against public DBAASP"],
                    "deliverables": ["Open-source GitHub repo", "Live demo"],
                    "stage": "IDEATION",
                    "team_size": 4,
                    "beginner_friendly": 1,
                    "hours": 6,
                    "duration": 6,
                    "deadline": "2027-01-30",
                    "work_mode": "HYBRID",
                    "location": "Anna Auditorium / Online",
                    "lab": "",
                    "mentor": None,
                    "endorsement": "INDEPENDENT_STUDENT",
                    "visibility": "VERIFIED_UNIVERSITY",
                    "school": "SBST",
                    "centre": "CNBT",
                    "roles": [
                        ("ML / Bioinformatics Developer", "Train sequence classifier in Python/PyTorch on public peptide datasets.", 1, ["Python", "PyTorch", "Bioinformatics"], ["SCOPE", "SAS", "SBST"], "BEGINNER", ["Have you trained any tabular or sequence ML models?"]),
                        ("Frontend & Data Viz Contributor", "Build interactive molecule/score explorer UI.", 1, ["React", "UI/UX Design", "Figma"], ["SCORE", "VSIGN", "SCOPE"], "BEGINNER", ["Share a UI project you built."]),
                    ],
                },
                {
                    "owner": "phd_scholar",
                    "title": "Point-of-Care Water Quality Nanobiosensor (Ph.D. Research Assistantship)",
                    "short_summary": "Ph.D.-led CNBT research recruiting UG/PG assistants for signal processing and field water validation around Vellore.",
                    "detailed_description": "Developing a low-cost nanomaterial sensor strip and smartphone colorimetric reader to detect heavy-metal contaminants in groundwater.",
                    "problem_statement": "Rural groundwater testing around Vellore lacks rapid, affordable heavy-metal screening.",
                    "proposed_solution": "Functionalized nanobiosensor strip + calibrated smartphone computer vision reader.",
                    "category": "RESEARCH_ASSISTANTSHIP",
                    "domains": ["Nanobiotechnology", "Clean Environment", "Computer Vision"],
                    "objectives": ["Calibrate colorimetric curves", "Collect 150 field water samples", "Co-author Q1 journal article"],
                    "deliverables": ["Smartphone CV calibration app", "Co-authored manuscript"],
                    "stage": "RESEARCH_ACTIVE",
                    "team_size": 3,
                    "beginner_friendly": 0,
                    "hours": 10,
                    "duration": 20,
                    "deadline": "2027-03-10",
                    "work_mode": "IN_PERSON",
                    "location": "CNBT Lab, SMV Building",
                    "lab": "CNBT Wet Lab & Spectrophotometer",
                    "mentor": "faculty_cfair",
                    "endorsement": "FACULTY_SUPERVISED",
                    "visibility": "VERIFIED_UNIVERSITY",
                    "school": "SBST",
                    "centre": "CNBT",
                    "roles": [
                        ("Colorimetric Computer Vision Assistant", "Develop lighting-invariant color extraction and regression in Python.", 1, ["Python", "Computer Vision", "Statistical Analysis"], ["SCOPE", "SAS", "SENSE"], "INTERMEDIATE", ["Have you worked with OpenCV color spaces?"]),
                    ],
                },
            ]

            pids = []
            for p in projects_seed:
                cur = conn.execute(
                    """
                    INSERT INTO projects (
                        owner_id, title, short_summary, detailed_description, problem_statement, proposed_solution,
                        category, domains, objectives, expected_deliverables, stage, total_team_size,
                        beginner_friendly, weekly_commitment_hours, duration_weeks, application_deadline,
                        work_mode, project_location, lab_equipment_required, mentor_id, endorsement_status,
                        visibility, status, school_id, research_centre_id, is_synthetic_seed
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'OPEN', ?, ?, 1)
                    """,
                    (
                        uids[p["owner"]], p["title"], p["short_summary"], p["detailed_description"],
                        p["problem_statement"], p["proposed_solution"], p["category"],
                        json.dumps(p["domains"]), json.dumps(p["objectives"]), json.dumps(p["deliverables"]),
                        p["stage"], p["team_size"], p["beginner_friendly"], p["hours"], p["duration"],
                        p["deadline"], p["work_mode"], p["location"], p["lab"],
                        uids[p["mentor"]] if p["mentor"] else None,
                        p["endorsement"], p["visibility"], school_ids[p["school"]],
                        centre_ids[p["centre"]] if p["centre"] else None,
                    ),
                )
                pid = cur.lastrowid
                pids.append(pid)
                conn.execute("INSERT INTO team_memberships (project_id, user_id, team_role, status) VALUES (?, ?, 'OWNER', 'ACTIVE')", (pid, uids[p["owner"]]))
                if p["mentor"]:
                    conn.execute("INSERT OR IGNORE INTO team_memberships (project_id, user_id, team_role, status) VALUES (?, ?, 'MENTOR', 'ACTIVE')", (pid, uids[p["mentor"]]))
                for rtitle, rdesc, vtot, rsks, rscs, rlvl, rqs in p["roles"]:
                    rcur = conn.execute(
                        """
                        INSERT INTO project_roles (project_id, title, description, vacancies_total, required_skills, preferred_schools, experience_level)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (pid, rtitle, rdesc, vtot, json.dumps(rsks), json.dumps(rscs), rlvl),
                    )
                    rid = rcur.lastrowid
                    for idx, q in enumerate(rqs):
                        conn.execute("INSERT INTO screening_questions (role_id, question_text, is_required, sort_order) VALUES (?, ?, 1, ?)", (rid, q, idx))

            # Add cross-school member & realistic workspace data to Project 1 (AI Chemical Compound)
            p1_id = pids[0]
            p1_chem_role = conn.execute("SELECT id FROM project_roles WHERE project_id = ? AND title LIKE 'Chemical%'", (p1_id,)).fetchone()["id"]
            conn.execute("UPDATE project_roles SET vacancies_filled = 1 WHERE id = ?", (p1_chem_role,))
            conn.execute(
                "INSERT INTO team_memberships (project_id, user_id, role_id, team_role, status) VALUES (?, ?, ?, 'MEMBER', 'ACTIVE')",
                (p1_id, uids["chem_student"], p1_chem_role),
            )
            conn.execute(
                "INSERT INTO workspace_announcements (project_id, author_id, title, body) VALUES (?, ?, ?, ?)",
                (p1_id, uids["cs_student"], "Dataset Validation Protocol v1 Ready", "Ananya uploaded the 12-class compound labeling guide. Weekly sync is Fridays 5:30 PM at SJT 402."),
            )
            conn.execute(
                "INSERT INTO workspace_milestones (project_id, title, due_date, status) VALUES (?, ?, ?, ?)",
                (p1_id, "M1: Curate & Validate 500 Micrographs", "2027-01-20", "IN_PROGRESS"),
            )
            conn.execute(
                "INSERT INTO workspace_milestones (project_id, title, due_date, status) VALUES (?, ?, ?, ?)",
                (p1_id, "M2: Baseline ResNet50 + Grad-CAM Benchmark", "2027-02-15", "PLANNED"),
            )
            conn.execute(
                "INSERT INTO workspace_tasks (project_id, assignee_id, title, description, status, due_date, created_by) VALUES (?, ?, ?, ?, 'IN_PROGRESS', '2027-01-12', ?)",
                (p1_id, uids["chem_student"], "Verify spectroscopy ground-truth labels", "Cross-check batch 1–4 compound labels against SMV lab logbook.", uids["cs_student"]),
            )
            conn.execute(
                "INSERT INTO workspace_tasks (project_id, assignee_id, title, description, status, due_date, created_by) VALUES (?, ?, ?, ?, 'TODO', '2027-01-18', ?)",
                (p1_id, uids["cs_student"], "Set up PyTorch training pipeline", "Configure stratified train/val split and Grad-CAM export.", uids["cs_student"]),
            )
            conn.execute(
                "INSERT INTO workspace_resources (project_id, added_by, title, url, resource_type) VALUES (?, ?, ?, ?, 'GITHUB')",
                (p1_id, uids["cs_student"], "GitHub Repository (Synthetic Demo)", "https://github.com/vellore-nexus-demo/chem-compound-cv"),
            )

            # Seed 1 Completed Showcase Project
            cur_comp = conn.execute(
                """
                INSERT INTO projects (
                    owner_id, title, short_summary, detailed_description, category, domains, stage,
                    total_team_size, work_mode, endorsement_status, visibility, status, school_id, is_synthetic_seed
                ) VALUES (?, ?, ?, ?, 'CAPSTONE_PROJECT', ?, 'COMPLETED', 3, 'HYBRID', 'FACULTY_SUPERVISED', 'VERIFIED_UNIVERSITY', 'COMPLETED', ?, 1)
                """,
                (
                    uids["ece_student"],
                    "Smart Campus Accessibility Navigation Beacon Network",
                    "Completed SENSE + SCOPE + V-SIGN Capstone delivering BLE indoor wayfinding for visually impaired students across SJT and TT.",
                    "Deployed 18 low-energy beacons with a WCAG 2.2 AA mobile voice assistant tested with 12 student volunteers.",
                    json.dumps(["Accessibility", "IoT", "Mobile UX"]),
                    school_ids["SENSE"],
                ),
            )
            comp_pid = cur_comp.lastrowid
            for mkey, trole in [("ece_student", "OWNER"), ("cs_student", "MEMBER"), ("design_student", "MEMBER")]:
                conn.execute("INSERT INTO team_memberships (project_id, user_id, team_role, status) VALUES (?, ?, ?, 'ACTIVE')", (comp_pid, uids[mkey], trole))
            conn.execute(
                """
                INSERT INTO project_showcases (
                    project_id, outcome_summary, deliverables_summary, technologies_used,
                    github_url, competition_awards, faculty_verified, verified_by_faculty_id
                ) VALUES (?, ?, ?, ?, ?, ?, 1, ?)
                """,
                (
                    comp_pid,
                    "Reduced indoor navigation time by 42% in pilot accessibility trials across SJT floors 1–5.",
                    "Open-source BLE firmware, accessible PWA, 3D-printed enclosures.",
                    json.dumps(["ESP32", "Python", "Figma", "WCAG 2.2 AA"]),
                    "https://github.com/vellore-nexus-demo/campus-beacon-nav",
                    "Best Interdisciplinary Capstone — VIT Vellore Demo Showcase",
                    uids["faculty_vspace"],
                ),
            )

            # Seed 1 Sample Moderation Report for Moderator Queue Demo
            conn.execute(
                "INSERT INTO reports (reporter_id, target_type, target_id, reason, details, status) VALUES (?, 'PROJECT', ?, 'COMMERCIAL_SOLICITATION', ?, 'OPEN')",
                (uids["design_student"], pids[3], "[Synthetic Demo Report] Please verify that startup listing discloses equity terms clearly before recruitment."),
            )

            print(f"Seeded {len(VIT_VELLORE_SCHOOLS)} VIT Vellore schools, {len(VIT_RESEARCH_CENTRES)} research centres, {len(demo_users)} synthetic demo users, and {len(pids)+1} projects.")


if __name__ == "__main__":
    seed_database()
