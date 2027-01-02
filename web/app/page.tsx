"use client";

import { useEffect, useState } from "react";

type AuthUser = { id: string; email: string; display_name?: string | null };
type Section = "Overview" | "Inbox" | "Connections" | "Approvals" | "Activity" | "Notifications" | "Your Queen" | "Personal Agent";
type WorkspaceSummary = { mode: "preview" | "live" | "unavailable"; reason?: string; accounts?: Array<{ id: string; provider: string; status: string; display_label?: string | null }>; conversations?: Array<{ id: string; provider: string; participant_name?: string | null; participant_id: string; account_id?: string; last_message_preview?: string | null; gmail_subject?: string | null; gmail_reply_ready?: boolean; last_message_at: string }>; approvals?: Array<{ id: string; provider: string; action: string; status: string; payload: Record<string, string>; payload_hash?: string; requested_by?: string; approved_by?: string | null; expires_at?: string; executed_at?: string | null; failure_code?: string | null; delivery_status?: string; delivery_updated_at?: string | null; provider_message_id?: string | null }> };
type LiveMessage = { id: string; provider: string; direction: string; sender_name?: string | null; sender_id?: string | null; body?: string | null; content_type?: string | null; timestamp: string };
type ActivityEvent = { id: string; event_type: string; target_type?: string | null; target_id?: string | null; details?: Record<string, unknown>; created_at: string };
type NotificationItem = { id: string; category: string; title: string; body: string; target_type?: string | null; target_id?: string | null; read_at?: string | null; created_at: string };
type WorkspaceChoice = { id: string; name: string; kind: string; role: string };
type PersonalAgentProfile = { id: string; relationship: string; context: string; boundaries: string; reply_style: string; autonomy_mode: string; updated_at?: string };
type ConnectedAccount = { id: string; provider: string; provider_account_id: string; display_label?: string | null; status: string; created_at?: string };
type SearchResult = { message_id: string; conversation_id: string; provider: string; participant_name?: string | null; participant_id: string; body?: string | null; direction: string; timestamp: string; subject?: string | null };
type IntegrationHealth = { accounts: Array<{ account_id: string; provider: string; label: string; status: string; reason?: string | null; token_expires_at?: string | null }>; webhook_queue: Record<string, number>; webhook_queue_age?: { oldest_pending_seconds?: number | null; oldest_dead_letter_seconds?: number | null }; workers: Array<{ instance_id: string; last_seen_at: string; age_seconds: number; status: string; last_cycle_status?: string; last_cycle_finished_at?: string | null; consecutive_failures?: number; total_processed?: number; last_processed_count?: number; last_error_type?: string | null }>; worker_monitoring: string; dead_letter_events: Array<{ id: string; provider: string; attempts: number; received_at: string; error_type?: string | null }> };

const conversations = [
  { id: "c1", channel: "Gmail", initials: "AK", name: "Ayesha Khan", subject: "Re: Brand film proposal", preview: "The direction looks interesting. Could you share the timeline?", time: "10:42 AM", unread: true, body: "The direction looks interesting. Could you share the timeline and the next steps? We are hoping to start planning this week." },
  { id: "c2", channel: "WhatsApp", initials: "ST", name: "Studio Team", subject: "Campaign shoot", preview: "Can we lock the production date for Friday?", time: "9:18 AM", unread: true, body: "Can we lock the production date for Friday? Please send the shot list when it is ready." },
  { id: "c3", channel: "Telegram", initials: "MR", name: "M. Rahman", subject: "Project files", preview: "Uploaded the revised references.", time: "Yesterday", unread: false, body: "Uploaded the revised references. The second moodboard is the closest to what we discussed." },
];

const nav: Section[] = ["Overview", "Inbox", "Connections", "Approvals", "Activity", "Notifications", "Your Queen", "Personal Agent"];

export default function Home() {
  const [section, setSection] = useState<Section>("Inbox");
  const [accountMenuOpen, setAccountMenuOpen] = useState(false);
  const [authUser, setAuthUser] = useState<AuthUser | null>(null);
  const [signingOut, setSigningOut] = useState(false);
  const [selected, setSelected] = useState("c1");
  const [query, setQuery] = useState("");
  const [showAll, setShowAll] = useState(false);
  const [draft, setDraft] = useState("");
  const [replySubject, setReplySubject] = useState("");
  const [gmailAttachments, setGmailAttachments] = useState<File[]>([]);
  const [searchResults, setSearchResults] = useState<SearchResult[]>([]);
  const [searchBusy, setSearchBusy] = useState(false);
  const [searchError, setSearchError] = useState("");
  const [searchProvider, setSearchProvider] = useState("");
  const [draftSaved, setDraftSaved] = useState(false);
  const [replySubmitting, setReplySubmitting] = useState(false);
  const [replyFeedback, setReplyFeedback] = useState("");
  const [workspace, setWorkspace] = useState<WorkspaceSummary>({ mode: "preview" });
  const [workspaceLoading, setWorkspaceLoading] = useState(true);
  const [workspaceChoices, setWorkspaceChoices] = useState<WorkspaceChoice[]>([]);
  const [selectedWorkspace, setSelectedWorkspace] = useState("");
  const [workspaceSelectionReady, setWorkspaceSelectionReady] = useState(false);
  const [workspaceSwitching, setWorkspaceSwitching] = useState(false);
  const [liveMessages, setLiveMessages] = useState<LiveMessage[]>([]);
  const [messagesLoading, setMessagesLoading] = useState(false);
  const [messagesError, setMessagesError] = useState("");
  const [activityEvents, setActivityEvents] = useState<ActivityEvent[]>([]);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [notificationUnread, setNotificationUnread] = useState(0);
  const [notificationMode, setNotificationMode] = useState<"loading" | "live" | "preview" | "unavailable">("loading");
  const [notificationPrefs, setNotificationPrefs] = useState({ enabled: true, categories: { approvals: true, delivery: true, webhooks: true, connections: true } });
  const [notificationPrefsSaving, setNotificationPrefsSaving] = useState(false);
  const [activityMode, setActivityMode] = useState<"loading" | "live" | "preview" | "unavailable">("loading");
  const [selectedApprovalId, setSelectedApprovalId] = useState("");
  const [approvalBusy, setApprovalBusy] = useState("");
  const [approvalMessage, setApprovalMessage] = useState("");
  const [persona, setPersona] = useState({ personality: "Regal & confident", tone: "Warm and natural", presence: "Balanced and proactive", appearance: "Elegant and sophisticated", accent: "violet" });
  const [personaReady, setPersonaReady] = useState(false);
  const [personalAgent, setPersonalAgent] = useState({ relationship: "Friend", context: "", boundaries: "", replyStyle: "My natural style", mode: "Draft suggestions only", enabled: false });
  const [personalAgentReady, setPersonalAgentReady] = useState(false);
  const [agentProfiles, setAgentProfiles] = useState<PersonalAgentProfile[]>([]);
  const [activeAgentProfileId, setActiveAgentProfileId] = useState("");
  const [agentApiStatus, setAgentApiStatus] = useState<"checking" | "available" | "locked" | "unavailable">("checking");
  const [agentSaving, setAgentSaving] = useState(false);
  const [agentMessage, setAgentMessage] = useState("");
  const [connectedAccounts, setConnectedAccounts] = useState<ConnectedAccount[]>([]);
  const [integrationHealth, setIntegrationHealth] = useState<IntegrationHealth | null>(null);
  const [healthMessage, setHealthMessage] = useState("");
  const [healthCheckBusy, setHealthCheckBusy] = useState("");
  const [connectionMode, setConnectionMode] = useState<"loading" | "live" | "preview" | "unavailable">("loading");
  const [connectionBusy, setConnectionBusy] = useState("");
  const [connectionMessage, setConnectionMessage] = useState("");
  const [telegramToken, setTelegramToken] = useState("");
  const [telegramLabel, setTelegramLabel] = useState("");
  const [waPhoneId, setWaPhoneId] = useState("");
  const [waToken, setWaToken] = useState("");
  const [waLabel, setWaLabel] = useState("");
  useEffect(() => {
    let cancelled = false;
    fetch("/api/rani/auth/session", { cache: "no-store" })
      .then(async (response) => {
        if (response.status === 401) {
          window.location.replace("/login");
          return null;
        }
        if (!response.ok) throw new Error("RANI session unavailable");
        return response.json();
      })
      .then((data) => {
        if (!cancelled && data?.user && typeof data.user.email === "string") setAuthUser(data.user as AuthUser);
      })
      .catch(() => { if (!cancelled) setAuthUser(null); });
    return () => { cancelled = true; };
  }, []);
  const accountName = authUser?.display_name?.trim() || authUser?.email || "RANI account";
  const accountInitials = (authUser?.display_name?.trim() || authUser?.email || "R").split(/[\\s@._-]+/).filter(Boolean).slice(0, 2).map((part) => part[0]).join("").toUpperCase() || "R";
  useEffect(() => {
    try {
      const saved = window.localStorage.getItem("rani.persona.v1");
      if (saved) setPersona((current) => ({ ...current, ...JSON.parse(saved) }));
    } catch { /* Keep the safe default persona if local storage is unavailable. */ }
    try {
      const savedAgent = window.localStorage.getItem("rani.personal-agent.concept.v1");
      if (savedAgent) setPersonalAgent((current) => ({ ...current, ...JSON.parse(savedAgent), enabled: false }));
    } catch { /* Keep the safe, disabled default. */ }
    setPersonaReady(true);
    setPersonalAgentReady(true);
  }, []);
  useEffect(() => {
    if (personaReady) window.localStorage.setItem("rani.persona.v1", JSON.stringify(persona));
  }, [persona, personaReady]);
  useEffect(() => {
    if (personalAgentReady && agentApiStatus !== "available") window.localStorage.setItem("rani.personal-agent.concept.v1", JSON.stringify({ ...personalAgent, enabled: false }));
  }, [personalAgent, personalAgentReady, agentApiStatus]);

  useEffect(() => {
    if (section !== "Personal Agent") return;
    let cancelled = false;
    fetch("/api/rani/personal-agent/profiles", { cache: "no-store" })
      .then(async (response) => {
        const data = await response.json();
        if (response.status === 402) { if (!cancelled) setAgentApiStatus("locked"); return; }
        if (!response.ok) throw new Error(data.detail || data.error || "Personal Agent API unavailable");
        if (!cancelled) {
          const profiles = Array.isArray(data) ? data as PersonalAgentProfile[] : [];
          setAgentProfiles(profiles); setAgentApiStatus("available");
          if (profiles.length) {
            const profile = profiles[0]; setActiveAgentProfileId(profile.id);
            setPersonalAgent({ relationship: profile.relationship, context: profile.context, boundaries: profile.boundaries, replyStyle: profile.reply_style, mode: "Draft suggestions only", enabled: false });
          }
        }
      })
      .catch(() => { if (!cancelled) setAgentApiStatus("unavailable"); });
    return () => { cancelled = true; };
  }, [section]);
  useEffect(() => {
    let cancelled = false;
    fetch("/api/rani/workspaces", { cache: "no-store" }).then(async (res) => {
      if (!res.ok) return [];
      const data = await res.json();
      return Array.isArray(data) ? data as WorkspaceChoice[] : [];
    }).then(async (items) => {
      if (cancelled) return;
      setWorkspaceChoices(items);
      if (items.length) {
        const current = items.find((item) => item.id === selectedWorkspace);
        if (!current) {
          const response = await fetch("/api/rani/workspaces", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ workspace_id: items[0].id }) });
          if (response.ok && !cancelled) setSelectedWorkspace(items[0].id);
        }
      }
      if (!cancelled) setWorkspaceSelectionReady(true);
    }).catch(() => { if (!cancelled) { setWorkspaceChoices([]); setWorkspaceSelectionReady(true); } });
    return () => { cancelled = true; };
  }, []);
  async function switchWorkspace(id: string) {
    setWorkspaceSwitching(true);
    try {
      const response = await fetch("/api/rani/workspaces", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ workspace_id: id }) });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "Could not switch workspace");
      setSelectedWorkspace(id); setWorkspaceLoading(true); setWorkspace({ mode: "unavailable", reason: "Loading selected workspace…" });
      window.location.reload();
    } catch (error) { window.alert(error instanceof Error ? error.message : "Could not switch workspace"); }
    finally { setWorkspaceSwitching(false); }
  }
  useEffect(() => {
    if (!workspaceSelectionReady) return;
    let activeRequest = true;
    fetch("/api/rani/summary", { cache: "no-store" })
      .then(async (response) => {
        const data = await response.json();
        if (!response.ok) throw new Error(data.reason || "RANI API unavailable");
        if (activeRequest) setWorkspace(data);
      })
      .catch(() => { if (activeRequest) setWorkspace({ mode: "unavailable", reason: "The RANI API could not be reached." }); })
      .finally(() => { if (activeRequest) setWorkspaceLoading(false); });
    return () => { activeRequest = false; };
  }, [selectedWorkspace, workspaceSelectionReady]);
  useEffect(() => {
    if (section !== "Activity") return;
    let cancelled = false;
    fetch("/api/rani/activity", { cache: "no-store" }).then(async (response) => {
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "Activity unavailable");
      if (!cancelled) {
        setActivityEvents(Array.isArray(data.events) ? data.events : []);
        setActivityMode(data.mode === "live" ? "live" : "preview");
      }
    }).catch(() => { if (!cancelled) setActivityMode("unavailable"); });
    return () => { cancelled = true; };
  }, [section, selectedWorkspace]);
  useEffect(() => {
    if (section !== "Notifications") return;
    let cancelled = false;
    fetch("/api/rani/notifications", { cache: "no-store" }).then(async (response) => {
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "Notifications unavailable");
      if (!cancelled) { setNotifications(Array.isArray(data.items) ? data.items : []); setNotificationUnread(Number(data.unread_count || 0)); setNotificationMode(data.mode === "live" ? "live" : "preview"); }
    }).catch(() => { if (!cancelled) setNotificationMode("unavailable"); });
    fetch("/api/rani/notifications/preferences", { cache: "no-store" }).then(async (response) => {
      if (!response.ok) return;
      const prefs = await response.json();
      if (!cancelled) setNotificationPrefs({ enabled: prefs.enabled !== false, categories: { approvals: prefs.categories?.approvals !== false, delivery: prefs.categories?.delivery !== false, webhooks: prefs.categories?.webhooks !== false, connections: prefs.categories?.connections !== false } });
    }).catch(() => { /* Preferences remain at safe defaults when unavailable. */ });
    return () => { cancelled = true; };
  }, [section, selectedWorkspace]);

  const liveConversations = workspace.mode === "live" ? (workspace.conversations ?? []).map((item) => ({
    id: item.id, accountId: item.account_id, participantId: item.participant_id, gmailSubject: item.gmail_subject, gmailReplyReady: item.gmail_reply_ready, channel: item.provider, initials: (item.participant_name || item.participant_id || "?").slice(0, 2).toUpperCase(),
    name: item.participant_name || item.participant_id, subject: item.last_message_preview || "Conversation",
    preview: item.last_message_preview || "No message preview", time: item.last_message_at ? new Date(item.last_message_at).toLocaleString() : "",
    unread: false, body: item.last_message_preview || "Select to load messages.",
  })) : [];
  const displayedConversations = workspace.mode === "live" ? liveConversations : conversations;
  const active = displayedConversations.find((item) => item.id === selected) ?? displayedConversations[0];
  useEffect(() => {
    setGmailAttachments([]);
    if (active?.channel === "gmail") setReplySubject((active as typeof active & { gmailSubject?: string | null }).gmailSubject || "");
    else setReplySubject("");
  }, [active?.id, (active as typeof active & { gmailSubject?: string | null } | undefined)?.gmailSubject]);
  useEffect(() => {
    if (workspace.mode === "live" && liveConversations.length > 0 && !liveConversations.some((item) => item.id === selected)) {
      setSelected(liveConversations[0].id);
    }
  }, [workspace.mode, workspace.conversations, selected]);
  useEffect(() => {
    if (workspace.mode !== "live" || !active?.id) { setLiveMessages([]); return; }
    let cancelled = false;
    setMessagesLoading(true); setMessagesError("");
    fetch(`/api/rani/conversations/${encodeURIComponent(active.id)}/messages`, { cache: "no-store" })
      .then(async (res) => { const data = await res.json(); if (!res.ok) throw new Error(data.detail || data.error || "Could not load messages"); return data; })
      .then((data) => { if (!cancelled) setLiveMessages(Array.isArray(data) ? data : []); })
      .catch((err) => { if (!cancelled) setMessagesError(err.message || "Could not load messages"); })
      .finally(() => { if (!cancelled) setMessagesLoading(false); });
    return () => { cancelled = true; };
  }, [workspace.mode, active?.id]);
  const filtered = displayedConversations.filter((item) => `${item.name} ${item.subject} ${item.channel}`.toLowerCase().includes(query.toLowerCase()));
  const activeApproval = (workspace.approvals ?? []).find((item) => item.id === selectedApprovalId) ?? (workspace.approvals ?? [])[0];
  useEffect(() => {
    if (workspace.mode === "live" && workspace.approvals?.length && !workspace.approvals.some((item) => item.id === selectedApprovalId)) {
      setSelectedApprovalId(workspace.approvals[0].id);
    }
  }, [workspace.mode, workspace.approvals, selectedApprovalId]);

  async function searchWorkspaceMessages() {
    if (workspace.mode !== "live" || query.trim().length < 2) return;
    setSearchBusy(true); setSearchError("");
    try {
      const params = new URLSearchParams({ q: query.trim() });
      if (searchProvider) params.set("provider", searchProvider);
      const response = await fetch(`/api/rani/search?${params.toString()}`, { cache: "no-store" });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || data.error || "Search failed");
      setSearchResults(Array.isArray(data) ? data : []);
    } catch (error) { setSearchError(error instanceof Error ? error.message : "Search failed"); setSearchResults([]); }
    finally { setSearchBusy(false); }
  }

  async function encodeAttachment(file: File) {
    const bytes = new Uint8Array(await file.arrayBuffer());
    let binary = "";
    const chunk = 0x8000;
    for (let offset = 0; offset < bytes.length; offset += chunk) {
      binary += String.fromCharCode(...bytes.subarray(offset, Math.min(offset + chunk, bytes.length)));
    }
    return { filename: file.name, mime_type: file.type || "application/octet-stream", data_base64: btoa(binary) };
  }

  async function requestReplyApproval() {
    if (!active || workspace.mode !== "live" || !draft.trim()) return;
    const provider = active.channel;
    const accountId = (active as typeof active & { accountId?: string }).accountId;
    const participantId = (active as typeof active & { participantId?: string }).participantId;
    const action = provider === "gmail" ? "gmail_send" : provider === "facebook_messenger" ? "facebook_messenger_send" : provider === "instagram_messaging" ? "instagram_messaging_send" : provider === "telegram" ? "telegram_send" : provider === "whatsapp_business" ? "whatsapp_send" : null;
    if (!accountId || !participantId || !action) { setReplyFeedback("This conversation does not have a supported connected account for approval-based replies."); return; }
    if (provider === "gmail" && !replySubject.trim()) { setReplyFeedback("The original email subject is unavailable. Sync this conversation before replying."); return; }
    let payload: Record<string, unknown> = provider === "gmail" ? { to: participantId, subject: replySubject.trim(), body: draft.trim(), conversation_id: active.id } : provider === "facebook_messenger" || provider === "instagram_messaging" ? { conversation_id: active.id, text: draft.trim() } : provider === "telegram" ? { chat_id: participantId, text: draft.trim() } : { to: participantId, text: draft.trim() };
    if (provider === "gmail" && gmailAttachments.length) {
      const total = gmailAttachments.reduce((sum, file) => sum + file.size, 0);
      const allowed = new Set(["application/pdf", "image/png", "image/jpeg", "text/plain", "text/csv"]);
      if (gmailAttachments.length > 5 || total > 5 * 1024 * 1024 || gmailAttachments.some((file) => !allowed.has(file.type))) {
        setReplyFeedback("Choose up to five PDF, PNG, JPEG, TXT or CSV files, with a 5 MB total limit."); return;
      }
      try { payload = { ...payload, attachments: await Promise.all(gmailAttachments.map(encodeAttachment)) }; }
      catch { setReplyFeedback("Could not read one of the selected attachments."); return; }
    }
    setReplySubmitting(true); setReplyFeedback("");
    try {
      const response = await fetch("/api/rani/approvals", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ workspace_id: selectedWorkspace, account_id: accountId, action, payload }) });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || data.error || "Could not request send approval");
      setDraft(""); setGmailAttachments([]); setDraftSaved(false); setReplyFeedback("Reply submitted to the approval queue. Nothing has been sent yet.");
      const refreshed = await fetch("/api/rani/summary", { cache: "no-store" });
      if (refreshed.ok) setWorkspace(await refreshed.json());
      setSection("Approvals"); setSelectedApprovalId(data.id || "");
    } catch (error) { setReplyFeedback(error instanceof Error ? error.message : "Could not request approval"); }
    finally { setReplySubmitting(false); }
  }

  async function performApprovalAction(approvalId: string, action: "approve" | "reject" | "execute") {
    if (action === "execute" && !window.confirm("Execute this exact approved action now? The provider may send an external message.")) return;
    setApprovalBusy(approvalId); setApprovalMessage("");
    try {
      const response = await fetch(`/api/rani/approvals/${encodeURIComponent(approvalId)}/${action === "execute" ? "execute" : "decision"}`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        ...(action === "execute" ? {} : { body: JSON.stringify({ decision: action }) }), cache: "no-store",
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || data.error || `Could not ${action} approval`);
      setApprovalMessage(action === "execute" ? "Execution completed and provider response recorded." : action === "approve" ? "Approval granted. Execution remains a separate step." : "Approval rejected.");
      const refreshed = await fetch("/api/rani/summary", { cache: "no-store" });
      if (refreshed.ok) setWorkspace(await refreshed.json());
      const activity = await fetch("/api/rani/activity", { cache: "no-store" });
      if (activity.ok) { const a = await activity.json(); setActivityEvents(a.events || []); setActivityMode("live"); }
    } catch (error) { setApprovalMessage(error instanceof Error ? error.message : `Could not ${action} approval`); }
    finally { setApprovalBusy(""); }
  }

  async function refreshConnections() {
    setConnectionMode("loading");
    try {
      const response = await fetch("/api/rani/connections", { cache: "no-store" });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "Connections unavailable");
      setConnectedAccounts(Array.isArray(data) ? data as ConnectedAccount[] : []);
      const healthResponse = await fetch("/api/rani/connections/health", { cache: "no-store" });
      const healthData = await healthResponse.json();
      if (healthResponse.ok) setIntegrationHealth(healthData as IntegrationHealth);
      else setHealthMessage(healthData.error || healthData.detail || "Integration health unavailable");
      setConnectionMode("live");
    } catch (error) {
      setConnectionMode("unavailable");
      setConnectionMessage(error instanceof Error ? error.message : "Could not load connected accounts");
    }
  }
  function startReconnect(provider: string) {
    if (provider === "gmail") { void connectGmail(); return; }
    if (provider === "facebook_messenger" || provider === "instagram_messaging") {
      void connectMeta(provider); return;
    }
    setConnectionMessage(`Enter the replacement ${provider === "telegram" ? "bot token" : "WhatsApp Business credentials"} in the connection form above, then reconnect.`);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  async function checkProviderConnection(accountId: string) {
    setHealthCheckBusy(accountId); setHealthMessage("");
    try {
      const response = await fetch(`/api/rani/connections/${encodeURIComponent(accountId)}/check`, { method: "POST", cache: "no-store" });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || data.detail || "Connection check failed");
      setHealthMessage(data.status === "healthy" ? "Provider accepted the stored credentials." : data.reason?.replaceAll("_", " ") || `Connection status: ${data.status}`);
      await refreshConnections();
    } catch (error) { setHealthMessage(error instanceof Error ? error.message : "Connection check failed"); }
    finally { setHealthCheckBusy(""); }
  }

  async function requeueWebhookEvent(eventId: string) {
    setHealthMessage("Requeueing webhook event…");
    try {
      const response = await fetch(`/api/rani/connections/health/${encodeURIComponent(eventId)}/requeue`, { method: "POST", cache: "no-store" });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || data.error || "Requeue failed");
      setHealthMessage("Event returned to the pending queue. The worker will retry it.");
      await refreshConnections();
    } catch (error) { setHealthMessage(error instanceof Error ? error.message : "Requeue failed"); }
  }

  useEffect(() => { void refreshConnections(); }, [selectedWorkspace]);
  useEffect(() => {
    const url = new URL(window.location.href);
    const result = url.searchParams.get("connected");
    if (result === "gmail") setConnectionMessage("Gmail authorization completed. Your account is now available in this workspace.");
    if (result === "gmail_error") setConnectionMessage("Google authorization was cancelled or could not be completed.");
    if (result === "meta") setConnectionMessage("Meta authorization completed. Eligible Facebook Pages and linked Instagram professional accounts have been added.");
    if (result === "meta_no_pages") setConnectionMessage("Meta authorized successfully, but no eligible Pages were returned. Check Page access and Instagram professional-account linkage.");
    if (result === "meta_error") setConnectionMessage("Meta authorization was cancelled or could not be completed.");
    if (result) { url.searchParams.delete("connected"); window.history.replaceState({}, "", url.pathname + url.search + url.hash); void refreshConnections(); }
  }, []);

  async function connectMeta(provider: "facebook_messenger" | "instagram_messaging") {
    setConnectionBusy(provider); setConnectionMessage("");
    try {
      const response = await fetch("/api/rani/connections/meta/start", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ provider }), cache: "no-store" });
      const data = await response.json();
      if (!response.ok || !data.authorization_url) throw new Error(data.detail || data.error || "Meta OAuth is not configured on this deployment");
      window.location.assign(data.authorization_url);
    } catch (error) { setConnectionMessage(error instanceof Error ? error.message : "Could not start Meta authorization"); setConnectionBusy(""); }
  }

  async function connectGmail() {
    setConnectionBusy("gmail"); setConnectionMessage("");
    try {
      const response = await fetch("/api/rani/connections/gmail/start", { method: "POST", cache: "no-store" });
      const data = await response.json();
      if (!response.ok || !data.authorization_url) throw new Error(data.detail || data.error || "Google OAuth is not configured on this deployment");
      window.location.assign(data.authorization_url);
    } catch (error) { setConnectionMessage(error instanceof Error ? error.message : "Could not start Gmail authorization"); }
    finally { setConnectionBusy(""); }
  }
  async function connectProvider(provider: "telegram" | "whatsapp") {
    setConnectionBusy(provider); setConnectionMessage("");
    const payload = provider === "telegram" ? { bot_token: telegramToken, label: telegramLabel || undefined } : { phone_number_id: waPhoneId, access_token: waToken, label: waLabel || undefined };
    try {
      const response = await fetch(`/api/rani/connections/${provider}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload), cache: "no-store" });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || data.error || `Could not connect ${provider}`);
      setConnectionMessage(`${provider === "telegram" ? "Telegram bot" : "WhatsApp Business number"} connected successfully.`);
      setTelegramToken(""); setWaToken("");
      await refreshConnections();
      await Promise.all([fetch("/api/rani/summary", { cache: "no-store" }).then(async r => { if (r.ok) setWorkspace(await r.json()); }), fetch("/api/rani/activity", { cache: "no-store" }).then(async r => { if (r.ok) { const a=await r.json(); setActivityEvents(a.events || []); setActivityMode("live"); } })]);
    } catch (error) { setConnectionMessage(error instanceof Error ? error.message : `Could not connect ${provider}`); }
    finally { setConnectionBusy(""); }
  }
  async function disconnectAccount(account: ConnectedAccount) {
    if (!window.confirm(`Disconnect ${account.display_label || account.provider}? RANI will delete its stored connection credentials.`)) return;
    setConnectionBusy(account.id); setConnectionMessage("");
    try {
      const response = await fetch(`/api/rani/connections/${encodeURIComponent(account.id)}`, { method: "DELETE", cache: "no-store" });
      const data = await response.json(); if (!response.ok) throw new Error(data.detail || data.error || "Disconnect failed");
      setConnectionMessage(`${account.display_label || account.provider} disconnected.`); await refreshConnections();
    } catch (error) { setConnectionMessage(error instanceof Error ? error.message : "Could not disconnect account"); }
    finally { setConnectionBusy(""); }
  }
  async function syncGmail(account: ConnectedAccount) {
    setConnectionBusy(account.id); setConnectionMessage("");
    try {
      const response = await fetch(`/api/rani/connections/${encodeURIComponent(account.id)}/sync`, { method: "POST", cache: "no-store" });
      const data = await response.json(); if (!response.ok) throw new Error(data.detail || data.error || "Gmail sync failed");
      setConnectionMessage(`Gmail sync complete: ${data.messages_processed ?? 0} messages processed (${data.mode || "sync"}).`);
      const summary = await fetch("/api/rani/summary", { cache: "no-store" }); if (summary.ok) setWorkspace(await summary.json());
    } catch (error) { setConnectionMessage(error instanceof Error ? error.message : "Could not sync Gmail"); }
    finally { setConnectionBusy(""); }
  }

  async function savePersonalAgentProfile() {
    setAgentSaving(true); setAgentMessage("");
    const payload = { relationship: personalAgent.relationship, context: personalAgent.context, boundaries: personalAgent.boundaries, reply_style: personalAgent.replyStyle, autonomy_mode: "draft_only" };
    try {
      const response = await fetch(activeAgentProfileId ? `/api/rani/personal-agent/profiles/${encodeURIComponent(activeAgentProfileId)}` : "/api/rani/personal-agent/profiles", {
        method: activeAgentProfileId ? "PUT" : "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload), cache: "no-store",
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || data.error || `Save failed (${response.status})`);
      const saved = data as PersonalAgentProfile;
      setAgentProfiles((current) => [saved, ...current.filter((profile) => profile.id !== saved.id)]);
      setActiveAgentProfileId(saved.id); setAgentApiStatus("available"); setAgentMessage("Encrypted profile saved to your RANI workspace.");
    } catch (error) {
      setAgentMessage(error instanceof Error ? error.message : "Could not save this profile.");
    } finally { setAgentSaving(false); }
  }

  async function deletePersonalAgentProfile() {
    if (!activeAgentProfileId) { setPersonalAgent({ relationship: "Friend", context: "", boundaries: "", replyStyle: "My natural style", mode: "Draft suggestions only", enabled: false }); return; }
    setAgentSaving(true); setAgentMessage("");
    try {
      const response = await fetch(`/api/rani/personal-agent/profiles/${encodeURIComponent(activeAgentProfileId)}`, { method: "DELETE", cache: "no-store" });
      if (!response.ok) { const data = await response.json().catch(() => ({})); throw new Error(data.detail || data.error || "Delete failed"); }
      setAgentProfiles((current) => current.filter((profile) => profile.id !== activeAgentProfileId)); setActiveAgentProfileId("");
      setPersonalAgent({ relationship: "Friend", context: "", boundaries: "", replyStyle: "My natural style", mode: "Draft suggestions only", enabled: false });
      setAgentMessage("Profile deleted from your RANI workspace.");
    } catch (error) { setAgentMessage(error instanceof Error ? error.message : "Could not delete this profile."); }
    finally { setAgentSaving(false); }
  }

  async function signOut() {
    if (signingOut) return;
    setSigningOut(true);
    try {
      const response = await fetch("/api/rani/auth/session", { method: "DELETE", cache: "no-store" });
      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.error || data.detail || "Could not sign out");
      }
      window.location.assign("/login");
    } catch (error) {
      setSigningOut(false);
      window.alert(error instanceof Error ? error.message : "Could not sign out");
    }
  }

  async function markNotificationRead(id: string) {
    try {
      const response = await fetch(`/api/rani/notifications/${encodeURIComponent(id)}/read`, { method: "POST" });
      if (!response.ok) throw new Error("Could not update notification");
      setNotifications((items) => items.map((item) => item.id === id ? { ...item, read_at: new Date().toISOString() } : item));
      setNotificationUnread((count) => Math.max(0, count - (notifications.find((item) => item.id === id && !item.read_at) ? 1 : 0)));
    } catch { /* Keep the notification unread if the API update fails. */ }
  }
  async function saveNotificationPreferences(next: typeof notificationPrefs) {
    setNotificationPrefs(next); setNotificationPrefsSaving(true);
    try {
      const response = await fetch("/api/rani/notifications/preferences", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(next) });
      if (!response.ok) throw new Error("Could not save notification preferences");
    } catch { /* Local controls remain usable; next load will restore server preferences. */ }
    finally { setNotificationPrefsSaving(false); }
  }
  async function markAllNotificationsRead() {
    try {
      const response = await fetch("/api/rani/notifications/read-all", { method: "POST" });
      if (!response.ok) throw new Error("Could not update notifications");
      const now = new Date().toISOString();
      setNotifications((items) => items.map((item) => ({ ...item, read_at: item.read_at || now })));
      setNotificationUnread(0);
    } catch { /* Keep the current state if the API update fails. */ }
  }

  return (
    <main className="app-frame">
      <aside className="sidebar">
        <div className="brand"><div className="brand-mark"><span>♛</span></div><div><strong>RANI</strong><small>YOUR AI QUEEN</small></div></div>
        <div className="workspace-switch"><span className="workspace-avatar">R</span><span><b>My workspace</b><small>{workspaceChoices.length ? "Your workspaces" : "Workspace preview"}</small></span>{workspaceChoices.length > 1 ? <select aria-label="Choose workspace" disabled={workspaceSwitching} value={selectedWorkspace} onChange={(event) => switchWorkspace(event.target.value)}>{workspaceChoices.map((item) => <option key={item.id} value={item.id}>{item.name} · {item.kind}</option>)}</select> : <span className="chevron">⌄</span>}</div>
        <div className="nav-label">WORKSPACE</div>
        <nav>{nav.map((item, index) => <button key={item} className={`nav-item ${section === item ? "active" : ""}`} onClick={() => setSection(item)}><span className="nav-icon">{["⌂", "▤", "⌘", "◷", "◴", "♧", "♛", "♡"][index]}</span>{item}{item === "Approvals" && <i className="nav-count">{workspace.mode === "live" ? (workspace.approvals ?? []).filter((a) => a.status === "pending").length : 2}</i>}{item === "Notifications" && notificationUnread > 0 && <i className="nav-count">{notificationUnread}</i>}</button>)}</nav>
        <div className="sidebar-bottom"><div className="rani-presence"><span className="presence-dot"/><div><b>Your Queen is ready</b><small>AI companion · {persona.personality}</small></div></div><button className="profile"><span className="profile-avatar">{accountInitials}</span><span><b>{accountName}</b><small>Settings & account</small></span><span className="chevron">···</span></button></div>
      </aside>

      <section className="main-area">
        <header className="topbar"><div className="breadcrumb">Workspace <span>/</span> <b>{section}</b></div><div className="top-actions"><span className="preview-pill"><i/> {workspaceLoading ? "CHECKING API" : workspace.mode === "live" ? "LIVE API DATA" : workspace.mode === "unavailable" ? "API UNAVAILABLE" : "PREVIEW MODE"}</span><button className="icon-button" aria-label="Notifications" onClick={() => setSection("Notifications")}>♧{notificationUnread > 0 && <i className="nav-count">{notificationUnread}</i>}</button><div className="account-menu-wrap"><button type="button" className="top-avatar" aria-label="Open account menu" aria-expanded={accountMenuOpen} onClick={() => setAccountMenuOpen((open) => !open)}>{accountInitials}</button>{accountMenuOpen && <div className="account-menu" role="menu"><div className="account-menu-heading"><b>{accountName}</b><small>{authUser?.email || "RANI account"}</small></div><button type="button" role="menuitem" onClick={() => { setAccountMenuOpen(false); setSection("Overview"); }}>Workspace</button><button type="button" role="menuitem" disabled={signingOut} onClick={() => void signOut()}>{signingOut ? "Signing out…" : "Sign out"}</button></div>}</div></div></header>
        <div className="page-content">
          {section === "Overview" && <>
            <div className="page-heading"><div><div className="kicker">YOUR QUEEN IS HERE</div><h1>Welcome to your kingdom.</h1><p>Here’s what’s happening across your workspace.</p></div><button className="primary-button" onClick={() => setSection("Connections")}>＋ Connect an app</button></div>
            {workspace.mode !== "live" && <div className="notice"><b>{workspace.mode === "unavailable" ? "API connection unavailable" : "Preview workspace"}</b><p>{workspace.reason || "Configure the server-side RANI API environment to load real workspace data. Sample content is not provider data."}</p></div>}
            <div className="stat-grid"><div className="stat-card"><span>CONNECTED APPS</span><strong>{workspace.mode === "live" ? (workspace.accounts ?? []).filter((a) => a.status === "connected").length : 0} <small>/ {(workspace.accounts ?? []).length}</small></strong><p>{workspace.mode === "live" ? "Connected accounts from API" : "Waiting for account authorization"}</p></div><div className="stat-card"><span>CONVERSATIONS</span><strong>{workspace.mode === "live" ? (workspace.conversations ?? []).length : 3}</strong><p>{workspace.mode === "live" ? "Conversations from API" : "Sample preview conversations"}</p></div><div className="stat-card"><span>AWAITING APPROVAL</span><strong>{workspace.mode === "live" ? (workspace.approvals ?? []).filter((a) => a.status === "pending").length : 2}</strong><p>{workspace.mode === "live" ? "Pending API approvals" : "Illustrative approval queue"}</p></div><div className="stat-card"><span>RANI STATUS</span><strong className="ready-text">Ready</strong><p>Core workspace preview</p></div></div>
            <div className="overview-grid"><div className="panel"><div className="panel-head"><div><h2>Recent conversations</h2><p>Your channels, brought together.</p></div><button className="text-button" onClick={() => setSection("Inbox")}>Open inbox →</button></div>{displayedConversations.slice(0, 3).map((item) => <button className="conversation-row" key={item.id} onClick={() => { setSelected(item.id); setSection("Inbox"); }}><span className="contact-avatar">{item.initials}</span><span className="conversation-info"><b>{item.name}</b><small>{item.subject}</small></span><span className="row-time">{item.time}</span></button>)}</div>
            <div className="panel pulse-panel"><div className="rani-orb">♛</div><div className="kicker">YOUR AI QUEEN</div><h2>RANI is at your side.</h2><p>Once you authorize your apps, RANI can bring conversations into one place, help you understand them and prepare actions for approval.</p><button className="outline-button" onClick={() => setSection("Connections")}>Set up connections →</button></div></div>
          </>}

          {section === "Inbox" && <><div className="page-heading"><div><div className="kicker">YOUR CONVERSATIONS</div><h1>Messages</h1><p>All your conversations, with your AI queen close by.</p></div><span className="sample-tag">{workspace.mode === "live" ? "LIVE CONVERSATIONS" : "SAMPLE DATA"}</span></div><div className="inbox-layout"><div className="panel inbox-list"><div className="inbox-toolbar"><input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search or start a new chat"/>{workspace.mode === "live" ? <><select aria-label="Filter search provider" value={searchProvider} onChange={(e) => setSearchProvider(e.target.value)}><option value="">All channels</option><option value="gmail">Gmail</option><option value="telegram">Telegram</option><option value="whatsapp_business">WhatsApp</option><option value="facebook_messenger">Messenger</option><option value="instagram_messaging">Instagram</option></select><button className="filter-button selected" disabled={searchBusy || query.trim().length < 2} onClick={() => void searchWorkspaceMessages()}>{searchBusy ? "Searching…" : "Search messages"}</button></> : <button className={`filter-button ${showAll ? "selected" : ""}`} onClick={() => setShowAll(!showAll)}>{showAll ? "All messages" : "Unread only"}</button>}</div>{workspace.mode === "live" && searchError && <div className="empty-state" role="status">{searchError}</div>}{workspace.mode === "live" && searchResults.length > 0 && <div className="search-results"><b>Message matches · {searchResults.length}</b>{searchResults.map((result) => <button key={result.message_id} className="inbox-item" onClick={() => setSelected(result.conversation_id)}><span className="contact-avatar">{(result.participant_name || result.participant_id || "?").slice(0, 2).toUpperCase()}</span><span className="inbox-item-info"><b>{result.participant_name || result.participant_id}</b><small>{result.provider} · {new Date(result.timestamp).toLocaleString()}</small><strong>{result.subject || result.direction}</strong><small>{result.body || "Non-text message"}</small></span></button>)}</div>}{filtered.filter((item) => showAll || workspace.mode === "live" || item.unread).map((item) => <button key={item.id} className={`inbox-item ${selected === item.id ? "chosen" : ""}`} onClick={() => setSelected(item.id)}><span className="contact-avatar">{item.initials}</span><span className="inbox-item-info"><span><b>{item.name}</b><small>{item.time}</small></span><strong>{item.subject}</strong><small>{item.preview}</small><em>{item.channel}</em></span></button>)}{filtered.filter((item) => showAll || workspace.mode === "live" || item.unread).length === 0 && <div className="empty-state">No conversations match this view.</div>}</div><div className="panel message-panel">{active ? <><div className="message-header"><span className="contact-avatar">{active.initials}</span><div><b>{active.name}</b><small>{active.channel} · {workspace.mode === "live" ? "Connected conversation" : "Sample conversation"}</small></div></div><div className="message-body">{workspace.mode === "live" ? <>{messagesLoading && <div className="empty-state">Loading messages…</div>}{messagesError && <div className="notice">{messagesError}</div>}{!messagesLoading && !messagesError && liveMessages.length === 0 && <div className="empty-state">No messages have been synced for this conversation yet.</div>}{liveMessages.map((message) => <div className={`message-bubble ${message.direction === "outgoing" ? "outgoing" : ""}`} key={message.id}><p>{message.body || `[${message.provider} message: ${message.content_type || "non-text content"}]`}</p><small>{message.sender_name || message.sender_id || message.direction} · {message.timestamp ? new Date(message.timestamp).toLocaleString() : ""}</small></div>)}</> : <><div className="message-date">TODAY</div><div className="message-bubble"><p>{active.body}</p><small>{active.time}</small></div><div className="assistant-note"><span className="mini-r">R</span><p>RANI can summarize this conversation and prepare a reply after your account is connected.</p></div></>}</div><div className="reply-area">{workspace.mode === "live" && active.channel === "gmail" && <input className="reply-subject" aria-label="Email subject" value={replySubject} readOnly placeholder="Original email subject required"/>}<textarea value={draft} onChange={(e) => { setDraft(e.target.value); setDraftSaved(false); }} placeholder="Message…"/>{workspace.mode === "live" && active.channel === "gmail" && <div className="attachment-picker"><label className="outline-button">Attach files<input type="file" multiple accept=".pdf,.png,.jpg,.jpeg,.txt,.csv,application/pdf,image/png,image/jpeg,text/plain,text/csv" onChange={(event) => { const files = Array.from(event.target.files || []); const combined = [...gmailAttachments, ...files]; if (combined.length > 5 || combined.reduce((sum, file) => sum + file.size, 0) > 5 * 1024 * 1024) { setReplyFeedback("Choose up to five files with a 5 MB total limit."); } else { setGmailAttachments(combined); setReplyFeedback(""); } event.target.value = ""; }}/></label>{gmailAttachments.map((file, index) => <span key={`${file.name}-${index}`}>{file.name} ({Math.ceil(file.size / 1024)} KB) <button type="button" aria-label={`Remove ${file.name}`} onClick={() => setGmailAttachments((current) => current.filter((_, i) => i !== index))}>×</button></span>)}</div>}<div><span>{workspace.mode === "live" ? "Approval required · Sending is a separate step" : "Draft only · Nothing will be sent"}</span>{workspace.mode === "live" ? <button className="primary-button" disabled={!draft.trim() || replySubmitting || (active.channel === "gmail" && !(active as typeof active & { gmailReplyReady?: boolean }).gmailReplyReady)} onClick={() => void requestReplyApproval()}>{replySubmitting ? "Requesting…" : "Request approval to send"}</button> : <button className="primary-button" disabled={!draft.trim()} onClick={() => setDraftSaved(true)}>Save draft locally</button>}</div>{active.channel === "gmail" && !(active as typeof active & { gmailReplyReady?: boolean }).gmailReplyReady && <small className="saved-message">Sync this conversation before replying; verified Gmail reply headers are missing.</small>}{draftSaved && <small className="saved-message">Draft saved in this preview session.</small>}{replyFeedback && <small className="saved-message" role="status">{replyFeedback}</small>}</div></> : <div className="empty-state">Select a conversation to view its messages.</div>}</div></div></>}

          {section === "Connections" && <>
            <div className="page-heading"><div><div className="kicker">BRING YOUR TOOLS TO RANI</div><h1>App connections</h1><p>Connect official accounts and manage the services RANI is allowed to use.</p></div><button className="outline-button" onClick={() => void refreshConnections()} disabled={connectionMode === "loading"}>↻ Refresh</button></div>
            <div className="connection-summary"><span><i className={connectionMode === "live" ? "connected-dot" : ""}/>{connectionMode === "live" ? `${connectedAccounts.filter(a => a.status === "connected").length} connected accounts` : connectionMode === "loading" ? "Checking connection status…" : connectionMode === "preview" ? "Preview mode · no account access" : "Connection service unavailable"}</span><small>Credentials are stored encrypted by the API. They are never displayed again after submission.</small></div>
            {connectionMessage && <div className="connection-feedback" role="status">{connectionMessage}</div>}
            <div className="connection-grid">
              <div className="panel connection-card"><div className="app-icon gmail">M</div><h2>Gmail</h2><p>Email conversations, drafts and approved sending through Google OAuth.</p><div className="connection-status"><i/>{connectedAccounts.some(a => a.provider === "gmail" && a.status === "connected") ? "Connected" : "Google OAuth required"}</div><button className="primary-button" onClick={() => void connectGmail()} disabled={!!connectionBusy || connectionMode !== "live"}>{connectionBusy === "gmail" ? "Opening Google…" : "Connect with Google"}</button><small className="connection-help">Requires Google OAuth client credentials and a registered callback URL on the server.</small></div>
              <div className="panel connection-card"><div className="app-icon telegram">➤</div><h2>Telegram</h2><p>Connect a bot. RANI validates the token and registers its webhook.</p><label>Bot token</label><input type="password" autoComplete="off" value={telegramToken} onChange={e => setTelegramToken(e.target.value)} placeholder="Paste token from BotFather"/><label>Display label (optional)</label><input value={telegramLabel} onChange={e => setTelegramLabel(e.target.value)} placeholder="My Telegram bot"/><button className="primary-button" onClick={() => void connectProvider("telegram")} disabled={!telegramToken.trim() || !!connectionBusy || connectionMode !== "live"}>{connectionBusy === "telegram" ? "Validating & connecting…" : "Connect Telegram bot"}</button><small className="connection-help">Use a bot you control. A publicly reachable HTTPS webhook is required.</small></div>
              <div className="panel connection-card"><div className="app-icon whatsapp">◉</div><h2>WhatsApp Business</h2><p>Connect a Meta WhatsApp Business Cloud API number.</p><label>Phone number ID</label><input value={waPhoneId} onChange={e => setWaPhoneId(e.target.value)} placeholder="Meta phone number ID"/><label>Permanent access token</label><input type="password" autoComplete="off" value={waToken} onChange={e => setWaToken(e.target.value)} placeholder="Paste access token"/><label>Display label (optional)</label><input value={waLabel} onChange={e => setWaLabel(e.target.value)} placeholder="Business number"/><button className="primary-button" onClick={() => void connectProvider("whatsapp")} disabled={!waPhoneId.trim() || !waToken.trim() || !!connectionBusy || connectionMode !== "live"}>{connectionBusy === "whatsapp" ? "Validating & connecting…" : "Connect WhatsApp Business"}</button><small className="connection-help">Requires a Meta app, WhatsApp Business setup and a public webhook.</small></div>
              <div className="panel connection-card"><div className="app-icon instagram">◎</div><h2>Instagram</h2><p>Connect eligible Instagram professional accounts linked to a Facebook Page, using Meta's official messaging permissions.</p><div className="connection-status"><i/>{connectedAccounts.some(a => a.provider === "instagram_messaging" && a.status === "connected") ? "Connected" : "Meta authorization required"}</div><button className="primary-button" onClick={() => void connectMeta("instagram_messaging")} disabled={!!connectionBusy || connectionMode !== "live"}>{connectionBusy === "instagram_messaging" ? "Opening Meta…" : "Connect Instagram"}</button><small className="connection-help">Uses Meta Facebook Login + Messenger API for Instagram. App Review may be required for external users.</small></div>
              <div className="panel connection-card"><div className="app-icon facebook">f</div><h2>Facebook Pages</h2><p>Connect Pages you manage for official Messenger Platform access. Linked eligible Instagram accounts are discovered too.</p><div className="connection-status"><i/>{connectedAccounts.some(a => a.provider === "facebook_messenger" && a.status === "connected") ? "Connected" : "Meta authorization required"}</div><button className="primary-button" onClick={() => void connectMeta("facebook_messenger")} disabled={!!connectionBusy || connectionMode !== "live"}>{connectionBusy === "facebook_messenger" ? "Opening Meta…" : "Connect Facebook Pages"}</button><small className="connection-help">Requires a configured Meta app, Page access and approved permissions.</small></div>
            </div>
            <div className="panel connected-list"><div className="panel-head"><div><h2>Connected accounts</h2><p>Accounts authorized in this workspace.</p></div><span className="sample-tag">{connectionMode === "live" ? "LIVE" : connectionMode.toUpperCase()}</span></div>
              {connectionMode === "live" && connectedAccounts.length === 0 && <div className="empty-state">No accounts connected yet. Start with Gmail or Telegram.</div>}
              {connectionMode === "unavailable" && <div className="empty-state">{connectionMessage || "Connect the deployed RANI API to manage accounts."}</div>}
              {connectedAccounts.map(account => <div className="connected-account" key={account.id}><div className={`app-icon ${account.provider === "gmail" ? "gmail" : account.provider === "telegram" ? "telegram" : account.provider === "instagram_messaging" ? "instagram" : account.provider === "facebook_messenger" ? "facebook" : "whatsapp"}`}>{account.provider === "gmail" ? "M" : account.provider === "telegram" ? "➤" : account.provider === "instagram_messaging" ? "◎" : account.provider === "facebook_messenger" ? "f" : "◉"}</div><div className="connected-account-info"><b>{account.display_label || account.provider_account_id || account.provider}</b><small>{account.provider} · {account.status} · {account.provider_account_id}</small></div><div className="connected-account-actions">{account.provider === "gmail" && account.status === "connected" && <button className="outline-button" disabled={!!connectionBusy} onClick={() => void syncGmail(account)}>{connectionBusy === account.id ? "Syncing…" : "Sync now"}</button>}<button className="outline-button danger-button" disabled={!!connectionBusy || account.status !== "connected"} onClick={() => void disconnectAccount(account)}>{connectionBusy === account.id ? "Working…" : "Disconnect"}</button></div></div>)}
            </div>
            <div className="panel connected-list"><div className="panel-head"><div><h2>Integration health</h2><p>Live credential checks, webhook backlog and worker heartbeat. Checks contact the provider and are owner/admin restricted.</p></div><button className="outline-button" onClick={() => void refreshConnections()}>Refresh health</button></div>
              {!integrationHealth ? <div className="empty-state">Health information is unavailable.</div> : <>
                <div className="notification-preferences"><span>Pending: {integrationHealth.webhook_queue.pending || 0}</span><span>Dead-letter: {integrationHealth.webhook_queue.dead || 0}</span><span>Workers: {integrationHealth.workers.length}</span><span>Oldest pending: {integrationHealth.webhook_queue_age?.oldest_pending_seconds == null ? "—" : `${integrationHealth.webhook_queue_age.oldest_pending_seconds}s`}</span><span>Oldest dead-letter: {integrationHealth.webhook_queue_age?.oldest_dead_letter_seconds == null ? "—" : `${integrationHealth.webhook_queue_age.oldest_dead_letter_seconds}s`}</span></div>
                {integrationHealth.accounts.map((item) => <div className="connected-account" key={item.account_id}><div className="connected-account-info"><b>{item.label}</b><small>{item.provider} · {item.status}{item.reason ? ` · ${item.reason.replaceAll("_", " ")}` : " · No locally detected issue"}</small></div>{(workspaceChoices.find((choice) => choice.id === selectedWorkspace)?.role === "owner" || workspaceChoices.find((choice) => choice.id === selectedWorkspace)?.role === "admin") && <div className="connected-account-actions"><button className="outline-button" disabled={!!healthCheckBusy || !!connectionBusy} onClick={() => void checkProviderConnection(item.account_id)}>{healthCheckBusy === item.account_id ? "Checking…" : "Check connection"}</button>{(item.status === "action_required" || item.status === "attention" || item.status === "unknown") && <button className="outline-button" disabled={!!connectionBusy} onClick={() => startReconnect(item.provider)}>Reconnect</button>}</div>}</div>)}
                <div className="panel-head"><div><h2>Webhook workers</h2><p>Heartbeats older than 30 seconds are marked stale.</p></div></div>
                {integrationHealth.workers.length === 0 ? <div className="empty-state">No worker heartbeat received yet. Start the webhook worker to enable monitoring.</div> : integrationHealth.workers.map((worker) => <div className="connected-account" key={worker.instance_id}><div className="connected-account-info"><b>{worker.instance_id}</b><small>{worker.status} · Last seen {worker.age_seconds}s ago · Last cycle: {worker.last_cycle_status || "unknown"} · Failures: {worker.consecutive_failures || 0} · Processed: {worker.total_processed || 0}{worker.last_error_type ? ` · Last error: ${worker.last_error_type}` : ""}</small></div></div>)}
                {integrationHealth.dead_letter_events.length > 0 && <><div className="panel-head"><div><h2>Dead-letter events</h2><p>Manual requeue resets the retry counter and is audit logged.</p></div></div>{integrationHealth.dead_letter_events.map((event) => <div className="connected-account" key={event.id}><div className="connected-account-info"><b>{event.provider} · {event.id.slice(0, 8)}</b><small>{event.error_type || "Processing error"} · {event.attempts} attempts · {new Date(event.received_at).toLocaleString()}</small></div>{(workspaceChoices.find((item) => item.id === selectedWorkspace)?.role === "owner" || workspaceChoices.find((item) => item.id === selectedWorkspace)?.role === "admin") && <button className="outline-button" onClick={() => void requeueWebhookEvent(event.id)}>Requeue</button>}</div>)}</>}
              </>}{healthMessage && <p role="status" className="empty-state">{healthMessage}</p>}</div>
            <div className="notice"><b>Security and access</b><p>Tokens are submitted to the same-origin server route, encrypted by the API and never returned in account listings. Disconnecting removes stored credentials. Outbound messages remain subject to the existing approval and explicit-confirmation controls.</p></div>
          </>}

          {section === "Approvals" && <><div className="page-heading"><div><div className="kicker">YOU STAY IN CONTROL</div><h1>Approval queue</h1><p>Inspect the exact action RANI is requesting permission to perform.</p></div><span className="sample-tag">{workspace.mode === "live" ? "LIVE APPROVAL RECORDS · ACTIONS ROLE-GATED" : "ILLUSTRATIVE ONLY"}</span></div>
            {workspace.mode === "live" ? <div className="approval-workspace"><div className="panel approval-panel"><div className="panel-head"><div><h2>Requests</h2><p>{(workspace.approvals ?? []).length} recorded approvals</p></div></div>{(workspace.approvals ?? []).map((item) => <button className={`approval-row approval-select ${activeApproval?.id === item.id ? "approval-selected" : ""}`} key={item.id} onClick={() => setSelectedApprovalId(item.id)}><div className="approval-symbol">{item.provider === "gmail" ? "✉" : item.provider === "telegram" ? "➤" : "◉"}</div><div className="approval-info"><span>{item.provider} · {item.action}</span><h3>{item.payload.subject || item.payload.to || item.payload.chat_id || "Action request"}</h3><p>{item.payload.text || item.payload.body || "No message preview"}</p></div><span className={`approval-status status-${item.status}`}>{item.status}</span><small className="approval-delivery">Delivery: {item.delivery_status || item.status}</small></button>)}{(workspace.approvals ?? []).length === 0 && <div className="empty-state">No approval requests in this workspace.</div>}</div>
              <div className="panel approval-detail">{activeApproval ? <><div className="panel-head"><div><div className="kicker">REQUEST DETAILS</div><h2>{activeApproval.action.replaceAll("_", " ")}</h2><p>{activeApproval.provider} · Request {activeApproval.id.slice(0, 8)}</p></div><span className={`approval-status status-${activeApproval.status}`}>{activeApproval.status}</span></div><div className="approval-warning"><b>Review before authorizing</b><p>This is the exact payload recorded by the API. The interface is currently read-only; no message can be sent from this screen.</p></div><div className="approval-fields">{Object.entries(activeApproval.payload || {}).map(([key, value]) => <div className="approval-field" key={key}><span>{key.replaceAll("_", " ")}</span><p>{value}</p></div>)}</div><div className="approval-metadata"><div><span>Expires</span><b>{activeApproval.expires_at ? new Date(activeApproval.expires_at).toLocaleString() : "Not provided"}</b></div><div><span>Requested by</span><b>{activeApproval.requested_by || "Not provided"}</b></div><div><span>Approved by</span><b>{activeApproval.approved_by || "Not approved"}</b></div><div><span>Executed at</span><b>{activeApproval.executed_at ? new Date(activeApproval.executed_at).toLocaleString() : "Not executed"}</b></div></div>{activeApproval.failure_code && <div className="notice"><b>Execution issue</b><p>{activeApproval.failure_code}</p></div>}<div className="approval-metadata"><div><span>Delivery state</span><b>{activeApproval.delivery_status || activeApproval.status}</b></div><div><span>Provider message ID</span><b>{activeApproval.provider_message_id || "Not supplied"}</b></div></div><div className="hash-block"><span>PAYLOAD INTEGRITY · SHA-256</span><code>{activeApproval.payload_hash || "Not supplied by API"}</code></div>{approvalMessage && <div className="notice" role="status">{approvalMessage}</div>}
                {workspaceChoices.find((item) => item.id === selectedWorkspace)?.role === "owner" || workspaceChoices.find((item) => item.id === selectedWorkspace)?.role === "admin" ? <div className="personal-agent-controls">
                  {activeApproval.status === "pending" && <><button className="primary-button" disabled={!!approvalBusy} onClick={() => void performApprovalAction(activeApproval.id, "approve")}>{approvalBusy === activeApproval.id ? "Working…" : "Approve exact message"}</button><button className="outline-button danger-button" disabled={!!approvalBusy} onClick={() => void performApprovalAction(activeApproval.id, "reject")}>Reject</button></>}
                  {activeApproval.status === "approved" && <button className="primary-button" disabled={!!approvalBusy} onClick={() => void performApprovalAction(activeApproval.id, "execute")}>{approvalBusy === activeApproval.id ? "Executing…" : "Execute approved action"}</button>}
                  {activeApproval.status !== "pending" && activeApproval.status !== "approved" && <span className="persona-saved">No further action available for this status.</span>}
                </div> : <div className="approval-locked"><span>⌑</span><div><b>Owner/admin permission required</b><p>Your current workspace role cannot approve or execute external actions.</p></div></div>}</> : <div className="empty-state">Select an approval request to inspect its details.</div>}</div></div> : <><div className="panel approval-panel">{[{type:"Email",title:"Send proposal follow-up",target:"To: client@example.com",detail:"Gmail · Drafted message",risk:"External communication"},{type:"Message",title:"Send project update",target:"To: Telegram contact",detail:"Telegram · Drafted message",risk:"External communication"}].map((item) => <div className="approval-row" key={item.title}><div className="approval-symbol">✉</div><div className="approval-info"><span>{item.type} · {item.risk}</span><h3>{item.title}</h3><p>{item.target} · {item.detail}</p></div><span className="approval-status status-pending">Pending review</span></div>)}</div><div className="notice"><b>Preview only</b><p>These examples are illustrative and are not real approval records.</p></div></>}
          </>}

          {section === "Your Queen" && <>
            <div className="queen-hero">
              <div className="queen-portrait" aria-hidden="true"><span>♛</span></div>
              <div className="queen-copy"><div className="kicker">YOUR PERSONAL AI IDENTITY</div><h1>Your Queen.</h1><p>I'm RANI — intelligent, capable and shaped around the way you prefer to work together.</p><div className="queen-tags"><span>Female AI identity</span><span>Personalised persona</span><span>Always in your control</span></div></div>
            </div>
            <div className="persona-layout">
              <section className="panel persona-panel"><div className="panel-head"><div><h2>Shape her personality</h2><p>Choose how RANI communicates and presents herself.</p></div><span className="persona-saved">{personaReady ? "Saved on this device" : "Loading preferences"}</span></div>
                <label className="persona-field">Personality<select value={persona.personality} onChange={(e) => setPersona({ ...persona, personality: e.target.value })}><option>Regal & confident</option><option>Friendly & playful</option><option>Intelligent & composed</option><option>Bold & ambitious</option><option>Gentle & caring</option></select></label>
                <label className="persona-field">Communication style<select value={persona.tone} onChange={(e) => setPersona({ ...persona, tone: e.target.value })}><option>Warm and natural</option><option>Direct and concise</option><option>Professional</option><option>Playful and expressive</option></select></label>
                <label className="persona-field">How present should she be?<select value={persona.presence} onChange={(e) => setPersona({ ...persona, presence: e.target.value })}><option>Quiet unless needed</option><option>Balanced and proactive</option><option>More proactive with configurable check-ins</option></select></label>
                <label className="persona-field">Visual appearance<select value={persona.appearance} onChange={(e) => setPersona({ ...persona, appearance: e.target.value })}><option>Elegant and sophisticated</option><option>Modern and futuristic</option><option>Friendly and approachable</option><option>Minimal and understated</option></select></label>
                <div className="persona-field"><span>Accent colour</span><div className="accent-picker"><button type="button" aria-label="Violet accent" className={`accent-choice violet ${persona.accent === "violet" ? "chosen" : ""}`} onClick={() => setPersona({ ...persona, accent: "violet" })}/><button type="button" aria-label="Blue accent" className={`accent-choice blue ${persona.accent === "blue" ? "chosen" : ""}`} onClick={() => setPersona({ ...persona, accent: "blue" })}/><button type="button" aria-label="Rose accent" className={`accent-choice rose ${persona.accent === "rose" ? "chosen" : ""}`} onClick={() => setPersona({ ...persona, accent: "rose" })}/><button type="button" aria-label="Emerald accent" className={`accent-choice emerald ${persona.accent === "emerald" ? "chosen" : ""}`} onClick={() => setPersona({ ...persona, accent: "emerald" })}/></div></div>
                <button className="outline-button reset-persona" onClick={() => setPersona({ personality: "Regal & confident", tone: "Warm and natural", presence: "Balanced and proactive", appearance: "Elegant and sophisticated", accent: "violet" })}>Reset to RANI's default persona</button>
              </section>
              <aside className={`panel persona-preview accent-${persona.accent}`}><div className="preview-crown">♛</div><span className="preview-eyebrow">YOUR QUEEN</span><h2>Hey, I'm RANI.</h2><p>What shall we conquer today?</p><div className="preview-divider"/><div className="preview-detail"><span>PERSONALITY</span><b>{persona.personality}</b></div><div className="preview-detail"><span>COMMUNICATION</span><b>{persona.tone}</b></div><div className="preview-detail"><span>PRESENCE</span><b>{persona.presence}</b></div><div className="preview-detail"><span>APPEARANCE</span><b>{persona.appearance}</b></div><small className="preview-footnote">Your preferences are stored on this device in this preview build.</small></aside>
            </div>
            <div className="persona-principle"><b>Her core stays recognisable.</b> RANI can adapt her voice, style and presentation to each user's preferences, while remaining honest, respectful and under the user's control. Persona settings never grant extra permissions or change what she is allowed to do.</div>
          </>}

          {section === "Personal Agent" && <>
            <div className="page-heading"><div><div className="kicker">PERSONAL WORKSPACE · PAID FEATURE CONCEPT</div><h1>Let RANI help with the replies.</h1><p>Give her the context, relationship and boundaries before she ever suggests a response.</p></div><span className="sample-tag">PERSONAL ONLY · PLANNED PAID TIER</span></div>
            <div className="personal-agent-hero"><div className="personal-agent-mark">♡</div><div><b>Your conversations, with your context.</b><p>Describe who someone is to you and how you normally communicate. The future Personal Agent can use that context to prepare replies in the style you choose.</p></div></div>
            <div className="personal-agent-grid">
              <section className="panel personal-agent-form"><div className="panel-head"><div><h2>Conversation context</h2><p>Keep each relationship profile separate and editable.</p></div><span className="persona-saved">{agentApiStatus === "available" ? "Workspace storage" : agentApiStatus === "locked" ? "Paid plan required" : agentApiStatus === "checking" ? "Checking access" : "Local preview"}</span></div>
                {agentProfiles.length > 0 && <label className="persona-field">Saved relationship profiles<select value={activeAgentProfileId} onChange={(e) => { const profile = agentProfiles.find((item) => item.id === e.target.value); setActiveAgentProfileId(e.target.value); if (profile) setPersonalAgent({ relationship: profile.relationship, context: profile.context, boundaries: profile.boundaries, replyStyle: profile.reply_style, mode: "Draft suggestions only", enabled: false }); }}><option value="">New profile</option>{agentProfiles.map((profile) => <option key={profile.id} value={profile.id}>{profile.relationship} · {profile.id.slice(0, 8)}</option>)}</select></label>}
                <label className="persona-field">Who is this person to you?<select value={personalAgent.relationship} onChange={(e) => setPersonalAgent({ ...personalAgent, relationship: e.target.value })}><option>Friend</option><option>Close friend</option><option>Family member</option><option>Partner</option><option>Colleague</option><option>Client</option><option>Someone I'm getting to know</option><option>Other</option></select></label>
                <label className="persona-field">What should RANI understand about this relationship?<textarea value={personalAgent.context} onChange={(e) => setPersonalAgent({ ...personalAgent, context: e.target.value })} placeholder="Shared context, how you know each other, current topics, and anything important to understand…" rows={4}/></label>
                <label className="persona-field">Boundaries and things RANI must not do<textarea value={personalAgent.boundaries} onChange={(e) => setPersonalAgent({ ...personalAgent, boundaries: e.target.value })} placeholder="Topics to avoid, promises never to make, when to leave the reply to me…" rows={3}/></label>
                <label className="persona-field">Preferred reply style<select value={personalAgent.replyStyle} onChange={(e) => setPersonalAgent({ ...personalAgent, replyStyle: e.target.value })}><option>My natural style</option><option>Warm and friendly</option><option>Short and direct</option><option>Playful and casual</option><option>Thoughtful and composed</option><option>Professional</option></select></label>
                <label className="persona-field">Autonomy level<select value={personalAgent.mode} onChange={(e) => setPersonalAgent({ ...personalAgent, mode: e.target.value })}><option>Draft suggestions only</option><option disabled>Assisted replies · planned</option><option disabled>Autonomous replies · planned</option></select></label>
                <div className="personal-agent-controls"><button className="primary-button" type="button" disabled={agentSaving || agentApiStatus !== "available"} onClick={savePersonalAgentProfile}>{agentSaving ? "Saving…" : activeAgentProfileId ? "Save changes securely" : "Save profile securely"}</button><button className="outline-button" type="button" disabled={agentSaving} onClick={deletePersonalAgentProfile}>{activeAgentProfileId ? "Delete profile" : "Clear fields"}</button></div>
                {agentMessage && <p role="status" className="agent-feedback">{agentMessage}</p>}
                {agentApiStatus === "locked" && <p className="agent-feedback">This workspace does not currently have an active Personal paid entitlement. Your profile cannot be saved to the backend.</p>}
                {agentApiStatus === "unavailable" && <p className="agent-feedback">Secure workspace storage is unavailable. Changes remain only in this browser preview.</p>}
              </section>
              <aside className="panel personal-agent-status"><div className="personal-agent-status-icon">✧</div><span className="preview-eyebrow">PERSONAL AGENT</span><h2>Not active yet.</h2><p>This is a planning and profile interface only. RANI is not reading private chats, generating replies or sending messages in the background.</p><div className="preview-divider"/><div className="preview-detail"><span>WORKSPACE SCOPE</span><b>Personal only</b></div><div className="preview-detail"><span>COMMERCIAL MODEL</span><b>Paid Personal tier</b></div><div className="preview-detail"><span>DEFAULT PERMISSION</span><b>Off · draft-only concept</b></div><div className="preview-detail"><span>STYLE ADAPTATION</span><b>Opt-in, user-controlled</b></div></aside>
            </div>
            <div className="personal-agent-safety"><b>Trust rule built into the concept:</b> RANI may learn your preferred writing style, but she must not secretly impersonate you. If she ever sends a message autonomously, the recipient must be clearly told that RANI is assisting or replying on your behalf. Sensitive, emotional or unclear conversations should always come back to you for review.</div>
          </>}

          {section === "Activity" && <><div className="page-heading"><div><div className="kicker">TRANSPARENCY BY DEFAULT</div><h1>Activity</h1><p>A clear record of actions recorded by this workspace.</p></div><span className="sample-tag">{activityMode === "live" ? "LIVE AUDIT LOG" : activityMode === "preview" ? "PREVIEW" : activityMode === "loading" ? "LOADING" : "UNAVAILABLE"}</span></div><div className="panel activity-panel">{activityMode === "loading" ? <p className="empty-state">Loading workspace activity…</p> : activityMode === "preview" ? <p className="empty-state">Connect and sign in to a RANI API workspace to see its real activity. No sample events are presented as real.</p> : activityMode === "unavailable" ? <p className="empty-state">Workspace activity could not be loaded. Check the connection and try again.</p> : activityEvents.length === 0 ? <p className="empty-state">No workspace actions have been recorded yet.</p> : activityEvents.map((event) => <div className="activity-row" key={event.id}><span className="activity-line"/><div><span>{new Date(event.created_at).toLocaleString()} · {event.target_type || "Workspace"}</span><h3>{event.event_type.replaceAll(".", " · ")}</h3><p>{event.details && Object.keys(event.details).length ? Object.entries(event.details).map(([key, value]) => `${key}: ${String(value)}`).join(" · ") : event.target_id ? `Target: ${event.target_id}` : "Workspace event recorded."}</p></div></div>)}</div></>}
          {section === "Notifications" && <><div className="page-heading"><div><div className="kicker">IMPORTANT WORKSPACE UPDATES</div><h1>Notifications</h1><p>Approvals, delivery issues and webhook events that need your attention.</p></div><div><span className="sample-tag">{notificationMode === "live" ? "LIVE NOTIFICATIONS" : notificationMode === "preview" ? "PREVIEW" : notificationMode === "loading" ? "LOADING" : "UNAVAILABLE"}</span>{notificationUnread > 0 && <button className="text-button" onClick={markAllNotificationsRead}>Mark all read</button>}</div></div><div className="panel activity-panel"><div className="panel-head"><div><h2>Notification preferences</h2><p>Choose which workspace events should reach you. {notificationPrefsSaving ? "Saving…" : "Changes save to your workspace."}</p></div></div><label className="persona-field"><input type="checkbox" checked={notificationPrefs.enabled} onChange={(e) => saveNotificationPreferences({ ...notificationPrefs, enabled: e.target.checked })}/> Enable notifications</label><div className="notification-preferences">{(["approvals", "delivery", "webhooks", "connections"] as const).map((category) => <label key={category}><input type="checkbox" checked={notificationPrefs.categories[category]} onChange={(e) => saveNotificationPreferences({ ...notificationPrefs, categories: { ...notificationPrefs.categories, [category]: e.target.checked } })}/>{category[0].toUpperCase() + category.slice(1)}</label>)}</div><hr/>{notificationMode === "loading" ? <p className="empty-state">Loading notifications…</p> : notificationMode === "preview" ? <p className="empty-state">Sign in to a RANI workspace to view real notifications. No sample alerts are shown as real.</p> : notificationMode === "unavailable" ? <p className="empty-state">Notifications could not be loaded. Check the API connection and try again.</p> : notifications.length === 0 ? <p className="empty-state">You're all caught up. No notifications yet.</p> : notifications.map((item) => <div className="activity-row" key={item.id}><span className="activity-line"/><div><span>{new Date(item.created_at).toLocaleString()} · {item.category}{!item.read_at ? " · UNREAD" : ""}</span><h3>{item.title}</h3><p>{item.body}</p>{!item.read_at && <button className="text-button" onClick={() => markNotificationRead(item.id)}>Mark read</button>}</div></div>)}</div></>}
        </div>
      </section>
    </main>
  );
}
