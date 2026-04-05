/**
 * SkillSwap Platform — Main JavaScript
 * Handles: notification polling, skill tag input, UI helpers
 */

// ── Auto-dismiss flash messages ─────────────────
document.addEventListener("DOMContentLoaded", () => {
  const alerts = document.querySelectorAll(".ss-alert");
  alerts.forEach(alert => {
    setTimeout(() => {
      const bsAlert = bootstrap.Alert.getOrCreateInstance(alert);
      bsAlert.close();
    }, 5000);
  });
});

// ── Notification Polling ─────────────────────────
// Polls every 30 seconds to update navbar badges
let notifInterval = null;

function startNotifPolling() {
  // Only poll if user is logged in
  const notifDropdown = document.getElementById("notificationDropdown");
  if (!notifDropdown) return;

  async function pollNotifs() {
    try {
      const res = await fetch("/api/notifications");
      if (!res.ok) return;
      const data = await res.json();

      // Update notification badge
      const badge = notifDropdown.querySelector(".badge");
      if (data.unread_count > 0) {
        if (!badge) {
          const newBadge = document.createElement("span");
          newBadge.className = "position-absolute top-0 start-100 translate-middle badge rounded-pill bg-danger";
          newBadge.textContent = data.unread_count;
          notifDropdown.appendChild(newBadge);
        } else {
          badge.textContent = data.unread_count;
        }
      } else {
        if (badge) badge.remove();
      }

      // Update dropdown list
      const notifList = document.getElementById("notificationList");
      if (notifList) {
        if (data.notifications.length > 0) {
          let html = "";
          data.notifications.forEach(notif => {
            const icon = getNotificationIcon(notif.type);
            html += `
              <a href="#" class="dropdown-item" style="white-space: normal; font-size: 0.9rem;">
                <i class="${icon}" style="margin-right: 0.5rem;"></i>
                <small>${notif.message}</small>
                <br/>
                <small class="text-muted">${notif.created_at}</small>
              </a>
            `;
          });
          notifList.innerHTML = html;
        } else {
          notifList.innerHTML = `
            <div class="text-center text-muted p-3">
              <span>No new notifications</span>
            </div>
          `;
        }
      }
    } catch (e) {
      console.error("Failed to load notifications:", e);
    }
  }

  function getNotificationIcon(type) {
    const icons = {
      "follow": "bi bi-person-plus",
      "purchase": "bi bi-bag-check",
      "comment": "bi bi-chat-left-text",
    };
    return icons[type] || "bi bi-info-circle";
  }

  pollNotifs(); // Immediate first call
  notifInterval = setInterval(pollNotifs, 30000);
}

document.addEventListener("DOMContentLoaded", startNotifPolling);

// ── Skill Tag Input Enhancement ──────────────────
// Converts comma-separated skill inputs into visual tags while typing
document.addEventListener("DOMContentLoaded", () => {
  const skillInputs = document.querySelectorAll('input[name="skills_offered"], input[name="skills_wanted"]');

  skillInputs.forEach(input => {
    input.addEventListener("keydown", (e) => {
      // Auto-capitalize first letter of each skill on comma
      if (e.key === ",") {
        const val = input.value;
        // Nothing to do — just let it type naturally
      }
    });

    // Trim whitespace on blur
    input.addEventListener("blur", () => {
      const parts = input.value.split(",").map(s => s.trim()).filter(Boolean);
      input.value = parts.join(", ");
    });
  });
});

// ── Browse Page: Live Search ─────────────────────
document.addEventListener("DOMContentLoaded", () => {
  const searchInput = document.querySelector(".search-input");
  if (!searchInput) return;

  let debounceTimer;
  searchInput.addEventListener("input", () => {
    clearTimeout(debounceTimer);
    debounceTimer = setTimeout(() => {
      // Auto-submit the search form after 600ms pause
      const form = searchInput.closest("form");
      if (form && searchInput.value.length > 2) {
        form.submit();
      }
    }, 600);
  });
});

// ── Animated Counter for Stats ───────────────────
function animateCounter(el) {
  const target = parseInt(el.textContent, 10);
  if (isNaN(target) || target === 0) return;

  let current = 0;
  const step = Math.ceil(target / 40);
  const timer = setInterval(() => {
    current += step;
    if (current >= target) {
      current = target;
      clearInterval(timer);
    }
    el.textContent = current;
  }, 25);
}

document.addEventListener("DOMContentLoaded", () => {
  // Observe stat numbers and animate when visible
  const statNums = document.querySelectorAll(".stat-num");
  if (!statNums.length) return;

  const observer = new IntersectionObserver((entries) => {
    entries.forEach(entry => {
      if (entry.isIntersecting) {
        animateCounter(entry.target);
        observer.unobserve(entry.target);
      }
    });
  }, { threshold: 0.5 });

  statNums.forEach(el => observer.observe(el));
});

// ── Confirm Delete / Reject actions ─────────────
document.addEventListener("DOMContentLoaded", () => {
  // Handled inline via onclick="return confirm(...)" in templates
  // This is just a fallback graceful degradation
});

// ── Scroll to bottom of chat on load ────────────
document.addEventListener("DOMContentLoaded", () => {
  const msgs = document.getElementById("messages");
  if (msgs) {
    msgs.scrollTop = msgs.scrollHeight;
  }
});

// ── Navbar active link highlight ─────────────────
document.addEventListener("DOMContentLoaded", () => {
  const currentPath = window.location.pathname;
  const navLinks = document.querySelectorAll(".ss-navbar .nav-link");
  navLinks.forEach(link => {
    const href = link.getAttribute("href");
    if (href && currentPath.startsWith(href) && href !== "/") {
      link.style.color = "var(--accent)";
      link.style.background = "rgba(110,232,154,.08)";
    }
  });
});
