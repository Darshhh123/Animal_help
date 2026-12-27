import logging
import asyncio
import hashlib
import json
import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from .database import connect, init_db, record_activity
from .doctors import authenticate, delete_session, doctor_from_token, update_doctor
from .schemas import AppointmentCreate, ChatRequest, ChatResponse, DoctorLogin, DoctorProfileUpdate, UserLogin, UserRegistration
from .users import authenticate as authenticate_user, delete_session as delete_user_session, register as register_user, user_from_token
from .rag.ingestion import ingest_directory, ingest_pdf
from .rag.monitor import scan_and_ingest, watch_directory
from .rag.retriever import retrieve
from .rag.vector_store import delete_document as delete_document_chunks
from .agents.graph import run_agent
from .tools.appointment_tools import book_appointment

logger = logging.getLogger(__name__)

load_dotenv(Path(__file__).resolve().parents[1] / '.env')
KNOWLEDGE_BASE_DIR = Path(__file__).resolve().parents[1] / 'knowledge_base' / 'pet_care'
MAX_PDF_SIZE = 10 * 1024 * 1024
watch_task: asyncio.Task | None = None


def require_doctor(authorization: str | None = Header(default=None)) -> dict:
    token = ""
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    doctor = doctor_from_token(token) if token else None
    if not doctor:
        raise HTTPException(status_code=401, detail="Doctor sign-in is required.")
    return doctor


def require_user(authorization: str | None = Header(default=None)) -> dict:
    token = authorization[7:].strip() if authorization and authorization.lower().startswith("bearer ") else ""
    user = user_from_token(token) if token else None
    if not user:
        raise HTTPException(status_code=401, detail="Pet-owner sign-in is required.")
    return user


def bearer_token(authorization: str | None) -> str:
    return authorization[7:].strip() if authorization and authorization.lower().startswith("bearer ") else ""


@asynccontextmanager
async def lifespan(_: FastAPI):
    global watch_task
    try:
        await scan_and_ingest(KNOWLEDGE_BASE_DIR)
    except sqlite3.OperationalError as error:
        if "locked" not in str(error).lower():
            raise
        logger.warning("Knowledge-base startup scan skipped because SQLite is locked: %s", error)
    watch_task = asyncio.create_task(watch_directory(KNOWLEDGE_BASE_DIR))
    yield
    if watch_task:
        watch_task.cancel()
        await asyncio.gather(watch_task, return_exceptions=True)


app = FastAPI(title='AnimalCare AI API', version='1.0.0', lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=['http://localhost:4200'],
                   allow_credentials=True, allow_methods=['*'], allow_headers=['*'])
init_db()


@app.exception_handler(sqlite3.OperationalError)
async def sqlite_operational_error_handler(_, error: sqlite3.OperationalError):
    if "locked" in str(error).lower():
        return JSONResponse(
            status_code=503,
            content={"detail": "The SQLite database is busy. Close DB Browser for SQLite or commit its open transaction, then try again."},
        )
    return JSONResponse(status_code=500, content={"detail": "A database operation failed."})

@app.get('/api/health')
def health():
    return {'status': 'ok'}


@app.post('/api/doctor/login')
@app.post('/api/auth/doctor/login')
def doctor_login(body: DoctorLogin):
    result = authenticate(body.email, body.password)
    if not result:
        raise HTTPException(status_code=401, detail='Email or password is incorrect.')
    doctor, token = result
    return {'token': token, 'doctor': doctor}


@app.post('/api/auth/register')
@app.post('/api/auth/user/register')
def user_register(body: UserRegistration):
    if body.password != body.confirm_password:
        raise HTTPException(status_code=400, detail='Passwords do not match.')
    try:
        user, token = register_user(body.full_name, body.email, body.password, body.phone)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return {'token': token, 'user': user}


@app.post('/api/auth/login')
@app.post('/api/auth/user/login')
def user_login(body: UserLogin):
    result = authenticate_user(body.email, body.password)
    if not result:
        raise HTTPException(status_code=401, detail='Email or password is incorrect.')
    user, token = result
    return {'token': token, 'user': user}


@app.get('/api/auth/me')
@app.get('/api/auth/user/me')
def user_me(user: dict = Depends(require_user)):
    return user


@app.delete('/api/auth/session')
@app.post('/api/auth/user/logout')
def user_logout(authorization: str | None = Header(default=None)):
    token = bearer_token(authorization)
    if token:
        delete_user_session(token)
    return {'signed_out': True}


@app.get('/api/doctor/me')
@app.get('/api/auth/doctor/me')
def doctor_me(doctor: dict = Depends(require_doctor)):
    return doctor


@app.put('/api/doctor/me')
def doctor_update(body: DoctorProfileUpdate, doctor: dict = Depends(require_doctor)):
    new_password = (body.new_password or '').strip() or None
    if new_password and len(new_password) < 8:
        raise HTTPException(status_code=400, detail='A new password must be at least 8 characters.')
    try:
        updated = update_doctor(doctor['id'], body.model_dump(), new_password)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    record_activity('updated', 'Doctor profile updated', updated['full_name'])
    return updated


@app.delete('/api/doctor/session')
@app.post('/api/auth/doctor/logout')
def doctor_logout(authorization: str | None = Header(default=None)):
    token = bearer_token(authorization)
    if token:
        delete_session(token)
    return {'signed_out': True}


@app.post('/api/documents/upload')
async def upload_document(file: UploadFile = File(...), _: dict = Depends(require_doctor)):
    filename = Path(file.filename or '').name
    if not filename or filename.lower() != (file.filename or '').lower() or not filename.lower().endswith('.pdf'):
        raise HTTPException(status_code=400, detail='Only PDF files with a simple filename are accepted.')
    if file.content_type not in ('application/pdf', 'application/octet-stream'):
        raise HTTPException(status_code=400, detail='The uploaded file must be a PDF.')

    content = await file.read(MAX_PDF_SIZE + 1)
    if not content:
        raise HTTPException(status_code=400, detail='The uploaded PDF is empty.')
    if len(content) > MAX_PDF_SIZE:
        raise HTTPException(status_code=413, detail='PDF exceeds the 10 MB size limit.')

    KNOWLEDGE_BASE_DIR.mkdir(parents=True, exist_ok=True)
    destination = KNOWLEDGE_BASE_DIR / filename
    if destination.exists():
        raise HTTPException(status_code=409, detail='A document with this filename already exists.')
    if not content.startswith(b'%PDF-'):
        raise HTTPException(status_code=400, detail='The uploaded file is not a valid PDF.')
    content_hash = hashlib.sha256(content).hexdigest()
    with connect() as conn:
        duplicate = conn.execute("SELECT filename FROM knowledge_documents WHERE document_hash=? AND status != 'deleted'", (content_hash,)).fetchone()
    if duplicate:
        raise HTTPException(status_code=409, detail=f"This PDF is already indexed as {duplicate['filename']}.")

    try:
        with destination.open('xb') as output:
            output.write(content)
        record_activity('uploaded', 'PDF uploaded', filename)
        chunks = ingest_pdf(destination)
        with connect() as conn:
            record = conn.execute("SELECT status, chunk_count, error FROM knowledge_documents WHERE filename=?", (filename,)).fetchone()
        status = record['status'] if record else ('indexed' if chunks else 'no_text')
        if status == 'failed':
            raise HTTPException(status_code=422, detail='The PDF could not be indexed.')
        return {'filename': filename, 'chunks': record['chunk_count'] if record else chunks, 'status': status}
    except HTTPException:
        raise
    except Exception:
        logger.exception('Document ingestion failed for %s', filename)
        destination.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail='Document ingestion failed.')

def list_documents():
    with connect() as conn:
        rows = conn.execute("SELECT document_id, filename, category, file_size, status, chunk_count, uploaded_at, last_indexed_at, error FROM knowledge_documents WHERE status != 'deleted' ORDER BY filename COLLATE NOCASE").fetchall()
    return [dict(row) for row in rows]


@app.get('/api/documents')
def documents(_: dict = Depends(require_doctor)):
    return list_documents()


@app.get('/api/documents/stats')
def document_stats(_: dict = Depends(require_doctor)):
    items = list_documents()
    return {
        'total_documents': len(items),
        'indexed_documents': sum(item['status'] == 'indexed' for item in items),
        'processing_documents': sum(item['status'] == 'processing' for item in items),
        'failed_documents': sum(item['status'] == 'failed' for item in items),
        'total_chunks': sum(item['chunk_count'] or 0 for item in items),
        'documents': items,
    }


@app.post('/api/documents/ingest-folder')
def ingest_folder(_: dict = Depends(require_doctor)):
    return {'results': ingest_directory(KNOWLEDGE_BASE_DIR)}


def resolve_document(document_id: str):
    with connect() as conn:
        row = conn.execute("SELECT * FROM knowledge_documents WHERE document_id=? OR filename=?", (document_id, document_id)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail='Document not found.')
    safe_name = Path(row['filename']).name
    if safe_name != row['filename'] or not safe_name.lower().endswith('.pdf'):
        raise HTTPException(status_code=400, detail='Invalid document name.')
    return row, safe_name, KNOWLEDGE_BASE_DIR / safe_name


@app.post('/api/documents/{document_id}/reindex')
def reindex_document(document_id: str, _: dict = Depends(require_doctor)):
    row, safe_name, path = resolve_document(document_id)
    if not path.exists():
        raise HTTPException(status_code=404, detail='Document not found.')
    chunks = ingest_pdf(path)
    with connect() as conn:
        row = conn.execute("SELECT status, error FROM knowledge_documents WHERE filename=?", (safe_name,)).fetchone()
    return {'filename': safe_name, 'chunks': chunks, 'status': row['status'], 'error': row['error']}


@app.post('/api/documents/{document_id}/retry')
def retry_document(document_id: str, doctor: dict = Depends(require_doctor)):
    return reindex_document(document_id, doctor)


@app.get('/api/documents/{document_id}/status')
def document_status(document_id: str, _: dict = Depends(require_doctor)):
    row, _, _ = resolve_document(document_id)
    return dict(row)


@app.delete('/api/documents/{document_id}')
def delete_document_endpoint(document_id: str, _: dict = Depends(require_doctor)):
    row, safe_name, path = resolve_document(document_id)
    if not path.exists():
        raise HTTPException(status_code=404, detail='Document not found.')
    path.unlink()
    delete_document_chunks(safe_name)
    with connect() as conn:
        conn.execute("UPDATE knowledge_documents SET status='deleted', chunk_count=0 WHERE filename=?", (safe_name,))
    record_activity('deleted', 'PDF deleted', safe_name)
    return {'filename': safe_name, 'status': 'deleted'}


@app.get('/api/admin/activity')
def admin_activity(limit: int = 30, _: dict = Depends(require_doctor)):
    with connect() as conn:
        rows = conn.execute("SELECT event_type, message, filename, created_at FROM activity_events ORDER BY id DESC LIMIT ?", (max(1, min(limit, 100)),)).fetchall()
    return {'events': [dict(row) for row in rows]}

@app.post('/api/retrieve')
def retrieve_documents(body: ChatRequest):
    return {'question': body.message, 'results': retrieve(body.message)}

@app.post('/api/chat', response_model=ChatResponse)
def chat(body: ChatRequest):
    try:
        state = run_agent(body.message, body.session_id)
        answer = state.get('answer', 'Please try asking in another way.')
        activity = [{'type': 'status', 'message': item} for item in state.get('activity', [])]
        return {
            'answer': answer,
            'reply': answer,
            'sources': state.get('sources', []),
            'used_rag': state.get('used_rag', False),
            'intent': state.get('intent', 'general'),
            'action_status': state.get('action_status', 'none'),
            'activity': activity,
            'tools_used': ['search_pet_knowledge'] if state.get('used_rag') else [],
        }
    except Exception:
        logger.exception('Agent workflow failed')
        raise HTTPException(status_code=502, detail='AI service temporarily unavailable.')


@app.post('/api/chat/stream')
async def chat_stream(body: ChatRequest):
    async def events():
        def event(event_type: str, **payload: object) -> str:
            return f"data: {json.dumps({'type': event_type, **payload})}\n\n"

        yield event('status', message='Understanding your question')
        try:
            state = await asyncio.to_thread(run_agent, body.message, body.session_id)
            activity = state.get('activity', [])
            for item in activity:
                yield event('status', message=item)
            if state.get('used_rag'):
                yield event('tool_started', tool='search_pet_knowledge')
                for source in state.get('sources', []):
                    yield event('source_found', filename=source['filename'], page=source['page_number'])
                yield event('tool_completed', tool='search_pet_knowledge')
            answer = state.get('answer', 'Please try asking in another way.')
            yield event('answer', answer=answer, sources=state.get('sources', []),
                        used_rag=state.get('used_rag', False), intent=state.get('intent', 'general'),
                        action_status=state.get('action_status', 'none'))
            yield event('done')
        except asyncio.CancelledError:
            logger.info('Chat stream cancelled by client')
        except Exception:
            logger.exception('Streaming agent workflow failed')
            yield event('error', message='AI service temporarily unavailable.')

    return StreamingResponse(events(), media_type='text/event-stream', headers={'Cache-Control': 'no-cache'})

@app.post('/api/appointments')
def create_appointment(body: AppointmentCreate):
    result = book_appointment(
        pet_type=body.pet_type,
        pet_name=body.pet_name,
        owner_name=body.owner_name,
        service=body.service,
        appointment_date=body.appointment_date,
        appointment_time=body.appointment_time,
        confirmed=True,
    )
    if not result.get('success'):
        raise HTTPException(status_code=400, detail=result.get('message', 'Appointment could not be booked.'))
    return {'booking_id': result['booking_id'], 'message': result['message']}


@app.post('/api/user/appointments')
def create_user_appointment(body: AppointmentCreate, user: dict = Depends(require_user)):
    result = book_appointment(
        pet_type=body.pet_type,
        pet_name=body.pet_name,
        owner_name=user['full_name'],
        service=body.service,
        appointment_date=body.appointment_date,
        appointment_time=body.appointment_time,
        confirmed=True,
        user_id=user['id'],
    )
    if not result.get('success'):
        raise HTTPException(status_code=400, detail=result.get('message', 'Appointment could not be booked.'))
    return {'booking_id': result['booking_id'], 'message': result['message']}


@app.get('/api/user/appointments')
def list_user_appointments(user: dict = Depends(require_user)):
    with connect() as conn:
        rows = conn.execute('SELECT * FROM appointments WHERE user_id=? ORDER BY appointment_date, appointment_time', (user['id'],)).fetchall()
    return [dict(row) for row in rows]


@app.put('/api/user/appointments/{booking_id}/cancel')
def cancel_user_appointment(booking_id: str, user: dict = Depends(require_user)):
    with connect() as conn:
        cur = conn.execute("UPDATE appointments SET status='Cancelled' WHERE booking_id=? AND user_id=? AND status='Booked'", (booking_id, user['id']))
    if cur.rowcount == 0:
        raise HTTPException(status_code=404, detail='Active booking not found.')
    record_activity('cancelled', f"{user['full_name']} cancelled an appointment", booking_id)
    return {'message': 'Appointment cancelled.'}

@app.get('/api/appointments')
def list_appointments(_: dict = Depends(require_doctor)):
    with connect() as conn:
        rows = conn.execute('SELECT * FROM appointments ORDER BY id DESC').fetchall()
    return [dict(row) for row in rows]

@app.put('/api/appointments/{booking_id}/cancel')
def cancel_appointment(booking_id: str, doctor: dict = Depends(require_doctor)):
    with connect() as conn:
        cur = conn.execute("UPDATE appointments SET status='Cancelled' WHERE booking_id=? AND status='Booked'", (booking_id,))
    if cur.rowcount == 0:
        raise HTTPException(status_code=404, detail='Active booking not found.')
    record_activity('cancelled', f"{doctor['full_name']} cancelled an appointment", booking_id)
    return {'message': 'Appointment cancelled.'}
