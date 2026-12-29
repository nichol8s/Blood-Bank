document.documentElement.classList.add("js");
const reduced = matchMedia("(prefers-reduced-motion:reduce)");
const compact = matchMedia("(max-width:900px)");
const nav = document.getElementById("navigation");
const trigger = document.querySelector(".toggle");
const aside = document.querySelector("aside");
const fold = document.querySelector(".fold");
const veil = document.querySelector(".veil");
const site = document.querySelector(".mast");
const topbar = document.querySelector(".top");

function drawer(show, restore = false) {
  if (!trigger || !nav) return;
  const open = show && compact.matches;
  nav.classList.toggle("open", open);
  trigger.setAttribute("aria-expanded", String(open));
  document.documentElement.classList.toggle("drawer-active", open);
  document.querySelector("main").inert = open;
  document.querySelector(".skip").inert = open;
  if (veil) veil.hidden = !open;
  if (aside) {
    topbar.inert = open;
    if (open) {
      aside.setAttribute("role", "dialog");
      aside.setAttribute("aria-modal", "true");
    } else {
      aside.removeAttribute("role");
      aside.removeAttribute("aria-modal");
    }
  }
  if (site) {
    site.querySelector(".brand").inert = open;
    site.querySelector(".actions").inert = open;
  }
  if (open) nav.querySelector("a")?.focus();
  else if (restore) trigger.focus();
}
trigger?.addEventListener("click", () => drawer(!nav.classList.contains("open")));
nav?.querySelector(".drawer-x")?.addEventListener("click", () => drawer(false, true));
document.addEventListener("click", (event) => {
  if (
    nav?.classList.contains("open") &&
    !trigger.contains(event.target) &&
    (!nav.contains(event.target) || event.target.closest("a"))
  )
    drawer(false);
  document.querySelectorAll(".top details[open]").forEach((menu) => {
    if (!menu.contains(event.target)) menu.open = false;
  });
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") {
    if (nav?.classList.contains("open")) drawer(false, true);
    document.querySelectorAll(".top details[open]").forEach((menu) => {
      menu.open = false;
      menu.querySelector("summary").focus();
    });
  }
  if (event.key === "Tab" && nav?.classList.contains("open")) {
    const nodes = [...nav.querySelectorAll("summary,a,button")].filter(
      (node) => node.getClientRects().length,
    );
    const first = nodes[0],
      last = nodes.at(-1);
    if (document.activeElement === (event.shiftKey ? first : last)) {
      event.preventDefault();
      (event.shiftKey ? last : first).focus();
    }
  }
});
document.addEventListener("focusin", (event) => {
  document.querySelectorAll(".top details[open]").forEach((menu) => {
    if (!menu.contains(event.target)) menu.open = false;
  });
  if (nav?.classList.contains("open") && !nav.contains(event.target) && event.target !== trigger)
    drawer(false);
});
compact.addEventListener("change", () => drawer(false));
document.querySelector("[role=alert]")?.focus();

if (aside) {
  const links = [...aside.querySelectorAll("nav a")];
  const path = location.pathname;
  const current =
    links.find((a) => path.startsWith(a.pathname)) ||
    links.find(
      (a) => path.startsWith("/new/") && a.pathname.endsWith("/" + path.split("/")[2] + "/"),
    ) ||
    links.find((a) => a.pathname === document.querySelector(".trail a:last-of-type")?.pathname);
  current?.setAttribute("aria-current", "page");
  function compactRail(closed) {
    document.body.classList.toggle("folded", closed);
    fold.setAttribute("aria-expanded", String(!closed));
    fold.setAttribute("aria-label", closed ? "Expand sidebar" : "Collapse sidebar");
    for (const link of links) {
      link.title = link.textContent.trim();
      link.setAttribute("aria-label", link.title);
    }
  }
  fold.addEventListener("click", () => {
    const folded = !document.body.classList.contains("folded");
    compactRail(folded);
    try {
      if (folded) sessionStorage.setItem("bank-rail", "folded");
      else sessionStorage.removeItem("bank-rail");
    } catch {
      /* A restricted browser can still toggle this page's rail. */
    }
  });
  // Only layout preference survives navigation. No account or form data.
  function railPreference() {
    try {
      compactRail(!compact.matches && sessionStorage.getItem("bank-rail") === "folded");
    } catch {
      compactRail(false);
    }
  }
  railPreference();
  compact.addEventListener("change", railPreference);
  aside.querySelectorAll("nav details").forEach((section) => {
    section.addEventListener("toggle", () => {
      if (!section.open && !compact.matches && document.body.classList.contains("folded"))
        section.open = true;
    });
  });
  fold.addEventListener("click", () => {
    if (document.body.classList.contains("folded"))
      aside.querySelectorAll("details").forEach((el) => (el.open = true));
  });
}

const confirmBox = document.querySelector("#confirm-dialog");
for (const form of document.querySelectorAll("form")) {
  if (form.method === "dialog") continue;
  form.addEventListener("submit", (event) => {
    if (event.defaultPrevented) return;
    if (form.hasAttribute("aria-busy")) {
      event.preventDefault();
      return;
    }
    if (form.dataset.confirm && confirmBox?.showModal && !form.dataset.confirmed) {
      event.preventDefault();
      confirmBox.querySelector("p").textContent = form.dataset.confirm;
      const state = form.querySelector("select[name=status]");
      confirmBox.querySelector("[value=yes]").textContent = state
        ? state.selectedOptions[0].textContent
        : "Confirm";
      confirmBox.returnValue = "";
      confirmBox.addEventListener(
        "close",
        () => {
          if (confirmBox.returnValue === "yes") {
            form.dataset.confirmed = "yes";
            form.requestSubmit();
            delete form.dataset.confirmed;
          }
        },
        { once: true },
      );
      confirmBox.showModal();
      return;
    }
    form.setAttribute("aria-busy", "true");
    const panel = form.closest(".panel");
    if (form.method === "get") panel?.classList.add("fetching");
  });
}
if (confirmBox) {
  const dismiss = (event) => {
    if (reduced.matches || event.submitter?.value === "yes") return;
    event.preventDefault();
    if (confirmBox.classList.contains("closing")) return;
    confirmBox.classList.add("closing");
    setTimeout(() => {
      confirmBox.classList.remove("closing");
      confirmBox.close("back");
    }, 130);
  };
  confirmBox.addEventListener("cancel", dismiss);
  confirmBox.querySelector("form").addEventListener("submit", dismiss);
}
window.addEventListener("pageshow", () => {
  document.querySelectorAll("form").forEach((form) => form.removeAttribute("aria-busy"));
  document.querySelectorAll(".fetching").forEach((el) => el.classList.remove("fetching"));
  drawer(false);
});
window.addEventListener("pagehide", () => drawer(false));
const anchors = [...document.querySelectorAll(".mast nav a")];
if (anchors.length) {
  const sections = anchors.map((link) => document.getElementById(link.hash.slice(1)));
  let last = -1;
  function currentSection() {
    const bottom = Math.ceil(scrollY + innerHeight) >= document.documentElement.scrollHeight;
    const index = bottom
      ? sections.length - 1
      : sections.findLastIndex(
          (section) => section.getBoundingClientRect().top <= innerHeight * 0.35,
        );
    if (index === last) return;
    last = index;
    anchors.forEach((link, i) => {
      if (i === index) link.setAttribute("aria-current", "location");
      else link.removeAttribute("aria-current");
    });
  }
  addEventListener("scroll", currentSection, { passive: true });
  currentSection();
}
if (!reduced.matches) {
  document.querySelectorAll(".portal .panel, .metrics a, .guest .narrow").forEach((panel, i) => {
    panel.animate(
      [
        { opacity: 0.35, transform: "translateY(10px)" },
        { opacity: 1, transform: "none" },
      ],
      {
        duration: 320,
        delay: Math.min(i * 33, 160),
        easing: "cubic-bezier(.19,.77,.24,1)",
        fill: "backwards",
      },
    );
  });
}

for (const toast of document.querySelectorAll(".notice[role=status]")) {
  const dismiss = document.createElement("button");
  dismiss.type = "button";
  dismiss.textContent = "×";
  dismiss.setAttribute("aria-label", "Dismiss message");
  dismiss.addEventListener("click", () => toast.remove());
  toast.append(dismiss);
  toast.closest("main").classList.add("recorded");
}

// A fast reload, resize or traversal may cancel an optional cross-document snapshot.
for (const name of ["pageswap", "pagereveal"]) {
  addEventListener(name, (event) => {
    const transition = event.viewTransition;
    if (!transition) return;
    // Native navigation still succeeds if Chrome cannot start its optional animation.
    transition.ready.catch(() => {});
    if (reduced.matches || document.documentElement.classList.contains("opening"))
      transition.skipTransition();
  });
}

document.querySelectorAll(".ledger .plot a").forEach((point) => {
  point.addEventListener("keydown", (event) => {
    if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
      event.preventDefault();
      const next =
        event.key === "ArrowRight" ? point.nextElementSibling : point.previousElementSibling;
      next?.focus();
    }
    if (event.key === "Escape") point.blur();
  });
});

