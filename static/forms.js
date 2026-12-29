// Keep submitted values in their original controls. Never copy credentials into summaries.
(() => {
  const form = document.querySelector("main form[method=post]:has(.field)");
  if (!form) return;
  const control = (name) => form.elements.namedItem(name);
  const status = control("status");
  const reason = control("reason");
  if (status?.tagName === "SELECT" && reason) {
    function explain() {
      reason.required = status.value === "Rejected";
    }
    status.addEventListener("change", explain);
    explain();
  }
  for (const field of form.querySelectorAll(".field :is(input,select)")) {
    field.addEventListener("input", () => {
      field.removeAttribute("aria-invalid");
      field.closest(".field").querySelector(".errorlist")?.remove();
    });
    field.addEventListener("blur", () => {
      if (field.value && !field.validity.valid) field.setAttribute("aria-invalid", "true");
    });
  }

  const signup = Boolean(control("role") && control("password2"));
  const units = control("units");
  if (!signup && !units) return;
  const group = control("group");
  const submit = form.querySelector("button.primary");
  const fields = [...form.querySelectorAll(".field")];
  const steps = signup ? ["Profile", "Password", "Review"] : ["Details", "Review"];
  const last = steps.length - 1;
  const invalid = form.querySelector(".errorlist");
  const labels = document.createElement("div");
  labels.className = "progress-head";
  labels.setAttribute("aria-live", "polite");
  const meter = document.createElement("progress");
  meter.setAttribute("aria-label", "Form progress");
  meter.max = steps.length;
  const summary = document.createElement("section");
  summary.className = "review";
  const heading = document.createElement("h2");
  heading.tabIndex = -1;
  heading.textContent = signup
    ? "Check your details"
    : "Review your " + (group.disabled ? "donation" : "request");
  const info = document.createElement("dl");
  const note = document.createElement("p");
  note.className = "hint";
  note.textContent = signup
    ? "Your password stays private. Sign in after your account is created."
    : "Your submission will be pending until an administrator reviews it.";
  summary.append(heading, info, note);
  const back = document.createElement("button");
  back.type = "button";
  back.className = "back";
  back.textContent = "Back";
  const next = document.createElement("button");
  next.className = "primary next";
  next.type = "button";
  next.textContent = "Continue →";
  form.prepend(labels, meter);
  form.insertBefore(summary, submit);
  form.insertBefore(back, submit);
  form.insertBefore(next, submit);
  const partitions = fields.map((field) =>
    Number(signup && Boolean(field.querySelector('[type="password"]'))),
  );
  let step = invalid ? partitions[fields.indexOf(invalid.closest(".field"))] || 0 : 0;

  function preview() {
    const labels = signup
      ? { role: "Account type", first_name: "Display name", email: "Email", group: "Blood group" }
      : { group: "Blood group", units: "Units" };
    info.replaceChildren();
    for (const [id, label] of Object.entries(labels)) {
      const input = control(id);
      const dt = document.createElement("dt"),
        dd = document.createElement("dd");
      dt.textContent = label;
      dd.textContent = !input.value
        ? "Unspecified"
        : input.tagName === "SELECT"
          ? input.selectedOptions[0].text
          : input.value.trim();
      info.append(dt, dd);
    }
  }
  function show(index, initial = false) {
    const direction = index > step ? 1 : -1;
    step = index;
    labels.textContent = "Step " + (step + 1) + " of " + steps.length + "  ·  " + steps[step];
    meter.value = step + 1;
    fields.forEach((field, i) => (field.hidden = partitions[i] !== step));
    back.hidden = step === 0;
    next.hidden = step === last;
    submit.hidden = step !== last;
    summary.hidden = step !== last;
    if (step === last) preview();
    if (initial) return;
    const visible = step === last ? [summary] : fields.filter((field) => !field.hidden);
    if (!matchMedia("(prefers-reduced-motion:reduce)").matches) {
      visible.forEach((field) =>
        field.animate(
          [
            { opacity: 0.28, transform: "translateX(" + direction * 12 + "px)" },
            { opacity: 1, transform: "none" },
          ],
          { duration: 260 },
        ),
      );
    }
    (step === last
      ? heading
      : visible
          .map((field) => field.querySelector("input:not(:disabled),select:not(:disabled)"))
          .find(Boolean) || next
    ).focus();
  }
  function advance() {
    for (const field of fields.filter((f) => !f.hidden)) {
      const input = field.querySelector("input,select");
      if (!input.reportValidity()) return;
    }
    show(step + 1);
  }
  if (signup) {
    const syncGroup = () => (group.required = control("role").value === "donor");
    control("role").addEventListener("change", syncGroup);
    syncGroup();
    const check = () =>
      control("password2").setCustomValidity(
        control("password1").value === control("password2").value
          ? ""
          : "The two passwords must match.",
      );
    control("password1").addEventListener("input", check);
    control("password2").addEventListener("input", check);
  } else {
    const help = document.createElement("p");
    help.className = "hint";
    help.id = "unit-guidance";
    units.setAttribute(
      "aria-describedby",
      [units.getAttribute("aria-describedby"), help.id].filter(Boolean).join(" "),
    );
    units.after(help);
    function update() {
      help.textContent = group.disabled
        ? "This donation uses your profile group " + group.value + ". Enter 1–100 whole units."
        : "Enter 1–100 whole units. A request does not reserve inventory.";
    }
    update();
  }
  form.addEventListener(
    "invalid",
    (event) => {
      const i = fields.indexOf(event.target.closest(".field"));
      if (i >= 0 && partitions[i] !== step) show(partitions[i]);
    },
    true,
  );
  form.addEventListener(
    "submit",
    (event) => {
      if (step !== last) {
        event.preventDefault();
        event.stopImmediatePropagation();
        advance();
        return;
      }
      preview();
    },
    true,
  );
  form.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && event.target.matches("input") && step < last) {
      event.preventDefault();
      advance();
    }
  });
  back.onclick = () => show(step - 1);
  next.onclick = advance;
  form.classList.add("guided");
  show(step, true);
})();

const signIn = document.querySelector(".sign-in");
if (signIn) {
  signIn.querySelectorAll(".field input").forEach((input) => {
    input.placeholder = " ";
    input.closest(".field").classList.add("floating");
  });
}
