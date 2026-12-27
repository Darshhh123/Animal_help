# AnimalCare AI (Angular + FastAPI)

## Requirements
Python 3.10+, Node.js 18+.

## Backend (PowerShell)
```powershell
cd backend
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Add your Gemini API key to backend/.env
uvicorn app.main:app --reload
```
Swagger: http://127.0.0.1:8000/docs

## Frontend (second terminal)
```powershell
cd frontend
npm install
npm start
```
Open http://localhost:4200

Appointments are stored in backend/animalcare.db (SQLite). This is a demo and does not
check a real clinic calendar. Pet-care information is educational, not diagnosis or treatment.

## RAG knowledge base

The backend uses the local `sentence-transformers/all-MiniLM-L6-v2` model and a persistent
ChromaDB collection. PDF files are stored in `backend/knowledge_base/pet_care/`; the vector
database is stored in `backend/vector_store/` and is not served as a public directory.

After installing the backend requirements and starting FastAPI, use Swagger at
http://127.0.0.1:8000/docs:

1. Use `POST /api/documents/upload`, choose a PDF, and execute. Files are limited to 10 MB,
   must have a PDF extension/signature, and an existing filename is rejected instead of
   being overwritten.
2. Use `GET /api/documents` to see ingested filenames, chunk counts, and page numbers.
3. Use `GET /api/documents/stats` for document/chunk totals, status, file size, and errors.
4. Use `POST /api/documents/ingest-folder` to manually rescan the folder when needed.
5. Use `POST /api/documents/{filename}/retry` or `DELETE /api/documents/{filename}` for management.
6. Use `POST /api/retrieve` with this request body to verify retrieval:

```json
{
  "message": "What are common signs of dehydration in a dog?"
}
```

The response contains up to four matching chunks with `source_filename` and `page_number`.
The first ingestion downloads the embedding model, so it can take longer than later requests;
the model is cached and reused within the backend process.

FastAPI performs a startup scan and watches `backend/knowledge_base/pet_care/` while running.
New, modified, and deleted PDFs are reflected in the registry and persistent Chroma collection.
The Angular **Pet Care Knowledge Base** panel uploads and manages PDFs through the same APIs.
Those routes, the appointment list, and cancellation require a signed-in doctor. Clinic opening
and closing times are columns on the doctor row in SQLite. Change them from **Doctor Portal →
Settings**. They are not environment variables.

The top-right **Doctor Portal** switch opens a login screen. On a fresh database, set
`ANIMALCARE_DOCTOR_EMAIL` and `ANIMALCARE_DOCTOR_PASSWORD` in `backend/.env` before the
first startup to create the initial clinic administrator. Existing doctor records are
preserved. Change the password and hours after signing in. The user chatbot stays available
without that login.

## Agentic chat workflow

`POST /api/chat` is the frontend entry point. LangGraph classifies each message and routes it
to one of three branches: the local RAG retriever for pet-care knowledge, safe SQLite-backed
appointment tools for appointment requests, or Gemini for general conversation. Appointment
booking and cancellation require explicit confirmation. Chat uses the doctor's saved clinic
hours when it checks a slot. Pet owners do not see the full appointment list; that list is in
the Doctor Portal.

`POST /api/chat/stream` provides SSE events for status, retrieval sources, the final answer,
errors, and completion. The Angular chat consumes this stream and displays user-facing activity
without exposing hidden model reasoning.
