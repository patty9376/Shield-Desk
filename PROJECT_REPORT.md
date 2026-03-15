# 🛡️ ShieldDesk — Project Report
### AI-Powered Offline Productivity & Focus Tracker
**Hackathon 2026**

---

## 👥 Team Members

| Name | Role | Presenting |
| :--- | :--- | :--- |
| **Ganeshan Rathor** | Lead Developer & Architect | Part 1: Introduction, Problem & Solution |
| **Laksyajeet Singh Rathod** | AI & Backend Engineer | Part 2: Technical Architecture & AI Engine |
| **Kushal Yadav** | UI/UX Designer & Business Lead | Part 3: Design, Demo & Business Model |

---

# 🎤 PART 1 — Ganeshan Rathor
## Introduction, Problem Statement & Our Solution

### 1.1 What is ShieldDesk?
ShieldDesk is a **desktop application** that uses **Artificial Intelligence** to monitor your screen activity in real time and detect whether you are **focused on work** or **distracted** by social media, entertainment, or other non-productive activities.

Unlike traditional app blockers or website blockers, ShieldDesk uses **Computer Vision** — it actually *sees* and *understands* what is on your screen, just like a human would.

**The most important part**: Everything runs **100% offline on your computer**. Your screenshots, your data, your habits — nothing ever leaves your machine. This makes ShieldDesk the most **privacy-respecting** productivity tool ever built.

### 1.2 The Problem We Are Solving

**Problem 1: Distraction is Engineered**
Social media platforms like Instagram, YouTube, and Twitter are designed by teams of psychologists and engineers to keep you scrolling. A "quick 5-minute break" regularly turns into 45 minutes of lost productivity.

**Problem 2: Existing Solutions Are Weak**
- **Website blockers** (like Cold Turkey, Freedom) only block specific URLs. You can easily bypass them by opening a different browser or app.
- **App timers** (like Screen Time) only count time — they don't understand *what* you're doing inside the app.
- **None of them use AI** to understand the visual context of your screen.

**Problem 3: Privacy is a Dealbreaker**
Tools like RescueTime, Hubstaff, and Time Doctor upload your screenshots to their servers. For developers, students, and professionals working with sensitive code or documents, this is unacceptable.

### 1.3 Our Solution: ShieldDesk

| Feature | Traditional Blockers | ShieldDesk |
| :--- | :--- | :--- |
| Detection Method | App name / URL | **AI Vision (sees your screen)** |
| Privacy | Cloud-based | **100% Local / Offline** |
| Bypass Difficulty | Easy (switch browser) | **Very Hard (AI understands context)** |
| API Costs | Monthly fees | **Zero (runs locally)** |
| Setup | Complex configuration | **One-click .exe** |

**How Ganeshan should explain this to judges:**
> "Imagine you have a smart assistant sitting next to you who can see your screen. If you open VS Code and start coding, it says 'Great, you're focused!' But the moment you switch to a meme page or YouTube, it immediately says 'Hey, you're getting distracted!' and plays a gentle alert sound. That's ShieldDesk. And everything happens right on your laptop — we never touch your data."

---

# 🎤 PART 2 — Laksyajeet Singh Rathod
## Technical Architecture & AI Engine

### 2.1 System Architecture Overview

```
┌─────────────────────────────────────────────┐
│              ShieldDesk Application          │
│                                              │
│  ┌──────────┐  ┌──────────┐  ┌───────────┐  │
│  │ Screen   │→ │ AI Engine│→ │ Alert     │  │
│  │ Capture  │  │ (CLIP)   │  │ System    │  │
│  │ (mss)    │  │          │  │ (pygame)  │  │
│  └──────────┘  └──────────┘  └───────────┘  │
│       ↓              ↓             ↓         │
│  ┌──────────────────────────────────────┐    │
│  │     Session Controller (Core)        │    │
│  │  - Manages timing & state            │    │
│  │  - Tracks FOCUSED / DISTRACTED       │    │
│  │  - Stores sessions in SQLite DB      │    │
│  └──────────────────────────────────────┘    │
│       ↓                                      │
│  ┌──────────────────────────────────────┐    │
│  │     Premium UI (CustomTkinter)       │    │
│  │  - Dark Mode with Glassmorphism      │    │
│  │  - Real-time status badges           │    │
│  │  - AI reasoning display              │    │
│  └──────────────────────────────────────┘    │
└─────────────────────────────────────────────┘
```

### 2.2 The AI Brain: OpenAI CLIP

**What is CLIP?**
CLIP (Contrastive Language-Image Pre-training) is a neural network developed by OpenAI. It was trained on **400 million image-text pairs** from the internet. It can understand images by comparing them to text descriptions.

**How We Use CLIP (Zero-Shot Classification):**
Instead of training a custom model (which would need thousands of labeled screenshots), we use CLIP's *zero-shot* ability:

1. We define text labels like:
   - `"a person coding in a text editor or IDE"`
   - `"a person browsing social media"`
   - `"a person watching videos or entertainment"`
   - `"a person reading documentation or articles"`

2. Every few seconds, ShieldDesk captures a screenshot of your screen.

3. CLIP compares the screenshot against all text labels and returns the best match with a confidence score.

4. Based on the match, the app classifies your state as **FOCUSED**, **DISTRACTED**, or **IDLE**.

**Why CLIP is Perfect for This Project:**
- **No training required** — it works out of the box.
- **No API key needed** — the model runs 100% locally.
- **Model size**: ~600MB (one-time download, then works forever offline).
- **Speed**: Classification takes less than 1 second per frame.

### 2.3 Key Technical Files

| File | Purpose |
| :--- | :--- |
| `main.py` | Application entry point; initializes the app |
| `core/ai_classifier.py` | Loads CLIP model and performs zero-shot image classification |
| `core/session_controller.py` | Manages focus tracking sessions, timers, and state transitions |
| `core/audio_alert.py` | Generates and plays alert sounds using pygame when distraction is detected |
| `core/config.py` | Central configuration for paths, thresholds, and model settings |
| `ui/app.py` | The full premium GUI built with CustomTkinter |
| `build_exe.py` | PyInstaller script to create a multi-file distributable folder |
| `build_onefile.py` | PyInstaller script to create a single portable `.exe` |
| `installer_script.iss` | Inno Setup script to create a professional Windows installer |

### 2.4 Performance Optimizations
- **Pre-computed Text Embeddings**: Text labels are tokenized and embedded *once* during startup. Only the image needs to be processed per frame, reducing classification time by 50%.
- **Background Model Loading**: The CLIP model loads in a separate thread so the UI remains responsive during the 5-10 second loading phase.
- **Stereo Audio Generation**: Alert sounds are generated programmatically using numpy sine waves, eliminating the need for external audio files.

**How Laksyajeet should explain this to judges:**
> "The core innovation is that we use OpenAI's CLIP model in a zero-shot configuration. This means we never had to collect training data or label thousands of screenshots. We simply describe what 'focused work' and 'distraction' look like in plain English, and the AI figures out which description matches the user's screen. The entire model runs locally — we have zero cloud dependency."

---

# 🎤 PART 3 — Kushal Yadav
## UI/UX Design, Live Demo & Business Model

### 3.1 UI/UX Design Philosophy
Our UI was designed with three principles:

1. **Premium Feel**: We used a modern dark theme with gradient accents, glow-border cards, and glassmorphism effects. The goal was to make the app feel like a $50+ commercial product, not a hackathon prototype.

2. **Minimal Distraction**: Ironic as it sounds, a focus tool should not itself be distracting. The interface is clean, with only essential information visible at a glance.

3. **Instant Feedback**: The status badge uses color-coded states:
   - 🟢 **FOCUSED** (Green glow) — You're on track!
   - 🔴 **DISTRACTED** (Red glow) — An alert sound plays.
   - 🟡 **IDLE** (Yellow glow) — No activity detected.
   - 🔵 **LOADING AI** (Blue pulse) — Model is initializing.

### 3.2 Live Demo Script
**Step 1**: Launch `ShieldDesk.exe`. Point out the "LOADING AI" badge.
**Step 2**: Once loaded, show VS Code or any editor. The badge should turn **FOCUSED**.
**Step 3**: Open YouTube or Instagram. The badge should turn **DISTRACTED** and an alert sound will play.
**Step 4**: Minimize everything. The badge should turn **IDLE**.
**Step 5** (Wow Factor): Disconnect the internet cable/Wi-Fi and repeat Steps 2-4 to prove it works **completely offline**.

### 3.3 Distribution & Source Code Protection
We built three distribution formats to prove commercial viability:

| Format | File | Use Case |
| :--- | :--- | :--- |
| **Portable EXE** | `dist/ShieldDesk.exe` (243 MB) | Share via USB, email, or cloud link |
| **Folder Version** | `dist/ShieldDesk/` | Fastest startup, best for local use |
| **Setup Installer** | Via `installer_script.iss` | Professional Windows installer wizard |

**Source code protection**: PyInstaller compiles all `.py` files into bytecode (`.pyc`), which is bundled inside the executable. Clients receive a working product but cannot read or copy your Python source code.

### 3.4 Business Model

**Target Markets:**
- **Students & Freelancers** (B2C): Sold as a one-time purchase on platforms like Gumroad for ₹499–₹999.
- **Corporates & Remote Teams** (B2B): Licensed per-seat to companies who want to help employees manage focus *without* invasive cloud-based monitoring.

**Competitive Advantage:**
- **Zero recurring costs**: No monthly API fees (unlike tools using GPT-4 or Claude).
- **Privacy compliance**: GDPR-friendly by design — no user data is collected or transmitted.
- **Offline-first**: Works in classrooms, offices, and locations without reliable internet.

### 3.5 Future Roadmap
- **Custom Distraction Rules**: Let users define their own "focus" and "distraction" categories.
- **Daily/Weekly Analytics Dashboard**: Visualize focus trends over time from the local SQLite database.
- **Cross-Platform**: Extend to macOS and Linux.
- **Mobile Companion App**: Sync focus session summaries to your phone.

**How Kushal should explain this to judges:**
> "What makes ShieldDesk different from a hackathon prototype is that it's a real, sellable product. We have a portable executable, a professional installer, and a clear business model. The app looks premium, works offline, and protects the user's privacy. We believe this can genuinely help millions of students and remote workers reclaim their productivity."

---

## 📚 Technologies Used

| Category | Technology |
| :--- | :--- |
| Language | Python 3.13 |
| AI Model | OpenAI CLIP (ViT-B-32) via Hugging Face Transformers |
| GUI Framework | CustomTkinter |
| Screen Capture | mss (cross-platform) |
| Audio | pygame + numpy (programmatic sound generation) |
| Database | SQLite3 (local session storage) |
| Packaging | PyInstaller + Inno Setup |
| Image Processing | Pillow (PIL) |
| System | psutil, pygetwindow |

---

## ❓ Anticipated Judge Questions & Answers

**Q: How accurate is the AI?**
A: CLIP achieves high accuracy for clear visual contexts (coding vs. social media). For ambiguous screens, it defaults to "IDLE" to avoid false alerts.

**Q: Does it work without internet?**
A: Yes, 100%. After the first-time model download (~600MB), the app never needs internet again.

**Q: Can users cheat the system?**
A: Unlike URL blockers, ShieldDesk uses vision. Even if you open social media in an unusual browser, the AI still sees what's on screen.

**Q: What about privacy?**
A: Screenshots are processed in RAM and immediately discarded. Nothing is ever saved to disk or uploaded. There is no cloud component.

**Q: How long does it take to set up?**
A: Just double-click the `.exe`. The only wait is the first-time AI model download.

---

*ShieldDesk — Reclaiming Attention, One Session at a Time.*
*Hackathon 2026 | Team: Ganeshan Rathor, Laksyajeet Singh Rathod, Kushal Yadav*
