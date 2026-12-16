import { Injectable } from '@angular/core';
import { HttpClient, HttpHeaders } from '@angular/common/http';
import { Observable } from 'rxjs';
import { ActivityEvent, Appointment, ChatResponse, ChatStreamEvent, DoctorProfile, DocumentStats, KnowledgeDocument } from './models';
import { environment } from '../environments/environment';

@Injectable({ providedIn: 'root' })
export class AnimalCareApiService {
  private readonly apiUrl = environment.apiUrl;

  constructor(private readonly http: HttpClient) {}

  private doctorOptions(): { headers: HttpHeaders } {
    const token = localStorage.getItem('animalcare_doctor_token');
    return { headers: token ? new HttpHeaders({ Authorization: `Bearer ${token}` }) : new HttpHeaders() };
  }

  loginDoctor(email: string, password: string): Observable<{ token: string; doctor: DoctorProfile }> {
    return this.http.post<{ token: string; doctor: DoctorProfile }>(`${this.apiUrl}/doctor/login`, { email, password });
  }

  doctorMe(): Observable<DoctorProfile> {
    return this.http.get<DoctorProfile>(`${this.apiUrl}/doctor/me`, this.doctorOptions());
  }

  updateDoctor(profile: Partial<DoctorProfile> & { new_password?: string }): Observable<DoctorProfile> {
    return this.http.put<DoctorProfile>(`${this.apiUrl}/doctor/me`, profile, this.doctorOptions());
  }

  logoutDoctor(): Observable<unknown> {
    return this.http.delete(`${this.apiUrl}/doctor/session`, this.doctorOptions());
  }

  chat(message: string): Observable<ChatResponse> {
    return this.http.post<ChatResponse>(`${this.apiUrl}/chat`, { message });
  }

  getAppointments(): Observable<Appointment[]> {
    return this.http.get<Appointment[]>(`${this.apiUrl}/appointments`, this.doctorOptions());
  }

  cancelAppointment(bookingId: string): Observable<unknown> {
    return this.http.put(`${this.apiUrl}/appointments/${encodeURIComponent(bookingId)}/cancel`, {}, this.doctorOptions());
  }

  listDocuments(): Observable<KnowledgeDocument[]> {
    return this.http.get<KnowledgeDocument[]>(`${this.apiUrl}/documents`, this.doctorOptions());
  }

  documentStats(): Observable<DocumentStats> {
    return this.http.get<DocumentStats>(`${this.apiUrl}/documents/stats`, this.doctorOptions());
  }

  uploadDocument(file: File): Observable<unknown> {
    const body = new FormData();
    body.append('file', file, file.name);
    return this.http.post(`${this.apiUrl}/documents/upload`, body, { ...this.doctorOptions(), reportProgress: true, observe: 'events' });
  }

  retryDocument(filename: string): Observable<unknown> {
    return this.http.post(`${this.apiUrl}/documents/${encodeURIComponent(filename)}/retry`, {}, this.doctorOptions());
  }

  deleteDocument(filename: string): Observable<unknown> {
    return this.http.delete(`${this.apiUrl}/documents/${encodeURIComponent(filename)}`, this.doctorOptions());
  }

  reindexDocument(documentId: string): Observable<unknown> {
    return this.http.post(`${this.apiUrl}/documents/${encodeURIComponent(documentId)}/reindex`, {}, this.doctorOptions());
  }

  documentStatus(documentId: string): Observable<KnowledgeDocument> {
    return this.http.get<KnowledgeDocument>(`${this.apiUrl}/documents/${encodeURIComponent(documentId)}/status`, this.doctorOptions());
  }

  adminActivity(): Observable<{ events: ActivityEvent[] }> {
    return this.http.get<{ events: ActivityEvent[] }>(`${this.apiUrl}/admin/activity`, this.doctorOptions());
  }

  streamChat(message: string, sessionId?: string): Observable<ChatStreamEvent> {
    return new Observable(observer => {
      const controller = new AbortController();
      fetch(`${this.apiUrl}/chat/stream`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message, session_id: sessionId }), signal: controller.signal
      }).then(async response => {
        if (!response.ok || !response.body) throw new Error('The assistant could not be reached.');
        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';
        while (true) {
          const part = await reader.read();
          if (part.done) break;
          buffer += decoder.decode(part.value, { stream: true });
          const records = buffer.split('\n\n');
          buffer = records.pop() || '';
          for (const record of records) {
            const line = record.split('\n').find(item => item.startsWith('data: '));
            if (line) observer.next(JSON.parse(line.slice(6)) as ChatStreamEvent);
          }
        }
        observer.complete();
      }).catch(error => observer.error(error));
      return () => controller.abort();
    });
  }
}
