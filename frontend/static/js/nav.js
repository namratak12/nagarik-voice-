// Opens and closes the mobile navigation menu.
document.addEventListener("DOMContentLoaded", () => {
  const button = document.querySelector("[data-menu-toggle]");
  const menu = document.getElementById("mobile-menu");
  if (!button || !menu) return;

  button.addEventListener("click", () => {
    const open = button.getAttribute("aria-expanded") === "true";
    button.setAttribute("aria-expanded", String(!open));
    button.querySelector(".sr-only").textContent = open ? "Open menu" : "Close menu";
    menu.classList.toggle("hidden", open);
  });
});
