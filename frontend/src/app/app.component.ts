import { CommonModule } from '@angular/common';
import { Component } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { AnimalCareApiService } from './animalcare-api.service';
import { ActivityEvent, Appointment, ChatMessage, ChatStreamEvent, DocumentStats, KnowledgeDocument } from './models';
import { HttpEventType } from '@angular/common/http';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <div class="layout">
      <aside class="side">
        <div class="brand"><span class="paw">🐾</span><div><b>AnimalCare AI</b><small>YOUR PET'S WELLNESS PARTNER</small></div></div>
        <div class="intro"><label>CARE THAT CONNECTS</label><h1>Because every<br><em>paw matters.</em></h1><p>Friendly guidance and simple appointment booking for the pets you love.</p></div>
        <div class="pets"><img src="assets/pet-friends.jpg" alt="Friendly cartoon dog and cat"></div>
        <div class="sidebox">🟢 &nbsp; <b>Pet care, made easier</b><small>Ask questions. Plan visits. Feel prepared.</small></div>
        <div class="disclaimer">Educational information only. Consult a veterinarian for medical concerns.</div>
      </aside>

      <main [class.portal-hidden]="adminPortal">
        <button class="portal-switch" (click)="openAdminPortal()">Admin Portal</button>
        <header><div class="spark">✦</div><div><b>AnimalCare Assistant</b><small>● Online · Here to help</small></div><button class="ghost" (click)="showAppointments()" [disabled]="dashboardLoading">Appointments</button></header>
        <section class="welcome"><label>✦ &nbsp; YOUR FRIENDLY PET COMPANION</label><h2>Hi there! How can I help<br>your <em>best friend</em> today?</h2><p>Choose a quick action or ask me anything about your cat or dog.</p></section>
        <section class="actions">
          <button (click)="ask('I want to book a pet appointment. What details do you need?')"><strong>＋</strong><b>Book appointment</b><small>Plan your next visit</small></button>
          <button (click)="ask('Give me everyday pet care tips for cats and dogs.')"><strong>♡</strong><b>Pet care tips</b><small>Everyday wellness</small></button>
          <button (click)="ask('What are common signs that my pet needs a veterinarian?')"><strong>✓</strong><b>Health information</b><small>Know what to watch for</small></button>
        </section>

        <section class="chat" aria-live="polite">
          <div *ngFor="let message of messages" class="msg" [class.user]="message.role === 'user'">
            <span class="avatar">{{ message.role === 'bot' ? '✦' : '☺' }}</span>
            <div class="message-body">
              <div>{{ message.text }}</div>
              <div class="message-meta" *ngIf="message.role === 'bot' && message.usedRag">Knowledge base used</div>
              <div class="sources" *ngIf="message.role === 'bot' && message.sources?.length">
                <small>Sources</small><span *ngFor="let source of message.sources">{{ source.filename }} · page {{ source.page_number }}</span>
              </div>
              <div class="action-status" *ngIf="message.role === 'bot' && message.actionStatus && message.actionStatus !== 'none'">{{ formatStatus(message.actionStatus) }}</div>
              <div class="activity" *ngIf="message.activity?.length"><small *ngFor="let item of message.activity">✓ {{ item }}</small></div>
            </div>
          </div>
          <div *ngIf="loading" class="msg"><span class="avatar">✦</span><div class="message-body"><div>Thinking…</div><small class="loading-note">Checking the AnimalCare assistant</small></div></div>
        </section>

        <div class="composer"><input [(ngModel)]="draft" (keyup.enter)="send()" [disabled]="loading" placeholder="Ask about pet care or appointments…"><button (click)="send()" [disabled]="!draft.trim() || loading">Send ↑</button></div>
        <footer>AnimalCare AI · Made with care for every paw</footer>
      </main>
      <div class="veil document-confirm-veil" *ngIf="documentAction" (click)="cancelDocumentAction()"><section class="confirm-modal" (click)="$event.stopPropagation()"><div class="confirm-icon">!</div><div><span class="eyebrow">KNOWLEDGE BASE</span><h3>{{ documentAction.kind === 'delete' ? 'Delete document?' : 'Re-index document?' }}</h3><p>{{ documentAction.kind === 'delete' ? 'This will remove the PDF and its indexed chunks permanently.' : 'The existing indexed content will be refreshed from this PDF.' }}</p><b class="confirm-file">{{ documentAction.filename }}</b></div><div class="confirm-actions"><button class="document-button cancel-button" (click)="cancelDocumentAction()">Keep document</button><button class="document-button" [class.delete-button]="documentAction.kind === 'delete'" [class.reindex-button]="documentAction.kind === 'reindex'" (click)="confirmDocumentAction()">{{ documentAction.kind === 'delete' ? 'Delete document' : 'Re-index document' }}</button></div></section></div>
      <main *ngIf="adminPortal" class="admin-main">
        <section class="admin-redesign">
          <header class="admin-topbar"><div class="admin-heading"><div class="spark">✦</div><div><b>Admin Portal</b><small>Manage appointments and pet care services</small></div></div><button class="portal-toggle" (click)="closeAdminPortal()">User Portal</button><span class="portal-active">Admin Portal</span></header>
          <section class="dashboard-heading"><span>ADMIN PORTAL</span><h1>Admin Dashboard</h1><p>Monitor appointments, manage pet visits and oversee your veterinary platform.</p></section>
          <section class="dashboard-stats"><article><span class="stat-icon">▣</span><div><strong>{{ appointments.length }}</strong><small>Total Appointments</small></div></article><article><span class="stat-icon success-icon">✓</span><div><strong>{{ upcomingCount }}</strong><small>Upcoming Appointments</small></div></article><article><span class="stat-icon amber-icon">◷</span><div><strong>{{ todayCount }}</strong><small>Today's Appointments</small></div></article><article><span class="stat-icon paw-icon">●</span><div><strong>{{ totalPets }}</strong><small>Total Pets</small></div></article><article><span class="stat-icon">▤</span><div><strong>{{ documentStats?.total_documents || 0 }}</strong><small>PDF Documents</small></div></article></section>
          <section class="dashboard-columns"><article class="appointments-panel"><div class="panel-title"><div><span class="eyebrow">CLINIC SCHEDULE</span><h2>Appointments Overview</h2></div><button class="view-all" (click)="showAdminAppointments()">View All →</button></div><div class="appointment-summary"><div><strong>{{ upcomingCount }}</strong><span>Upcoming</span></div><div class="summary-complete"><strong>{{ appointmentCount('Completed') }}</strong><span>Completed</span></div><div class="summary-pending"><strong>{{ appointmentCount('Pending') }}</strong><span>Pending</span></div><div class="summary-cancelled"><strong>{{ appointmentCount('Cancelled') }}</strong><span>Cancelled</span></div></div><div class="table-heading"><h3>Upcoming Appointments</h3><span>{{ upcomingRows.length }} scheduled</span></div><div class="appointments-table" *ngIf="upcomingRows.length; else noUpcoming"><table><thead><tr><th>Date &amp; Time</th><th>Pet Name</th><th>Pet Type</th><th>Service</th><th>Owner</th><th>Status</th><th>Actions</th></tr></thead><tbody><tr *ngFor="let appointment of upcomingRows"><td>{{ appointment.appointment_date }}<small>{{ appointment.appointment_time }}</small></td><td><b>{{ appointment.pet_name }}</b></td><td>{{ appointment.pet_type | titlecase }}</td><td>{{ appointment.service }}</td><td>{{ appointment.owner_name }}</td><td><span class="status-badge" [class.status-pending]="appointment.status === 'Pending'" [class.status-cancelled]="appointment.status === 'Cancelled'">{{ displayAppointmentStatus(appointment) }}</span></td><td><button class="icon-action" title="View appointment" (click)="openAppointmentDetails(appointment)">◉</button></td></tr></tbody></table></div><ng-template #noUpcoming><div class="empty-state">No upcoming appointments are scheduled.</div></ng-template></article><article class="activity-panel"><div class="panel-title"><div><span class="eyebrow">SYSTEM EVENTS</span><h2>Recent Activity</h2></div><button class="view-all" (click)="showAdminSection('activity')">View All →</button></div><div class="activity-list" *ngIf="activityEvents.length; else noActivity"><div *ngFor="let event of activityEvents | slice:0:6" class="activity-item"><span class="activity-dot" [class.activity-success]="event.event_type === 'indexed'" [class.activity-danger]="event.event_type === 'failed'"></span><div><b>{{ event.message }}</b><small>{{ event.filename || 'AnimalCare platform' }}</small><time>{{ event.created_at | date:'MMM d, y · h:mm a' }}</time></div></div></div><ng-template #noActivity><div class="empty-state">No recent backend activity.</div></ng-template></article></section>
          <section class="quick-actions"><div><span class="eyebrow">SHORTCUTS</span><h2>Quick Actions</h2></div><button class="quick-primary" (click)="showAdminAppointments()">▣ <span>View Appointments</span></button><button (click)="openAdminKnowledge()">▤ <span>Manage Knowledge Base</span></button><button (click)="closeAdminPortal()">□ <span>Open AI Chat</span></button></section>
        </section>
        <section class="admin-redesign">
          <header class="admin-topbar"><div class="admin-heading"><div class="spark">✦</div><div><b>Admin Portal</b><small>Manage appointments and pet care services</small></div></div><button class="portal-toggle" (click)="closeAdminPortal()">User Portal</button><span class="portal-active">Admin Portal</span></header>
          <section class="dashboard-heading"><span>ADMIN PORTAL</span><h1>Admin Dashboard</h1><p>Monitor appointments, manage pet visits and oversee your veterinary platform.</p></section>
          <section class="dashboard-stats"><article><span class="stat-icon">▣</span><div><strong>{{ appointments.length }}</strong><small>Total Appointments</small></div></article><article><span class="stat-icon success-icon">✓</span><div><strong>{{ upcomingCount }}</strong><small>Upcoming Appointments</small></div></article><article><span class="stat-icon amber-icon">◷</span><div><strong>{{ todayCount }}</strong><small>Today's Appointments</small></div></article><article><span class="stat-icon paw-icon">●</span><div><strong>{{ totalPets }}</strong><small>Total Pets</small></div></article><article><span class="stat-icon">▤</span><div><strong>{{ documentStats?.total_documents || 0 }}</strong><small>PDF Documents</small></div></article></section>
          <section class="dashboard-columns"><article class="appointments-panel"><div class="panel-title"><div><span class="eyebrow">CLINIC SCHEDULE</span><h2>Appointments Overview</h2></div><button class="view-all" (click)="showAdminAppointments()">View All →</button></div><div class="appointment-summary"><div><strong>{{ upcomingCount }}</strong><span>Upcoming</span></div><div class="summary-complete"><strong>{{ appointmentCount('Completed') }}</strong><span>Completed</span></div><div class="summary-pending"><strong>{{ appointmentCount('Pending') }}</strong><span>Pending</span></div><div class="summary-cancelled"><strong>{{ appointmentCount('Cancelled') }}</strong><span>Cancelled</span></div></div><div class="table-heading"><h3>Upcoming Appointments</h3><span>{{ upcomingRows.length }} scheduled</span></div><div class="appointments-table" *ngIf="upcomingRows.length; else noUpcoming"><table><thead><tr><th>Date &amp; Time</th><th>Pet Name</th><th>Pet Type</th><th>Service</th><th>Owner</th><th>Status</th><th>Actions</th></tr></thead><tbody><tr *ngFor="let appointment of upcomingRows"><td>{{ appointment.appointment_date }}<small>{{ appointment.appointment_time }}</small></td><td><b>{{ appointment.pet_name }}</b></td><td>{{ appointment.pet_type | titlecase }}</td><td>{{ appointment.service }}</td><td>{{ appointment.owner_name }}</td><td><span class="status-badge" [class.status-pending]="appointment.status === 'Pending'" [class.status-cancelled]="appointment.status === 'Cancelled'">{{ displayAppointmentStatus(appointment) }}</span></td><td><button class="icon-action" title="View appointment" (click)="openAppointmentDetails(appointment)">◉</button></td></tr></tbody></table></div><ng-template #noUpcoming><div class="empty-state">No upcoming appointments are scheduled.</div></ng-template></article><article class="activity-panel"><div class="panel-title"><div><span class="eyebrow">SYSTEM EVENTS</span><h2>Recent Activity</h2></div><button class="view-all" (click)="showAdminSection('activity')">View All →</button></div><div class="activity-list" *ngIf="activityEvents.length; else noActivity"><div *ngFor="let event of activityEvents | slice:0:6" class="activity-item"><span class="activity-dot" [class.activity-success]="event.event_type === 'indexed'" [class.activity-danger]="event.event_type === 'failed'"></span><div><b>{{ event.message }}</b><small>{{ event.filename || 'AnimalCare platform' }}</small><time>{{ event.created_at | date:'MMM d, y · h:mm a' }}</time></div></div></div><ng-template #noActivity><div class="empty-state">No recent backend activity.</div></ng-template></article></section>
          <section class="quick-actions"><div><span class="eyebrow">SHORTCUTS</span><h2>Quick Actions</h2></div><button class="quick-primary" (click)="showAdminAppointments()">▣ <span>View Appointments</span></button><button (click)="openAdminKnowledge()">▤ <span>Manage Knowledge Base</span></button><button (click)="closeAdminPortal()">□ <span>Open AI Chat</span></button></section>
        </section>
        <header><div class="spark">✦</div><div><b>AnimalCare Admin Portal</b><small>Demo administration workspace</small></div><button class="ghost" (click)="closeAdminPortal()">User Portal</button></header>
        <section class="welcome admin-welcome"><label>ADMIN DASHBOARD</label><h2>Knowledge base control center</h2><p>Manage indexed pet-care documents and monitor real backend activity.</p></section>
        <div class="stats admin-stats" *ngIf="documentStats"><span><b>{{ documentStats.total_documents }}</b>Total PDFs</span><span><b>{{ documentStats.indexed_documents }}</b>Indexed</span><span><b>{{ documentStats.processing_documents || 0 }}</b>Processing</span><span><b>{{ documentStats.failed_documents }}</b>Failed</span><span><b>{{ documentStats.total_chunks }}</b>Vector chunks</span></div>
        <nav class="admin-nav"><button [class.active]="adminSection === 'dashboard'" (click)="showAdminSection('dashboard')">Dashboard</button><button [class.active]="adminSection === 'knowledge'" (click)="openAdminKnowledge()">Knowledge Base</button><button [class.active]="adminSection === 'activity'" (click)="showAdminSection('activity')">AI Chat Activity</button><button [class.active]="adminSection === 'appointments'" (click)="showAdminAppointments()">Appointments</button><button [class.active]="adminSection === 'settings'" (click)="showAdminSection('settings')">Settings</button></nav>
        <div class="admin-actions"><button class="primary" (click)="openAdminKnowledge()">Manage Knowledge Base</button><button class="ghost" (click)="loadAdminData()">Refresh dashboard</button></div>
        <section class="admin-grid"><article class="admin-card"><h3>Recent activity</h3><p *ngIf="!activityEvents.length">No backend activity recorded yet.</p><div class="activity-row" *ngFor="let event of activityEvents"><b>{{ formatStatus(event.event_type) }}</b><span>{{ event.message }}<ng-container *ngIf="event.filename"> · {{ event.filename }}</ng-container></span><small>{{ event.created_at }}</small></div></article><article class="admin-card"><h3>Documents</h3><div class="activity-row" *ngFor="let document of documents"><b>{{ document.category }}</b><span>{{ document.filename }} · {{ document.chunk_count }} chunks</span><small>{{ formatStatus(document.status) }}</small></div></article></section>
      </main>
    </div>

    <div class="veil" *ngIf="knowledgeOpen" (click)="closeKnowledgeBase()"><section class="modal knowledge" (click)="$event.stopPropagation()">
      <div class="modalhead"><h3>Pet Care Knowledge Base <small>(demo admin)</small></h3><button (click)="closeKnowledgeBase()">×</button></div>
      <div class="dropzone" (dragover)="$event.preventDefault()" (drop)="dropFile($event)"><input #pdfInput type="file" accept="application/pdf" (change)="selectFile($event)" hidden><p>Drag a PDF here or <button class="link-button" (click)="pdfInput.click()">choose a file</button></p><small *ngIf="selectedFile">{{ selectedFile.name }} · {{ formatBytes(selectedFile.size) }}</small></div>
      <button class="primary" (click)="uploadSelected()" [disabled]="!selectedFile || uploading">{{ uploading ? 'Processing… ' + uploadProgress + '%' : 'Upload and index PDF' }}</button>
      <p class="error" *ngIf="knowledgeError">{{ knowledgeError }}</p>
      <div class="stats" *ngIf="documentStats"><span><b>{{ documentStats.total_documents }}</b> PDFs</span><span><b>{{ documentStats.indexed_documents }}</b> indexed</span><span><b>{{ documentStats.total_chunks }}</b> chunks</span><span><b>{{ documentStats.failed_documents }}</b> failed</span></div>
      <article class="document" *ngFor="let document of documents"><b>{{ document.filename }}</b><small>{{ document.category }} · {{ formatBytes(document.file_size) }} · {{ document.chunk_count }} chunks · {{ formatStatus(document.status) }}</small><small *ngIf="document.error" class="error">{{ document.error }}</small><div class="document-actions"><button class="document-button reindex-button" (click)="reindex(document.document_id)">Re-index</button><button *ngIf="document.status === 'failed'" class="document-button retry-button" (click)="retry(document.document_id)">Retry</button><button class="document-button delete-button" (click)="remove(document.document_id)">Delete</button></div></article>
    </section></div>

    <div class="veil" *ngIf="selectedAppointment" (click)="closeAppointmentDetails()"><section class="modal appointment-details" (click)="$event.stopPropagation()"><div class="modalhead"><h3>Appointment Details</h3><button (click)="closeAppointmentDetails()">×</button></div><div class="detail-grid"><div><small>Booking ID</small><b>{{ selectedAppointment.booking_id }}</b></div><div><small>Status</small><b>{{ displayAppointmentStatus(selectedAppointment) }}</b></div><div><small>Pet Name</small><b>{{ selectedAppointment.pet_name }}</b></div><div><small>Pet Type</small><b>{{ selectedAppointment.pet_type | titlecase }}</b></div><div><small>Owner</small><b>{{ selectedAppointment.owner_name }}</b></div><div><small>Service</small><b>{{ selectedAppointment.service }}</b></div><div><small>Date</small><b>{{ selectedAppointment.appointment_date }}</b></div><div><small>Time</small><b>{{ selectedAppointment.appointment_time }}</b></div></div><section class="booked-list"><div class="booked-list-header"><h4>Booked Appointments</h4><span>{{ bookedAppointments.length }} active</span></div><div class="booked-rows" *ngIf="bookedAppointments.length; else noBookedAppointments"><div class="booked-row" *ngFor="let booked of bookedAppointments"><div><b>{{ booked.pet_name }} · {{ booked.service }}</b><span>{{ booked.owner_name }} · {{ booked.appointment_date }} at {{ booked.appointment_time }}</span><small>Booking ID: {{ booked.booking_id }}</small></div><span class="status-badge">Booked</span></div></div><ng-template #noBookedAppointments><div class="empty-state">No booked appointments.</div></ng-template></section><button class="primary" *ngIf="selectedAppointment.status === 'Booked'" (click)="cancelAsDoctor(selectedAppointment.booking_id); closeAppointmentDetails()">Cancel appointment</button></section></div>

    <div class="veil" *ngIf="open" (click)="closeAppointments()"><section class="modal" (click)="$event.stopPropagation()">
      <div class="modalhead"><h3>Recent appointments</h3><button (click)="closeAppointments()">×</button></div>
      <p *ngIf="dashboardLoading">Loading appointments…</p><p class="error" *ngIf="dashboardError">{{ dashboardError }}</p><p *ngIf="!dashboardLoading && !dashboardError && !appointments.length">No appointments yet.</p>
      <article *ngFor="let appointment of appointments"><b>{{ appointment.pet_name }} · {{ appointment.service }}</b><small>{{ appointment.pet_type }} · {{ appointment.appointment_date }} at {{ appointment.appointment_time }} · {{ appointment.status }}</small><small>Booking ID: {{ appointment.booking_id }}</small></article>
    </section></div>
  `
})
export class AppComponent {
  readonly sessionId = `web-${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`;
  draft = '';
  loading = false;
  liveActivity = '';
  open = false;
  dashboardLoading = false;
  dashboardError = '';
  appointments: Appointment[] = [];
  knowledgeOpen = false;
  documents: KnowledgeDocument[] = [];
  documentStats: DocumentStats | null = null;
  selectedFile: File | null = null;
  uploading = false;
  uploadProgress = 0;
  knowledgeError = '';
  documentAction: { kind: 'reindex' | 'delete'; documentId: string; filename: string } | null = null;
  adminPortal = false;
  adminSection: 'dashboard' | 'knowledge' | 'activity' | 'appointments' | 'settings' = 'dashboard';
  activityEvents: ActivityEvent[] = [];
  selectedAppointment: Appointment | null = null;
  messages: ChatMessage[] = [{ role: 'bot', text: 'Welcome! I can help with general cat and dog care information or appointment questions. What would you like to do today?' }];

  constructor(private readonly api: AnimalCareApiService) {}

  openAdminPortal(): void { this.adminPortal = true; this.loadAdminData(); }
  closeAdminPortal(): void { this.adminPortal = false; }
  showAdminSection(section: 'dashboard' | 'knowledge' | 'activity' | 'appointments' | 'settings'): void { this.adminSection = section; }
  openAdminKnowledge(): void { this.adminSection = 'knowledge'; this.showKnowledgeBase(); }
  showAdminAppointments(): void { this.adminSection = 'appointments'; this.showAppointments(); }
  get upcomingRows(): Appointment[] {
    const today = new Date().toISOString().slice(0, 10);
    return this.appointments.filter(item => item.status !== 'Cancelled' && item.status !== 'Completed' && item.appointment_date >= today).sort((a, b) => `${a.appointment_date} ${a.appointment_time}`.localeCompare(`${b.appointment_date} ${b.appointment_time}`)).slice(0, 6);
  }
  get upcomingCount(): number { return this.appointments.filter(item => this.upcomingRows.includes(item)).length; }
  get todayCount(): number { const today = new Date().toISOString().slice(0, 10); return this.appointments.filter(item => item.appointment_date === today && item.status !== 'Cancelled').length; }
  get totalPets(): number { return new Set(this.appointments.map(item => item.pet_name.trim().toLowerCase()).filter(Boolean)).size; }
  get bookedAppointments(): Appointment[] { return this.appointments.filter(item => item.status.toLowerCase() === 'booked'); }
  appointmentCount(status: string): number { return this.appointments.filter(item => item.status.toLowerCase() === status.toLowerCase()).length; }
  displayAppointmentStatus(appointment: Appointment): string { return appointment.status === 'Booked' && this.upcomingRows.includes(appointment) ? 'Upcoming' : appointment.status; }
  openAppointmentDetails(appointment: Appointment): void { this.selectedAppointment = appointment; }
  closeAppointmentDetails(): void { this.selectedAppointment = null; }
  cancelAsDoctor(bookingId: string): void { if (confirm(`Cancel appointment ${bookingId}?`)) this.api.cancelAppointment(bookingId).subscribe({ next: () => this.showAppointments(), error: () => this.dashboardError = 'Unable to cancel that appointment.' }); }
  loadAdminData(): void {
    this.api.getAppointments().subscribe({ next: appointments => this.appointments = appointments, error: () => this.appointments = [] });
    this.api.documentStats().subscribe({ next: stats => { this.documentStats = stats; this.documents = stats.documents; }, error: () => this.knowledgeError = 'Unable to load dashboard statistics.' });
    this.api.adminActivity().subscribe({ next: result => this.activityEvents = result.events, error: () => this.activityEvents = [] });
  }

  ask(message: string): void {
    this.draft = message;
    this.send();
  }

  send(): void {
    const message = this.draft.trim();
    if (!message || this.loading) return;
    this.messages.push({ role: 'user', text: message });
    this.draft = '';
    this.loading = true;
    const activity: string[] = [];
    this.api.streamChat(message, this.sessionId).subscribe({
      next: (event: ChatStreamEvent) => {
        if (event.message) { this.liveActivity = event.message; activity.push(event.message); }
        if (event.type === 'source_found' && event.filename) activity.push(`Retrieved ${event.filename} · page ${event.page}`);
        if (event.type === 'answer') {
          this.messages.push({ role: 'bot', text: event.answer || 'The assistant returned an empty answer.', sources: event.sources || [], usedRag: event.used_rag, intent: event.intent, actionStatus: event.action_status, activity });
        }
      },
      error: error => {
        this.messages.push({ role: 'bot', text: error?.error?.detail || 'I could not reach the AnimalCare assistant. Please check that FastAPI is running and try again.' });
        this.loading = false;
      },
      complete: () => { this.loading = false; this.liveActivity = ''; }
    });
  }

  showAppointments(): void {
    this.open = true;
    this.dashboardLoading = true;
    this.dashboardError = '';
    this.api.getAppointments().subscribe({
      next: appointments => { this.appointments = appointments; this.dashboardLoading = false; },
      error: () => { this.appointments = []; this.dashboardLoading = false; this.dashboardError = 'Unable to load appointments. Please check the backend connection.'; }
    });
  }

  closeAppointments(): void { this.open = false; }

  formatStatus(status: string): string { return status.replaceAll('_', ' '); }

  showKnowledgeBase(): void { this.knowledgeOpen = true; this.loadKnowledgeBase(); }
  closeKnowledgeBase(): void { this.knowledgeOpen = false; }
  loadKnowledgeBase(): void {
    this.knowledgeError = '';
    this.api.documentStats().subscribe({ next: stats => { this.documentStats = stats; this.documents = stats.documents; }, error: () => this.knowledgeError = 'Unable to load knowledge-base status.' });
    this.api.adminActivity().subscribe({ next: result => this.activityEvents = result.events, error: () => undefined });
  }
  selectFile(event: Event): void { const input = event.target as HTMLInputElement; this.setFile(input.files?.[0] || null); }
  dropFile(event: DragEvent): void { event.preventDefault(); this.setFile(event.dataTransfer?.files?.[0] || null); }
  setFile(file: File | null): void { this.knowledgeError = ''; this.selectedFile = file && file.type === 'application/pdf' && file.size <= 10 * 1024 * 1024 ? file : null; if (file && !this.selectedFile) this.knowledgeError = 'Choose a PDF smaller than 10 MB.'; }
  uploadSelected(): void {
    if (!this.selectedFile) return;
    this.uploading = true; this.uploadProgress = 0;
    this.api.uploadDocument(this.selectedFile).subscribe({ next: event => { if ((event as any).type === HttpEventType.UploadProgress) this.uploadProgress = Math.round(100 * ((event as any).loaded || 0) / ((event as any).total || 1)); }, error: error => { this.knowledgeError = error?.error?.detail || 'Upload or indexing failed.'; this.uploading = false; }, complete: () => { this.uploading = false; this.selectedFile = null; this.loadKnowledgeBase(); } });
  }
  askDocumentAction(kind: 'reindex' | 'delete', documentId: string, filename: string): void { this.documentAction = { kind, documentId, filename }; }
  cancelDocumentAction(): void { this.documentAction = null; }
  confirmDocumentAction(): void {
    if (!this.documentAction) return;
    const action = this.documentAction;
    this.documentAction = null;
    const request = action.kind === 'delete' ? this.api.deleteDocument(action.documentId) : this.api.reindexDocument(action.documentId);
    request.subscribe({ next: () => this.loadKnowledgeBase(), error: () => this.knowledgeError = action.kind === 'delete' ? 'Delete failed.' : 'Re-index failed.' });
  }
  reindex(documentId: string): void { const document = this.documents.find(item => item.document_id === documentId); this.askDocumentAction('reindex', documentId, document?.filename || documentId); }
  retry(documentId: string): void { this.api.retryDocument(documentId).subscribe({ next: () => this.loadKnowledgeBase(), error: () => this.knowledgeError = 'Retry failed.' }); }
  remove(documentId: string): void { const document = this.documents.find(item => item.document_id === documentId); this.askDocumentAction('delete', documentId, document?.filename || documentId); }
  formatBytes(size: number): string { return `${(size / 1024 / 1024).toFixed(2)} MB`; }
}
