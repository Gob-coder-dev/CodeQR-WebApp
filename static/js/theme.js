(function () {
  const root = document.documentElement;
  root.classList.add("js");
  const preference = window.matchMedia("(prefers-color-scheme: dark)");
  const cookieName = "qr_theme";

  function readTheme() {
    try {
      const prefix = `${cookieName}=`;
      const entry = document.cookie.split(";").map((part) => part.trim())
        .find((part) => part.startsWith(prefix));
      const value = entry?.slice(prefix.length);
      return value === "dark" || value === "light" ? value : null;
    } catch {
      return null;
    }
  }

  function rememberTheme(theme) {
    try {
      const secure = location.protocol === "https:" ? "; Secure" : "";
      document.cookie = `${cookieName}=${theme}; Path=/; Max-Age=31536000; SameSite=Lax${secure}`;
    } catch {
      // The toggle still works for this page when cookies are unavailable.
    }
  }

  const storedTheme = readTheme();
  if (storedTheme) {
    root.dataset.theme = storedTheme;
  }

  document.addEventListener("DOMContentLoaded", () => {
    const button = document.querySelector("#theme-button");
    if (!button) {
      return;
    }

    function currentTheme() {
      return root.dataset.theme || (preference.matches ? "dark" : "light");
    }

    function updateButton() {
      button.setAttribute("aria-pressed", String(currentTheme() === "dark"));
    }

    button.addEventListener("click", () => {
      const theme = currentTheme() === "dark" ? "light" : "dark";
      root.dataset.theme = theme;
      updateButton();
      rememberTheme(theme);
    });
    preference.addEventListener("change", updateButton);
    updateButton();
    button.hidden = false;
  });
}());
