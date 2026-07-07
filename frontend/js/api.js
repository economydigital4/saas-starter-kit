/* ==========================================================================
   API client — a thin, promise-based wrapper around the backend REST API.
   The JWT is persisted in localStorage and attached to every request. A 401
   response clears the stored session so the app falls back to the auth screen.
   ========================================================================== */

(function (global) {
  "use strict";

  // The backend base URL. When the SPA is served by the bundled nginx image,
  // requests are same-origin and proxied to the API, so the default is "".
  // Override at runtime with `window.API_BASE_URL` (see index.html/nginx).
  const BASE = (global.API_BASE_URL || "").replace(/\/$/, "");
  const TOKEN_KEY = "ssk.token";

  const Session = {
    get token() {
      return localStorage.getItem(TOKEN_KEY);
    },
    set token(value) {
      if (value) localStorage.setItem(TOKEN_KEY, value);
      else localStorage.removeItem(TOKEN_KEY);
    },
    get isAuthenticated() {
      return Boolean(this.token);
    },
    clear() {
      localStorage.removeItem(TOKEN_KEY);
    },
  };

  /** Raised for any non-2xx response; carries status and parsed detail. */
  class ApiError extends Error {
    constructor(status, detail) {
      super(typeof detail === "string" ? detail : "Request failed");
      this.name = "ApiError";
      this.status = status;
      this.detail = detail;
    }
  }

  async function request(method, path, body) {
    const headers = { "Content-Type": "application/json" };
    if (Session.token) headers["Authorization"] = `Bearer ${Session.token}`;

    let response;
    try {
      response = await fetch(`${BASE}${path}`, {
        method,
        headers,
        body: body === undefined ? undefined : JSON.stringify(body),
      });
    } catch (networkErr) {
      throw new ApiError(0, "Network error — is the backend running?");
    }

    if (response.status === 401) {
      Session.clear();
    }

    let payload = null;
    const text = await response.text();
    if (text) {
      try {
        payload = JSON.parse(text);
      } catch (_) {
        payload = text;
      }
    }

    if (!response.ok) {
      const detail = payload && payload.detail ? payload.detail : response.statusText;
      throw new ApiError(response.status, normalizeDetail(detail));
    }
    return payload;
  }

  // FastAPI validation errors arrive as a list of {msg, loc}; flatten to text.
  function normalizeDetail(detail) {
    if (Array.isArray(detail)) {
      return detail.map((d) => d.msg || JSON.stringify(d)).join("; ");
    }
    return detail;
  }

  const Api = {
    Session,
    ApiError,

    // --- auth ---
    register: (data) => request("POST", "/api/auth/register", data),
    login: (data) => request("POST", "/api/auth/login", data),
    me: () => request("GET", "/api/auth/me"),

    // --- organizations ---
    listOrgs: () => request("GET", "/api/orgs"),
    createOrg: (data) => request("POST", "/api/orgs", data),
    listMembers: (slug) => request("GET", `/api/orgs/${slug}/members`),
    updateMemberRole: (slug, memberId, role) =>
      request("PATCH", `/api/orgs/${slug}/members/${memberId}`, { role }),
    removeMember: (slug, memberId) =>
      request("DELETE", `/api/orgs/${slug}/members/${memberId}`),

    // --- invitations ---
    listInvitations: (slug) => request("GET", `/api/orgs/${slug}/invitations`),
    createInvitation: (slug, data) =>
      request("POST", `/api/orgs/${slug}/invitations`, data),
    revokeInvitation: (slug, id) =>
      request("DELETE", `/api/orgs/${slug}/invitations/${id}`),
    acceptInvitation: (token) =>
      request("POST", "/api/invitations/accept", { token }),

    // --- projects ---
    listProjects: (slug) => request("GET", `/api/orgs/${slug}/projects`),
    createProject: (slug, data) => request("POST", `/api/orgs/${slug}/projects`, data),
    updateProject: (slug, id, data) =>
      request("PATCH", `/api/orgs/${slug}/projects/${id}`, data),
    deleteProject: (slug, id) => request("DELETE", `/api/orgs/${slug}/projects/${id}`),
  };

  global.Api = Api;
})(window);
