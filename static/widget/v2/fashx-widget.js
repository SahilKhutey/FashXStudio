(function () {
  "use strict";

  const SCRIPT = document.currentScript;
  const RAW_API_BASE = (SCRIPT?.dataset.fashxApi || "https://api.fashxstudio.com").replace(/\/+$/, "");
  const ROOT_SELECTOR = "[data-fashx-widget]";
  const MAX_BYTES = 10 * 1024 * 1024;
  const ALLOWED_TYPES = ["image/jpeg", "image/png", "image/webp"];

  function isSafeUrl(raw, allowLocalHttp = true) {
    if (typeof raw !== "string" || !raw.trim()) return false;
    try {
      const u = new URL(raw, window.location?.origin || "https://api.fashxstudio.com");
      if (u.protocol === "https:") return !u.username && !u.password;
      if (allowLocalHttp && u.protocol === "http:") {
        return (u.hostname === "localhost" || u.hostname === "127.0.0.1") && !u.username && !u.password;
      }
      return false;
    } catch {
      return false;
    }
  }

  const API_BASE = isSafeUrl(RAW_API_BASE, true) ? RAW_API_BASE : "https://api.fashxstudio.com";

  function createIdempotencyKey() {
    if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
      return crypto.randomUUID();
    }
    const bytes = new Uint8Array(16);
    crypto.getRandomValues(bytes);
    bytes[6] = (bytes[6] & 0x0f) | 0x40;
    bytes[8] = (bytes[8] & 0x3f) | 0x80;
    const hex = Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
    return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
  }

  const STATES = {
    INITIALIZING: "INITIALIZING",
    READY: "READY",
    CONSENT_REQUIRED: "CONSENT_REQUIRED",
    PHOTO_SELECTION: "PHOTO_SELECTION",
    PHOTO_PREVIEW: "PHOTO_PREVIEW",
    UPLOADING: "UPLOADING",
    VALIDATING: "VALIDATING",
    QUEUED: "QUEUED",
    PROCESSING: "PROCESSING",
    RESULT: "RESULT",
    SESSION_EXPIRED: "SESSION_EXPIRED",
    ERROR: "ERROR",
  };

  const BUSY_STATES = new Set([
    STATES.INITIALIZING,
    STATES.UPLOADING,
    STATES.VALIDATING,
    STATES.QUEUED,
    STATES.PROCESSING,
  ]);

  class FashXWidget {
    constructor(root) {
      this.root = root;
      this.shadow = root.attachShadow({ mode: "open" });
      this.widgetId = root.dataset.fashxWidget || "";
      this.productId = root.dataset.productId || "";
      this.offerId = root.dataset.offerId || "";
      this.sessionToken = null;
      this.sessionId = null;
      this.uploadId = null;
      this.jobId = null;
      this.idempotencyKey = null;
      this.inFlight = false;
      this.photo = null;
      this.previewObjectUrl = null;
      this.config = null;
      this.product = null;
      this.state = STATES.INITIALIZING;
      this.abortController = new AbortController();
      this.destroyed = false;
    }

    async request(path, options = {}) {
      if (this.destroyed) {
        throw new Error("Widget has been closed");
      }
      const headers = new Headers(options.headers || {});
      if (!headers.has("Content-Type") && options.body) {
        headers.set("Content-Type", "application/json");
      }
      if (this.sessionToken) {
        headers.set("Authorization", `Bearer ${this.sessionToken}`);
      }

      const response = await fetch(`${API_BASE}${path}`, {
        ...options,
        headers,
        credentials: "omit",
        signal: options.signal || this.abortController.signal,
      });

      if (response.status === 204) {
        return null;
      }

      let body = null;
      try {
        body = await response.json();
      } catch {
        throw new Error("The service returned an invalid response");
      }

      if (!response.ok) {
        const message =
          body?.error?.message ||
          body?.detail ||
          "The request could not be completed";
        const err = new Error(message);
        err.status = response.status;
        err.code = body?.error?.code || body?.detail || "UNKNOWN_ERROR";
        throw err;
      }
      return body;
    }

    setState(state) {
      this.state = state;
      const panel = this.shadow.querySelector("[data-panel]");
      if (panel) {
        panel.setAttribute("aria-busy", BUSY_STATES.has(state) ? "true" : "false");
      }
      const statusEl = this.shadow.querySelector("[data-status]");
      if (statusEl) {
        statusEl.textContent = this.messageForState(state);
      }
      this.root.dispatchEvent(
        new CustomEvent("fashx:state-change", {
          bubbles: true,
          composed: true,
          detail: { state, widgetId: this.widgetId },
        })
      );
    }

    messageForState(state) {
      const messages = {
        INITIALIZING: "Preparing your try-on experience...",
        READY: "Ready to begin",
        CONSENT_REQUIRED: "Review privacy information to continue",
        PHOTO_SELECTION: "Select a JPEG, PNG, or WebP photo",
        PHOTO_PREVIEW: "Review your photo before submitting",
        UPLOADING: "Uploading securely...",
        VALIDATING: "Checking your image...",
        QUEUED: "Your try-on is queued",
        PROCESSING: "Generating your visual simulation...",
        RESULT: "Your visual simulation is ready",
        SESSION_EXPIRED: "Your session expired. Start a new session to try again.",
        ERROR: "Something went wrong",
      };
      return messages[state] || "Please wait";
    }

    clearError() {
      const errEl = this.shadow.querySelector("[data-error]");
      if (errEl) {
        errEl.textContent = "";
      }
      const restartBtn = this.shadow.querySelector("[data-restart]");
      if (restartBtn) {
        restartBtn.hidden = true;
      }
    }

    async initialize() {
      this.destroyed = false;
      this.abortController = new AbortController();
      this.render();
      try {
        if (!this.widgetId || !this.productId) {
          throw new Error("Widget configuration and product ID are required");
        }
        const cfg = await this.request(
          `/widget/v1/config/${encodeURIComponent(this.widgetId)}`
        );
        this.config = cfg;

        const session = await this.request("/widget/v1/session", {
          method: "POST",
          body: JSON.stringify({
            widget_id: this.widgetId,
            product_id: this.productId,
            offer_id: this.offerId || null,
            widget_version: "2.0.0",
            locale: cfg.locale || "en-IN",
          }),
        });
        this.sessionId = session.session_id;
        this.sessionToken = session.session_token;
        this.product = session.product;
        this.config = { ...cfg, ...session.configuration, ...session.privacy };
        this.clearError();
        this.setState(STATES.READY);
        this.renderProduct();
        this.recordBrowserEvent("WIDGET_LOADED");
      } catch (error) {
        this.showError(error);
      }
    }

    render() {
      this.shadow.innerHTML = `
        <style>
          :host { display: block; font-family: system-ui, -apple-system, sans-serif; }
          button { cursor: pointer; min-height: 44px; font: inherit; }
          .panel { border: 1px solid #d1d5db; border-radius: 12px; padding: 16px; color: #111827; background: #ffffff; }
          .primary { background: #111827; color: #ffffff; border: 0; border-radius: 8px; padding: 10px 16px; }
          .primary:disabled { opacity: 0.5; cursor: not-allowed; }
          .error { color: #b91c1c; font-size: 14px; }
          .disclosure { font-size: 12px; color: #4b5563; margin-top: 8px; }
          [hidden] { display: none !important; }
        </style>
        <section class="panel" data-panel aria-live="polite">
          <button type="button" class="primary" data-open>Try it on</button>
          <div data-body hidden>
            <h3>Virtual Try-On</h3>
            <p data-status role="status"></p>
            <p data-error class="error" role="alert"></p>
            <button type="button" data-restart class="primary" hidden>Start new session</button>
            <div data-product></div>
            <div data-consent hidden>
              <p>Your photo will be processed to create an AI-generated visual simulation.</p>
              <label>
                <input type="checkbox" data-consent-check>
                I agree to third-party virtual try-on processing.
              </label>
              <button type="button" data-consent-continue class="primary" disabled>Continue</button>
            </div>
            <div data-photo hidden>
              <input type="file" data-file accept="image/jpeg,image/png,image/webp">
              <img data-preview alt="Selected photo preview" hidden style="max-width:100%;max-height:240px">
              <button type="button" data-submit class="primary" disabled>Generate virtual try-on</button>
            </div>
            <div data-result hidden>
              <img data-result-image alt="AI-generated virtual try-on result" style="max-width:100%">
              <p class="disclosure" data-disclosure></p>
              <p class="disclosure" data-fit-guidance></p>
            </div>
          </div>
        </section>
      `;
      this.bindEvents();
    }

    bindEvents() {
      const $ = (sel) => this.shadow.querySelector(sel);

      $("[data-open]").addEventListener("click", () => {
        $("[data-body]").hidden = false;
        if (!this.sessionToken) {
          this.initialize();
          $("[data-body]").hidden = false;
          return;
        }
        this.clearError();
        $("[data-consent]").hidden = false;
        this.setState(STATES.CONSENT_REQUIRED);
        this.recordBrowserEvent("WIDGET_OPENED");
      });

      $("[data-restart]").addEventListener("click", () => {
        this.sessionToken = null;
        this.uploadId = null;
        this.jobId = null;
        this.idempotencyKey = null;
        this.initialize();
        const bodyEl = $("[data-body]");
        if (bodyEl) bodyEl.hidden = false;
      });

      $("[data-consent-check]").addEventListener("change", (ev) => {
        this.clearError();
        $("[data-consent-continue]").disabled = !ev.target.checked;
      });

      $("[data-consent-continue]").addEventListener("click", async () => {
        const btn = $("[data-consent-continue]");
        if (btn.disabled) return;
        btn.disabled = true;
        this.clearError();
        try {
          await this.request("/widget/v1/consents", {
            method: "POST",
            body: JSON.stringify({
              purpose: "THIRD_PARTY_VTO_PROCESSING",
              policy_version: this.config?.consent_policy_version || "2026.1",
              granted: true,
            }),
          });
          $("[data-consent]").hidden = true;
          $("[data-photo]").hidden = false;
          this.setState(STATES.PHOTO_SELECTION);
        } catch (error) {
          this.showError(error);
          btn.disabled = !$("[data-consent-check]").checked;
        }
      });

      $("[data-file]").addEventListener("change", (ev) => {
        const file = ev.target.files?.[0];
        const preview = $("[data-preview]");
        const submitBtn = $("[data-submit]");
        if (!file) return;
        if (!ALLOWED_TYPES.includes(file.type) || file.size > MAX_BYTES) {
          if (this.previewObjectUrl) {
            URL.revokeObjectURL(this.previewObjectUrl);
            this.previewObjectUrl = null;
          }
          this.photo = null;
          this.uploadId = null;
          this.idempotencyKey = null;
          preview.hidden = true;
          preview.removeAttribute("src");
          submitBtn.disabled = true;
          this.showError(
            new Error(
              !ALLOWED_TYPES.includes(file.type)
                ? "Please choose a JPEG, PNG, or WebP image"
                : "Your image exceeds the 10 MB upload limit"
            )
          );
          return;
        }
        if (this.previewObjectUrl) {
          URL.revokeObjectURL(this.previewObjectUrl);
        }
        this.clearError();
        this.photo = file;
        this.uploadId = null;
        this.idempotencyKey = null;
        this.previewObjectUrl = URL.createObjectURL(file);
        preview.src = this.previewObjectUrl;
        preview.hidden = false;
        submitBtn.disabled = false;
        this.setState(STATES.PHOTO_PREVIEW);
        this.recordBrowserEvent("WIDGET_PHOTO_SELECTED");
      });

      $("[data-submit]").addEventListener("click", () => {
        if (this.inFlight || !this.photo) return;
        this.startTryOn().catch((error) => this.showError(error));
      });
    }

    async uploadPhoto() {
      this.setState(STATES.UPLOADING);
      const reservation = await this.request("/widget/v1/uploads", {
        method: "POST",
        body: JSON.stringify({
          content_type: this.photo.type,
          size_bytes: this.photo.size,
        }),
      });

      if (!isSafeUrl(reservation?.upload_url, true)) {
        throw new Error("Upload URL is invalid or insecure");
      }

      // Never attach FashX Authorization token to the signed storage request.
      const putRes = await fetch(reservation.upload_url, {
        method: reservation.upload_method || "PUT",
        headers: reservation.required_headers || {},
        body: this.photo,
        credentials: "omit",
        signal: this.abortController.signal,
      });
      if (!putRes.ok) {
        throw new Error("Photo upload failed");
      }

      this.setState(STATES.VALIDATING);
      const completed = await this.request(
        `/widget/v1/uploads/${encodeURIComponent(reservation.upload_id)}/complete`,
        { method: "POST", body: "{}" }
      );
      this.uploadId = completed.upload_id;
    }

    async startTryOn() {
      this.inFlight = true;
      this.clearError();
      const submitBtn = this.shadow.querySelector("[data-submit]");
      if (submitBtn) submitBtn.disabled = true;
      try {
        if (!this.uploadId) {
          await this.uploadPhoto();
        }
        if (!this.idempotencyKey) {
          this.idempotencyKey = createIdempotencyKey();
        }
        const job = await this.request("/widget/v1/tryon", {
          method: "POST",
          headers: { "Idempotency-Key": this.idempotencyKey },
          body: JSON.stringify({
            upload_id: this.uploadId,
            idempotency_key: this.idempotencyKey,
          }),
        });
        this.jobId = job.job_id;
        this.setState(STATES.QUEUED);
        await this.pollJob();
      } finally {
        this.inFlight = false;
        if (submitBtn) submitBtn.disabled = !this.photo;
      }
    }

    async pollJob() {
      const deadline = Date.now() + 4 * 60 * 1000;
      while (!this.destroyed && Date.now() < deadline) {
        const job = await this.request(`/widget/v1/tryon/${encodeURIComponent(this.jobId)}`);
        const status = (job.status || "").toUpperCase();
        if (status === "COMPLETED" || status === "SUCCEEDED") {
          await this.loadResult();
          return;
        }
        if (["FAILED", "CANCELLED", "EXPIRED"].includes(status)) {
          throw new Error("Try-on could not be completed");
        }
        this.setState(status === "QUEUED" ? STATES.QUEUED : STATES.PROCESSING);
        await new Promise((resolve) => setTimeout(resolve, 3000));
      }
      if (this.destroyed) return;
      throw new Error("The try-on is taking longer than expected. Please check again.");
    }

    async loadResult() {
      const data = await this.request(
        `/widget/v1/tryon/${encodeURIComponent(this.jobId)}/result`
      );
      if (!isSafeUrl(data?.result?.image_url, true)) {
        throw new Error("Result image URL is invalid or unavailable");
      }
      const imageEl = this.shadow.querySelector("[data-result-image]");
      imageEl.src = data.result.image_url;
      this.shadow.querySelector("[data-disclosure]").textContent =
        data.disclosure?.message ||
        "This AI-generated image is a visual simulation. It does not verify garment measurements or physical fit.";
      this.shadow.querySelector("[data-fit-guidance]").textContent =
        data.fit_guidance?.explanation || "";
      this.shadow.querySelector("[data-result]").hidden = false;
      this.shadow.querySelector("[data-photo]").hidden = true;
      this.setState(STATES.RESULT);
      this.recordBrowserEvent("WIDGET_RESULT_VIEWED", this.jobId);
    }

    renderProduct() {
      const container = this.shadow.querySelector("[data-product]");
      if (container && this.product) {
        const title = document.createElement("p");
        title.textContent = this.product.title || "";
        container.replaceChildren(title);
      }
    }

    recordBrowserEvent(eventType, jobId = null) {
      if (!this.sessionToken || this.destroyed) return;
      this.request("/widget/v1/events", {
        method: "POST",
        body: JSON.stringify({
          event_type: eventType,
          job_id: jobId,
          context: { widget_version: "2.0.0" },
        }),
      }).catch(() => {});
    }

    showError(error) {
      const errEl = this.shadow.querySelector("[data-error]");
      if (errEl) {
        errEl.textContent = error?.message || "Please try again later";
      }
      const restartBtn = this.shadow.querySelector("[data-restart]");
      if (error?.status === 401) {
        this.sessionToken = null;
        this.uploadId = null;
        this.idempotencyKey = null;
        if (restartBtn) restartBtn.hidden = false;
        this.setState(STATES.SESSION_EXPIRED);
      } else {
        if (restartBtn && !this.sessionToken) restartBtn.hidden = false;
        this.setState(STATES.ERROR);
      }
    }

    destroy() {
      this.destroyed = true;
      this.abortController.abort();
      if (this.previewObjectUrl) {
        URL.revokeObjectURL(this.previewObjectUrl);
        this.previewObjectUrl = null;
      }
      this.photo = null;
      this.sessionToken = null;
    }
  }

  function mountAll() {
    document.querySelectorAll(ROOT_SELECTOR).forEach((root) => {
      if (root.dataset.fashxMounted === "true") return;
      root.dataset.fashxMounted = "true";
      const instance = new FashXWidget(root);
      root.fashxWidgetInstance = instance;
      instance.initialize();
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", mountAll, { once: true });
  } else {
    mountAll();
  }
})();
