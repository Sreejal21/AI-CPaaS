# AI-CPaaS: AI-Powered Customer Engagement Platform

An AI-powered voice assistant designed to automate real-estate customer interactions through natural conversations, intelligent property recommendations, customer profiling, and automated call summaries.

The platform combines Speech-to-Text (STT), Large Language Models (LLMs), and Text-to-Speech (TTS) to create an interactive voice-based customer engagement experience.

## 🚀 Features

- **AI-Powered Voice Conversations:** Natural, interactive conversations with customers using Google Gemini.
- **Speech-to-Text:** Converts customer speech into text using Faster-Whisper.
- **Text-to-Speech:** Generates spoken AI responses using Piper TTS.
- **Real-Time Voice Activity Detection:** Uses WebRTC VAD to detect speech and manage audio input.
- **Customer Profiling:** Extracts customer preferences such as location, property type, BHK configuration, budget, and purchase timeline.
- **Intelligent Property Matching:** Recommends suitable properties based on customer requirements.
- **Multi-Agent Routing:** Routes conversations to specialized agents based on customer intent and requirements.
- **Automated Minutes of Meeting (MoM):** Generates structured call summaries containing conversation details, customer requirements, and follow-up information.
- **Telephony Integration:** Supports Asterisk AudioSocket integration for voice-call workflows.
- **Local Microphone Demo:** Allows testing the voice assistant directly through a computer microphone without requiring a phone system.

## 🛠️ Tech Stack

| Technology | Purpose |
|---|---|
| Python | Core application and backend logic |
| Google Gemini | Conversational AI and response generation |
| Faster-Whisper | Speech-to-Text |
| Piper TTS | Text-to-Speech |
| WebRTC VAD | Voice Activity Detection |
| Asterisk | Telephony integration |
| AudioSocket | Audio communication between Asterisk and Python |
| Asyncio | Asynchronous communication and processing |

## 🏗️ System Architecture

```mermaid
flowchart TD
    A[Customer Voice Input] --> B[Voice Activity Detection]
    B --> C[Faster-Whisper STT]
    C --> D[Customer Profile Extraction]
    D --> E[Agent Router]
    E --> F[Property Knowledge Base]
    E --> G[Google Gemini AI]
    F --> G
    G --> H[Response Generation]
    H --> I[Piper TTS]
    I --> J[Audio Response to Customer]
    J --> A

    A --> K[Call Recording]
    K --> L[Post-Call Transcription]
    L --> M[Automated MoM Generation]
```

### Voice Call Workflow

```text
Phone / Softphone
       |
       v
    Asterisk
       |
       v
  AudioSocket
       |
       v
  Python Backend
       |
       +--> WebRTC VAD
       +--> Faster-Whisper
       +--> Customer Profiling
       +--> Agent Router
       +--> Property Knowledge Base
       +--> Google Gemini
       +--> Piper TTS
       |
       v
  Audio Response
```

## 📂 Project Structure

```text
AI-CPaaS/
│
├── asterisk/          # Telephony configuration
├── data/              # Property information and sample data
├── docs/              # Documentation and setup guides
├── models/            # Local voice models
├── mom_output/        # Generated call summaries
├── recordings/        # Call recordings
├── scripts/           # Setup, diagnostic and demo scripts
├── src/
│   ├── agents/        # AI agents, routing and customer profiling
│   ├── mom/           # Minutes of Meeting generation
│   └── main.py         # Application entry point
├── tests/              # Automated tests
├── requirements.txt    # Python dependencies
├── .env.example        # Environment configuration template
└── README.md
```

## ⚙️ Installation and Setup

### Prerequisites

- Python 3.10 or 3.11
- Git
- A Google Gemini API key
- Microphone and speaker or headphones
- Internet connection for API access and initial model downloads

### 1. Clone the Repository

```bash
git clone https://github.com/YOUR_USERNAME/AI-CPaaS.git
cd AI-CPaaS
```

### 2. Create a Virtual Environment

```bash
python -m venv .venv
```

Activate it on Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, run:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
```

Then activate the environment again.

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Download Voice Models

```bash
python scripts/download_models.py
```

This downloads the required local voice model files.

### 5. Configure Environment Variables

Copy the example environment file:

```powershell
Copy-Item .env.example .env
```

Open `.env` and add your Gemini API key:

```env
GEMINI_API_KEY=your_gemini_api_key
```

**Never commit your `.env` file or expose your API key publicly.**

### 6. Run the Diagnostic Check

```bash
python scripts/doctor.py
```

This checks the environment, dependencies, configuration, model files, and required services.

### 7. Test Microphone and Audio

```bash
python scripts/test_listen.py
```

Follow the instructions to verify microphone and speaker functionality.

## ▶️ Running the Application

### Terminal 1: Start the AI Backend

```bash
python -m src.main
```

Wait for the server to report that it is ready and listening.

### Terminal 2: Start a Voice Demo

```bash
python scripts/mic_call.py
```

Speak naturally into your microphone and interact with the AI assistant.

Press **Enter** to end the call. The application will process the conversation and generate a Minutes of Meeting report.

Generated reports are saved in:

```text
mom_output/
```

## 🧪 Running Tests

Run the test suite using:

```bash
python -m unittest discover -s tests -v
```

## 🏡 Sample Use Case

A customer is looking for a 2 BHK apartment in Noida.

The AI assistant can:

1. Interact with the customer through voice.
2. Extract the customer's location and property preferences.
3. Understand the budget and expected purchase timeline.
4. Match the requirements against available sample property data.
5. Respond conversationally with relevant property information.
6. Generate a structured call summary after the interaction.

The project includes sample real-estate data for demonstration purposes. Property availability, prices, and details should not be treated as live commercial listings.

## 🔌 Telephony Integration

The platform supports an Asterisk-based call workflow using AudioSocket to connect telephony audio with the Python backend.

Refer to the project documentation in `docs/` for advanced telephony setup.

The local microphone workflow can be used to test the application without configuring Asterisk.

## 🔮 Future Enhancements

- Multilingual support for Hindi, English, and Hinglish
- Web dashboard for customer interaction and call summaries
- Database integration for customer profiles and call history
- Improved conversation memory and follow-up workflows
- Enhanced error handling and call analytics
- Integration with live property inventory systems

## 🔐 Security Notes

- Keep API keys and credentials in environment variables.
- Do not upload `.env` files to GitHub.
- Avoid committing private recordings or customer transcripts.
- Use anonymized data when sharing demo reports.

## 👨‍💻 Author

**Your Name**

B.Tech Student | Software Development | AI Applications

## 📄 License

This project uses third-party libraries and models with their respective licenses. Refer to the licenses of the individual dependencies and models before redistributing them.

---

*AI-CPaaS — Making customer engagement smarter through conversational AI and voice automation.*
