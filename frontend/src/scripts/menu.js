const header = document.querySelector(".topbar");
const toggle = document.querySelector("#menu-toggle");
const navigation = document.querySelector("#primary-nav");

if (header && toggle && navigation) {
  function setMenuOpen(open) {
    header.classList.toggle("menu-open", open);
    toggle.setAttribute("aria-expanded", String(open));
    toggle.setAttribute("aria-label", open ? "Close navigation menu" : "Open navigation menu");
    toggle.querySelector(".menu-toggle-label").textContent = open ? "Close" : "Menu";
  }

  toggle.addEventListener("click", () => {
    setMenuOpen(toggle.getAttribute("aria-expanded") !== "true");
  });
  navigation.querySelectorAll("a").forEach((link) =>
    link.addEventListener("click", () => setMenuOpen(false)));
  document.addEventListener("click", (event) => {
    if (!header.contains(event.target)) setMenuOpen(false);
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && toggle.getAttribute("aria-expanded") === "true") {
      setMenuOpen(false);
      toggle.focus();
    }
  });
  window.addEventListener("resize", () => {
    if (window.matchMedia("(min-width: 1101px)").matches) setMenuOpen(false);
  });
}
