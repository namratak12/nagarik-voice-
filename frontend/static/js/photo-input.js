// Photo buttons (templates/partials/photo_button.html): show the names of the chosen photos under the button.
document.querySelectorAll("[data-photo-input]").forEach((input) =>
  input.addEventListener("change", () => {
    const names = [...input.files].map((file) => file.name).join(", ");
    const label = input.closest("label")?.querySelector("[data-photo-names]");
    if (label && names) label.textContent = names;
  })
);
