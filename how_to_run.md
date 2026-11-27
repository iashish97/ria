Here are all the commands to run this app manually from scratch, in order:

---

## 📋 Manual Setup & Run Commands

**Working directory: `c:\Users\ashis\Downloads\regulatory-impact-analyser-v2\ria`**

### 1. Create the virtual environment (Python 3.14)
```powershell
py -3.14 -m venv .\backend\.venv
```

### 2. Install dependencies
```powershell
.\backend\.venv\Scripts\python.exe -m pip install -r .\backend\requirements.txt
```

### 3. (Optional) Set your Groq API key
Edit [`backend\.env`](file:///c:/Users/ashis/Downloads/regulatory-impact-analyser-v2/ria/backend/.env) and set:
```
GROQ_API_KEY=your_key_here
```
> Without a key, the app still runs in **offline rule-based mode**.

### 4. Start the server
```powershell
cd backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000 --host 127.0.0.1
```
Then open **http://127.0.0.1:8000** in your browser.

---

### Optional Commands

**Run tests:**
```powershell
.\backend\.venv\Scripts\python.exe -m pytest backend\tests
```

**Run the evaluation CLI:**
```powershell
cd backend
..\.venv\Scripts\python.exe -m app.evaluate
```

**Health check (PowerShell):**
```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/health"
```