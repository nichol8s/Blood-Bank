(() => {
  const reduced = matchMedia("(prefers-reduced-motion:reduce)");
  const hero = document.querySelector(".hero");
  const drop = hero.querySelector(".vessel");
  const plane = hero.querySelector(".anatomy");
  const simple =
    navigator.connection?.saveData ||
    navigator.hardwareConcurrency <= 2 ||
    matchMedia("(update:slow)").matches;
  let inFrame = false;
  let scheduled = 0;
  function active() {
    return !simple && !reduced.matches && inFrame && !document.hidden;
  }
  function refresh() {
    hero.classList.toggle("in-sight", active());
    if (!active()) {
      cancelAnimationFrame(scheduled);
      scheduled = 0;
      drop.removeAttribute("style");
      plane.style.removeProperty("translate");
    }
  }
  const visibility = new IntersectionObserver(([entry]) => {
    inFrame = entry.isIntersecting;
    refresh();
  });
  visibility.observe(hero);
  reduced.addEventListener("change", refresh);
  document.addEventListener("visibilitychange", refresh);
  window.addEventListener(
    "scroll",
    () => {
      if (!active() || scheduled) return;
      scheduled = requestAnimationFrame(() => {
        scheduled = 0;
        plane.style.translate = "0 " + Math.min(scrollY * 0.085, 62) + "px";
      });
    },
    { passive: true },
  );
  hero.addEventListener(
    "pointermove",
    (e) => {
      if (!active()) return;
      const bounds = hero.getBoundingClientRect();
      const x = (e.clientX - bounds.left) / bounds.width - 0.5;
      const y = (e.clientY - bounds.top) / bounds.height - 0.5;
      drop.style.setProperty("--mx", x * 32 + "px");
      drop.style.setProperty("--my", y * 22 + "px");
      drop.style.setProperty("--tilt", x * 8 + "deg");
    },
    { passive: true },
  );
  const reset = () => drop.removeAttribute("style");
  for (const name of ["pointerleave", "pointercancel", "touchend"])
    hero.addEventListener(name, reset, { passive: true });
  for (const link of hero.querySelectorAll(".copy a")) {
    link.addEventListener("pointermove", (e) => {
      if (!active() || e.pointerType !== "mouse") return;
      const r = link.getBoundingClientRect();
      link.style.translate =
        (e.clientX - r.left - r.width / 2) * 0.045 +
        "px " +
        (e.clientY - r.top - r.height / 2) * 0.09 +
        "px";
    });
    link.addEventListener("pointerleave", () => link.style.removeProperty("translate"));
  }
  const facts = JSON.parse(document.getElementById("group-facts").textContent);
  const display = document.getElementById("group-info");
  const choices = [...document.querySelectorAll(".types a")];
  choices.forEach((link, index) => {
    link.addEventListener("keydown", (event) => {
      const offset = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: 4, ArrowUp: -4 }[event.key];
      if (offset) {
        event.preventDefault();
        const next = choices[(index + offset + choices.length) % choices.length];
        next.focus();
        next.click();
      }
      if (event.key === " ") {
        event.preventDefault();
        link.click();
      }
    });
    link.addEventListener("click", (event) => {
      if (event.ctrlKey || event.shiftKey || event.metaKey) return;
      event.preventDefault();
      const code = link.textContent.trim();
      choices.forEach((a) => a.setAttribute("aria-pressed", String(a === link)));
      display.querySelector("strong").textContent = code;
      display.querySelector("b").textContent = code.slice(0, -1);
      display.querySelector("b:last-of-type").textContent = code.slice(-1);
      display.querySelectorAll("span").forEach((node, i) => (node.textContent = facts[code][i]));
      if (!reduced.matches) {
        display.animate(
          [
            { opacity: 0.35, transform: "translateY(8px)" },
            { opacity: 1, transform: "none" },
          ],
          { duration: 300 },
        );
        link.animate([{ scale: 0.95 }, { scale: 1 }], { duration: 210 });
      }
    });
  });
  if (!simple && !reduced.matches) {
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach(({ target, isIntersecting }) => {
          if (!isIntersecting) return;
          observer.unobserve(target);
          if (reduced.matches) return;
          target
            .querySelectorAll(".eyebrow,h2,article,.explorer,details")
            .forEach((node, index) => {
              node.animate(
                [
                  { opacity: 0.18, transform: "translateY(19px)", clipPath: "inset(0 0 36%)" },
                  { opacity: 1, transform: "none", clipPath: "inset(0)" },
                ],
                {
                  duration: 610,
                  delay: index * 56,
                  easing: "cubic-bezier(.19,.76,.27,1)",
                  fill: "backwards",
                },
              );
            });
        });
      },
      { rootMargin: "0px 0px -3% 0px" },
    );
    document
      .querySelectorAll("#process,#groups,#faq")
      .forEach((section) => observer.observe(section));
  }
  const nav = document.querySelector(".mast nav");
  const marker = document.createElement("span");
  marker.className = "indicator";
  nav.append(marker);
  function move() {
    const current = nav.querySelector("[aria-current]");
    if (current)
      marker.style.transform =
        "translateX(" + (current.offsetLeft + current.offsetWidth / 2 - 11) + "px)";
  }
  new MutationObserver(move).observe(nav, {
    attributes: true,
    attributeFilter: ["aria-current"],
    subtree: true,
  });
  new ResizeObserver(move).observe(nav);
  move();
})();
