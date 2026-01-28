## Agentic AI-Based Adaptive Proctoring System for Secure and Ethical Online Examinations

Competition-ready reference implementation demonstrating **multi-agent autonomy**, **ethical decision-making**, **action execution**, **learning & memory**, **multi-agent communication**, and **audit-ready reporting**.

### What this project delivers
- **Two separate auth systems**
  - **Student**: PRN-based login (unique), bcrypt password hashing
  - **Admin/Teacher**: Institutional email login, bcrypt hashing
- **Exam lifecycle**
  - Admin creates exams + questions, sets duration + strictness
  - Students view active exams, start attempt, submit
- **Agentic AI proctoring loop**
  - **OBSERVE → ANALYZE → DECIDE → ACT → LEARN → REPORT**
  - Multi-agent event bus + shared memory store
  - Explainable cheating-score timeline (non-binary)
  - Human-in-the-loop escalation agent
- **Post-exam PDF reports (tamper-evident)**
  - ReportLab PDF generation
  - Cryptographic **HMAC signature** embedded + stored for audit verification
  - Downloadable from Admin dashboard
- **Security & ethics**
  - No raw video storage (only derived events + scores)
  - Encrypted event logs (Fernet)
  - Least-intrusive interventions (warnings before pauses/escalation)

### Tech stack
- **Frontend**: Streamlit (dark academic theme)
- **Backend**: Python + SQLAlchemy + SQLite
- **Proctoring**: OpenCV + MediaPipe + streamlit-webrtc
- **PDF**: ReportLab
- **Security**: bcrypt (password), Fernet (encrypted event logs), HMAC (tamper-evident report signature)

### Quickstart (Windows PowerShell)
Create a virtual environment and install dependencies:

```bash
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Run the app:

```bash
streamlit run app.py
```

### Proctoring dependencies (WebRTC + OpenCV + MediaPipe)
The full real-time proctoring stack uses native wheels. For best compatibility, use **Python 3.11**.

Install proctoring extras:

```bash
pip install -r requirements-proctoring.txt
```

### Real-time proctoring (webcam + mic)
Once proctoring extras are installed, open **Exam Attempt** and expand **Real proctoring (Webcam + Mic)**.
- The system detects **face absence**, **multiple faces**, and **noise bursts** and routes them into the agent bus.
- It stores **only derived events**, never raw media.

### Demo script (judge-friendly)
- (Optional) Open **Demo Setup** and seed demo data in one click.
- **Admin registers** → logs in → creates an exam with strictness level
- **Student registers** → logs in → opens Student Dashboard → starts exam
- Proctoring shows live monitoring, warnings appear on suspicious events
- Submit exam → PDF report is generated instantly
- Admin downloads report and views the full event timeline with explainable justifications
- Open **Judge Mode** to show the full OBSERVE→ANALYZE→DECIDE→ACT→LEARN→REPORT timeline with verification.

### Demo setup (one-click)
Use the **Demo Setup** page to create a demo admin, student, exam, and questions (idempotent).
It prints ready-to-use credentials for a live judge demo.

### Deployment (production-ready)
This repo is deployment-ready via **Docker** (recommended).

#### Docker (recommended)

```bash
docker compose up --build
```

Open: `http://localhost:8501`

#### Production environment variables
- **PROCTOR_DB_PATH**: absolute path for SQLite DB (mounted volume recommended)
- **PROCTOR_HMAC_KEY_B64**: report signing key (urlsafe-base64)
- **PROCTOR_FERNET_KEY_B64**: encrypted audit log key (urlsafe-base64)
- **PROCTOR_KEY_ID**: key identifier string written into reports

#### Persistence
- DB stored at `PROCTOR_DB_PATH`
- PDFs in `reports/`
- Encrypted audit log in `logs/audit.log`

### Security note: focus lock / “tab switch prevention”
True screen-focus lock (kiosk) and guaranteed tab-switch prevention require a **lockdown browser** (e.g., Safe Exam Browser) or a **native wrapper**.
This Streamlit reference implementation provides:
- **Detection** (blur/focus simulation + optional real signals), and
- **Least-intrusive interventions + HITL escalation**, and
- **Audit-ready signed reporting**.

### Safe Exam Browser (SEB) integration pack
This repo includes a demo-friendly SEB integration:
- Admin generates a **tokenized Start URL** and downloads a **`.seb` config** from **SEB Setup**.
- Student opens the `.seb` file in Safe Exam Browser; the exam attempt page validates the token before allowing the attempt.

Pages / code:
- `pages/7_SEB_Setup.py`
- `src/services/seb_service.py`
- `src/seb/config_generator.py`

Install SEB:
- Windows/macOS: use the official Safe Exam Browser from `https://safeexambrowser.org/`

Limitations (honest, judge-friendly):
- Token validation is a practical demo gate. For high-stakes deployments, integrate SEB **Browser Exam Key (BEK)** verification in a dedicated backend that can access request headers and perform cryptographic validation.

### Architecture diagram (Mermaid)
```mermaid
flowchart TB
  UI[Streamlit UI\n(Student/Admin)] --> SVC[App Services\nAuth/Exams/Attempts]
  SVC --> DB[(SQLite\nSQLAlchemy Models)]

  subgraph AG[Agentic Proctoring System]
    BUS[Event Bus]
    OBS[Monitoring Agent\n(face/gaze/audio/temporal)]
    RZN[Behavior Analysis Agent\n(anomaly + rules)]
    ACT[Intervention Agent\n(least intrusive)]
    MEM[Learning & Memory Agent\n(threshold adaptation)]
    HITL[Human-in-the-Loop Agent\n(escalation decisions)]
    REP[Report Generation Agent\n(PDF + signature)]
  end

  UI --> WEBRTC[WebRTC Video/Audio Stream]
  WEBRTC --> OBS
  OBS --> BUS
  BUS --> RZN --> BUS
  BUS --> ACT --> BUS
  BUS --> MEM --> BUS
  BUS --> HITL --> BUS
  BUS --> REP --> DB
  REP --> PDF[(Signed PDF Report)]
  DB --> UI
```

### Ethical design notes (what judges usually ask)
- **Non-binary outcomes**: we compute a **dynamic cheating score** over time and label integrity as *Cleared / Suspicious / Cheating Confirmed* using transparent thresholds.
- **Explainability**: every suspicious event records **what**, **when**, **severity**, and **why** it influenced the score.
- **Least-intrusive interventions**: warnings precede pauses/escalation; strictness tunes sensitivity.
- **Bias-aware approach**: no identity classification; only behavioral signals (face presence, multiple faces, gaze away duration, noise bursts).

### Project layout
- `app.py`: Streamlit entrypoint + shared navigation/session
- `pages/`: Student/Admin pages + exam attempt UI
- `src/agents/`: multi-agent proctoring core + event bus + memory
- `src/pdf/`: ReportLab PDF generator + signature verification helpers
- `src/models.py`: DB schema

### Viva / Judge explanation (short)
This system is agentic because it contains **multiple autonomous agents** coordinating through an **event bus**:
- The Monitoring Agent observes raw signals (video/audio).
- The Reasoning Agent converts signals into a **time-aware risk score** with explanations.
- The Action Agent chooses **least intrusive** responses.
- The Memory Agent adapts thresholds using outcomes to reduce false positives.
- The HITL Agent escalates only when needed (ethical safeguard).
- The Reporting Agent generates an **audit-ready signed report**.

