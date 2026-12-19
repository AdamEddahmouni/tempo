// Single place for the product name in previews. The real app gets the same single module.
window.BRAND = { name: "Adaptive Deal Intelligence", note: "working name" };
document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll("[data-brand]").forEach((el) => (el.textContent = window.BRAND.name));
});
