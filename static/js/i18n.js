// Language selection and text application. Text dictionaries live in language.js.
(function () {
  const app = window.QRApp || (window.QRApp = {});
  const languageStorageKey = "qr_language";

  function createI18n({ languageConfig, elements = {}, serverLocalized = false }) {
    if (!languageConfig) {
      throw new Error("Missing language configuration. Load language.js before i18n.js.");
    }

    const { supportedLanguages, translations } = languageConfig;
    const languageButton = document.querySelector("#language-button");
    const languageButtonFlag = document.querySelector("#language-button-flag");
    const languageButtonCode = document.querySelector("#language-button-code");
    const languageMenu = document.querySelector("#language-menu");
    const languageChoices = languageMenu.querySelectorAll("[data-language]");
    const applyCallbacks = [];
    let currentLanguage = "en";
    let lastStatus = null;

    function hasTranslation(key) {
      return Boolean(translations[currentLanguage]?.[key] || translations.en[key]);
    }

    function translate(key, params = {}) {
      const template = translations[currentLanguage]?.[key] || translations.en[key] || key;
      return template.replace(/\{(\w+)\}/g, (_match, name) => params[name] ?? "");
    }

    function resolveMessage(messageOrKey, params = {}) {
      return hasTranslation(messageOrKey) ? translate(messageOrKey, params) : messageOrKey;
    }

    function getStoredLanguage() {
      try {
        return window.localStorage.getItem(languageStorageKey);
      } catch (_error) {
        return null;
      }
    }

    function storeLanguage(language) {
      try {
        window.localStorage.setItem(languageStorageKey, language);
      } catch (_error) {
        // Language selection still works for the current page when storage is unavailable.
      }
    }

    function chooseInitialLanguage() {
      const storedLanguage = getStoredLanguage();
      if (supportedLanguages[storedLanguage]) {
        return storedLanguage;
      }

      const browserLanguages = navigator.languages?.length ? navigator.languages : [navigator.language];
      for (const browserLanguage of browserLanguages) {
        const language = String(browserLanguage || "").toLowerCase().split("-")[0];
        if (supportedLanguages[language]) {
          return language;
        }
      }

      return "en";
    }

    function updateLanguageControls() {
      const language = supportedLanguages[currentLanguage];
      renderFlags(languageButtonFlag, language.flags);
      languageButtonCode.textContent = language.code;

      languageChoices.forEach((choice) => {
        const selected = choice.dataset.language === currentLanguage;
        choice.setAttribute("aria-current", selected ? (serverLocalized ? "page" : "true") : "false");
      });
    }

    function renderFlags(container, flags) {
      container.textContent = "";
      container.classList.toggle("language-flag-slot--pair", flags.length > 1);

      flags.forEach((flagName) => {
        const flag = document.createElement("span");
        flag.className = `flag flag--${flagName}`;
        container.append(flag);
      });
    }

    function applyTranslations() {
      if (!serverLocalized) {
        document.documentElement.lang = currentLanguage;
        document.title = translate("meta.title");
        document
          .querySelector('meta[name="description"]')
          ?.setAttribute("content", translate("meta.description"));
      }

      document.querySelectorAll("[data-i18n]").forEach((element) => {
        element.textContent = translate(element.dataset.i18n);
      });
      document.querySelectorAll("[data-i18n-placeholder]").forEach((element) => {
        element.setAttribute("placeholder", translate(element.dataset.i18nPlaceholder));
      });
      document.querySelectorAll("[data-i18n-aria-label]").forEach((element) => {
        element.setAttribute("aria-label", translate(element.dataset.i18nAriaLabel));
      });
      document.querySelectorAll("[data-i18n-alt]").forEach((element) => {
        element.setAttribute("alt", translate(element.dataset.i18nAlt));
      });
      document.querySelectorAll("[data-i18n-title]").forEach((element) => {
        element.setAttribute("title", translate(element.dataset.i18nTitle));
      });
      document.querySelectorAll("[data-legal-link]").forEach((link) => {
        link.setAttribute("href", `${link.dataset[currentLanguage]}${link.hash}`);
      });

      updateLanguageControls();
      if (lastStatus) {
        elements.statusBox.textContent = resolveMessage(lastStatus.message, lastStatus.params);
      }
      if (elements.resetDelight?.hidden === false) {
        elements.resetDelight.textContent = translate("delight.reset");
      }
      applyCallbacks.forEach((callback) => callback());
    }

    function setLanguage(language) {
      if (!supportedLanguages[language]) {
        return;
      }

      currentLanguage = language;
      storeLanguage(language);
      applyTranslations();
    }

    function setLanguageMenuOpen(isOpen) {
      languageMenu.hidden = !isOpen;
      languageButton.setAttribute("aria-expanded", String(isOpen));
    }

    function setStatus(message, type = "info", params = {}) {
      lastStatus = { message, params };
      elements.statusBox.textContent = resolveMessage(message, lastStatus.params);
      elements.statusBox.dataset.state = type;
    }

    function bindEvents() {
      languageButton.hidden = false;
      languageButton.addEventListener("click", () => {
        setLanguageMenuOpen(languageMenu.hidden);
      });
      languageChoices.forEach((choice) => {
        choice.addEventListener("click", () => {
          const language = choice.dataset.language;
          if (serverLocalized) {
            storeLanguage(language);
            return;
          }
          setLanguage(language);
          setLanguageMenuOpen(false);
          languageButton.focus();
        });
      });
      document.addEventListener("click", (event) => {
        if (languageButton.contains(event.target) || languageMenu.contains(event.target)) {
          return;
        }

        setLanguageMenuOpen(false);
      });
      document.addEventListener("focusin", (event) => {
        if (!languageMenu.hidden && event.target !== languageButton && !languageMenu.contains(event.target)) {
          setLanguageMenuOpen(false);
        }
      });
      document.addEventListener("keydown", (event) => {
        if (event.key === "Escape" && !languageMenu.hidden) {
          const focusWasInMenu = languageMenu.contains(document.activeElement);
          setLanguageMenuOpen(false);
          if (focusWasInMenu) {
            languageButton.focus();
          }
        }
      });
    }

    function addApplyListener(callback) {
      applyCallbacks.push(callback);
    }

    function init() {
      currentLanguage = serverLocalized ? document.documentElement.lang : chooseInitialLanguage();
      applyTranslations();
    }

    return {
      addApplyListener,
      applyTranslations,
      bindEvents,
      init,
      resolveMessage,
      setLanguage,
      setLanguageMenuOpen,
      setStatus,
      translate,
    };
  }

  app.createI18n = createI18n;
  if (document.body.hasAttribute("data-server-localized")) {
    const i18n = createI18n({ languageConfig: window.qrLanguageConfig, serverLocalized: true });
    i18n.bindEvents();
    i18n.init();
  }
}());
