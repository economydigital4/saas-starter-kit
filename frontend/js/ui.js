/* ==========================================================================
   UI helpers — DOM utilities, toast notifications, and a reusable modal.
   Kept separate from application logic so app.js reads as pure orchestration.
   ========================================================================== */

(function (global) {
  "use strict";

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  /** Escape text before inserting into innerHTML to prevent XSS. */
  function esc(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function initials(name) {
    const parts = String(name || "").trim().split(/\s+/).slice(0, 2);
    return parts.map((p) => p[0] || "").join("").toUpperCase() || "?";
  }

  let toastTimer = null;
  function toast(message, kind = "success") {
    const el = $("#toast");
    el.textContent = message;
    el.className = `toast ${kind}`;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.add("hidden"), 3200);
  }

  const Modal = {
    open({ title, bodyHTML, onMount }) {
      $("#modal-title").textContent = title;
      const body = $("#modal-body");
      body.innerHTML = bodyHTML;
      $("#modal-backdrop").classList.remove("hidden");
      if (onMount) onMount(body);
      const firstInput = body.querySelector("input, textarea, select");
      if (firstInput) firstInput.focus();
    },
    close() {
      $("#modal-backdrop").classList.add("hidden");
      $("#modal-body").innerHTML = "";
    },
  };

  // Wire up modal close affordances once.
  document.addEventListener("DOMContentLoaded", () => {
    $("#modal-close").addEventListener("click", () => Modal.close());
    $("#modal-backdrop").addEventListener("click", (e) => {
      if (e.target.id === "modal-backdrop") Modal.close();
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") Modal.close();
    });
  });

  global.UI = { $, $$, esc, initials, toast, Modal };
})(window);
