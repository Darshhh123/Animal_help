export interface DocumentSource {
  filename: string;
  page_number: number;
}

export interface ChatResponse {
  answer: string;
  reply?: string;
  sources: DocumentSource[];
  used_rag: boolean;
  intent: string;
  action_status: string;
  activity?: { type: string; message: string }[];
  tools_used?: string[];
}

export interface ChatMessage {
  role: 'user' | 'bot';
  text: string;
  sources?: DocumentSource[];
  usedRag?: boolean;
  intent?: string;
  actionStatus?: string;
  activity?: string[];
}

export interface KnowledgeDocument {
  document_id: string;
  filename: string;
  category: string;
  file_size: number;
  status: string;
  chunk_count: number;
  uploaded_at: string;
  last_indexed_at?: string;
  error?: string | null;
}

export interface DocumentStats {
  total_documents: number;
  indexed_documents: number;
  failed_documents: number;
  processing_documents?: number;
  total_chunks: number;
  documents: KnowledgeDocument[];
}

export interface ActivityEvent {
  event_type: string;
  message: string;
  filename?: string;
  created_at: string;
}

export interface ChatStreamEvent {
  type: string;
  message?: string;
  answer?: string;
  sources?: DocumentSource[];
  used_rag?: boolean;
  intent?: string;
  action_status?: string;
  filename?: string;
  page?: number;
}

export interface DoctorProfile {
  id: number;
  full_name: string;
  email: string;
  phone: string;
  specialty: string;
  clinic_name: string;
  open_time: string;
  close_time: string;
}

export interface UserProfile {
  id: number;
  full_name: string;
  email: string;
  phone: string;
}

export interface Appointment {
  booking_id: string;
  pet_type: string;
  pet_name: string;
  service: string;
  appointment_date: string;
  appointment_time: string;
  owner_name: string;
  status: string;
}
