# 🧠 S.A.G.E.(Smart Automated Guidance Engine) v2 - The Smart Interview Assistant

for Excellence (optional tagline)

**No BS. No over-engineering. Just what works.**

## What It Does

- 🎤 Listens to interview questions via microphone
- 📚 Searches your textbooks/documents using RAG (all-MiniLM-L6-v2)
- 🤖 Gets answers from Llama 3.3 70B (via free Groq API)
- 💻 Generates code solutions on demand
- 🕵️ Hides automatically when you share your screen
- ⚡ Fast, clean, simple

## Setup (5 minutes)

```bash
# 1. Install
pip install -r requirements.txt

# 2. Add your Groq API key to .env
GROQ_API_KEY=your_key_here

# 3. Put your PDFs in documents/ folder
cp ~/Downloads/ml_textbook.pdf documents/

# 4. Run
python app.py