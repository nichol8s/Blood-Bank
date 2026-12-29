// Only direct visits and reloads get a curtain. No tracking cookie or storage.
(() => {
  const layer = document.querySelector("#pulse");
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const navigation = performance.getEntriesByType("navigation")[0]?.type;
  const returning =
    navigation === "back_forward" ||
    location.hash ||
    (navigation !== "reload" &&
      document.referrer &&
      new URL(document.referrer).origin === location.origin);
  if (returning || reduced.matches) {
    layer.remove();
    if (!returning) document.documentElement.classList.add("quiet-start");
    return;
  }

  const root = document.documentElement;
  const listeners = new AbortController();
  const options = { signal: listeners.signal };
  const fallback = setTimeout(finish, 4450);
  function finish() {
    clearTimeout(fallback);
    listeners.abort();
    root.classList.remove("opening");
    layer.remove();
  }
  layer.hidden = false;
  root.classList.add("opening");
  layer.querySelector("button").addEventListener("click", finish, options);
  layer.addEventListener(
    "animationend",
    (event) => {
      if (event.animationName === "unveil") finish();
    },
    options,
  );
  document.addEventListener(
    "keydown",
    (event) => {
      if (event.key === "Escape") finish();
    },
    options,
  );
  // Keep the useful site links live, including during the handoff.
  document.addEventListener(
    "focusin",
    (event) => {
      if (!layer.contains(event.target)) finish();
    },
    options,
  );
  document.addEventListener(
    "pointerdown",
    (event) => {
      if (!layer.contains(event.target)) finish();
    },
    options,
  );
  for (const name of ["pagehide", "hashchange"]) window.addEventListener(name, finish, options);
  reduced.addEventListener("change", finish, options);
})();
