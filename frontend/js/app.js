import { api, setCsrfToken } from "/static/js/api.js";

const state = {
  user: null,
  taxonomy: { schools: [], programmes: [], research_centres: [], skills: [] },
  unreadNotifications: 0,
};

const appEl = document.getElementById("main-content");
const actionsEl = document.getElementById("header-actions");
const toastEl = document.getElementById("toast-region");

function esc(str) {
  return String(str ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function toast(msg, isError = false) {
  const el = document.createElement("div");
  el.className = `toast ${isError ? "error" : ""}`;
  el.textContent = msg;
  toastEl.appendChild(el);
  setTimeout(() => el.remove(), 3800);
}

function endorsementBadge(status) {
  const map = {
    INSTITUTION_FUNDED: ["Institution-Funded Research", "badge-success"],
    FACULTY_SUPERVISED: ["Faculty-Supervised", "badge-info"],
    VIT_TBI_INCUBATED: ["VIT-TBI Incubated", "badge-accent"],
    INDEPENDENT_STUDENT: ["Independent Student Project", "badge"],
  };
  const [label, cls] = map[status] || ["Independent", "badge"];
  return `<span class="badge ${cls}">${esc(label)}</span>`;
}

function renderHeader() {
  document.querySelectorAll(".auth-only").forEach((el) => el.classList.toggle("hidden", !state.user));
  const isAdmin = state.user && ["DEPT_ADMIN", "UNIV_ADMIN", "MODERATOR"].includes(state.user.role);
  document.querySelectorAll(".admin-only").forEach((el) => el.classList.toggle("hidden", !isAdmin));

  if (!state.user) {
    actionsEl.innerHTML = `
      <a href="#/login" class="btn btn-secondary btn-sm">Sign In</a>
      <a href="#/register" class="btn btn-primary btn-sm">Join Platform</a>
    `;
    return;
  }
  actionsEl.innerHTML = `
    <a href="#/projects/new" class="btn btn-accent btn-sm">+ New Project</a>
    <a href="#/messages" class="btn btn-secondary btn-sm">Messages</a>
    <a href="#/notifications" class="btn btn-secondary btn-sm">Alerts (${state.unreadNotifications})</a>
    <a href="#/profile/${state.user.id}" class="btn btn-secondary btn-sm">${esc(state.user.full_name.split(" ")[0])} (${esc(state.user.school_code || state.user.role)})</a>
    <button id="btn-logout" class="btn btn-secondary btn-sm" type="button">Sign Out</button>
  `;
  document.getElementById("btn-logout").onclick = async () => {
    try {
      await api("/api/v1/auth/logout", { method: "POST" });
    } catch {}
    state.user = null;
    setCsrfToken("");
    renderHeader();
    toast("Signed out safely.");
    location.hash = "#/";
  };
}

// ============================================================================
// VIEWS (All 25 Required Views & States)
// ============================================================================
async function viewLanding() {
  const [projData, showcaseData] = await Promise.all([
    api("/api/v1/projects?page_size=6"),
    api("/api/v1/showcase"),
  ]);
  appEl.innerHTML = `
    <section class="card">
      <span class="badge badge-accent">Provisional Campus Pilot · 17 VIT Vellore Schools · 14 Research Centres</span>
      <h1 style="margin-top:10px;">Break Departmental Silos Across VIT Vellore</h1>
      <p class="muted" style="max-width:760px;">
        A structured, verified collaboration ecosystem connecting 40,000+ students, Ph.D. scholars, and faculty across SCOPE, SENSE, SMEC, SCHEME, SBST, VIT BS, V-SIGN, and all 17 schools for Multidisciplinary Projects, Capstone, hackathons, startups, and funded research.
      </p>
      <div class="flex-row" style="margin-top:16px;">
        <a href="#/discover" class="btn btn-primary">Explore Open Projects</a>
        <a href="#/research" class="btn btn-secondary">Faculty &amp; Lab Research</a>
        <a href="#/login" class="btn btn-accent">Sign In / Demo Accounts</a>
      </div>
    </section>

    <section class="grid-4" aria-label="Platform highlights">
      <div class="kpi-box"><div class="kpi-val">17</div><div class="kpi-lbl">VIT Vellore Academic Schools</div></div>
      <div class="kpi-box"><div class="kpi-val">14</div><div class="kpi-lbl">Research Centres &amp; VIT-TBI</div></div>
      <div class="kpi-box"><div class="kpi-val">${projData.total}</div><div class="kpi-lbl">Open Multi-Role Projects</div></div>
      <div class="kpi-box"><div class="kpi-val">${showcaseData.items.length}</div><div class="kpi-lbl">Verified Completed Showcases</div></div>
    </section>

    <section style="margin-top:24px;">
      <div class="flex-between">
        <h2>Active Interdisciplinary Opportunities</h2>
        <a href="#/discover" class="btn btn-secondary btn-sm">View All &amp; Filter</a>
      </div>
      <div class="grid-2">
        ${projData.items.map(renderProjectCard).join("")}
      </div>
    </section>
  `;
}

function renderProjectCard(p) {
  const roleBadges = (p.roles || []).slice(0, 3).map((r) => `<span class="tag">${esc(r.title)} (${r.vacancies_remaining} left)</span>`).join("");
  return `
    <article class="card">
      <div class="flex-between">
        <div>
          ${endorsementBadge(p.endorsement_status)}
          <span class="badge badge-navy">${esc(p.category.replace(/_/g, " "))}</span>
        </div>
        <span class="small muted">${esc(p.school_code || "VIT")} · ${p.weekly_commitment_hours} hrs/wk</span>
      </div>
      <h3 style="margin-top:10px;"><a href="#/projects/${p.id}" style="color:var(--navy);text-decoration:none;">${esc(p.title)}</a></h3>
      <p class="small muted">${esc(p.short_summary)}</p>
      <div class="tag-list">${roleBadges}</div>
      <div class="flex-between" style="margin-top:14px;padding-top:10px;border-top:1px solid var(--border-light);">
        <span class="small muted">Lead: ${esc(p.owner_name)} · Deadline: ${esc(p.application_deadline || "Rolling")}</span>
        <a href="#/projects/${p.id}" class="btn btn-secondary btn-sm">Inspect Roles</a>
      </div>
    </article>
  `;
}

async function viewLogin() {
  appEl.innerHTML = `
    <div class="grid-2">
      <section class="card">
        <h1>Sign In to Vellore Nexus</h1>
        <p class="small muted">Use your verified VIT Vellore institutional email (<code>@vitstudent.ac.in</code>, <code>@vit.ac.in</code>, or <code>@vitalum.ac.in</code>). Supports password managers and copy-paste (WCAG 2.2 3.3.8).</p>
        <form id="login-form">
          <div class="form-group">
            <label for="login-email">Institutional Email</label>
            <input id="login-email" type="email" required autocomplete="username" placeholder="name@vitstudent.ac.in" />
          </div>
          <div class="form-group">
            <label for="login-password">Password</label>
            <input id="login-password" type="password" required autocomplete="current-password" />
          </div>
          <button type="submit" class="btn btn-primary">Sign In</button>
          <a href="#/register" class="btn btn-secondary">Create Account</a>
        </form>
      </section>

      <section class="card">
        <h2>Synthetic Demo Accounts (Password: <code>DemoPass@2026</code>)</h2>
        <p class="small muted">Clearly labeled synthetic personas stored in the live SQLite database for HOD/admin walkthroughs:</p>
        <div class="flex-row" style="flex-direction:column;align-items:stretch;">
          <button type="button" class="btn btn-secondary demo-login" data-email="aarav.sharma2023@vitstudent.ac.in">Aarav Sharma — UG CSE Student (SCOPE · Project Owner)</button>
          <button type="button" class="btn btn-secondary demo-login" data-email="ananya.iyer2023@vitstudent.ac.in">Ananya Iyer — UG Chemical Engg (SCHEME · Collaborator)</button>
          <button type="button" class="btn btn-secondary demo-login" data-email="dr.lakshmi.narayanan@vit.ac.in">Dr. Lakshmi Narayanan — Faculty (SENSE / V-SPACE)</button>
          <button type="button" class="btn btn-secondary demo-login" data-email="admin.nexus@vit.ac.in">University Admin — Governance &amp; Analytics</button>
          <button type="button" class="btn btn-secondary demo-login" data-email="mod.safety@vit.ac.in">Safety Moderator — Moderation Queue</button>
        </div>
      </section>
    </div>
  `;

  async function doLogin(email, password) {
    try {
      const res = await api("/api/v1/auth/login", { method: "POST", body: JSON.stringify({ email, password }) });
      setCsrfToken(res.csrf_token);
      await loadSession();
      toast(`Welcome, ${res.user.full_name}`);
      location.hash = ["UNIV_ADMIN", "DEPT_ADMIN", "MODERATOR"].includes(res.user.role) ? "#/admin" : "#/dashboard";
    } catch (e) {
      toast(e.message, true);
    }
  }

  document.getElementById("login-form").onsubmit = (e) => {
    e.preventDefault();
    doLogin(document.getElementById("login-email").value, document.getElementById("login-password").value);
  };
  document.querySelectorAll(".demo-login").forEach((b) => {
    b.onclick = () => doLogin(b.dataset.email, "DemoPass@2026");
  });
}

async function viewRegister() {
  const schoolOpts = state.taxonomy.schools.map((s) => `<option value="${esc(s.code)}">${esc(s.code)} — ${esc(s.name)}</option>`).join("");
  appEl.innerHTML = `
    <section class="card" style="max-width:720px;margin:0 auto;">
      <h1>Register with Institutional Identity</h1>
      <div class="notice-box">
        <strong>Standalone DPDP Act 2023 (Rule 3) Data Notice:</strong> We collect your institutional email, name, school, and registration number strictly for campus collaboration matching. Registration numbers and emails are <em>hidden by default</em>. You may export or erase your data anytime under Settings → DPDP.
      </div>
      <form id="reg-form">
        <div class="grid-2">
          <div class="form-group">
            <label for="reg-name">Full Name</label>
            <input id="reg-name" type="text" required placeholder="e.g. Kavya Subramanian" />
          </div>
          <div class="form-group">
            <label for="reg-role">University Role</label>
            <select id="reg-role">
              <option value="UG_STUDENT">Undergraduate Student</option>
              <option value="PG_STUDENT">Postgraduate Student</option>
              <option value="PHD_SCHOLAR">Ph.D. Scholar</option>
              <option value="FACULTY">Faculty Member</option>
              <option value="ALUMNI">Alumni</option>
            </select>
          </div>
        </div>
        <div class="grid-2">
          <div class="form-group">
            <label for="reg-email">Institutional Email</label>
            <input id="reg-email" type="email" required placeholder="name2024@vitstudent.ac.in" />
          </div>
          <div class="form-group">
            <label for="reg-no">VIT Vellore Registration Number (YYXXX0NNN)</label>
            <input id="reg-no" type="text" placeholder="e.g. 24BCE0412" />
          </div>
        </div>
        <div class="grid-2">
          <div class="form-group">
            <label for="reg-school">Academic School</label>
            <select id="reg-school">${schoolOpts}</select>
          </div>
          <div class="form-group">
            <label for="reg-pw">Password (min 8 chars)</label>
            <input id="reg-pw" type="password" required minlength="8" />
          </div>
        </div>
        <div class="form-group">
          <label><input type="checkbox" id="reg-minor" /> I am under 18 years old (DPDP Act Section 9 requires verifiable parent/guardian consent)</label>
          <input id="reg-parent" type="email" class="hidden" placeholder="Parent/Guardian Email" style="margin-top:8px;" />
        </div>
        <div class="form-group">
          <label><input type="checkbox" id="reg-consent" checked required /> I acknowledge the standalone DPDP data notice above and consent to processing for academic collaboration.</label>
        </div>
        <button type="submit" class="btn btn-primary">Register &amp; Verify Email</button>
      </form>
      <div id="reg-result" style="margin-top:16px;"></div>
    </section>
  `;
  const minorCb = document.getElementById("reg-minor");
  const parentInput = document.getElementById("reg-parent");
  minorCb.onchange = () => parentInput.classList.toggle("hidden", !minorCb.checked);

  document.getElementById("reg-form").onsubmit = async (e) => {
    e.preventDefault();
    try {
      const res = await api("/api/v1/auth/register", {
        method: "POST",
        body: JSON.stringify({
          full_name: document.getElementById("reg-name").value,
          role: document.getElementById("reg-role").value,
          email: document.getElementById("reg-email").value,
          registration_number: document.getElementById("reg-no").value,
          school_code: document.getElementById("reg-school").value,
          password: document.getElementById("reg-pw").value,
          is_minor: minorCb.checked,
          parent_guardian_email: parentInput.value || null,
          dpdp_consent_accepted: document.getElementById("reg-consent").checked,
        }),
      });
      document.getElementById("reg-result").innerHTML = `
        <div class="warn-box">
          <strong>Account created (${esc(res.verification_level)}):</strong> ${esc(res.notice)}<br/>
          <button type="button" id="btn-dev-verify" class="btn btn-primary btn-sm" style="margin-top:8px;">Complete Email Verification Now (Local Dev Token)</button>
        </div>
      `;
      document.getElementById("btn-dev-verify").onclick = async () => {
        await api(`/api/v1/auth/verify-email?token=${encodeURIComponent(res.verification_token_dev)}`, { method: "POST" });
        toast("Institutional email verified! You can now sign in.");
        location.hash = "#/login";
      };
    } catch (err) {
      toast(err.message, true);
    }
  };
}

async function viewDashboard() {
  if (!state.user) return (location.hash = "#/login");
  const [recs, myProjects, myApps, invs] = await Promise.all([
    api("/api/v1/matching/projects?limit=6"),
    api("/api/v1/projects?mine=true&include_closed=true&include_expired=true"),
    api("/api/v1/applications/mine"),
    api("/api/v1/applications/invitations/mine"),
  ]);

  appEl.innerHTML = `
    <div class="flex-between" style="margin-bottom:14px;">
      <div>
        <h1>Welcome, ${esc(state.user.full_name)}</h1>
        <p class="small muted">${esc(state.user.school_name || state.user.role)} · Verification: <span class="badge ${state.user.verification_level === "ADMIN_VERIFIED" ? "badge-success" : "badge-accent"}">${esc(state.user.verification_level)}</span></p>
      </div>
      <div class="flex-row">
        <a href="#/projects/new" class="btn btn-primary">+ Create Project</a>
        <a href="#/saved" class="btn btn-secondary">Saved &amp; Bookmarks</a>
        <a href="#/applications" class="btn btn-secondary">My Applications (${myApps.items.length})</a>
      </div>
    </div>

    ${state.user.verification_level === "EMAIL_ONLY" ? `
      <div class="warn-box flex-between">
        <span><strong>Identity Status (Email-Only):</strong> Your branch and registration number are not yet administratively verified.</span>
        <button id="btn-req-verif" class="btn btn-accent btn-sm" type="button">Request Dept. Verification</button>
      </div>` : ""}

    <section class="card">
      <div class="flex-between">
        <div>
          <h2>Explainable Recommended Projects</h2>
          <p class="small muted">Mode: <strong>${esc(recs.engine_mode)}</strong> · Advisory ranking based on skills, school complementarity, and schedule (never uses CGPA or sensitive attributes).</p>
        </div>
        <button id="btn-toggle-fallback" class="btn btn-secondary btn-sm" type="button">Test Deterministic Fallback</button>
      </div>
      <div id="rec-list" class="grid-2" style="margin-top:12px;">
        ${recs.recommendations.map(renderRecCard).join("") || '<div class="empty-state">Complete your profile skills to receive tailored recommendations.</div>'}
      </div>
    </section>

    <div class="grid-2">
      <section class="card">
        <h2>My Active Projects &amp; Workspaces (${myProjects.items.length})</h2>
        ${myProjects.items.map((p) => `
          <div style="padding:10px 0;border-bottom:1px solid var(--border-light);" class="flex-between">
            <div>
              <strong><a href="#/projects/${p.id}">${esc(p.title)}</a></strong>
              <div class="small muted">${esc(p.status)} · ${esc(p.stage)}</div>
            </div>
            <div class="flex-row">
              <a href="#/workspace/${p.id}" class="btn btn-primary btn-sm">Workspace</a>
              ${p.owner_id === state.user.id ? `<a href="#/projects/${p.id}/applicants" class="btn btn-secondary btn-sm">Applicants</a>` : ""}
            </div>
          </div>
        `).join("") || '<p class="small muted">You have not joined or created any projects yet.</p>'}
      </section>

      <section class="card">
        <h2>Pending Team Invitations (${invs.items.filter((i) => i.status === "PENDING").length})</h2>
        ${invs.items.filter((i) => i.status === "PENDING").map((i) => `
          <div style="padding:10px 0;border-bottom:1px solid var(--border-light);">
            <strong>${esc(i.project_title)}</strong> — ${esc(i.role_title || "Team Member")}<br/>
            <span class="small muted">Invited by ${esc(i.inviter_name)}: "${esc(i.message)}"</span>
            <div class="flex-row" style="margin-top:8px;">
              <button class="btn btn-primary btn-sm inv-resp" data-id="${i.id}" data-acc="true">Accept</button>
              <button class="btn btn-secondary btn-sm inv-resp" data-id="${i.id}" data-acc="false">Decline</button>
            </div>
          </div>
        `).join("") || '<p class="small muted">No pending invitations.</p>'}
      </section>
    </div>
  `;

  const reqBtn = document.getElementById("btn-req-verif");
  if (reqBtn) {
    reqBtn.onclick = async () => {
      await api("/api/v1/auth/request-identity-review?notes=Requested+from+dashboard", { method: "POST" });
      await loadSession();
      toast("Identity review request submitted to department admin.");
      viewDashboard();
    };
  }
  document.getElementById("btn-toggle-fallback").onclick = async () => {
    const fb = await api("/api/v1/matching/projects?limit=6&force_fallback=true");
    document.getElementById("rec-list").innerHTML = fb.recommendations.map(renderRecCard).join("");
    toast("Switched to deterministic fallback matching engine.");
  };
  document.querySelectorAll(".inv-resp").forEach((b) => {
    b.onclick = async () => {
      try {
        await api(`/api/v1/applications/invitations/${b.dataset.id}/respond?accept=${b.dataset.acc}`, { method: "POST" });
        toast("Invitation updated.");
        viewDashboard();
      } catch (e) { toast(e.message, true); }
    };
  });
}

function renderRecCard(r) {
  return `
    <article class="card" style="margin-bottom:0;">
      <div class="flex-between">
        <span class="badge badge-success">${r.match_score}% Match</span>
        <span class="small muted">${esc(r.engine_mode)}</span>
      </div>
      <h3 style="margin-top:8px;"><a href="#/projects/${r.project_id}" style="color:var(--navy);">${esc(r.title)}</a></h3>
      <p class="small" style="background:#f3f4f6;padding:8px 10px;border-radius:4px;">${esc(r.explanation)}</p>
      <div class="flex-between small muted">
        <span>${r.open_roles_count} open role(s) · ${r.weekly_commitment_hours} hrs/wk</span>
        <a href="#/projects/${r.project_id}" class="btn btn-secondary btn-sm">View</a>
      </div>
    </article>
  `;
}

async function viewDiscover(preset = {}) {
  const schoolOpts = `<option value="">All 17 Schools</option>` + state.taxonomy.schools.map((s) => `<option value="${esc(s.code)}">${esc(s.code)}</option>`).join("");
  appEl.innerHTML = `
    <div class="flex-between">
      <div>
        <h1>${preset.faculty_only ? "Faculty-Led & Sponsored Research Opportunities" : "Discover Interdisciplinary Projects"}</h1>
        <p class="small muted">Search across all VIT Vellore schools, skills, FFCS 5.0 project courses, hackathons, and research labs.</p>
      </div>
      ${state.user ? `<a href="#/projects/new" class="btn btn-primary">+ Publish Listing</a>` : ""}
    </div>

    <form id="filter-form" class="filter-bar">
      <input id="f-q" type="text" placeholder="Search title, keyword, domain..." value="${esc(preset.q || "")}" aria-label="Search projects" />
      <select id="f-school" aria-label="Filter by school">${schoolOpts}</select>
      <select id="f-cat" aria-label="Filter by category">
        <option value="">All Categories</option>
        <option value="INTERDISCIPLINARY_INNOVATION">Interdisciplinary Innovation</option>
        <option value="FACULTY_LED_RESEARCH">Faculty-Led Research</option>
        <option value="RESEARCH_ASSISTANTSHIP">Research Assistantship</option>
        <option value="MULTIDISCIPLINARY_PROJECT">Multidisciplinary Project (MDP)</option>
        <option value="CAPSTONE_PROJECT">Capstone Project</option>
        <option value="HACKATHON">Hackathon</option>
        <option value="STARTUP_IDEA">Startup Idea</option>
      </select>
      <input id="f-skill" type="text" placeholder="Skill (e.g. PyTorch)" aria-label="Filter by skill" />
      <select id="f-mode" aria-label="Work mode">
        <option value="">Any Mode</option>
        <option value="IN_PERSON">In-Person</option>
        <option value="HYBRID">Hybrid</option>
        <option value="REMOTE">Remote</option>
      </select>
      <button type="submit" class="btn btn-primary">Filter</button>
    </form>

    <div id="discover-results" class="grid-2"><div class="loading-state">Searching opportunities...</div></div>
  `;

  async function runSearch() {
    const qs = new URLSearchParams();
    const q = document.getElementById("f-q").value.trim();
    const sc = document.getElementById("f-school").value;
    const cat = document.getElementById("f-cat").value;
    const sk = document.getElementById("f-skill").value.trim();
    const mode = document.getElementById("f-mode").value;
    if (q) qs.set("q", q);
    if (sc) qs.set("school", sc);
    if (cat) qs.set("category", cat);
    if (sk) qs.set("skill", sk);
    if (mode) qs.set("work_mode", mode);
    if (preset.faculty_only) qs.set("faculty_only", "true");
    const data = await api(`/api/v1/projects?${qs.toString()}`);
    document.getElementById("discover-results").innerHTML =
      data.items.map(renderProjectCard).join("") || `<div class="empty-state" style="grid-column:1/-1;">No matching open projects found. Try broadening your filters.</div>`;
  }

  document.getElementById("filter-form").onsubmit = (e) => { e.preventDefault(); runSearch(); };
  await runSearch();
}

async function viewProjectDetail(projectId) {
  const p = await api(`/api/v1/projects/${projectId}`);
  const isOwner = state.user && state.user.id === p.owner_id;
  const isMember = state.user && (p.team_members || []).some((m) => m.user_id === state.user.id);
  let gapHtml = "";
  if (state.user) {
    try {
      const gap = await api(`/api/v1/matching/projects/${projectId}/skill-gaps`);
      gapHtml = `<div class="notice-box"><strong>Team Skill Coverage:</strong> ${gap.coverage_pct}% covered · Missing skills: ${esc((gap.missing_skills || []).join(", ") || "None")}</div>`;
    } catch {}
  }

  appEl.innerHTML = `
    <div class="flex-between" style="margin-bottom:12px;">
      <div>
        ${endorsementBadge(p.endorsement_status)}
        <span class="badge badge-navy">${esc(p.category.replace(/_/g, " "))}</span>
        <span class="badge">${esc(p.visibility.replace(/_/g, " "))}</span>
      </div>
      <div class="flex-row">
        ${state.user ? `<button id="btn-bookmark" class="btn btn-secondary btn-sm">${p.is_bookmarked ? "Bookmarked" : "Bookmark"}</button>` : ""}
        ${isMember ? `<a href="#/workspace/${p.id}" class="btn btn-primary btn-sm">Open Team Workspace</a>` : ""}
        ${isOwner ? `<a href="#/projects/${p.id}/applicants" class="btn btn-accent btn-sm">Manage Applicants</a>` : ""}
        ${state.user ? `<button id="btn-report-proj" class="btn btn-secondary btn-sm">Report</button>` : ""}
      </div>
    </div>

    <section class="card">
      <h1>${esc(p.title)}</h1>
      <p>${esc(p.short_summary)}</p>
      <div class="grid-4 small" style="margin:14px 0;">
        <div><strong>School:</strong> ${esc(p.school_code || "Multi-School")}</div>
        <div><strong>Stage:</strong> ${esc(p.stage)}</div>
        <div><strong>Commitment:</strong> ${p.weekly_commitment_hours} hrs/wk (${p.duration_weeks} wks)</div>
        <div><strong>Deadline:</strong> ${esc(p.application_deadline || "Rolling")}</div>
      </div>
      <h3>Detailed Description</h3>
      <p>${esc(p.detailed_description)}</p>
      ${p.problem_statement ? `<h3>Problem Statement</h3><p>${esc(p.problem_statement)}</p>` : ""}
      ${p.proposed_solution ? `<h3>Proposed Solution</h3><p>${esc(p.proposed_solution)}</p>` : ""}
      <div class="warn-box small"><strong>IP &amp; Confidentiality Notice:</strong> ${esc(p.ip_expectations)} Listing timestamp: ${esc(p.created_at)}.</div>
    </section>

    ${gapHtml}

    <section class="card">
      <h2>Open Recruitment Roles (${p.open_vacancies} total vacancies remaining)</h2>
      <div class="grid-2">
        ${(p.roles || []).map((r) => `
          <div class="card" style="margin-bottom:0;">
            <div class="flex-between">
              <h3>${esc(r.title)}</h3>
              <span class="badge ${r.is_open ? "badge-success" : "badge-danger"}">${r.vacancies_filled}/${r.vacancies_total} filled</span>
            </div>
            <p class="small muted">${esc(r.description)}</p>
            <div class="tag-list">${(r.required_skills || []).map((s) => `<span class="tag">${esc(s)}</span>`).join("")}</div>
            <div class="small muted" style="margin-top:8px;">Preferred Schools: ${esc((r.preferred_schools || []).join(", ") || "All VIT Schools")} · Level: ${esc(r.experience_level)}</div>
            ${r.is_open && state.user && !isOwner ? `
              <button class="btn btn-primary btn-sm btn-apply-role" data-role='${JSON.stringify({ id: r.id, title: r.title, questions: r.screening_questions }).replace(/'/g, "&#39;")}' style="margin-top:12px;">Apply for this Role</button>
            ` : ""}
          </div>
        `).join("")}
      </div>
    </section>

    <section id="apply-panel" class="card hidden"></section>

    <section class="card">
      <h2>Current Team (${(p.team_members || []).length})</h2>
      <div class="flex-row">
        ${(p.team_members || []).map((m) => `<a href="#/profile/${m.user_id}" class="badge badge-navy" style="text-decoration:none;padding:6px 10px;">${esc(m.full_name)} (${esc(m.school_code || m.team_role)})</a>`).join("")}
      </div>
    </section>
  `;

  const bm = document.getElementById("btn-bookmark");
  if (bm) {
    bm.onclick = async () => {
      const r = await api(`/api/v1/projects/${projectId}/bookmark`, { method: "POST" });
      bm.textContent = r.bookmarked ? "Bookmarked" : "Bookmark";
      toast(r.bookmarked ? "Saved to bookmarks." : "Removed from bookmarks.");
    };
  }
  const repBtn = document.getElementById("btn-report-proj");
  if (repBtn) {
    repBtn.onclick = async () => {
      const details = prompt("Describe why you are reporting this listing (min 10 characters):");
      if (!details || details.length < 10) return;
      await api("/api/v1/moderation/reports", {
        method: "POST",
        body: JSON.stringify({ target_type: "PROJECT", target_id: Number(projectId), reason: "FAKE_LISTING", details }),
      });
      toast("Report submitted to moderation queue.");
    };
  }

  document.querySelectorAll(".btn-apply-role").forEach((btn) => {
    btn.onclick = () => {
      const role = JSON.parse(btn.dataset.role);
      const panel = document.getElementById("apply-panel");
      panel.classList.remove("hidden");
      panel.innerHTML = `
        <h2>Apply for: ${esc(role.title)}</h2>
        <form id="apply-form">
          <div class="form-group">
            <label for="app-soi">Statement of Interest (min 15 chars)</label>
            <textarea id="app-soi" required minlength="15" placeholder="Explain how your skills and discipline fit this role..."></textarea>
          </div>
          <div class="form-group">
            <label for="app-exp">Relevant Experience / Links</label>
            <input id="app-exp" type="text" placeholder="GitHub, lab work, past hackathons..." />
          </div>
          ${(role.questions || []).map((q) => `
            <div class="form-group">
              <label for="sq-${q.id}">Screening Question: ${esc(q.question_text)}</label>
              <input id="sq-${q.id}" class="sq-input" data-qid="${q.id}" type="text" required />
            </div>
          `).join("")}
          <button type="submit" class="btn btn-primary">Submit Application</button>
        </form>
      `;
      panel.scrollIntoView({ behavior: "smooth" });
      document.getElementById("apply-form").onsubmit = async (e) => {
        e.preventDefault();
        const answers = Array.from(document.querySelectorAll(".sq-input")).map((el) => ({
          question_id: Number(el.dataset.qid),
          answer_text: el.value,
        }));
        try {
          await api("/api/v1/applications", {
            method: "POST",
            body: JSON.stringify({
              role_id: role.id,
              statement_of_interest: document.getElementById("app-soi").value,
              relevant_experience: document.getElementById("app-exp").value,
              availability_hours: 8,
              answers,
            }),
          });
          toast("Application submitted successfully!");
          panel.classList.add("hidden");
        } catch (err) { toast(err.message, true); }
      };
    };
  });
}

async function viewProjectCreate() {
  if (!state.user) return (location.hash = "#/login");
  const schoolOpts = state.taxonomy.schools.map((s) => `<option value="${esc(s.code)}">${esc(s.code)}</option>`).join("");
  appEl.innerHTML = `
    <section class="card" style="max-width:860px;margin:0 auto;">
      <h1>Create Interdisciplinary Project Listing</h1>
      <form id="create-proj-form">
        <div class="form-group"><label for="cp-title">Project Title</label><input id="cp-title" type="text" required minlength="4" /></div>
        <div class="form-group"><label for="cp-sum">Short Summary</label><input id="cp-sum" type="text" required minlength="10" /></div>
        <div class="form-group"><label for="cp-desc">Detailed Description</label><textarea id="cp-desc" required minlength="10"></textarea></div>
        <div class="grid-3">
          <div class="form-group">
            <label for="cp-cat">Category</label>
            <select id="cp-cat">
              <option value="INTERDISCIPLINARY_INNOVATION">Interdisciplinary Innovation</option>
              <option value="MULTIDISCIPLINARY_PROJECT">Multidisciplinary Project (MDP)</option>
              <option value="CAPSTONE_PROJECT">Capstone Project</option>
              <option value="HACKATHON">Hackathon</option>
              <option value="STARTUP_IDEA">Startup Idea</option>
              <option value="FACULTY_LED_RESEARCH">Faculty-Led Research</option>
              <option value="RESEARCH_ASSISTANTSHIP">Research Assistantship</option>
            </select>
          </div>
          <div class="form-group">
            <label for="cp-vis">Idea Visibility &amp; Privacy</label>
            <select id="cp-vis">
              <option value="VERIFIED_UNIVERSITY">Verified VIT Members</option>
              <option value="APPLICATION_ONLY">Application-Only Details</option>
              <option value="ACCEPTED_TEAM_ONLY">Accepted Team Only</option>
              <option value="INVITATION_ONLY">Invitation Only</option>
            </select>
          </div>
          <div class="form-group"><label for="cp-deadline">Application Deadline</label><input id="cp-deadline" type="date" value="2027-03-30" /></div>
        </div>
        <div class="grid-3">
          <div class="form-group"><label for="cp-school">Host School</label><select id="cp-school">${schoolOpts}</select></div>
          <div class="form-group"><label for="cp-hours">Weekly Hours</label><input id="cp-hours" type="number" value="8" min="1" max="40" /></div>
          <div class="form-group"><label for="cp-mode">Work Mode</label><select id="cp-mode"><option value="HYBRID">Hybrid</option><option value="IN_PERSON">In-Person</option><option value="REMOTE">Remote</option></select></div>
        </div>

        <h2>Open Roles (Multi-Role Recruitment)</h2>
        <div id="roles-container">
          <div class="card role-row">
            <div class="grid-3">
              <div class="form-group"><label>Role Title</label><input type="text" class="r-title" required placeholder="e.g. Chemical Engineering Specialist" /></div>
              <div class="form-group"><label>Vacancies</label><input type="number" class="r-vac" value="1" min="1" max="10" /></div>
              <div class="form-group"><label>Preferred Schools (comma-sep)</label><input type="text" class="r-schools" placeholder="SCHEME, SBST" /></div>
            </div>
            <div class="form-group"><label>Required Skills (comma-sep)</label><input type="text" class="r-skills" placeholder="Python, Laboratory Procedures" /></div>
            <div class="form-group"><label>Screening Question (optional)</label><input type="text" class="r-q" placeholder="Describe relevant lab or project experience" /></div>
          </div>
        </div>
        <div class="flex-row">
          <button type="button" id="btn-add-role" class="btn btn-secondary">+ Add Another Role</button>
          <button type="submit" class="btn btn-primary">Publish Project</button>
        </div>
      </form>
    </section>
  `;

  document.getElementById("btn-add-role").onclick = () => {
    const clone = document.querySelector(".role-row").cloneNode(true);
    clone.querySelectorAll("input").forEach((i) => (i.value = i.type === "number" ? "1" : ""));
    document.getElementById("roles-container").appendChild(clone);
  };

  document.getElementById("create-proj-form").onsubmit = async (e) => {
    e.preventDefault();
    const roles = Array.from(document.querySelectorAll(".role-row")).map((row) => ({
      title: row.querySelector(".r-title").value,
      vacancies_total: Number(row.querySelector(".r-vac").value || 1),
      required_skills: row.querySelector(".r-skills").value.split(",").map((s) => s.trim()).filter(Boolean),
      preferred_schools: row.querySelector(".r-schools").value.split(",").map((s) => s.trim().toUpperCase()).filter(Boolean),
      screening_questions: row.querySelector(".r-q").value.trim() ? [row.querySelector(".r-q").value.trim()] : [],
    }));
    try {
      const created = await api("/api/v1/projects", {
        method: "POST",
        body: JSON.stringify({
          title: document.getElementById("cp-title").value,
          short_summary: document.getElementById("cp-sum").value,
          detailed_description: document.getElementById("cp-desc").value,
          category: document.getElementById("cp-cat").value,
          visibility: document.getElementById("cp-vis").value,
          application_deadline: document.getElementById("cp-deadline").value || null,
          school_code: document.getElementById("cp-school").value,
          weekly_commitment_hours: Number(document.getElementById("cp-hours").value || 8),
          work_mode: document.getElementById("cp-mode").value,
          roles,
        }),
      });
      toast("Project published!");
      location.hash = `#/projects/${created.id}`;
    } catch (err) { toast(err.message, true); }
  };
}

async function viewProjectApplicants(projectId) {
  if (!state.user) return (location.hash = "#/login");
  const data = await api(`/api/v1/applications/project/${projectId}`);
  appEl.innerHTML = `
    <div class="flex-between" style="margin-bottom:14px;">
      <h1>Applicant Review &amp; Comparison</h1>
      <a href="#/projects/${projectId}" class="btn btn-secondary btn-sm">Back to Project</a>
    </div>
    <section class="card table-wrap">
      ${data.items.length ? `
        <table>
          <thead><tr><th>Applicant</th><th>Role</th><th>Skills &amp; Availability</th><th>Statement &amp; Answers</th><th>Status</th><th>Decision</th></tr></thead>
          <tbody>
            ${data.items.map((a) => `
              <tr>
                <td><strong><a href="#/profile/${a.applicant_id}">${esc(a.applicant_name)}</a></strong><br/><span class="small muted">${esc(a.school_code || "")} · ${esc(a.verification_level)}</span></td>
                <td>${esc(a.role_title)}<br/><span class="small muted">${a.vacancies_filled}/${a.vacancies_total} filled</span></td>
                <td><div class="tag-list">${(a.applicant_skills || []).map((s) => `<span class="tag">${esc(s)}</span>`).join("")}</div><span class="small muted">${a.availability_hours} hrs/wk</span></td>
                <td>${esc(a.statement_of_interest)}${(a.answers || []).map((q) => `<div class="small muted"><em>${esc(q.question_text)}</em>: ${esc(q.answer_text)}</div>`).join("")}</td>
                <td><span class="badge badge-info">${esc(a.status)}</span></td>
                <td>
                  <div class="flex-row">
                    <button class="btn btn-secondary btn-sm app-act" data-id="${a.id}" data-st="SHORTLISTED">Shortlist</button>
                    <button class="btn btn-primary btn-sm app-act" data-id="${a.id}" data-st="ACCEPTED">Accept</button>
                    <button class="btn btn-danger btn-sm app-act" data-id="${a.id}" data-st="REJECTED">Reject</button>
                  </div>
                </td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      ` : '<div class="empty-state">No applications received yet for this project.</div>'}
    </section>
  `;
  document.querySelectorAll(".app-act").forEach((b) => {
    b.onclick = async () => {
      try {
        await api(`/api/v1/applications/${b.dataset.id}/status`, { method: "PATCH", body: JSON.stringify({ status: b.dataset.st }) });
        toast(`Applicant marked ${b.dataset.st}.`);
        viewProjectApplicants(projectId);
      } catch (e) { toast(e.message, true); }
    };
  });
}

async function viewMyApplications() {
  if (!state.user) return (location.hash = "#/login");
  const data = await api("/api/v1/applications/mine");
  appEl.innerHTML = `
    <h1>My Applications</h1>
    <section class="card table-wrap">
      ${data.items.length ? `
        <table>
          <thead><tr><th>Project</th><th>Role</th><th>Status</th><th>Submitted</th><th>Action</th></tr></thead>
          <tbody>
            ${data.items.map((a) => `
              <tr>
                <td><a href="#/projects/${a.project_id}">${esc(a.project_title)}</a></td>
                <td>${esc(a.role_title)}</td>
                <td><span class="badge badge-info">${esc(a.status)}</span></td>
                <td>${esc(a.created_at.slice(0, 10))}</td>
                <td>${!["ACCEPTED", "WITHDRAWN", "REJECTED"].includes(a.status) ? `<button class="btn btn-secondary btn-sm app-wd" data-id="${a.id}">Withdraw</button>` : "—"}</td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      ` : '<div class="empty-state">You have not submitted any applications yet.</div>'}
    </section>
  `;
  document.querySelectorAll(".app-wd").forEach((b) => {
    b.onclick = async () => {
      await api(`/api/v1/applications/${b.dataset.id}/status`, { method: "PATCH", body: JSON.stringify({ status: "WITHDRAWN" }) });
      toast("Application withdrawn.");
      viewMyApplications();
    };
  });
}

async function viewTalentDirectory() {
  if (!state.user) return (location.hash = "#/login");
  const data = await api("/api/v1/directory/talent?open_only=true");
  appEl.innerHTML = `
    <h1>VIT Vellore Talent Directory</h1>
    <p class="small muted">Discover verified students &amp; researchers open to interdisciplinary collaboration. Private identifiers (registration number, email) are hidden unless explicitly opted in.</p>
    <div class="grid-3">
      ${data.items.map((u) => `
        <article class="card">
          <div class="flex-between">
            <span class="badge badge-navy">${esc(u.school_code || "VIT")}</span>
            <span class="badge badge-success">Open · ${u.availability_hours_week} hrs/wk</span>
          </div>
          <h3 style="margin-top:8px;"><a href="#/profile/${u.id}" style="color:var(--navy);">${esc(u.full_name)}</a></h3>
          <p class="small muted">${esc(u.headline || u.role)}</p>
          <div class="tag-list">${(u.skills || []).slice(0, 6).map((s) => `<span class="tag">${esc(s)}</span>`).join("")}</div>
        </article>
      `).join("")}
    </div>
  `;
}

async function viewResearchAndFaculty() {
  const [fac, projs] = await Promise.all([
    state.user ? api("/api/v1/directory/faculty") : Promise.resolve({ items: [] }),
    api("/api/v1/projects?faculty_only=true"),
  ]);
  appEl.innerHTML = `
    <h1>Faculty Mentors &amp; Research Ecosystem</h1>
    <p class="small muted">Officially supervised and institution-funded research openings across VIT Vellore schools and 13 research centres (including C-FAIR, V-SPACE, CNBT, and VIT-TBI).</p>
    <h2>Active Faculty-Supervised &amp; Funded Opportunities (${projs.items.length})</h2>
    <div class="grid-2">${projs.items.map(renderProjectCard).join("") || '<div class="empty-state">No open faculty research listings right now.</div>'}</div>

    <h2 style="margin-top:24px;">Faculty Research Directory</h2>
    ${state.user ? `
      <div class="grid-2">
        ${fac.items.map((f) => `
          <article class="card">
            <div class="flex-between">
              <span class="badge badge-navy">${esc(f.school_code)}</span>
              ${f.centre_code ? `<span class="badge badge-accent">${esc(f.centre_code)}</span>` : ""}
            </div>
            <h3 style="margin-top:8px;">${esc(f.full_name)}</h3>
            <p class="small muted">${esc(f.designation)} · Cabin: ${esc(f.cabin_location || "Campus")}</p>
            <p class="small">${esc(f.bio)}</p>
            <div class="tag-list">${(f.research_areas || []).map((a) => `<span class="tag">${esc(a)}</span>`).join("")}</div>
          </article>
        `).join("")}
      </div>
    ` : `<div class="notice-box">Sign in with your verified VIT Vellore account to browse the full faculty mentor directory.</div>`}
  `;
}

async function viewProfile(userId) {
  if (!state.user) return (location.hash = "#/login");
  const p = await api(`/api/v1/profiles/${userId}`);
  const isSelf = state.user.id === Number(userId);
  appEl.innerHTML = `
    <section class="card">
      <div class="flex-between">
        <div>
          <h1>${esc(p.full_name)}</h1>
          <p class="muted">${esc(p.headline || p.designation || p.role)} · ${esc(p.school_name || p.school_code || "")}</p>
        </div>
        <div class="flex-row">
          <span class="badge ${p.verification_level === "ADMIN_VERIFIED" ? "badge-success" : "badge-accent"}">${esc(p.verification_level)}</span>
          ${isSelf ? `<a href="#/settings" class="btn btn-secondary btn-sm">Edit Privacy &amp; Settings</a>` : `<button id="btn-dm-user" class="btn btn-primary btn-sm">Send Message</button>`}
        </div>
      </div>
      <p>${esc(p.bio || "No biography provided yet.")}</p>
      <div class="small muted">
        Email: ${p.email ? esc(p.email) : "<em>Hidden by privacy settings</em>"} ·
        Reg No: ${p.registration_number ? esc(p.registration_number) : "<em>Hidden by default</em>"}
      </div>
      <h3 style="margin-top:16px;">Skills</h3>
      <div class="tag-list">${(p.skills || []).map((s) => `<span class="tag">${esc(s)}</span>`).join("") || '<span class="small muted">None listed</span>'}</div>
    </section>
  `;
  const dmBtn = document.getElementById("btn-dm-user");
  if (dmBtn) {
    dmBtn.onclick = async () => {
      const body = prompt(`Send a message to ${p.full_name}:`);
      if (!body) return;
      try {
        await api("/api/v1/messages/send", { method: "POST", body: JSON.stringify({ recipient_id: Number(userId), body }) });
        toast("Message sent!");
        location.hash = "#/messages";
      } catch (e) { toast(e.message, true); }
    };
  }
}

async function viewWorkspace(projectId) {
  if (!state.user) return (location.hash = "#/login");
  const ws = await api(`/api/v1/workspaces/${projectId}`);
  appEl.innerHTML = `
    <div class="flex-between" style="margin-bottom:14px;">
      <div>
        <h1>Workspace: ${esc(ws.project.title)}</h1>
        <p class="small muted">Private team collaboration hub · Stage: ${esc(ws.project.stage)}</p>
      </div>
      <div class="flex-row">
        <a href="#/projects/${projectId}" class="btn btn-secondary btn-sm">Project Listing</a>
        <button id="btn-leave-team" class="btn btn-danger btn-sm">Leave Team</button>
      </div>
    </div>

    <div class="grid-2">
      <section class="card">
        <h2>Tasks (Single-Pointer WCAG 2.2 Controls)</h2>
        <form id="add-task-form" class="flex-row" style="margin-bottom:12px;">
          <input id="new-task-title" type="text" placeholder="Add new task..." required style="flex:1;" />
          <button type="submit" class="btn btn-primary btn-sm">Add</button>
        </form>
        ${ws.tasks.map((t) => `
          <div style="padding:8px 0;border-bottom:1px solid var(--border-light);" class="flex-between">
            <div><strong>${esc(t.title)}</strong><br/><span class="small muted">${esc(t.assignee_name || "Unassigned")}</span></div>
            <div class="flex-row">
              <span class="badge">${esc(t.status)}</span>
              ${t.status !== "DONE" ? `<button class="btn btn-secondary btn-sm task-done" data-id="${t.id}">Mark Done</button>` : ""}
            </div>
          </div>
        `).join("") || '<p class="small muted">No tasks yet.</p>'}
      </section>

      <section class="card">
        <h2>Milestones &amp; Shared Resources</h2>
        <h3>Milestones</h3>
        ${ws.milestones.map((m) => `<div class="small" style="margin-bottom:6px;">• <strong>${esc(m.title)}</strong> (${esc(m.due_date || "TBD")}) — <span class="badge">${esc(m.status)}</span></div>`).join("") || '<p class="small muted">No milestones yet.</p>'}
        <h3 style="margin-top:16px;">Resources &amp; GitHub</h3>
        ${ws.resources.map((r) => `<div class="small" style="margin-bottom:6px;">• [${esc(r.resource_type)}] <a href="${esc(r.url)}" target="_blank" rel="noopener">${esc(r.title)}</a></div>`).join("") || '<p class="small muted">No shared links yet.</p>'}
      </section>
    </div>

    <section class="card">
      <h2>Team Discussions</h2>
      <form id="disc-form" class="flex-row" style="margin-bottom:12px;">
        <input id="disc-msg" type="text" placeholder="Post an update to the team..." required style="flex:1;" />
        <button type="submit" class="btn btn-primary btn-sm">Post</button>
      </form>
      ${ws.discussions.map((d) => `<div style="padding:6px 0;border-bottom:1px solid var(--border-light);"><strong>${esc(d.author_name)}:</strong> ${esc(d.message)}</div>`).join("") || '<p class="small muted">No discussion messages yet.</p>'}
    </section>
  `;

  document.getElementById("add-task-form").onsubmit = async (e) => {
    e.preventDefault();
    await api(`/api/v1/workspaces/${projectId}/tasks`, { method: "POST", body: JSON.stringify({ title: document.getElementById("new-task-title").value }) });
    toast("Task added.");
    viewWorkspace(projectId);
  };
  document.querySelectorAll(".task-done").forEach((b) => {
    b.onclick = async () => {
      await api(`/api/v1/workspaces/${projectId}/tasks/${b.dataset.id}?status=DONE`, { method: "PATCH" });
      viewWorkspace(projectId);
    };
  });
  document.getElementById("disc-form").onsubmit = async (e) => {
    e.preventDefault();
    const msg = document.getElementById("disc-msg").value;
    await api(`/api/v1/workspaces/${projectId}/discussions?message=${encodeURIComponent(msg)}`, { method: "POST" });
    viewWorkspace(projectId);
  };
  document.getElementById("btn-leave-team").onclick = async () => {
    if (!confirm("Leave this team? If you are the owner, ownership will transfer to another active member.")) return;
    await api(`/api/v1/workspaces/${projectId}/leave`, { method: "POST" });
    toast("You have left the team.");
    location.hash = "#/dashboard";
  };
}

async function viewMessages() {
  if (!state.user) return (location.hash = "#/login");
  const convs = await api("/api/v1/messages/conversations");
  appEl.innerHTML = `
    <h1>Direct Messages</h1>
    <div class="grid-2">
      <section class="card">
        <h2>Conversations</h2>
        ${convs.items.map((c) => `
          <div style="padding:10px 0;border-bottom:1px solid var(--border-light);" class="flex-between">
            <div><strong>${esc((c.other_participants || []).map((p) => p.full_name).join(", ") || "Conversation")}</strong><br/><span class="small muted">${esc(c.last_message || "")}</span></div>
            <button class="btn btn-secondary btn-sm open-conv" data-id="${c.id}">Open</button>
          </div>
        `).join("") || '<div class="empty-state">No conversations yet. Visit any student profile to start a message.</div>'}
      </section>
      <section class="card" id="conv-thread"><p class="small muted">Select a conversation to view messages.</p></section>
    </div>
  `;
  document.querySelectorAll(".open-conv").forEach((b) => {
    b.onclick = async () => {
      const cid = b.dataset.id;
      const msgs = await api(`/api/v1/messages/conversations/${cid}`);
      document.getElementById("conv-thread").innerHTML = `
        <h2>Thread #${cid}</h2>
        ${msgs.items.map((m) => `<div style="margin-bottom:8px;"><strong>${esc(m.sender_name)}:</strong> ${esc(m.body)}</div>`).join("")}
        <form id="reply-form" class="flex-row" style="margin-top:12px;">
          <input id="reply-body" type="text" required placeholder="Type a reply..." style="flex:1;" />
          <button type="submit" class="btn btn-primary btn-sm">Send</button>
        </form>
      `;
      document.getElementById("reply-form").onsubmit = async (e) => {
        e.preventDefault();
        await api("/api/v1/messages/send", { method: "POST", body: JSON.stringify({ conversation_id: Number(cid), body: document.getElementById("reply-body").value }) });
        b.click();
      };
    };
  });
}

async function viewNotifications() {
  if (!state.user) return (location.hash = "#/login");
  const data = await api("/api/v1/notifications");
  appEl.innerHTML = `
    <div class="flex-between">
      <h1>Notifications (${data.unread_count} unread)</h1>
      <button id="btn-read-all" class="btn btn-secondary btn-sm">Mark All Read</button>
    </div>
    <section class="card">
      ${data.items.map((n) => `
        <div style="padding:10px 0;border-bottom:1px solid var(--border-light);">
          <strong>${esc(n.title)}</strong> ${!n.is_read ? '<span class="badge badge-accent">New</span>' : ""}<br/>
          <span class="small muted">${esc(n.body)} · ${esc(n.created_at)}</span>
        </div>
      `).join("") || '<div class="empty-state">No notifications yet.</div>'}
    </section>
  `;
  document.getElementById("btn-read-all").onclick = async () => {
    await api("/api/v1/notifications/mark-all-read", { method: "POST" });
    state.unreadNotifications = 0;
    renderHeader();
    viewNotifications();
  };
}

async function viewSaved() {
  if (!state.user) return (location.hash = "#/login");
  const bms = await api("/api/v1/projects/bookmarks");
  appEl.innerHTML = `
    <h1>Saved Opportunities</h1>
    <div class="grid-2">${bms.items.map(renderProjectCard).join("") || '<div class="empty-state" style="grid-column:1/-1;">No bookmarked projects yet.</div>'}</div>
  `;
}

async function viewShowcase() {
  const data = await api("/api/v1/showcase");
  appEl.innerHTML = `
    <h1>Completed Project Showcase</h1>
    <p class="small muted">Verified interdisciplinary outcomes built across VIT Vellore. Students retain opt-in control over public contributor attribution.</p>
    <div class="grid-2">
      ${data.items.map((s) => `
        <article class="card">
          <div class="flex-between">
            <span class="badge badge-navy">${esc(s.school_code || "VIT")}</span>
            ${s.faculty_verified ? `<span class="badge badge-success">Faculty Verified (${esc(s.verified_by_faculty_name || "Faculty")})</span>` : '<span class="badge">Student Published</span>'}
          </div>
          <h3 style="margin-top:10px;">${esc(s.title)}</h3>
          <p class="small">${esc(s.outcome_summary)}</p>
          ${s.competition_awards ? `<p class="small"><strong>Recognition:</strong> ${esc(s.competition_awards)}</p>` : ""}
          <div class="tag-list">${(s.technologies_used || []).map((t) => `<span class="tag">${esc(t)}</span>`).join("")}</div>
          <div class="small muted" style="margin-top:10px;">Contributors: ${(s.contributors || []).map((c) => `${esc(c.full_name)} (${esc(c.school_code || "")})`).join(", ")}</div>
        </article>
      `).join("") || '<div class="empty-state">No showcase entries published yet.</div>'}
    </div>
  `;
}

async function viewSettings() {
  if (!state.user) return (location.hash = "#/login");
  const prof = await api("/api/v1/profiles/me");
  const priv = prof.privacy || {};
  appEl.innerHTML = `
    <h1>Settings, Privacy &amp; DPDP Act 2023 Rights</h1>
    <div class="grid-2">
      <section class="card">
        <h2>Profile Privacy Controls</h2>
        <form id="priv-form">
          <div class="form-group"><label><input type="checkbox" id="p-open" ${prof.open_to_collaboration ? "checked" : ""} /> Open to Collaboration</label></div>
          <div class="form-group"><label><input type="checkbox" id="p-dir" ${priv.show_in_directory ? "checked" : ""} /> Visible in Campus Talent Directory</label></div>
          <div class="form-group"><label><input type="checkbox" id="p-email" ${priv.show_email ? "checked" : ""} /> Display Institutional Email on Profile (hidden by default)</label></div>
          <div class="form-group"><label><input type="checkbox" id="p-reg" ${priv.show_reg_no ? "checked" : ""} /> Display Registration Number on Profile (hidden by default)</label></div>
          <div class="form-group"><label><input type="checkbox" id="p-show" ${priv.show_showcase_credits ? "checked" : ""} /> Display My Name in Completed Project Showcases</label></div>
          <button type="submit" class="btn btn-primary">Save Privacy Settings</button>
        </form>
      </section>

      <section class="card">
        <h2>DPDP Data Principal Rights</h2>
        <p class="small muted">Under the Indian DPDP Act 2023 &amp; DPDP Rules 2025, you can export your personal data summary or request erasure. Anonymized security audit logs are retained for 1 year per Rule 6(1)(e).</p>
        <div class="flex-row" style="margin-top:14px;">
          <button id="btn-dpdp-export" class="btn btn-secondary">Download My Data (JSON)</button>
          <button id="btn-dpdp-erase" class="btn btn-danger">Request Account Erasure</button>
        </div>
        <pre id="dpdp-out" class="small hidden" style="background:#f3f4f6;padding:10px;overflow:auto;max-height:220px;margin-top:12px;"></pre>
      </section>
    </div>
  `;
  document.getElementById("priv-form").onsubmit = async (e) => {
    e.preventDefault();
    await api("/api/v1/profiles/me", {
      method: "PUT",
      body: JSON.stringify({
        open_to_collaboration: document.getElementById("p-open").checked,
        show_in_directory: document.getElementById("p-dir").checked,
        show_email: document.getElementById("p-email").checked,
        show_reg_no: document.getElementById("p-reg").checked,
        show_showcase_credits: document.getElementById("p-show").checked,
      }),
    });
    toast("Privacy preferences saved.");
  };
  document.getElementById("btn-dpdp-export").onclick = async () => {
    const data = await api("/api/v1/admin/dpdp/my-data-export");
    const pre = document.getElementById("dpdp-out");
    pre.classList.remove("hidden");
    pre.textContent = JSON.stringify(data, null, 2);
    toast("DPDP data export generated.");
  };
  document.getElementById("btn-dpdp-erase").onclick = async () => {
    if (!confirm("Permanently erase your personal profile identifiers and deactivate this account?")) return;
    await api("/api/v1/admin/dpdp/request-erasure", { method: "POST" });
    state.user = null;
    renderHeader();
    toast("Personal data erased per DPDP Section 12.");
    location.hash = "#/";
  };
}

async function viewAdmin() {
  if (!state.user || !["DEPT_ADMIN", "UNIV_ADMIN", "MODERATOR"].includes(state.user.role)) {
    appEl.innerHTML = `<div class="error-state"><strong>403 Forbidden:</strong> Administrative or Moderator privileges are required to view this dashboard.</div>`;
    return;
  }
  const [analytics, queue, logs] = await Promise.all([
    api("/api/v1/admin/analytics"),
    api("/api/v1/moderation/queue"),
    api("/api/v1/admin/audit-logs?limit=15"),
  ]);
  let verifs = { items: [] };
  if (["DEPT_ADMIN", "UNIV_ADMIN"].includes(state.user.role)) {
    verifs = await api("/api/v1/admin/verifications");
  }
  const k = analytics.kpis;
  const maxSchool = Math.max(1, ...analytics.school_participation.map((s) => s.member_count));

  appEl.innerHTML = `
    <h1>University &amp; Department Administration Dashboard</h1>
    <p class="small muted">Role: <strong>${esc(state.user.role)}</strong> · All administrative actions are strictly enforced on the server and recorded in immutable audit logs.</p>

    <section class="grid-4" style="margin-bottom:18px;">
      <div class="kpi-box"><div class="kpi-val">${k.total_verified_users}</div><div class="kpi-lbl">Verified Active Users</div></div>
      <div class="kpi-box"><div class="kpi-val">${k.interdisciplinary_teams}</div><div class="kpi-lbl">Interdisciplinary Teams (2+ Schools)</div></div>
      <div class="kpi-box"><div class="kpi-val">${k.active_projects}</div><div class="kpi-lbl">Active Open Projects</div></div>
      <div class="kpi-box"><div class="kpi-val">${k.open_moderation_reports}</div><div class="kpi-lbl">Open Safety Reports</div></div>
    </section>

    <div class="grid-2">
      <section class="card">
        <h2>School-Wise Participation (Privacy-Preserving)</h2>
        ${analytics.school_participation.map((s) => `
          <div class="bar-row">
            <div class="flex-between small"><strong>${esc(s.code)}</strong><span>${s.member_count} member(s)</span></div>
            <div class="bar-track"><div class="bar-fill" style="width:${Math.round((s.member_count / maxSchool) * 100)}%;"></div></div>
          </div>
        `).join("")}
      </section>

      <section class="card">
        <h2>Identified Campus Skill Shortages</h2>
        <table>
          <thead><tr><th>Skill</th><th>Open Role Demand</th><th>Known Supply</th></tr></thead>
          <tbody>
            ${analytics.skill_shortages.map((sk) => `<tr><td>${esc(sk.skill)}</td><td>${sk.open_role_demand}</td><td>${sk.known_supply}</td></tr>`).join("")}
          </tbody>
        </table>
      </section>
    </div>

    ${verifs.items.length ? `
      <section class="card table-wrap">
        <h2>Pending Institutional Identity Verifications</h2>
        <table>
          <thead><tr><th>User</th><th>School &amp; Reg No</th><th>Status</th><th>Action</th></tr></thead>
          <tbody>
            ${verifs.items.map((v) => `
              <tr>
                <td>${esc(v.full_name)}<br/><span class="small muted">${esc(v.email)}</span></td>
                <td>${esc(v.school_code || "")} · ${esc(v.registration_number || "N/A")}</td>
                <td><span class="badge badge-accent">${esc(v.verification_level)}</span></td>
                <td>
                  <button class="btn btn-primary btn-sm verif-btn" data-uid="${v.user_id}" data-ok="true">Approve</button>
                  <button class="btn btn-danger btn-sm verif-btn" data-uid="${v.user_id}" data-ok="false">Reject</button>
                </td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </section>` : ""}

    <section class="card table-wrap">
      <h2>Community Moderation Queue (${queue.items.length})</h2>
      <table>
        <thead><tr><th>Target</th><th>Reason</th><th>Details</th><th>Status</th><th>Action</th></tr></thead>
        <tbody>
          ${queue.items.map((r) => `
            <tr>
              <td>${esc(r.target_type)} #${r.target_id}</td>
              <td>${esc(r.reason)}</td>
              <td>${esc(r.details)}</td>
              <td><span class="badge">${esc(r.status)}</span></td>
              <td>${r.status === "OPEN" ? `<button class="btn btn-secondary btn-sm mod-dismiss" data-id="${r.id}">Dismiss</button>` : "—"}</td>
            </tr>
          `).join("") || '<tr><td colspan="5">No reports in queue.</td></tr>'}
        </tbody>
      </table>
    </section>

    <section class="card table-wrap">
      <h2>Recent Security &amp; Governance Audit Logs (1-Year DPDP Retention)</h2>
      <table>
        <thead><tr><th>Timestamp</th><th>Actor</th><th>Action</th><th>Entity</th></tr></thead>
        <tbody>
          ${logs.items.map((l) => `<tr><td class="small">${esc(l.created_at)}</td><td>${esc(l.actor_name || "System")}</td><td><code>${esc(l.action)}</code></td><td>${esc(l.entity_type)} #${esc(l.entity_id)}</td></tr>`).join("")}
        </tbody>
      </table>
    </section>
  `;

  document.querySelectorAll(".verif-btn").forEach((b) => {
    b.onclick = async () => {
      await api(`/api/v1/admin/verifications/${b.dataset.uid}?approve=${b.dataset.ok}`, { method: "POST" });
      toast("Identity verification updated.");
      viewAdmin();
    };
  });
  document.querySelectorAll(".mod-dismiss").forEach((b) => {
    b.onclick = async () => {
      await api(`/api/v1/moderation/reports/${b.dataset.id}/resolve`, {
        method: "POST",
        body: JSON.stringify({ status: "DISMISSED", action_type: "NO_ACTION", rationale: "Reviewed and verified compliant." }),
      });
      toast("Report resolved.");
      viewAdmin();
    };
  });
}

function viewHelp() {
  appEl.innerHTML = `
    <section class="card">
      <h1>Help, Community Guidelines &amp; Institutional Governance</h1>
      <h3>1. Provisional Institutional Notice</h3>
      <p>Vellore Nexus is a provisional university-wide collaboration platform designed for VIT Vellore. It does <strong>not</strong> access VTOP credentials or private university APIs, and does not claim official university endorsement until approved by HOD and VIT administration.</p>
      <h3>2. Intellectual Property &amp; Idea Confidentiality</h3>
      <p>Platform timestamps and visibility tiers (<em>Application-Only</em>, <em>Accepted-Team-Only</em>) help teams control early disclosure, but do <strong>not</strong> independently establish legal intellectual property ownership or replace formal institutional IP agreements (e.g., VIT-TBI incubation terms).</p>
      <h3>3. DPDP Act 2023 &amp; Under-18 Compliance</h3>
      <p>Students under 18 require verifiable parental consent under DPDP Act Section 9 unless operating under an approved educational institution exemption (Fourth Schedule). Behavioural ad tracking is strictly prohibited platform-wide.</p>
      <h3>4. Community Standards</h3>
      <p>Harassment, spam, impersonation, plagiarism, fraudulent recruitment, and unauthorized commercial solicitation are prohibited and subject to auditable moderation review and appeal.</p>
    </section>
  `;
}

// ============================================================================
// ROUTER & BOOTSTRAP
// ============================================================================
async function loadSession() {
  try {
    state.user = await api("/api/v1/auth/me");
    setCsrfToken(state.user.csrf_token);
    const n = await api("/api/v1/notifications");
    state.unreadNotifications = n.unread_count || 0;
  } catch {
    state.user = null;
    state.unreadNotifications = 0;
  }
  renderHeader();
}

async function route() {
  const hash = location.hash || "#/";
  appEl.innerHTML = `<div class="loading-state">Loading view...</div>`;
  try {
    if (hash === "#/" || hash === "") return await viewLanding();
    if (hash === "#/login") return await viewLogin();
    if (hash === "#/register") return await viewRegister();
    if (hash === "#/dashboard") return await viewDashboard();
    if (hash === "#/discover") return await viewDiscover();
    if (hash === "#/research") return await viewResearchAndFaculty();
    if (hash === "#/talent") return await viewTalentDirectory();
    if (hash === "#/projects/new") return await viewProjectCreate();
    if (hash === "#/applications") return await viewMyApplications();
    if (hash === "#/messages") return await viewMessages();
    if (hash === "#/notifications") return await viewNotifications();
    if (hash === "#/saved") return await viewSaved();
    if (hash === "#/showcase") return await viewShowcase();
    if (hash === "#/settings") return await viewSettings();
    if (hash === "#/admin") return await viewAdmin();
    if (hash === "#/help") return viewHelp();

    const mApp = hash.match(/^#\/projects\/(\d+)\/applicants$/);
    if (mApp) return await viewProjectApplicants(mApp[1]);
    const mProj = hash.match(/^#\/projects\/(\d+)$/);
    if (mProj) return await viewProjectDetail(mProj[1]);
    const mProf = hash.match(/^#\/profile\/(\d+)$/);
    if (mProf) return await viewProfile(mProf[1]);
    const mWs = hash.match(/^#\/workspace\/(\d+)$/);
    if (mWs) return await viewWorkspace(mWs[1]);

    appEl.innerHTML = `<div class="empty-state"><h2>Page Not Found</h2><p>The requested view does not exist.</p><a href="#/" class="btn btn-primary">Return Home</a></div>`;
  } catch (err) {
    appEl.innerHTML = `<div class="error-state"><h2>Unable to Load View</h2><p>${esc(err.message)}</p><a href="#/" class="btn btn-secondary">Back to Home</a></div>`;
  }
}

async function init() {
  try {
    state.taxonomy = await api("/api/v1/taxonomy");
  } catch {}
  await loadSession();
  window.addEventListener("hashchange", route);
  await route();
}

init();
