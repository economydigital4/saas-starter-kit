/* ==========================================================================
   Application controller — wires the API client and UI helpers into a small
   single-page app: authentication, an organization switcher, member
   management, invitations, and project CRUD. No framework, no build step.
   ========================================================================== */

(function () {
  "use strict";

  const { $, $$, esc, initials, toast, Modal } = window.UI;
  const Api = window.Api;

  // In-memory view state. `orgs` is the switcher list; `current` is the active
  // organization (with the caller's role) driving every scoped request.
  const state = {
    user: null,
    orgs: [],
    current: null,
    page: "projects",
  };

  const canWrite = () =>
    state.current && (state.current.role === "owner" || state.current.role === "admin");

  // ----------------------------------------------------------------------- //
  // Boot
  // ----------------------------------------------------------------------- //

  async function boot() {
    bindAuthUI();
    bindAppUI();
    if (Api.Session.isAuthenticated) {
      try {
        await loadSession();
        return;
      } catch (_) {
        Api.Session.clear();
      }
    }
    showAuth();
  }

  async function loadSession() {
    state.user = await Api.me();
    await loadOrgs();
    renderUser();
    showApp();
    await renderPage();
  }

  async function loadOrgs() {
    state.orgs = await Api.listOrgs();
    if (state.orgs.length === 0) {
      state.current = null;
      return;
    }
    // Preserve the current selection across reloads when possible.
    const keep = state.current && state.orgs.find((o) => o.slug === state.current.slug);
    state.current = keep || state.orgs[0];
    renderOrgSwitcher();
  }

  // ----------------------------------------------------------------------- //
  // Auth screen
  // ----------------------------------------------------------------------- //

  function bindAuthUI() {
    $$(".tab").forEach((tab) =>
      tab.addEventListener("click", () => {
        $$(".tab").forEach((t) => t.classList.toggle("active", t === tab));
        const isLogin = tab.dataset.tab === "login";
        $("#login-form").classList.toggle("hidden", !isLogin);
        $("#register-form").classList.toggle("hidden", isLogin);
        $("#auth-sub").textContent = isLogin
          ? "Sign in to your workspace"
          : "Start a new workspace in seconds";
      })
    );

    $("#login-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const data = formData(e.target);
      await withButton(e.target, async () => {
        const { access_token } = await Api.login(data);
        Api.Session.token = access_token;
        await loadSession();
      });
    });

    $("#register-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const data = formData(e.target);
      if (!data.organization_name) delete data.organization_name;
      await withButton(e.target, async () => {
        const { access_token } = await Api.register(data);
        Api.Session.token = access_token;
        await loadSession();
        toast("Welcome! Your workspace is ready.", "success");
      });
    });
  }

  // ----------------------------------------------------------------------- //
  // App shell
  // ----------------------------------------------------------------------- //

  function bindAppUI() {
    $("#logout-btn").addEventListener("click", () => {
      Api.Session.clear();
      state.user = null;
      state.orgs = [];
      state.current = null;
      showAuth();
    });

    $("#org-select").addEventListener("change", async (e) => {
      state.current = state.orgs.find((o) => o.slug === e.target.value);
      renderRoleBadge();
      await renderPage();
    });

    $$(".nav-item").forEach((item) =>
      item.addEventListener("click", async () => {
        state.page = item.dataset.page;
        $$(".nav-item").forEach((n) => n.classList.toggle("active", n === item));
        await renderPage();
      })
    );

    $("#new-project-btn").addEventListener("click", openProjectModal);
    $("#new-invite-btn").addEventListener("click", openInviteModal);
  }

  function renderUser() {
    $("#user-name").textContent = state.user.full_name;
    $("#user-email").textContent = state.user.email;
    $("#user-avatar").textContent = initials(state.user.full_name);
  }

  function renderOrgSwitcher() {
    const select = $("#org-select");
    select.innerHTML = state.orgs
      .map((o) => `<option value="${esc(o.slug)}">${esc(o.name)}</option>`)
      .join("");
    if (state.current) select.value = state.current.slug;
    renderRoleBadge();
  }

  function renderRoleBadge() {
    const badge = $("#role-badge");
    if (!state.current) {
      badge.textContent = "";
      return;
    }
    badge.textContent = state.current.role;
    badge.className = `badge role-${state.current.role}`;
  }

  // ----------------------------------------------------------------------- //
  // Page routing
  // ----------------------------------------------------------------------- //

  async function renderPage() {
    ["projects", "members", "invitations"].forEach((p) =>
      $(`#page-${p}`).classList.toggle("hidden", p !== state.page)
    );
    if (!state.current) return;
    try {
      if (state.page === "projects") await renderProjects();
      else if (state.page === "members") await renderMembers();
      else if (state.page === "invitations") await renderInvitations();
    } catch (err) {
      handleError(err);
    }
  }

  // ---------- Projects ----------

  async function renderProjects() {
    const list = $("#projects-list");
    $("#new-project-btn").classList.toggle("hidden", !canWrite());
    const projects = await Api.listProjects(state.current.slug);
    if (projects.length === 0) {
      list.innerHTML = emptyState(
        "No projects yet",
        canWrite()
          ? "Create your first project to get started."
          : "An admin or owner can create projects here."
      );
      return;
    }
    list.innerHTML = projects
      .map(
        (p) => `
        <article class="card">
          <h3>${esc(p.name)}</h3>
          <p>${esc(p.description) || "<span class='muted'>No description</span>"}</p>
          <div class="card-meta">Created ${formatDate(p.created_at)}</div>
          ${
            canWrite()
              ? `<div class="card-actions">
                   <button class="btn btn-ghost btn-sm" data-edit="${p.id}">Edit</button>
                   <button class="btn btn-danger btn-sm" data-del="${p.id}">Delete</button>
                 </div>`
              : ""
          }
        </article>`
      )
      .join("");

    $$("[data-edit]", list).forEach((b) =>
      b.addEventListener("click", () => {
        const p = projects.find((x) => String(x.id) === b.dataset.edit);
        openProjectModal(p);
      })
    );
    $$("[data-del]", list).forEach((b) =>
      b.addEventListener("click", () => confirmDeleteProject(b.dataset.del))
    );
  }

  function openProjectModal(project) {
    const editing = project && project.id;
    Modal.open({
      title: editing ? "Edit project" : "New project",
      bodyHTML: `
        <form id="project-form" class="auth-form">
          <label>Name
            <input name="name" required maxlength="200" value="${esc(editing ? project.name : "")}" />
          </label>
          <label>Description
            <textarea name="description" maxlength="5000">${esc(editing ? project.description : "")}</textarea>
          </label>
          <div class="modal-actions">
            <button type="button" class="btn btn-ghost" data-cancel>Cancel</button>
            <button type="submit" class="btn btn-primary">${editing ? "Save changes" : "Create project"}</button>
          </div>
        </form>`,
      onMount: (body) => {
        body.querySelector("[data-cancel]").addEventListener("click", () => Modal.close());
        body.querySelector("#project-form").addEventListener("submit", async (e) => {
          e.preventDefault();
          const data = formData(e.target);
          await withButton(e.target, async () => {
            if (editing) await Api.updateProject(state.current.slug, project.id, data);
            else await Api.createProject(state.current.slug, data);
            Modal.close();
            toast(editing ? "Project updated." : "Project created.", "success");
            await renderProjects();
          });
        });
      },
    });
  }

  function confirmDeleteProject(id) {
    Modal.open({
      title: "Delete project",
      bodyHTML: `
        <p>This action cannot be undone. The project and its data will be permanently removed.</p>
        <div class="modal-actions">
          <button type="button" class="btn btn-ghost" data-cancel>Cancel</button>
          <button type="button" class="btn btn-danger" data-confirm>Delete</button>
        </div>`,
      onMount: (body) => {
        body.querySelector("[data-cancel]").addEventListener("click", () => Modal.close());
        body.querySelector("[data-confirm]").addEventListener("click", async () => {
          try {
            await Api.deleteProject(state.current.slug, id);
            Modal.close();
            toast("Project deleted.", "success");
            await renderProjects();
          } catch (err) {
            handleError(err);
          }
        });
      },
    });
  }

  // ---------- Members ----------

  async function renderMembers() {
    const body = $("#members-body");
    const members = await Api.listMembers(state.current.slug);
    const manage = canWrite();
    body.innerHTML = members
      .map((m) => {
        const isSelf = m.user.id === state.user.id;
        return `
        <tr>
          <td>${esc(m.user.full_name)}${isSelf ? " <span class='muted'>(you)</span>" : ""}</td>
          <td>${esc(m.user.email)}</td>
          <td>
            ${
              manage && !isSelf
                ? roleSelect(m.id, m.role)
                : `<span class="badge role-${m.role}">${esc(m.role)}</span>`
            }
          </td>
          <td class="right">
            ${
              manage && !isSelf
                ? `<button class="btn btn-danger btn-sm" data-remove="${m.id}">Remove</button>`
                : ""
            }
          </td>
        </tr>`;
      })
      .join("");

    $$("[data-role]", body).forEach((sel) =>
      sel.addEventListener("change", async () => {
        try {
          await Api.updateMemberRole(state.current.slug, sel.dataset.role, sel.value);
          toast("Role updated.", "success");
          await refreshAfterMembershipChange();
        } catch (err) {
          handleError(err);
          await renderMembers();
        }
      })
    );
    $$("[data-remove]", body).forEach((b) =>
      b.addEventListener("click", async () => {
        try {
          await Api.removeMember(state.current.slug, b.dataset.remove);
          toast("Member removed.", "success");
          await renderMembers();
        } catch (err) {
          handleError(err);
        }
      })
    );
  }

  function roleSelect(memberId, role) {
    const opts = ["owner", "admin", "member"]
      .map((r) => `<option value="${r}" ${r === role ? "selected" : ""}>${r}</option>`)
      .join("");
    return `<select class="role-select" data-role="${memberId}" style="width:auto;padding:5px 8px;">${opts}</select>`;
  }

  // Changing your own org's roles could change your access; reload orgs so the
  // switcher badge stays truthful.
  async function refreshAfterMembershipChange() {
    await loadOrgs();
    await renderMembers();
  }

  // ---------- Invitations ----------

  async function renderInvitations() {
    const body = $("#invites-body");
    $("#new-invite-btn").classList.toggle("hidden", !canWrite());
    if (!canWrite()) {
      body.innerHTML = `<tr><td colspan="5" class="muted" style="text-align:center;padding:28px;">Only admins and owners can manage invitations.</td></tr>`;
      return;
    }
    const invites = await Api.listInvitations(state.current.slug);
    if (invites.length === 0) {
      body.innerHTML = `<tr><td colspan="5" class="muted" style="text-align:center;padding:28px;">No invitations yet.</td></tr>`;
      return;
    }
    body.innerHTML = invites
      .map(
        (i) => `
        <tr>
          <td>${esc(i.email)}</td>
          <td><span class="badge role-${i.role}">${esc(i.role)}</span></td>
          <td><span class="status-pill status-${i.status}">${esc(i.status)}</span></td>
          <td class="token-cell">${esc(i.token.slice(0, 12))}…</td>
          <td class="right">
            ${
              i.status === "pending"
                ? `<button class="btn btn-ghost btn-sm" data-copy="${esc(i.token)}">Copy link</button>
                   <button class="btn btn-danger btn-sm" data-revoke="${i.id}">Revoke</button>`
                : ""
            }
          </td>
        </tr>`
      )
      .join("");

    $$("[data-revoke]", body).forEach((b) =>
      b.addEventListener("click", async () => {
        try {
          await Api.revokeInvitation(state.current.slug, b.dataset.revoke);
          toast("Invitation revoked.", "success");
          await renderInvitations();
        } catch (err) {
          handleError(err);
        }
      })
    );
    $$("[data-copy]", body).forEach((b) =>
      b.addEventListener("click", async () => {
        try {
          await navigator.clipboard.writeText(b.dataset.copy);
          toast("Invitation token copied.", "success");
        } catch (_) {
          toast("Token: " + b.dataset.copy);
        }
      })
    );
  }

  function openInviteModal() {
    const canOwner = state.current.role === "owner";
    Modal.open({
      title: "Invite a teammate",
      bodyHTML: `
        <form id="invite-form" class="auth-form">
          <label>Email
            <input name="email" type="email" required placeholder="teammate@company.com" />
          </label>
          <label>Role
            <select name="role">
              <option value="member">Member</option>
              <option value="admin">Admin</option>
              ${canOwner ? `<option value="owner">Owner</option>` : ""}
            </select>
          </label>
          <div class="modal-actions">
            <button type="button" class="btn btn-ghost" data-cancel>Cancel</button>
            <button type="submit" class="btn btn-primary">Send invitation</button>
          </div>
        </form>`,
      onMount: (body) => {
        body.querySelector("[data-cancel]").addEventListener("click", () => Modal.close());
        body.querySelector("#invite-form").addEventListener("submit", async (e) => {
          e.preventDefault();
          const data = formData(e.target);
          await withButton(e.target, async () => {
            await Api.createInvitation(state.current.slug, data);
            Modal.close();
            toast("Invitation created.", "success");
            await renderInvitations();
          });
        });
      },
    });
  }

  // ----------------------------------------------------------------------- //
  // View toggles + helpers
  // ----------------------------------------------------------------------- //

  function showAuth() {
    $("#app-view").classList.add("hidden");
    $("#auth-view").classList.remove("hidden");
  }

  function showApp() {
    $("#auth-view").classList.add("hidden");
    $("#app-view").classList.remove("hidden");
  }

  function emptyState(title, sub) {
    return `<div class="empty"><h3>${esc(title)}</h3><p>${esc(sub)}</p></div>`;
  }

  function formData(form) {
    const out = {};
    new FormData(form).forEach((v, k) => (out[k] = typeof v === "string" ? v.trim() : v));
    return out;
  }

  // Disable a form's submit button while its async handler runs.
  async function withButton(form, fn) {
    const btn = form.querySelector('button[type="submit"]');
    const original = btn ? btn.textContent : null;
    if (btn) {
      btn.disabled = true;
      btn.textContent = "Please wait…";
    }
    try {
      await fn();
    } catch (err) {
      handleError(err);
    } finally {
      if (btn) {
        btn.disabled = false;
        btn.textContent = original;
      }
    }
  }

  function handleError(err) {
    if (err instanceof Api.ApiError) {
      if (err.status === 401) {
        showAuth();
        toast("Session expired. Please sign in again.", "error");
        return;
      }
      toast(err.detail || "Something went wrong.", "error");
    } else {
      toast("Unexpected error.", "error");
      // eslint-disable-next-line no-console
      console.error(err);
    }
  }

  function formatDate(iso) {
    const d = new Date(iso);
    return Number.isNaN(d.getTime())
      ? ""
      : d.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
  }

  document.addEventListener("DOMContentLoaded", boot);
})();
