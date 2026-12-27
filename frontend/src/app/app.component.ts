import { CommonModule } from '@angular/common';
import { Component } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { HttpEventType } from '@angular/common/http';
import { Observable } from 'rxjs';
import { AnimalCareApiService } from './animalcare-api.service';
import { AuthService } from './auth.service';
import { ActivityEvent, Appointment, ChatMessage, ChatStreamEvent, DoctorProfile, DocumentStats, KnowledgeDocument, UserProfile } from './models';

type OwnerView = 'dashboard' | 'assistant' | 'book' | 'appointments' | 'pets' | 'profile';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <section class="auth-page" *ngIf="authPage">
      <div class="auth-visual"><div class="auth-brand"><span class="brand-mark">✣</span><strong>AnimalCare AI</strong></div><span class="eyebrow">SMART CARE. HAPPY PETS.</span><h1>Every Paw<br>Deserves<br><em>Exceptional Care</em></h1><p>Ask pet care questions, book vet visits,<br>and keep your clinic knowledge organised.</p><img src="assets/pet-friends.jpg" alt="Happy dog and cat"></div>
      <section class="auth-page-card"><div class="auth-page-heading"><h2>Welcome Back</h2><p>{{ authRole === 'doctor' ? 'Clinic admin sign in' : authMode === 'login' ? 'Sign in to continue' : 'Create your pet-owner account' }}</p></div><div class="role-switch"><button [class.active]="authRole === 'user'" (click)="setAuthRole('user')">Pet Owner</button><button [class.active]="authRole === 'doctor'" (click)="setAuthRole('doctor')">Clinic Admin</button></div><div class="auth-tabs" *ngIf="authRole === 'user'"><button [class.active]="authMode === 'login'" (click)="authMode = 'login'; authError = ''">Sign In</button><button [class.active]="authMode === 'register'" (click)="authMode = 'register'; authError = ''">Create Account</button></div><form (ngSubmit)="submitAuth()"><input *ngIf="authRole === 'user' && authMode === 'register'" [(ngModel)]="authName" name="authName" placeholder="Full name" required><input *ngIf="authRole === 'user' && authMode === 'register'" [(ngModel)]="authPhone" name="authPhone" placeholder="Phone number (optional)"><input [(ngModel)]="authEmail" name="authEmail" type="email" placeholder="Email address" required><input [(ngModel)]="authPassword" name="authPassword" type="password" placeholder="Password" required><input *ngIf="authRole === 'user' && authMode === 'register'" [(ngModel)]="authConfirm" name="authConfirm" type="password" placeholder="Confirm password" required><p class="error" *ngIf="authError">{{ authError }}</p><button class="primary auth-submit" type="submit" [disabled]="authLoading">{{ authLoading ? 'Please wait…' : authRole === 'doctor' || authMode === 'login' ? 'Sign In' : 'Create Account' }}</button></form><small class="auth-foot">Educational information only. Consult a veterinarian for medical concerns.</small></section>
    </section>

    <div class="app-shell" *ngIf="!authPage" [class.admin-mode]="adminPortal">
      <aside class="sidebar">
        <div class="brand"><span class="brand-mark">✣</span><div><strong>AnimalCare AI</strong><small>Smart Care. Happy Pets.</small></div></div>
        <nav class="nav-list" *ngIf="!adminPortal">
          <button [class.active]="view === 'dashboard'" (click)="go('dashboard')"><span>⌂</span>Dashboard</button>
          <button [class.active]="view === 'assistant'" (click)="go('assistant')"><span>✦</span>AI Pet Assistant</button>
          <button [class.active]="view === 'book'" (click)="go('book')"><span>▣</span>Book Appointment</button>
          <button [class.active]="view === 'appointments'" (click)="go('appointments')"><span>◷</span>My Appointments</button>
          <button [class.active]="view === 'pets'" (click)="go('pets')"><span>♧</span>My Pets</button>
          <button [class.active]="view === 'profile'" (click)="go('profile')"><span>◉</span>Profile</button>
          <button class="sign-out" (click)="signOut()"><span>↪</span>Sign Out</button>
        </nav>
        <nav class="nav-list" *ngIf="adminPortal">
          <button [class.active]="adminSection === 'dashboard'" (click)="adminSection = 'dashboard'"><span>⌂</span>Dashboard</button>
          <button [class.active]="adminSection === 'appointments'" (click)="adminSection = 'appointments'"><span>◷</span>Appointments</button>
          <button [class.active]="adminSection === 'knowledge'" (click)="adminSection = 'knowledge'; loadKnowledgeBase()"><span>▤</span>Knowledge Base</button>
          <button [class.active]="adminSection === 'activity'" (click)="adminSection = 'activity'"><span>◌</span>RAG Monitoring</button>
          <button [class.active]="adminSection === 'settings'" (click)="adminSection = 'settings'"><span>◉</span>Profile</button>
          <button class="sign-out" (click)="signOut()"><span>↪</span>Sign Out</button>
        </nav>
        <div class="sidebar-foot"><div class="paw-orbit">✣</div><strong>Happy Pets,<br>Healthy Lives</strong></div>
      </aside>

      <main class="workspace">
        <header class="topbar"><div class="page-title"><span class="mobile-brand">✣</span><div><h1>{{ adminPortal ? adminTitle : pageTitle }}</h1><p>{{ adminPortal ? 'Clinic management overview' : pageSubtitle }}</p></div></div><div class="top-actions"><button class="icon-button">♧</button><button class="user-menu" (click)="go('profile')"><span class="avatar">{{ userInitials }}</span><span>{{ user?.full_name || 'Guest' }}</span><small>⌄</small></button><button class="admin-link" *ngIf="!adminPortal" (click)="openAdminPortal()">Clinic Admin</button></div></header>

        <ng-container *ngIf="!adminPortal">
          <section class="page-content" *ngIf="view === 'dashboard'">
            <section class="hero-card"><div><span class="eyebrow">YOUR PET'S WELLNESS PARTNER</span><h2>Healthy Pets.<br><em>Happier You.</em></h2><p>Get expert pet care guidance, book appointments<br>and give the best care to your furry friends.</p><button class="primary" (click)="go('assistant')">Chat with AI Assistant <b>→</b></button></div><img src="assets/pet-friends.jpg" alt="Happy dog and cat"></section>
            <section class="stat-grid"><article><span class="stat-icon orange">▣</span><div><small>Total Appointments</small><strong>{{ ownerAppointments.length }}</strong></div></article><article><span class="stat-icon blue">◷</span><div><small>Upcoming</small><strong>{{ ownerUpcomingCount }}</strong></div></article><article><span class="stat-icon green">✓</span><div><small>Completed</small><strong>{{ ownerCount('Completed') }}</strong></div></article></section>
            <section class="dashboard-grid"><article class="card appointment-card"><div class="section-heading"><div><span class="eyebrow">YOUR SCHEDULE</span><h3>Upcoming Appointment</h3></div><button class="text-button" (click)="go('appointments')">View all →</button></div><div class="next-appointment" *ngIf="ownerUpcoming[0]; else noOwnerAppointments"><div class="pet-thumb">🐶</div><div><strong>{{ ownerUpcoming[0].pet_name }}</strong><small>{{ ownerUpcoming[0].service }}</small><small>{{ ownerUpcoming[0].appointment_date }} · {{ ownerUpcoming[0].appointment_time }}</small></div><button class="soft-button" (click)="go('appointments')">View details →</button></div><ng-template #noOwnerAppointments><div class="empty-card">No upcoming appointment yet.<button class="text-button" (click)="go('book')">Book a visit →</button></div></ng-template></article><article class="card quick-card"><div class="section-heading"><div><span class="eyebrow">MAKE IT EASY</span><h3>Quick Actions</h3></div></div><button (click)="go('book')"><span>▣</span>Book Appointment <b>→</b></button><button (click)="go('assistant')"><span>✦</span>Ask AI Assistant <b>→</b></button></article></section>
          </section>

          <section class="page-content" *ngIf="view === 'assistant'"><div class="assistant-header"><div class="assistant-icon">✦</div><div><h2>AI Pet Assistant</h2><p>Your smart pet care companion</p></div><span class="online-dot">● Online</span></div><section class="chat-panel"><div class="message-list" aria-live="polite"><div *ngFor="let message of messages" class="chat-message" [class.from-user]="message.role === 'user'"><span class="message-avatar">{{ message.role === 'bot' ? '✦' : userInitials }}</span><div class="bubble"><p>{{ message.text }}</p><small *ngIf="message.role === 'bot' && message.usedRag" class="grounded">✓ Knowledge base used</small><div class="sources" *ngIf="message.sources?.length"><span *ngFor="let source of message.sources">▧ {{ source.filename }} · page {{ source.page_number }}</span></div></div></div><div *ngIf="loading" class="chat-message"><span class="message-avatar">✦</span><div class="bubble typing">Thinking<span>•••</span></div></div></div><div class="suggestions"><button (click)="ask('What vaccines does a puppy need?')">Pet Nutrition</button><button (click)="ask('What vaccines does a puppy need?')">Vaccination Schedule</button><button (click)="ask('What should I do if my pet is sick?')">What to do if my pet is sick?</button></div><div class="chat-composer"><input [(ngModel)]="draft" (keyup.enter)="send()" [disabled]="loading" placeholder="Type your question here..."><button (click)="send()" [disabled]="!draft.trim() || loading">➤</button></div></section></section>

          <section class="page-content" *ngIf="view === 'book'"><div class="section-intro"><span class="eyebrow">PLAN A VISIT</span><h2>Book Appointment</h2><p>Schedule a visit for your beloved pet.</p></div><section class="booking-layout"><form class="card booking-form" (ngSubmit)="bookOwnerAppointment()"><div class="form-heading">✣ <strong>Pet Information</strong></div><div class="form-grid"><label>Pet Type<select [(ngModel)]="booking.pet_type" name="pet_type"><option value="dog">Dog</option><option value="cat">Cat</option></select></label><label>Service<select [(ngModel)]="booking.service" name="service"><option>General Checkup</option><option>Vaccination</option><option>Grooming</option><option>Dental Care</option></select></label><label>Pet Name<input [(ngModel)]="booking.pet_name" name="pet_name" placeholder="Buddy" required></label><label>Appointment Date<input [(ngModel)]="booking.appointment_date" name="appointment_date" type="date" required></label><label class="full">Additional Information (Optional)<textarea [(ngModel)]="booking.notes" name="notes" placeholder="Any special notes..."></textarea></label><label>Appointment Time<input [(ngModel)]="booking.appointment_time" name="appointment_time" type="time" required></label></div><p class="error" *ngIf="bookingError">{{ bookingError }}</p><button class="primary" type="submit" [disabled]="bookingLoading">{{ bookingLoading ? 'Booking…' : 'Book Appointment →' }}</button></form><aside class="booking-aside"><div class="aside-illustration">🐶</div><strong>Ready for a healthier<br>and happier pet?</strong><button class="primary" (click)="go('assistant')">Ask AI Assistant →</button></aside></section></section>

          <section class="page-content" *ngIf="view === 'appointments'"><div class="section-intro"><span class="eyebrow">YOUR VISITS</span><h2>My Appointments</h2><p>Keep track of your pet's care schedule.</p></div><section class="card table-card"><div class="table-head"><h3>Appointment History</h3><button class="primary small" (click)="go('book')">+ Book Appointment</button></div><div class="appointment-list" *ngIf="ownerAppointments.length; else noHistory"><div class="appointment-row" *ngFor="let appointment of ownerAppointments"><div class="date-badge"><strong>{{ appointment.appointment_date | date:'dd' }}</strong><small>{{ appointment.appointment_date | date:'MMM' }}</small></div><div><strong>{{ appointment.pet_name }} · {{ appointment.service }}</strong><small>{{ appointment.pet_type | titlecase }} · {{ appointment.appointment_time }}</small></div><span class="status" [class.cancelled]="appointment.status === 'Cancelled'">{{ appointment.status }}</span></div></div><ng-template #noHistory><div class="empty-card">Sign in to view your private appointment history, or book your first visit.<button class="text-button" (click)="openAuth('login')">Sign in →</button></div></ng-template></section></section>

          <section class="page-content" *ngIf="view === 'pets'"><div class="section-intro"><span class="eyebrow">YOUR FAMILY</span><h2>My Pets</h2><p>Pet profiles will appear here as you add them.</p></div><section class="card empty-large"><div class="empty-paw">♧</div><h3>No pet profiles yet</h3><p>Your appointment details are already saved. Pet profiles can be added when the data model supports them.</p><button class="primary" (click)="go('book')">Book a visit →</button></section></section>

          <section class="page-content" *ngIf="view === 'profile'"><div class="section-intro"><span class="eyebrow">ACCOUNT</span><h2>Your Profile</h2><p>Manage your AnimalCare account.</p></div><section class="card profile-card" *ngIf="user; else guestProfile"><div class="profile-avatar">{{ userInitials }}</div><div><h3>{{ user.full_name }}</h3><p>{{ user.email }}</p><small>{{ user.phone || 'No phone number added' }}</small></div><button class="soft-button" (click)="signOut()">Sign out</button></section><ng-template #guestProfile><section class="card empty-large"><h3>Welcome to AnimalCare AI</h3><p>Create a pet-owner account to save appointments and keep your care history private.</p><button class="primary" (click)="openAuth('register')">Create Account →</button></section></ng-template></section>
        </ng-container>

        <section class="page-content admin-content" *ngIf="adminPortal"><section *ngIf="adminSection === 'dashboard'"><div class="section-intro"><span class="eyebrow">CLINIC MANAGEMENT OVERVIEW</span><h2>Admin Dashboard</h2><p>Monitor appointments, manage pet visits and oversee your veterinary platform.</p></div><section class="stat-grid admin-stats"><article><span class="stat-icon orange">▣</span><div><small>Total Appointments</small><strong>{{ appointments.length }}</strong></div></article><article><span class="stat-icon green">◷</span><div><small>Today's Appointments</small><strong>{{ todayCount }}</strong></div></article><article><span class="stat-icon blue">♙</span><div><small>Documents</small><strong>{{ documentStats?.total_documents || 0 }}</strong></div></article></section><section class="dashboard-grid"><article class="card table-card"><div class="section-heading"><div><span class="eyebrow">CLINIC SCHEDULE</span><h3>Appointments Overview</h3></div><button class="text-button" (click)="adminSection = 'appointments'">View all →</button></div><div class="appointment-list"><div class="appointment-row" *ngFor="let appointment of upcomingRows"><div class="date-badge"><strong>{{ appointment.appointment_date | date:'dd' }}</strong><small>{{ appointment.appointment_date | date:'MMM' }}</small></div><div><strong>{{ appointment.pet_name }} · {{ appointment.service }}</strong><small>{{ appointment.owner_name }} · {{ appointment.appointment_time }}</small></div><span class="status">{{ displayAppointmentStatus(appointment) }}</span></div><div class="empty-card" *ngIf="!upcomingRows.length">No upcoming appointments.</div></div></article><article class="card activity-card"><div class="section-heading"><div><span class="eyebrow">SYSTEM EVENTS</span><h3>Recent Activity</h3></div></div><div *ngFor="let event of activityEvents | slice:0:5" class="activity-row"><span class="activity-dot">●</span><div><strong>{{ event.message }}</strong><small>{{ event.filename || 'AnimalCare platform' }}</small></div></div></article></section></section><section *ngIf="adminSection === 'appointments'"><div class="section-intro"><span class="eyebrow">CLINIC SCHEDULE</span><h2>Appointments</h2><p>Review and manage all clinic appointments.</p></div><section class="card table-card"><div class="appointment-list"><div class="appointment-row" *ngFor="let appointment of appointments"><div class="date-badge"><strong>{{ appointment.appointment_date | date:'dd' }}</strong><small>{{ appointment.appointment_date | date:'MMM' }}</small></div><div><strong>{{ appointment.pet_name }} · {{ appointment.service }}</strong><small>{{ appointment.owner_name }} · {{ appointment.appointment_time }} · {{ appointment.booking_id }}</small></div><span class="status">{{ appointment.status }}</span><button class="icon-button" *ngIf="appointment.status === 'Booked'" (click)="cancelAsDoctor(appointment.booking_id)">×</button></div></div></section></section><section *ngIf="adminSection === 'knowledge'"><div class="section-intro split"><div><span class="eyebrow">AI KNOWLEDGE</span><h2>Knowledge Base Management</h2><p>Manage indexed pet care resources.</p></div><label class="upload-button">＋ Upload PDF<input type="file" accept="application/pdf" (change)="selectFile($event)" hidden></label></div><section class="stat-grid admin-stats"><article><span class="stat-icon blue">▧</span><div><small>Total Documents</small><strong>{{ documentStats?.total_documents || 0 }}</strong></div></article><article><span class="stat-icon green">✓</span><div><small>Indexed</small><strong>{{ documentStats?.indexed_documents || 0 }}</strong></div></article><article><span class="stat-icon red">!</span><div><small>Failed</small><strong>{{ documentStats?.failed_documents || 0 }}</strong></div></article></section><section class="card table-card"><div class="document-row" *ngFor="let document of documents"><span class="file-icon">▧</span><div><strong>{{ document.filename }}</strong><small>{{ document.chunk_count }} chunks · {{ formatStatus(document.status) }}</small></div><span class="status" [class.failed]="document.status === 'failed'">{{ formatStatus(document.status) }}</span><button class="icon-button" (click)="reindex(document.document_id)">↻</button><button class="icon-button danger" (click)="remove(document.document_id)">⌫</button></div><div class="empty-card" *ngIf="!documents.length">No documents found.</div><p class="error" *ngIf="knowledgeError">{{ knowledgeError }}</p></section></section><section *ngIf="adminSection === 'activity'"><div class="section-intro"><span class="eyebrow">OBSERVABILITY</span><h2>RAG Monitoring</h2><p>Real ingestion and activity events from the backend.</p></div><section class="card table-card"><div class="activity-row" *ngFor="let event of activityEvents"><span class="activity-dot">●</span><div><strong>{{ event.message }}</strong><small>{{ event.event_type }} · {{ event.created_at }}<ng-container *ngIf="event.filename"> · {{ event.filename }}</ng-container></small></div></div></section></section><section *ngIf="adminSection === 'settings'"><div class="section-intro"><span class="eyebrow">CLINIC ADMIN</span><h2>Profile & Settings</h2><p>Doctor account settings are available through the secure profile API.</p></div></section></section>
       <section class="page-content" *ngIf="adminPortal && adminSection === 'settings'"><div class="section-intro"><span class="eyebrow">CLINIC ADMIN</span><h2>Profile & Settings</h2><p>Signed-in doctor information from the clinic database.</p></div><section class="card profile-card" *ngIf="doctor"><div class="profile-avatar">{{ userInitials }}</div><div><h3>{{ doctor.full_name }}</h3><p>{{ doctor.email }}</p><small>{{ doctor.specialty }} · {{ doctor.clinic_name }}</small><small>{{ doctor.phone || 'No phone number added' }} · Clinic hours {{ doctor.open_time }}–{{ doctor.close_time }}</small></div><button class="soft-button" (click)="signOut()">Sign out</button></section></section>
       </main>
    </div>

    <div class="auth-overlay" *ngIf="doctorLoginOpen" (click)="doctorLoginOpen = false"><section class="auth-card" (click)="$event.stopPropagation()"><button class="close-button" (click)="doctorLoginOpen = false">×</button><div class="auth-brand"><span class="brand-mark">✣</span><strong>AnimalCare AI</strong></div><h2>Clinic Admin Sign In</h2><p>Authorized clinic staff only.</p><input [(ngModel)]="doctorEmail" type="email" placeholder="Email address"><input [(ngModel)]="doctorPassword" type="password" placeholder="Password"><p class="error" *ngIf="knowledgeError">{{ knowledgeError }}</p><button class="primary auth-submit" (click)="loginDoctor()">Sign In</button></section></div>
    <div class="auth-overlay" *ngIf="authOpen" (click)="authOpen = false"><section class="auth-card" (click)="$event.stopPropagation()"><button class="close-button" (click)="authOpen = false">×</button><div class="auth-brand"><span class="brand-mark">✣</span><strong>AnimalCare AI</strong></div><h2>{{ authMode === 'login' ? 'Welcome Back' : 'Create your account' }}</h2><p>{{ authMode === 'login' ? 'Sign in to continue' : 'Start caring smarter today' }}</p><div class="auth-tabs"><button [class.active]="authMode === 'login'" (click)="authMode = 'login'">Sign In</button><button [class.active]="authMode === 'register'" (click)="authMode = 'register'">Create Account</button></div><input *ngIf="authMode === 'register'" [(ngModel)]="authName" placeholder="Full name"><input [(ngModel)]="authEmail" type="email" placeholder="Email address"><input [(ngModel)]="authPassword" type="password" placeholder="Password"><input *ngIf="authMode === 'register'" [(ngModel)]="authConfirm" type="password" placeholder="Confirm password"><p class="error" *ngIf="authError">{{ authError }}</p><button class="primary auth-submit" (click)="submitAuth()" [disabled]="authLoading">{{ authLoading ? 'Please wait…' : authMode === 'login' ? 'Sign In' : 'Create Account' }}</button><small class="auth-foot">Educational information only. Consult a veterinarian for medical concerns.</small></section></div>
  `
})
export class AppComponent {
  view: OwnerView = 'dashboard';
  adminPortal = false;
  adminSection: 'dashboard' | 'appointments' | 'knowledge' | 'activity' | 'settings' = 'dashboard';
  user: UserProfile | null = null;
  doctor: DoctorProfile | null = null;
  appointments: Appointment[] = [];
  ownerAppointments: Appointment[] = [];
  documentStats: DocumentStats | null = null;
  documents: KnowledgeDocument[] = [];
  activityEvents: ActivityEvent[] = [];
  messages: ChatMessage[] = [{ role: 'bot', text: "Hello! I'm your AnimalCare AI assistant. Ask me anything about pet care, nutrition, vaccinations, or booking an appointment." }];
  readonly sessionId = `web-${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`;
  draft = '';
  loading = false;
  bookingLoading = false;
  bookingError = '';
  knowledgeError = '';
  selectedFile: File | null = null;
  authOpen = false;
  authPage = !localStorage.getItem('animalcare_user_token') && !localStorage.getItem('animalcare_doctor_token');
  authRole: 'user' | 'doctor' = 'user';
  authMode: 'login' | 'register' = 'login';
  authLoading = false;
  authError = '';
  authName = '';
  authEmail = '';
  authPhone = '';
  authPassword = '';
  authConfirm = '';
  doctorLoginOpen = false;
  doctorEmail = '';
  doctorPassword = '';
  booking = { pet_type: 'dog', pet_name: '', service: 'General Checkup', appointment_date: '', appointment_time: '10:00', notes: '' };

  constructor(private readonly api: AnimalCareApiService, private readonly auth: AuthService) {
    this.auth.account$.subscribe(account => {
      this.user = account ? account.profile as UserProfile : null;
      this.doctor = account?.role === 'doctor' ? account.profile as DoctorProfile : null;
      if (account?.role !== 'user') this.ownerAppointments = [];
      this.authPage = !account;
      if (account?.role === 'doctor') this.adminPortal = true;
    });
    this.auth.restore().subscribe(() => this.loadOwnerAppointments());
  }

  get pageTitle(): string { return this.view === 'assistant' ? 'AI Pet Assistant' : this.view === 'book' ? 'Book Appointment' : this.view === 'appointments' ? 'My Appointments' : this.view === 'pets' ? 'My Pets' : this.view === 'profile' ? 'Profile' : `Hello, ${this.user?.full_name?.split(' ')[0] || 'there'}! 👋`; }
  get pageSubtitle(): string { return this.view === 'dashboard' ? 'Welcome back to AnimalCare AI' : 'Your smart pet care companion'; }
  get adminTitle(): string { return this.adminSection === 'knowledge' ? 'Knowledge Base Management' : this.adminSection === 'appointments' ? 'Appointments' : this.adminSection === 'activity' ? 'RAG Monitoring' : 'Admin Dashboard'; }
  get activeProfile(): UserProfile | DoctorProfile | null { return this.user || this.doctor; }
  get activeDisplayName(): string { return this.activeProfile?.full_name || 'Guest'; }
  get userInitials(): string { return this.activeDisplayName.split(' ').map(part => part[0]).join('').slice(0, 2).toUpperCase(); }
  get ownerUpcoming(): Appointment[] { const today = new Date().toISOString().slice(0, 10); return this.ownerAppointments.filter(item => item.status !== 'Cancelled' && item.status !== 'Completed' && item.appointment_date >= today).sort((a, b) => `${a.appointment_date}${a.appointment_time}`.localeCompare(`${b.appointment_date}${b.appointment_time}`)); }
  get ownerUpcomingCount(): number { return this.ownerUpcoming.length; }
  get upcomingRows(): Appointment[] { const today = new Date().toISOString().slice(0, 10); return this.appointments.filter(item => item.status !== 'Cancelled' && item.status !== 'Completed' && item.appointment_date >= today).sort((a, b) => `${a.appointment_date}${a.appointment_time}`.localeCompare(`${b.appointment_date}${b.appointment_time}`)).slice(0, 8); }
  get todayCount(): number { const today = new Date().toISOString().slice(0, 10); return this.appointments.filter(item => item.appointment_date === today && item.status !== 'Cancelled').length; }
  ownerCount(status: string): number { return this.ownerAppointments.filter(item => item.status.toLowerCase() === status.toLowerCase()).length; }
  displayAppointmentStatus(item: Appointment): string { return item.status === 'Booked' ? 'Upcoming' : item.status; }
  go(view: OwnerView): void { this.adminPortal = false; this.view = view; if (view === 'appointments') this.loadOwnerAppointments(); }
  setAuthRole(role: 'user' | 'doctor'): void { this.authRole = role; this.authMode = 'login'; this.authError = ''; this.authName = ''; this.authPhone = ''; this.authPassword = ''; this.authConfirm = ''; }
  openAuth(mode: 'login' | 'register' = 'login'): void { this.authRole = 'user'; this.authMode = mode; this.authError = ''; this.authOpen = false; this.authPage = true; this.adminPortal = false; }
  submitAuth(): void {
    if (!this.authEmail.trim() || !this.authPassword) { this.authError = 'Email and password are required.'; return; }
    this.authLoading = true; this.authError = '';
    const request: Observable<unknown> = this.authRole === 'doctor'
      ? this.auth.loginDoctor(this.authEmail, this.authPassword)
      : this.authMode === 'login'
        ? this.auth.loginUser(this.authEmail, this.authPassword)
        : this.auth.registerUser({ full_name: this.authName, email: this.authEmail, phone: this.authPhone, password: this.authPassword, confirm_password: this.authConfirm });
    request.subscribe({ next: () => { this.authOpen = false; this.authPage = false; this.authLoading = false; this.adminPortal = this.authRole === 'doctor'; this.loadOwnerAppointments(); if (this.adminPortal) this.loadAdminData(); }, error: error => { this.authLoading = false; this.authError = error?.error?.detail || 'Unable to complete authentication.'; } });
  }
  signOut(): void { this.auth.logout().subscribe(); this.user = null; this.doctor = null; this.ownerAppointments = []; this.view = 'dashboard'; this.adminPortal = false; this.authRole = 'user'; this.authMode = 'login'; this.authEmail = ''; this.authPassword = ''; this.authError = ''; this.authPage = true; }
  loadOwnerAppointments(): void { if (!this.auth.isAuthenticated('user')) return; this.api.getUserAppointments().subscribe({ next: rows => this.ownerAppointments = rows, error: () => this.ownerAppointments = [] }); }
  ensureOwner(): boolean { if (this.auth.isAuthenticated('user')) return true; this.openAuth('login'); return false; }
  bookOwnerAppointment(): void { if (!this.ensureOwner()) return; this.bookingError = ''; this.bookingLoading = true; this.api.createUserAppointment(this.booking as any).subscribe({ next: () => { this.bookingLoading = false; this.booking = { ...this.booking, pet_name: '', notes: '' }; this.loadOwnerAppointments(); this.go('appointments'); }, error: error => { this.bookingLoading = false; this.bookingError = this.apiErrorMessage(error, 'Unable to book this appointment.'); } }); }
  apiErrorMessage(error: any, fallback: string): string { const detail = error?.error?.detail ?? error?.message; if (Array.isArray(detail)) return detail.map(item => item?.msg || item?.message || String(item)).join('; '); if (detail && typeof detail === 'object') return detail.message || detail.msg || JSON.stringify(detail); return detail || fallback; }
  ask(message: string): void { this.draft = message; this.send(); }
  send(): void { const text = this.draft.trim(); if (!text || this.loading) return; this.messages.push({ role: 'user', text }); this.draft = ''; this.loading = true; const activity: string[] = []; this.api.streamChat(text, this.sessionId).subscribe({ next: (event: ChatStreamEvent) => { if (event.message) activity.push(event.message); if (event.type === 'answer') this.messages.push({ role: 'bot', text: event.answer || 'I could not generate an answer.', sources: event.sources || [], usedRag: event.used_rag, activity }); }, error: error => { this.messages.push({ role: 'bot', text: error?.error?.detail || 'The assistant is temporarily unavailable.' }); this.loading = false; }, complete: () => this.loading = false }); }
  openAdminPortal(): void { this.authRole = 'doctor'; this.authMode = 'login'; this.authError = ''; if (!this.auth.doctorToken) { this.authPage = true; return; } this.auth.restore().subscribe(account => { if (account?.role === 'doctor') { this.authPage = false; this.adminPortal = true; this.loadAdminData(); } else this.authPage = true; }); }
  closeAdminPortal(): void { this.signOut(); }
  loadAdminData(): void { this.api.getAppointments().subscribe({ next: rows => this.appointments = rows }); this.api.documentStats().subscribe({ next: stats => { this.documentStats = stats; this.documents = stats.documents; } }); this.api.adminActivity().subscribe({ next: result => this.activityEvents = result.events }); }
  loginDoctor(): void { this.knowledgeError = ''; this.auth.loginDoctor(this.doctorEmail, this.doctorPassword).subscribe({ next: () => { this.doctorLoginOpen = false; this.adminPortal = true; this.loadAdminData(); }, error: error => this.knowledgeError = error?.error?.detail || 'Doctor sign-in failed.' }); }
  cancelAsDoctor(bookingId: string): void { this.api.cancelAppointment(bookingId).subscribe({ next: () => this.loadAdminData() }); }
  loadKnowledgeBase(): void { this.api.documentStats().subscribe({ next: stats => { this.documentStats = stats; this.documents = stats.documents; }, error: () => this.knowledgeError = 'Unable to load knowledge-base status.' }); this.api.adminActivity().subscribe({ next: result => this.activityEvents = result.events }); }
  selectFile(event: Event): void { const file = (event.target as HTMLInputElement).files?.[0] || null; if (!file) return; if (file.type !== 'application/pdf' || file.size > 10 * 1024 * 1024) { this.knowledgeError = 'Choose a PDF smaller than 10 MB.'; return; } this.selectedFile = file; this.uploadSelected(); }
  uploadSelected(): void { if (!this.selectedFile) return; this.api.uploadDocument(this.selectedFile).subscribe({ next: event => { if ((event as any).type === HttpEventType.UploadProgress) this.knowledgeError = `Uploading ${Math.round(100 * ((event as any).loaded || 0) / ((event as any).total || 1))}%`; }, error: error => this.knowledgeError = error?.error?.detail || 'Upload failed.', complete: () => { this.selectedFile = null; this.knowledgeError = ''; this.loadKnowledgeBase(); } }); }
  reindex(documentId: string): void { this.api.reindexDocument(documentId).subscribe({ next: () => this.loadKnowledgeBase(), error: () => this.knowledgeError = 'Re-index failed.' }); }
  remove(documentId: string): void { if (confirm('Delete this document and its indexed chunks?')) this.api.deleteDocument(documentId).subscribe({ next: () => this.loadKnowledgeBase(), error: () => this.knowledgeError = 'Delete failed.' }); }
  formatStatus(value: string): string { return value.replaceAll('_', ' '); }
}
